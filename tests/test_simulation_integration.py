"""Runs in GitHub Actions with apt-installed Icarus; skipped on machines lacking it."""
from pathlib import Path

import pytest

from veritrust.benchmark import evaluate
from veritrust.fixtures import all_cases
from veritrust.runner import Runner
from veritrust.simulator import available, run_simulation
from veritrust.workspace import Workspace

pytestmark = pytest.mark.skipif(not available(), reason="Icarus Verilog is not installed")


@pytest.mark.parametrize("case", all_cases(), ids=lambda c: c.id)
def test_independent_scoreboard_discriminates_injected_faults(case):
    result = run_simulation(case.family, case.source)
    assert result.stage == "simulation", result.stdout
    assert result.passed != case.defective, result.stdout


def test_repaired_mutants_pass_real_simulation(tmp_path: Path):
    ws = Workspace(tmp_path)
    runner = Runner(ws)
    for case in all_cases():
        report = runner.run(case.id, agent="rules")
        assert report["status"] == ("REPAIR_VERIFIED" if case.defective else "NO_DEFECT_DETECTED"), report
        if case.defective:
            assert report["candidate"]["passed"]
            assert (ws.run_dir(report["run_id"]) / "baseline.log").exists()


def test_full_benchmark_produces_actual_artifact(tmp_path: Path):
    ws = Workspace(tmp_path)
    report = evaluate(agent="rules", runner=Runner(ws), output=tmp_path / "measured.json")
    assert report["summary"]["trials"] == 9
    assert report["summary"]["true_positives"] == 6
    assert report["summary"]["false_positives"] == 0
    assert report["summary"]["verified_repair_rate"] == 1.0
    assert (tmp_path / "measured.md").exists()
