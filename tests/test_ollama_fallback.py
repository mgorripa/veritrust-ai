"""Tests proving invalid local-model edits trigger a different repair protocol."""
import hashlib
import io
import json

import pytest

from veritrust.fixtures import get_case
from veritrust.ollama import full_source_proposal, propose_fix
from veritrust.patches import PatchProposal, PatchRejected, RULES, apply_patch
from veritrust.runner import Runner
from veritrust.simulator import SimulationResult
from veritrust.workspace import Workspace


def test_whole_module_conversion_is_minimal_and_changes_logic():
    case = get_case("arbiter_priority_flip")
    corrected = case.source.replace(RULES[case.id].old, RULES[case.id].new)
    proposal = full_source_proposal(case.source, corrected, "Tie must favor requester 0", "test")
    assert proposal.old.strip().startswith("assign grant")
    assert proposal.new.strip().startswith("assign grant")
    assert apply_patch(case.source, proposal) == corrected


def test_refuse_whole_module_that_changes_interface():
    case = get_case("arbiter_priority_flip")
    bad = case.source.replace("input wire [1:0] req", "input wire [2:0] req")
    with pytest.raises(PatchRejected, match="interface"):
        full_source_proposal(case.source, bad, "bad interface change", "test")


def test_full_module_mode_sends_correct_schema_and_produces_diff(monkeypatch):
    from veritrust import ollama
    case = get_case("arbiter_priority_flip")
    corrected = case.source.replace(RULES[case.id].old, RULES[case.id].new)
    observed = {}

    def fake_urlopen(request, timeout):
        observed.update(json.loads(request.data))
        return io.BytesIO(json.dumps({"message": {"content": json.dumps({
            "corrected_rtl": corrected,
            "explanation": "Requester zero must win ties."
        })}}).encode())

    monkeypatch.setattr(ollama.urllib.request, "urlopen", fake_urlopen)
    proposal = propose_fix(source=case.source, full_spec=case.specification,
                           spec_highlights=[], failure="req=3 expected grant=1 got=2",
                           model="local-test", format_mode="full_module")
    assert observed["format"]["required"] == ["corrected_rtl", "explanation"]
    assert apply_patch(case.source, proposal) == corrected


def test_runner_retry_switches_protocols_and_saves_proposals(monkeypatch, tmp_path):
    from veritrust import runner
    case = get_case("arbiter_priority_flip")
    observed_modes = []

    def fake_sim(_family, rtl):
        good = "assign grant = req[0] ? 2'b01" in rtl
        out = "VERITRUST_PASS all vectors\n" if good else "ASSERT_FAIL step=3 arbitration expected=1 got=2\n"
        return SimulationResult(good, "simulation", 0 if good else 1, None if good else 3,
                                None if good else "ASSERT_FAIL step=3 arbitration expected=1 got=2",
                                100, out, hashlib.sha256(rtl.encode()).hexdigest(), "c" * 64)

    def fake_propose(**kwargs):
        observed_modes.append(kwargs["format_mode"])
        if len(observed_modes) == 1:
            return PatchProposal(RULES[case.id].old, RULES[case.id].old, "No change", "fake:no-op")
        return full_source_proposal(case.source, case.source.replace(
            RULES[case.id].old, RULES[case.id].new), "Tie goes to req0", "fake")

    monkeypatch.setattr(runner, "run_simulation", fake_sim)
    monkeypatch.setattr(runner, "propose_fix", fake_propose)
    result = Runner(Workspace(tmp_path), model="local-test", max_attempts=3).run(case.id, agent="ollama")
    assert result["status"] == "REPAIR_VERIFIED"
    assert observed_modes == ["substring", "full_module"]
    assert result["review"]["decision"] == "pending"
    for attempt in (1, 2):
        assert (tmp_path / "runs" / result["run_id"] / f"attempt_{attempt}.proposal.json").exists()
