from pathlib import Path

import pytest

from veritrust.runner import Runner
from veritrust.simulator import available
from veritrust.workspace import Workspace


def test_runner_reports_missing_simulator_truthfully(tmp_path: Path):
    if available():
        pytest.skip("Simulator installed")
    report = Runner(Workspace(tmp_path)).run("fifo_full_drop")
    assert report["status"] == "SIMULATOR_UNAVAILABLE"
    assert report["baseline"] is None
    assert report["candidate"] is None
    assert report["review"]["decision"] == "not_applicable"
