"""Independent FIFO decision evidence, without known-mutation repair strings."""
from __future__ import annotations

import hashlib

import pytest

from veritrust.diagnostics import UnsupportedExpression, evaluate_boolean, fifo_decision_evidence
from veritrust.fixtures import get_case
from veritrust.runner import Runner
from veritrust.simulator import SimulationResult
from veritrust.workspace import Workspace


def test_safe_restricted_boolean_parser():
    assert evaluate_boolean("write_en && (!full || do_read)",
                            {"write_en": True, "full": True, "do_read": True})
    assert not evaluate_boolean("write_en && !full", {"write_en": True, "full": True})
    assert evaluate_boolean("1'b0 || 1'b1 && !empty", {"empty": False})
    with pytest.raises(UnsupportedExpression):
        evaluate_boolean("write_en + 1", {"write_en": True})
    with pytest.raises(UnsupportedExpression):
        evaluate_boolean("$system", {})
    with pytest.raises(UnsupportedExpression):
        evaluate_boolean("write_en || (bad", {"write_en": True})


@pytest.mark.parametrize("case_id,step,required,observed", [
    ("fifo_full_drop", 6, True, False),
    ("fifo_overflow", 5, False, True),
])
def test_fifo_gate_diagnosis_detects_actual_fault(case_id, step, required, observed):
    case = get_case(case_id)
    result = fifo_decision_evidence(case.source, step)
    assert result is not None
    assert result.previous_verified_occupancy == 4
    assert result.expected_write_accepted is required
    assert result.source_write_accepted is observed
    assert "CAUSAL MISMATCH" in result.interpretation
    assert "source do_write differs" in result.prompt()
    assert "count update" in result.prompt()
    assert result.source_write_expression


def test_healthy_fifo_has_no_gate_disagreement():
    healthy = get_case("fifo_clean")
    for step in (5, 6, 7):
        evidence = fifo_decision_evidence(healthy.source, step)
        assert evidence is not None
        assert evidence.matches_expected_write
        assert evidence.matches_expected_read
    assert fifo_decision_evidence(healthy.source, 0) is None
    assert fifo_decision_evidence(healthy.source, 999) is None


def test_unsupported_source_returns_no_evidence():
    case = get_case("fifo_full_drop")
    assert fifo_decision_evidence(case.source.replace("write_en && !full", "write_en + full"), 6) is None


def test_runner_feeds_causal_evidence_to_model_and_candidate(monkeypatch, tmp_path):
    from veritrust import runner
    case = get_case("fifo_full_drop")
    captured = []
    # No simulator available in CI? Mock only Icarus integration here.
    def sim(_family, rtl):
        passed = False
        failure_step = 6
        text = "ASSERT_FAIL step=6 occupancy expected=4 got=3\nTRACE step=6 count=3\n"
        return SimulationResult(passed, "simulation", 1, failure_step,
                                "ASSERT_FAIL step=6 occupancy expected=4 got=3", 110,
                                text, hashlib.sha256(rtl.encode()).hexdigest(), "a" * 64)
    def proposal(**kwargs):
        captured.append(kwargs)
        from veritrust.patches import PatchProposal
        return PatchProposal("if (do_write && !do_read) count <= count + 3'd1;",
                             "if (do_write && !do_read) count <= count + 3'd2;",
                             "Change downstream state update (incorrect).", "mock")
    monkeypatch.setattr(runner, "run_simulation", sim)
    monkeypatch.setattr(runner, "propose_fix", proposal)
    result = Runner(Workspace(tmp_path), model="mock", max_attempts=2).run(case.id, agent="ollama")
    assert len(captured) == 2
    assert "INDEPENDENT FIFO DECISION TRACE" in captured[0]["oracle_context"]
    assert "CAUSAL MISMATCH" in captured[0]["oracle_context"]
    assert "Candidate decision trace" in captured[1]["failure"]
    assert result["evidence"]["fifo_decision_trace"]["source_write_accepted"] is False
    folder = tmp_path / "runs" / result["run_id"]
    assert (folder / "attempt_1.diagnostics.json").exists()
