"""Reproduce the Qwen 7B misdiagnosis and verify grounded retry defenses."""
from __future__ import annotations

import hashlib
import io
import json

from veritrust.fixtures import get_case
from veritrust.ollama import propose_fix
from veritrust.patches import PatchProposal
from veritrust.runner import Runner, is_layout_only_change, reference_counterexample_context
from veritrust.simulator import SimulationResult
from veritrust.workspace import Workspace


def test_independent_arbiter_truth_table_and_ternary_evaluation():
    case = get_case("arbiter_priority_flip")
    evidence = reference_counterexample_context(case.family, case.source, 3)
    assert "req=2'b11 -> required grant=2'b01" in evidence
    assert "req=2'b00 -> required grant=2'b00" in evidence
    assert "STATIC OUTER-TERNARY EVALUATION: for req=2'b11, req[1]=1" in evidence
    assert "outputs 2'b10 (decimal 2)" in evidence
    assert "changing only the inner fallback cannot solve" in evidence
    assert "valid test input" in evidence


def test_grounding_trace_is_not_hardcoded_for_other_arbiter():
    case = get_case("arbiter_clean")
    evidence = reference_counterexample_context(case.family, case.source, 3)
    assert "req=2'b11 -> required grant=2'b01" in evidence
    assert "changing only the inner fallback cannot solve" not in evidence
    assert reference_counterexample_context("fifo", case.source, 3) == ""
    assert reference_counterexample_context("arbiter", case.source, -1) == ""


def test_rejects_whitespace_only_changes_but_not_genuine_logic():
    case = get_case("arbiter_priority_flip")
    source = case.source
    whitespace = source.replace("    assign grant", "assign grant")
    assert is_layout_only_change(source, whitespace)
    fixed = source.replace("req[1] ? 2'b10 : (req[0] ? 2'b01", "req[0] ? 2'b01 : (req[1] ? 2'b10")
    assert not is_layout_only_change(source, fixed)
    assert not is_layout_only_change(source, source)


def test_model_prompt_receives_oracle_trace_and_uses_nonzero_retry_temperature(monkeypatch):
    from veritrust import ollama

    case = get_case("arbiter_priority_flip")
    trace = reference_counterexample_context(case.family, case.source, 3)
    captured = {}
    payload = {"message": {"content": json.dumps({
        "target_line": 3,
        "replacement_line": "    assign grant = req[0] ? 2'b01 : (req[1] ? 2'b10 : 2'b00);",
        "explanation": "The outermost condition must give priority to req0."
    })}}

    def fake_open(req, timeout):
        captured.update(json.loads(req.data))
        return io.BytesIO(json.dumps(payload).encode())

    monkeypatch.setattr(ollama.urllib.request, "urlopen", fake_open)
    propose_fix(source=case.source, full_spec=case.specification,
                spec_highlights=[], failure="ASSERT_FAIL step=3",
                model="test-model", format_mode="line_edit", oracle_context=trace)
    prompt = captured["messages"][1]["content"]
    assert "req=2'b11 -> required grant=2'b01" in prompt
    assert "req[1]=1" in prompt
    assert "Never classify a simulator counterexample as an invalid input" in prompt
    assert captured["options"]["temperature"] == 0.2


def test_runner_rejects_real_qwen_7b_whitespace_response(monkeypatch, tmp_path):
    from veritrust import runner
    case = get_case("arbiter_priority_flip")
    captured = []

    def fake_sim(_family, rtl):
        passed = "assign grant = req[0] ? 2'b01" in rtl
        msg = "VERITRUST_PASS all vectors\n" if passed else "ASSERT_FAIL step=3 arbitration expected=1 got=2\nTRACE step=3 req=3 grant=2\n"
        return SimulationResult(passed, "simulation", 0 if passed else 1,
                                None if passed else 3,
                                None if passed else "ASSERT_FAIL step=3 arbitration expected=1 got=2",
                                100, msg, hashlib.sha256(rtl.encode()).hexdigest(), "a" * 64)

    def fake_propose(**kwargs):
        captured.append(kwargs)
        return PatchProposal(case.source.splitlines()[2] + "\n",
                             "assign grant = req[1] ? 2'b10 : (req[0] ? 2'b01 : 2'b00);\n",
                             "The testbench input req=3 is invalid.", "mock-qwen7b")

    monkeypatch.setattr(runner, "run_simulation", fake_sim)
    monkeypatch.setattr(runner, "propose_fix", fake_propose)
    result = Runner(Workspace(tmp_path), model="mock-qwen7b", max_attempts=3).run(case.id, agent="ollama")
    assert result["status"] == "UNRESOLVED"
    assert len(result["attempts"]) == 3
    assert all("whitespace" in a["failure"] for a in result["attempts"])
    assert result["candidate"] is None
    assert "req[1]=1" in captured[0]["oracle_context"]
    assert "valid test input" in captured[0]["oracle_context"]
