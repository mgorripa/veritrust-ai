"""Workflow behavior with intentionally MOCKED simulator, not simulator evidence."""
import hashlib
from pathlib import Path

import pytest

from veritrust.runner import Runner
from veritrust.simulator import SimulationResult
from veritrust.workspace import Workspace


def fake_result(passed: bool, rtl: str) -> SimulationResult:
    return SimulationResult(passed, "simulation", 0 if passed else 1,
                            None if passed else 6, None if passed else "ASSERT_FAIL step=6 counterexample",
                            100, "VERITRUST_PASS all vectors\n" if passed else "ASSERT_FAIL step=6 counterexample\n",
                            hashlib.sha256(rtl.encode()).hexdigest(), "a"*64)


def test_mocked_pipeline_obtains_independent_verified_review_state(monkeypatch, tmp_path: Path):
    from veritrust import runner as workflow

    def simulate(family, rtl):
        return fake_result("!full || do_read" in rtl, rtl)

    monkeypatch.setattr(workflow, "run_simulation", simulate)
    ws = Workspace(tmp_path)
    report = Runner(ws).run("fifo_full_drop", agent="rules")
    assert report["status"] == "REPAIR_VERIFIED"
    assert report["review"]["decision"] == "pending"
    assert len(report["attempts"]) == 1
    assert report["trace"]
    assert (ws.run_dir(report["run_id"]) / "trace.json").exists()
    assert (ws.run_dir(report["run_id"]) / "candidate.v").exists()


def test_no_repair_agent_does_not_stage_patch(monkeypatch, tmp_path: Path):
    from veritrust import runner as workflow
    monkeypatch.setattr(workflow, "run_simulation", lambda family, rtl: fake_result(False, rtl))
    report = Runner(Workspace(tmp_path)).run("fifo_full_drop", agent="none")
    assert report["status"] == "UNRESOLVED"
    assert report["proposal"] is None
    assert report["review"]["decision"] == "not_applicable"


def test_selected_tool_permission_blocks_unselected_tools():
    from veritrust.runner import Runner
    session = {"selected_tools": [{"name": "read_spec"}]}
    with pytest.raises(PermissionError):
        Runner.require_tool(session, "export_patch")
