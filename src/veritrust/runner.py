"""Agent workflow: plan -> observe -> propose -> independently check -> review.

The 'rules' backend is a reproducible mutation-specific *baseline*, not an LLM.
The 'ollama' backend is model-driven, but can NEVER change the testbench/oracle.
"""
from __future__ import annotations

import hashlib
import json
import re
import time
import uuid
from pathlib import Path

from .diagnostics import fifo_decision_evidence
from .fixtures import get_case
from .memory import Memory
from .ollama import ModelError, propose_fix
from .patches import RULES, PatchRejected, PatchProposal, apply_patch, diff_source
from .retrieval import compact_log, retrieve_relevant
from .router import select_tools
from .simulator import SimulatorUnavailable, build_testbench, run_simulation
from .vectors import make_steps
from .workspace import Workspace, utc_now


def reference_counterexample_context(family: str, source: str, failure_step: int | None) -> str:
    """Ground model feedback in independent test vectors, never in model claims.

    Combinational four-state examples can show a complete oracle truth table.
    Source-level explanation of the first ternary branch is deliberately
    conservative; it is NOT a general Verilog parser or formal proof engine.
    """
    if family != "arbiter" or type(failure_step) is not int:
        return ""
    vectors = make_steps(family)
    if not 0 <= failure_step < len(vectors):
        return ""
    vector = vectors[failure_step]
    req = vector.inputs.get("req")
    if type(req) is not int:
        return ""
    expected = vector.expected.get("grant")
    by_input = {step.inputs["req"]: step.expected["grant"] for step in vectors}
    table = "\n".join(
        f"  req=2'b{r:02b} -> required grant=2'b{g:02b}"
        for r, g in sorted(by_input.items())
    )
    lines = [
        "INDEPENDENT ORACLE CONTRACT (these inputs are all valid, including ties):",
        table,
        f"The observed counterexample req={req} (2'b{req:02b}) is a valid test input; "
        f"required grant={expected} (2'b{expected:02b}).",
        "The simulator and oracle determine correctness; do not dismiss or edit the testbench.",
    ]
    # Explain an actually observed outer ternary when the initial condition
    # is a request bit and the true branch is a Verilog binary literal.
    match = re.search(
        r"\bassign\s+grant\s*=\s*req\[(\d+)\]\s*\?\s*(\d+)'b([01]+)\s*:",
        source,
    )
    if match:
        bit = int(match.group(1))
        literal = int(match.group(3), 2)
        if bit < 32 and ((req >> bit) & 1):
            lines.append(
                f"STATIC OUTER-TERNARY EVALUATION: for req=2'b{req:02b}, req[{bit}]=1, so the OUTERMOST "
                f"ternary takes its true branch and outputs {match.group(2)}'b{match.group(3)} "
                f"(decimal {literal}). The inner fallback branch is unreachable for this input."
            )
            if expected != literal:
                lines.append(
                    f"This outer-branch output {literal} disagrees with the oracle's {expected}; "
                    "changing only the inner fallback cannot solve the counterexample."
                )
    return "\n".join(lines)


def is_layout_only_change(source: str, candidate: str) -> bool:
    """Cheap lexical filter, NOT Verilog semantic equivalence/formal proof."""
    return source != candidate and re.sub(r"\s+", "", source) == re.sub(r"\s+", "", candidate)


