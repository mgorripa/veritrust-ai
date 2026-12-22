"""Minimal, reviewable RTL patches; never allow agents to rewrite the evaluator."""
from __future__ import annotations

import difflib
from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class PatchProposal:
    old: str
    new: str
    explanation: str
    origin: str

    def public(self) -> dict:
        return asdict(self)


# Deterministic repair baseline intentionally supports *only known mutations*.
# This is not an LLM: it is a transparent ceiling check on these toy fixtures.
# Never present these scores as generalization to real RTL repositories.
RULES: dict[str, PatchProposal] = {
    "fifo_full_drop": PatchProposal(
        "wire do_write = write_en && !full;",
        "wire do_write = write_en && (!full || do_read);",
        "At full occupancy, an accepted read frees a slot at the same edge.", "known-mutation-rule"
    ),
    "fifo_overflow": PatchProposal(
        "wire do_write = write_en;",
        "wire do_write = write_en && (!full || do_read);",
        "Ignore writes at full occupancy unless a read simultaneously frees a slot.", "known-mutation-rule"
    ),
    "arbiter_priority_flip": PatchProposal(
        "assign grant = req[1] ? 2'b10 : (req[0] ? 2'b01 : 2'b00);",
        "assign grant = req[0] ? 2'b01 : (req[1] ? 2'b10 : 2'b00);",
        "Honor requester zero's specified priority in the tie case.", "known-mutation-rule"
    ),
    "arbiter_multi_grant": PatchProposal(
        "assign grant = req;",
        "assign grant = req[0] ? 2'b01 : (req[1] ? 2'b10 : 2'b00);",
        "Use a one-hot priority encoder instead of mirroring simultaneous requests.", "known-mutation-rule"
    ),
    "counter_clear_priority": PatchProposal(
        "else if (enable) count <= count + 8'd1;\n        else if (clear) count <= 8'd0;",
        "else if (clear) count <= 8'd0;\n        else if (enable) count <= count + 8'd1;",
        "Clear must take precedence over enable when both are asserted.", "known-mutation-rule"
    ),
    "counter_missing_reset": PatchProposal(
        "if (rst) count <= count;",
        "if (rst) count <= 8'd0;",
        "Synchronous reset must initialize count rather than preserve unknown state.", "known-mutation-rule"
    ),
}


class PatchRejected(ValueError):
    pass


def apply_patch(source: str, proposal: PatchProposal) -> str:
    if not proposal.old.strip() or len(proposal.old) < 12:
        raise PatchRejected("Replace target must be nonempty and specific")
    if len(proposal.new) > 4096 or len(proposal.old) > 4096:
        raise PatchRejected("Patch hunk exceeds size limit")
    if source.count(proposal.old) != 1:
        raise PatchRejected("Expected exactly one matching hunk in source")
    # Defence-in-depth, not a complete parser or an isolation mechanism.
    forbidden = ("$system", "$fopen", "$fwrite", "$readmemh", "$readmemb", "`include", "`define")
    if any(item in proposal.new for item in forbidden):
        raise PatchRejected("Patch introduces an unapproved HDL operation")
    return source.replace(proposal.old, proposal.new, 1)


def diff_source(old: str, new: str, filename: str = "design.v") -> str:
    return "".join(difflib.unified_diff(old.splitlines(keepends=True), new.splitlines(keepends=True),
                                        fromfile=f"a/{filename}", tofile=f"b/{filename}"))
