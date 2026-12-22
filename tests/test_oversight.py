import hashlib
from pathlib import Path

import pytest

from veritrust.fixtures import get_case
from veritrust.patches import RULES, apply_patch
from veritrust.workspace import ReviewError, Workspace


def _mock_verified_artifact(ws: Workspace, run_id: str) -> None:
    # This is explicitly a POLICY UNIT TEST. It does not establish simulation success.
    case = get_case("fifo_full_drop")
    proposal = RULES["fifo_full_drop"]
    candidate = apply_patch(case.source, proposal)
    ws.save({"run_id": run_id, "case": case.id, "status": "REPAIR_VERIFIED",
             "created": "policy-test", "source_sha256": hashlib.sha256(case.source.encode()).hexdigest(),
             "candidate_sha256": hashlib.sha256(candidate.encode()).hexdigest(),
             "proposal": proposal.public(), "candidate": {"passed": True},
             "review": {"decision": "pending", "reason": None, "at": None}})


def test_unapproved_export_is_forbidden(tmp_path: Path):
    ws = Workspace(tmp_path)
    _mock_verified_artifact(ws, "cafe1234abcd")
    with pytest.raises(ReviewError):
        ws.export("cafe1234abcd")


def test_review_rationale_and_double_approval(tmp_path: Path):
    ws = Workspace(tmp_path)
    _mock_verified_artifact(ws, "cafe1234abcd")
    with pytest.raises(ReviewError):
        ws.review("cafe1234abcd", "approve", "yes")
    ws.review("cafe1234abcd", "reject", "Counterexample coverage is insufficient")
    with pytest.raises(ReviewError):
        ws.review("cafe1234abcd", "approve", "Changed my mind")
    with pytest.raises(ReviewError):
        ws.export("cafe1234abcd")


def test_explicit_approval_can_export_immutably(tmp_path: Path):
    ws = Workspace(tmp_path)
    _mock_verified_artifact(ws, "cafe1234abcd")
    ws.review("cafe1234abcd", "approve", "Checked simulator output and source diff")
    file = ws.export("cafe1234abcd")
    assert file.exists() and "!full || do_read" in file.read_text()
    assert (file.parent / "provenance.json").exists()
    with pytest.raises(ReviewError):
        ws.export("cafe1234abcd")


def test_run_id_path_traversal_is_refused(tmp_path: Path):
    with pytest.raises(ReviewError):
        Workspace(tmp_path).get("../secrets")