class Runner:
    def __init__(self, workspace: Workspace | None = None, model: str = "qwen2.5-coder:3b", max_attempts: int = 2):
        if not 1 <= max_attempts <= 5:
            raise ValueError("max_attempts must be between 1 and 5")
        self.workspace = workspace or Workspace()
        self.model = model
        self.max_attempts = max_attempts
        self.memory = Memory(self.workspace.root / "memory.sqlite3")

    def new(self, case_id: str, agent: str = "rules") -> dict:
        if agent not in {"rules", "none", "ollama"}:
            raise ValueError("Choose agent 'rules', 'none', or 'ollama'")
        case = get_case(case_id)
        run_id = uuid.uuid4().hex[:12]
        folder = self.workspace.run_dir(run_id)
        folder.mkdir(parents=True)
        (folder / "testbench.v").write_text(build_testbench(case.family), encoding="utf-8")
        query = f"Diagnose {case.family} RTL behavior, simulate, suggest fix, validate fix, read memory: {case.fault}"
        selected = select_tools(query)
        self.require_tool({"selected_tools": selected}, "read_spec")
        self.require_tool({"selected_tools": selected}, "read_memory")
        highlights = retrieve_relevant(case.specification, query, limit=4)
        return {"run_id": run_id, "created": utc_now(), "case": case.id,
                "family": case.family, "agent": agent, "model": self.model if agent == "ollama" else None,
                "status": "INITIALIZED", "expected_defective": case.defective,
                "source_sha256": hashlib.sha256(case.source.encode()).hexdigest(),
                "candidate_sha256": None, "spec_sha256": hashlib.sha256(case.specification.encode()).hexdigest(),
                "selected_tools": selected,
                "evidence": {"specification": highlights},
                "memory": self.memory.recall(subject=f"rtl:{case.id}",
                                             current_sources={case.rtl: case.source}),
                "baseline": None, "candidate": None, "proposal": None, "diff": None,
                "review": {"decision": "not_applicable", "reason": None, "at": None},
                "errors": [], "attempts": [], "trace": []}

    @staticmethod
    def require_tool(session: dict, tool_name: str) -> None:
        if tool_name not in {t["name"] for t in session["selected_tools"]}:
            raise PermissionError(f"Task-scoped tool {tool_name!r} is not selected")

    @staticmethod
    def record_span(session: dict, action: str, started: float, **details) -> None:
        session["trace"].append({"stage": action, "elapsed_ms": round((time.perf_counter()-started)*1000, 2),
                                 **details})

    def inspect(self, session: dict) -> dict:
        started = time.perf_counter()
        self.require_tool(session, "simulate")
        case = get_case(session["case"])
        try:
            result = run_simulation(case.family, case.source)
            folder = self.workspace.run_dir(session["run_id"])
            (folder / "baseline.log").write_text(result.stdout, encoding="utf-8")
            session["baseline"] = {**result.public(), "log": compact_log(result.stdout),
                                   "raw_log_artifact": "baseline.log"}
            session["status"] = "NO_DEFECT_DETECTED" if result.passed else "DEFECT_OBSERVED"
        except SimulatorUnavailable as exc:
            session["errors"].append(str(exc))
            session["status"] = "SIMULATOR_UNAVAILABLE"
        self.record_span(session, "inspect/simulate", started, status=session["status"])
        return session

    @staticmethod
    def _rule_proposal(source: str) -> PatchProposal | None:
        for proposal in RULES.values():
            if source.count(proposal.old) == 1:
                return proposal
        return None

    def repair(self, session: dict) -> dict:
        started = time.perf_counter()
        if session["status"] != "DEFECT_OBSERVED":
            return session
        if session["agent"] == "none":
            session["status"] = "UNRESOLVED"
            return session
        self.require_tool(session, "suggest_fix")
        self.require_tool(session, "validate_fix")
        case = get_case(session["case"])
        feedback = session["baseline"]["log"]["summary"]
        # The independent scoreboard already knows the counterexample inputs.
        # Present them to the LLM instead of expecting it to reverse-engineer
        # the stimulus from an output-only ASSERT_FAIL message.
        failed_at = session["baseline"].get("failure_step")
        if session["agent"] == "ollama" and isinstance(failed_at, int):
            vectors = make_steps(case.family)
            if 0 <= failed_at < len(vectors):
                vector = vectors[failed_at]
                feedback += ("\nCounterexample: inputs=" + json.dumps(vector.inputs, sort_keys=True)
                             + "; expected=" + json.dumps(vector.expected, sort_keys=True))
                grounded = reference_counterexample_context(case.family, case.source, failed_at)
                if case.family == "fifo":
                    diagnosis = fifo_decision_evidence(case.source, failed_at)
                    if diagnosis is not None:
                        session["evidence"]["fifo_decision_trace"] = diagnosis.public()
                        grounded += ("\n" if grounded else "") + diagnosis.prompt()
                if grounded:
                    # Stable evidence is repeated at every attempt. Keep this
                    # outside mutable retry feedback so it is not truncated.
                    session["evidence"]["oracle_counterexample"] = grounded
        # Only a model can benefit from iterative feedback. The known-rule
        # fixture baseline is deliberately a single deterministic pass.
        budget = self.max_attempts if session["agent"] == "ollama" else 1
        for attempt in range(1, budget + 1):
            trial_started = time.perf_counter()
            try:
                if session["agent"] == "rules":
                    proposal = self._rule_proposal(case.source)
                    if proposal is None:
                        raise PatchRejected("No deterministic rule matched this source")
                else:
                    proposal = propose_fix(source=case.source,
                                           spec_highlights=session["evidence"]["specification"],
                                           failure=feedback, model=self.model,
                                           full_spec=case.specification,
                                           oracle_context=session["evidence"].get("oracle_counterexample", ""),
                                           format_mode=("substring" if attempt == 1 else
                                                        "full_module" if attempt == 2 else "line_edit"),
                                           response_artifact=(self.workspace.run_dir(session["run_id"])
                                                              / f"attempt_{attempt}.ollama_response.json"))
                folder = self.workspace.run_dir(session["run_id"])
                # Persist every *structured* proposal, including rejected no-ops,
                # so reliability investigations can reproduce model behavior.
                (folder / f"attempt_{attempt}.proposal.json").write_text(
                    json.dumps(proposal.public(), indent=2) + "\n", encoding="utf-8")
                candidate_src = apply_patch(case.source, proposal)
                if candidate_src == case.source:
                    raise PatchRejected("Candidate does not change source")
                if is_layout_only_change(case.source, candidate_src):
                    raise PatchRejected("Candidate changes only whitespace, not RTL logic")
                folder = self.workspace.run_dir(session["run_id"])
                (folder / f"attempt_{attempt}.v").write_text(candidate_src, encoding="utf-8")
                result = run_simulation(case.family, candidate_src)
                (folder / f"attempt_{attempt}.log").write_text(result.stdout, encoding="utf-8")
                session["candidate"] = {**result.public(), "log": compact_log(result.stdout),
                                         "raw_log_artifact": f"attempt_{attempt}.log"}
                session["proposal"] = proposal.public()
                session["candidate_sha256"] = hashlib.sha256(candidate_src.encode()).hexdigest()
                session["diff"] = diff_source(case.source, candidate_src, case.rtl)
                session["attempts"].append({"attempt": attempt, "origin": proposal.origin,
                                            "passed": result.passed, "failure": result.failure,
                                            "elapsed_ms": round((time.perf_counter()-trial_started)*1000, 2)})
                self.record_span(session, "repair/verify", trial_started, attempt=attempt, passed=result.passed)
                if result.passed:
                    # 'candidate.v' is the exact version approved for export.
                    (folder / "candidate.v").write_text(candidate_src, encoding="utf-8")
                    (folder / "candidate.log").write_text(result.stdout, encoding="utf-8")
                    session["status"] = "REPAIR_VERIFIED"
                    session["review"] = {"decision": "pending", "reason": None, "at": None}
                    self.memory.add(subject=f"rtl:{case.id}", content=proposal.explanation,
                                    source_name=case.rtl, source_content=case.source, volatility="slow")
                    break
                session["status"] = "REPAIR_FAILED"
                causal_hint = ""
                if case.family == "fifo" and isinstance(result.failure_step, int):
                    candidate_trace = fifo_decision_evidence(candidate_src, result.failure_step)
                    if candidate_trace is not None:
                        causal_hint = "\nCandidate decision trace: " + candidate_trace.prompt()
                        (folder / f"attempt_{attempt}.diagnostics.json").write_text(
                            json.dumps(candidate_trace.public(), indent=2) + "\n", encoding="utf-8")
                feedback = (f"{feedback.split('Previous patch failed:')[0]}\n"
                            f"Previous patch failed: {result.failure}. "
                            "This patch did not solve the bug. Correct logic, not formatting.\n"
                            f"Previous change: {session['diff']}" + causal_hint)[-3600:]
            except (PatchRejected, ModelError, SimulatorUnavailable, ValueError) as exc:
                session["errors"].append(f"Attempt {attempt}: {exc}")
                session["attempts"].append({"attempt": attempt, "passed": False, "failure": str(exc),
                                            "elapsed_ms": round((time.perf_counter()-trial_started)*1000, 2)})
                self.record_span(session, "repair/error", trial_started, attempt=attempt)
                session["status"] = "UNRESOLVED"
                feedback = (feedback + f"\nPrevious attempt rejected: {exc}. If the previous output did not change behavior, generate a fresh logical fix, not the same patch.")[-2400:]
                if isinstance(exc, (ModelError, SimulatorUnavailable)):
                    break
        self.record_span(session, "repair/total", started, status=session["status"])
        return session

    def persist(self, session: dict) -> dict:
        self.workspace.save(session)
        folder = self.workspace.run_dir(session["run_id"])
        (folder / "trace.json").write_text(json.dumps(session["trace"], indent=2) + "\n", encoding="utf-8")
        return session

    def run(self, case_id: str, *, agent: str = "rules", graph: bool = False) -> dict:
        session = self.new(case_id, agent)
        if not graph:
            self.inspect(session)
            self.repair(session)
            return self.persist(session)
        try:
            from langgraph.graph import END, START, StateGraph
            from typing import TypedDict
        except ImportError as exc:
            raise RuntimeError("Install LangGraph to use --graph: pip install -e '.[agents]'") from exc

        class State(TypedDict):
            session: dict

        def inspect_node(s: State) -> State:
            return {"session": self.inspect(s["session"])}

        def repair_node(s: State) -> State:
            return {"session": self.repair(s["session"])}

        def persist_node(s: State) -> State:
            return {"session": self.persist(s["session"])}

        flow = StateGraph(State)
        flow.add_node("inspect", inspect_node)
        flow.add_node("repair", repair_node)
        flow.add_node("persist", persist_node)
        flow.add_edge(START, "inspect")
        flow.add_conditional_edges("inspect", lambda state: "repair" if state["session"]["status"] == "DEFECT_OBSERVED" else "persist")
        flow.add_edge("repair", "persist")
        flow.add_edge("persist", END)
        return flow.compile().invoke({"session": session})["session"]
