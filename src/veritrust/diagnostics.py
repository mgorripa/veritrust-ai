"""Conservative evidence-backed localization for small FIFO RTL fixtures.

This module interprets a very small *boolean expression subset* of Verilog. It
never changes an HDL design, guesses a repair, or establishes general semantic
equivalence. The independently evaluated simulator remains the arbiter of truth.
"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass

from .vectors import make_steps


class UnsupportedExpression(ValueError):
    """Outside the explicitly supported syntax; refuse to speculate."""


_TOKEN = re.compile(r"\s*(\&\&|\|\||!|\(|\)|1'b[01]|[a-zA-Z_]\w*)")
_GATE = re.compile(r"\bwire\s+(do_read|do_write)\s*=\s*([^;]+);", re.MULTILINE)


def evaluate_boolean(expression: str, signals: dict[str, bool]) -> bool:
    """Evaluate only !, &&, ||, parentheses, booleans and named signals."""
    tokens: list[str] = []
    offset = 0
    while offset < len(expression):
        if not expression[offset:].strip():
            break
        match = _TOKEN.match(expression, offset)
        if not match:
            raise UnsupportedExpression(f"Unsupported boolean RTL at offset {offset}")
        tokens.append(match.group(1))
        offset = match.end()
    if len(tokens) > 100:
        raise UnsupportedExpression("Boolean gate is too complex for conservative evaluation")
    idx = 0

    def atom() -> bool:
        nonlocal idx
        if idx >= len(tokens):
            raise UnsupportedExpression("Missing boolean operand")
        tok = tokens[idx]
        idx += 1
        if tok == "!":
            return not atom()
        if tok == "(":
            value = or_expr()
            if idx >= len(tokens) or tokens[idx] != ")":
                raise UnsupportedExpression("Mismatched parentheses")
            idx += 1
            return value
        if tok in ("1'b0", "1'b1"):
            return tok == "1'b1"
        if tok not in signals:
            raise UnsupportedExpression(f"Unknown signal {tok!r}")
        return signals[tok]

    def and_expr() -> bool:
        nonlocal idx
        value = atom()
        while idx < len(tokens) and tokens[idx] == "&&":
            idx += 1
            rhs = atom()
            value = value and rhs
        return value

    def or_expr() -> bool:
        nonlocal idx
        value = and_expr()
        while idx < len(tokens) and tokens[idx] == "||":
            idx += 1
            rhs = and_expr()
            value = value or rhs
        return value

    result = or_expr()
    if idx != len(tokens):
        raise UnsupportedExpression("Unexpected trailing boolean operator")
    return result


@dataclass(frozen=True)
class FifoDecisionEvidence:
    family: str
    first_failing_step: int
    previous_verified_occupancy: int
    write_en: int
    read_en: int
    expected_read_accepted: bool
    expected_write_accepted: bool
    source_read_accepted: bool
    source_write_accepted: bool
    source_read_expression: str
    source_write_expression: str
    matches_expected_read: bool
    matches_expected_write: bool
    interpretation: str

    def public(self) -> dict:
        return asdict(self)

    def prompt(self) -> str:
        read_ok = int(self.source_read_accepted)
        write_ok = int(self.source_write_accepted)
        expected_write = int(self.expected_write_accepted)
        expected_read = int(self.expected_read_accepted)
        return (
            "INDEPENDENT FIFO DECISION TRACE (restricted boolean interpreter; "
            "not a general Verilog proof):\n"
            f"Cycle {self.first_failing_step} starts from occupancy="
            f"{self.previous_verified_occupancy}, established by the previous passing step.\n"
            f"Inputs write_en={self.write_en}, read_en={self.read_en}.\n"
            f"Reference contract: accept_read={expected_read}, accept_write={expected_write}.\n"
            f"Current source: do_read = {self.source_read_expression} -> {read_ok}; "
            f"do_write = {self.source_write_expression} -> {write_ok}.\n"
            f"{self.interpretation}\n"
            "The do_write/do_read outputs describe whether operations are ACCEPTED "
            "before the clock edge. Occupancy is a downstream effect. "
            "Prioritize the earliest violated contract; verify with the simulator. "
            "Do not modify the testbench or reference model."
        )


def fifo_decision_evidence(source: str, failure_step: int | None) -> FifoDecisionEvidence | None:
    """Explain an observed FIRST failing FIFO edge using prior verified state.

    Strictly restricted to the fixture's do_read/do_write combinational gates.
    Incomplete/unknown expressions yield None rather than a fabricated claim.
    """
    if type(failure_step) is not int or failure_step <= 0:
        return None
    steps = make_steps("fifo")
    if failure_step >= len(steps):
        return None
    prior_count = steps[failure_step - 1].expected["count"]
    signals = {
        "write_en": bool(steps[failure_step].inputs["write_en"]),
        "read_en": bool(steps[failure_step].inputs["read_en"]),
        "full": prior_count == 4,
        "empty": prior_count == 0,
    }
    assignments = dict(_GATE.findall(source))
    if set(assignments) != {"do_read", "do_write"}:
        return None
    try:
        source_read = evaluate_boolean(assignments["do_read"], signals)
        source_write = evaluate_boolean(assignments["do_write"], {**signals, "do_read": source_read})
    except UnsupportedExpression:
        return None
    expected_read = signals["read_en"] and not signals["empty"]
    expected_write = signals["write_en"] and (not signals["full"] or expected_read)
    if source_write != expected_write:
        interpretation = (
            "CAUSAL MISMATCH: source do_write differs from the expected write-acceptance "
            "decision at the failure edge. Rewriting only the count update cannot correct "
            "an incorrect acceptance decision."
        )
    elif source_read != expected_read:
        interpretation = (
            "CAUSAL MISMATCH: source do_read differs from expected read acceptance at "
            "this edge. Investigate the read gate before modifying downstream updates."
        )
    else:
        interpretation = (
            "Both modeled acceptance gates agree with the reference on this edge. "
            "Investigate downstream state updates; this check cannot localize the bug."
        )
    return FifoDecisionEvidence(
        family="fifo", first_failing_step=failure_step,
        previous_verified_occupancy=prior_count,
        write_en=int(signals["write_en"]), read_en=int(signals["read_en"]),
        expected_read_accepted=expected_read, expected_write_accepted=expected_write,
        source_read_accepted=source_read, source_write_accepted=source_write,
        source_read_expression=assignments["do_read"].strip(),
        source_write_expression=assignments["do_write"].strip(),
        matches_expected_read=source_read == expected_read,
        matches_expected_write=source_write == expected_write,
        interpretation=interpretation,
    )
