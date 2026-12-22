"""Regression checks for evidence-grounded Ollama prompts (no model required)."""
import hashlib
import io
import json

from veritrust.ollama import propose_fix
from veritrust.patches import PatchProposal
from veritrust.runner import Runner
from veritrust.simulator import SimulationResult
from veritrust.workspace import Workspace


def test_ollama_prompt_contains_whole_small_spec_and_counterexample(monkeypatch):
    from veritrust import ollama

    observed = {}

    def fake_urlopen(request, timeout):
        observed.update(json.loads(request.data.decode("utf-8")))
        return io.BytesIO(json.dumps({"message": {"content": json.dumps({
            "old": "assign grant = req[1] ? 2'b10 : (req[0] ? 2'b01 : 2'b00);",
            "new": "assign grant = req[0] ? 2'b01 : (req[1] ? 2'b10 : 2'b00);",
            "explanation": "Requester zero must win simultaneous request."
        })}}).encode())

    monkeypatch.setattr(ollama.urllib.request, "urlopen", fake_urlopen)
    proposal = propose_fix(
        source="module arbiter2; assign grant = req[1] ? 2'b10 : (req[0] ? 2'b01 : 2'b00); endmodule",
        spec_highlights=[], full_spec="req[0] has higher priority than req[1].",
        failure='ASSERT_FAIL arbitration expected=1 got=2; inputs={"req": 3}', model="test-model"
    )
    prompt = observed["messages"][1]["content"]
    assert "req[0] has higher priority" in prompt
    assert 'inputs={"req": 3}' in prompt
    assert "not just make a cosmetic edit" in prompt
    assert observed["format"]["properties"]["old"]["minLength"] == 12
    assert proposal.origin == "ollama:test-model"


def test_agent_receives_failed_step_inputs_and_contract(monkeypatch, tmp_path):
    from veritrust import runner
    seen = []

    def fake_sim(family, rtl):
        passed = "assign grant = req[0] ? 2'b01" in rtl
        out = "VERITRUST_PASS all vectors\n" if passed else "ASSERT_FAIL step=3 arbitration expected=1 got=2\n"
        return SimulationResult(passed, "simulation", 0 if passed else 1,
                                None if passed else 3,
                                None if passed else "ASSERT_FAIL step=3 arbitration expected=1 got=2",
                                100, out, hashlib.sha256(rtl.encode()).hexdigest(), "b"*64)

    def fake_propose(**kwargs):
        seen.append(kwargs)
        return PatchProposal("assign grant = req[1] ? 2'b10 : (req[0] ? 2'b01 : 2'b00);",
                             "assign grant = req[0] ? 2'b01 : (req[1] ? 2'b10 : 2'b00);",
                             "Requester zero has priority", "mock-model")

    monkeypatch.setattr(runner, "run_simulation", fake_sim)
    monkeypatch.setattr(runner, "propose_fix", fake_propose)
    result = Runner(Workspace(tmp_path), model="mock", max_attempts=3).run("arbiter_priority_flip", agent="ollama")
    assert result["status"] == "REPAIR_VERIFIED"
    assert '"req": 3' in seen[0]["failure"]
    assert '"grant": 1' in seen[0]["failure"]
    assert 'req[0]' in seen[0]["full_spec"]
