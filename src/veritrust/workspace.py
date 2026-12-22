"""Human review and artifact provenance. No approval, no persisted patch export."""
from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

from .fixtures import get_case
from .patches import PatchProposal, apply_patch

_RUN_ID = re.compile(r"^[0-9a-f]{12}$")


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class ReviewError(ValueError):
    pass


class Workspace:
    def __init__(self, root: Path | str = ".veritrust") -> None:
        self.root = Path(root).resolve()
        self.runs = self.root / "runs"
        self.runs.mkdir(parents=True, exist_ok=True)

    def run_dir(self, run_id: str) -> Path:
        if not _RUN_ID.fullmatch(run_id):
            raise ReviewError("Invalid run ID")
        return self.runs / run_id

    def save(self, report: dict) -> Path:
        folder = self.run_dir(report["run_id"])
        folder.mkdir(exist_ok=True)
        target = folder / "report.json"
        temp = folder / ".report.json.tmp"
        temp.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        temp.replace(target)
        return target

    def get(self, run_id: str) -> dict:
        source = self.run_dir(run_id) / "report.json"
        if not source.is_file():
            raise ReviewError(f"Unknown run ID: {run_id}")
        return json.loads(source.read_text(encoding="utf-8"))

    def list_runs(self, limit: int = 100) -> list[dict]:
        found = []
        for file in sorted(self.runs.glob("*/report.json"), reverse=True):
            try:
                report = json.loads(file.read_text(encoding="utf-8"))
                found.append({"run_id": report["run_id"], "case": report["case"],
                              "status": report["status"], "review": report["review"]["decision"],
                              "created": report["created"]})
            except (ValueError, KeyError):
                continue
        found.sort(key=lambda r: r["created"], reverse=True)
        return found[:limit]

    def review(self, run_id: str, decision: str, reason: str) -> dict:
        if decision not in {"approve", "reject"}:
            raise ReviewError("Decision must be 'approve' or 'reject'")
        if len(reason.strip()) < 8:
            raise ReviewError("Please give a specific review rationale (at least 8 characters)")
        report = self.get(run_id)
        if report["status"] != "REPAIR_VERIFIED":
            raise ReviewError("Only independently verified repair candidates can be reviewed")
        if report["review"]["decision"] != "pending":
            raise ReviewError("Review is already final; decisions are immutable")
        report["review"] = {"decision": "approved" if decision == "approve" else "rejected",
                            "reason": reason.strip(), "at": utc_now()}
        self.save(report)
        return report

    def export(self, run_id: str) -> Path:
        report = self.get(run_id)
        if report["review"]["decision"] != "approved" or report["status"] != "REPAIR_VERIFIED":
            raise ReviewError("Export requires independently verified repair and explicit approval")
        fixture = get_case(report["case"])
        original = fixture.source
        if hashlib.sha256(original.encode()).hexdigest() != report["source_sha256"]:
            raise ReviewError("Fixture changed since the review: refusing export")
        prop = PatchProposal(**report["proposal"])
        candidate = apply_patch(original, prop)
        if hashlib.sha256(candidate.encode()).hexdigest() != report["candidate_sha256"]:
            raise ReviewError("Patch no longer matches verified candidate")
        output = self.root / "approved" / run_id
        output.mkdir(parents=True, exist_ok=True)
        target = output / fixture.rtl
        if target.exists():
            raise ReviewError("This run has already been exported; refusing to overwrite")
        target.write_text(candidate, encoding="utf-8")
        (output / "provenance.json").write_text(json.dumps({
            "run_id": run_id, "source_sha256": report["source_sha256"],
            "candidate_sha256": report["candidate_sha256"],
            "review": report["review"], "simulation": report["candidate"],
        }, indent=2) + "\n", encoding="utf-8")
        return target

    def approval_stats(self) -> dict:
        reports = [self.get(r["run_id"]) for r in self.list_runs(10_000)]
        decided = [r for r in reports if r["review"]["decision"] in {"approved", "rejected"}]
        approved = sum(r["review"]["decision"] == "approved" for r in decided)
        return {"decisions": len(decided), "approved": approved,
                "approval_rate": round(approved / len(decided), 4) if decided else None,
                "attention": "100% approval rate warrants review for possible approval fatigue" if len(decided) >= 5 and approved == len(decided) else None}
