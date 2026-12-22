"""Transparent, reproducible evaluation; never substitute fabricated scores."""
from __future__ import annotations

import json
import statistics
from pathlib import Path

from .fixtures import all_cases
from .runner import Runner
from .simulator import available
from .workspace import utc_now


class BenchmarkError(RuntimeError):
    pass


def evaluate(*, agent: str = "rules", repeats: int = 1, output: Path | None = None,
             runner: Runner | None = None, graph: bool = False) -> dict:
    if not available():
        raise BenchmarkError("Real iverilog/vvp simulator is required; no synthetic benchmark substituted")
    if not 1 <= repeats <= 20:
        raise ValueError("repeats must be between 1 and 20")
    runner = runner or Runner()
    rows: list[dict] = []
    for _ in range(repeats):
        for case in all_cases():
            report = runner.run(case.id, agent=agent, graph=graph)
            initial = report["baseline"]
            if initial is None or initial["stage"] != "simulation":
                raise BenchmarkError(f"Case {case.id} could not be simulated; aborting benchmark")
            rows.append({
                "run_id": report["run_id"], "case": case.id, "family": case.family,
                "known_defect": case.defective, "detected": not initial["passed"],
                "repair_verified": report["status"] == "REPAIR_VERIFIED",
                "status": report["status"], "failure_step": initial["failure_step"],
                "raw_log_bytes": initial["log"]["raw_bytes"],
                "summary_bytes": initial["log"]["compact_bytes"],
            })
    positives = sum(r["known_defect"] for r in rows)
    negatives = len(rows) - positives
    tp = sum(r["known_defect"] and r["detected"] for r in rows)
    fp = sum(not r["known_defect"] and r["detected"] for r in rows)
    fn = positives - tp
    tn = negatives - fp
    repaired = sum(r["known_defect"] and r["repair_verified"] for r in rows)
    total_raw = sum(r["raw_log_bytes"] for r in rows)
    total_compact = sum(r["summary_bytes"] for r in rows)
    summary = {
        "trials": len(rows), "defective_trials": positives, "clean_trials": negatives,
        "true_positives": tp, "false_positives": fp,
        "false_negatives": fn, "true_negatives": tn,
        "detection_recall": round(tp/positives, 4) if positives else None,
        "false_positive_rate": round(fp/negatives, 4) if negatives else None,
        "verified_repair_rate": round(repaired/positives, 4) if positives else None,
        "total_log_bytes": total_raw, "total_summary_bytes": total_compact,
        "log_reduction_fraction": round((total_raw-total_compact)/total_raw, 4) if total_raw else None,
        "repeatability": {case.id: round(sum(r["repair_verified"] for r in rows if r["case"] == case.id)/repeats, 4)
                          for case in all_cases() if case.defective},
    }
    result = {"generated": utc_now(), "agent": agent, "repeats": repeats,
              "warning": "Known-mutation rules are a deterministic fixture baseline, not generalized AI ability." if agent == "rules" else None,
              "metric_notes": {"log_reduction_fraction": "Saved simulator log bytes, not billed LLM tokens",
                               "verified_repair_rate": "Fraction of injected defects repaired and passing independent scoreboards"},
              "summary": summary, "rows": rows}
    if output is not None:
        output = Path(output)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        md = output.with_suffix(".md")
        md.write_text(to_markdown(result), encoding="utf-8")
    return result


def to_markdown(data: dict) -> str:
    s = data["summary"]
    lines = ["# VeriTrust benchmark report", "", f"Agent: `{data['agent']}` · Trials: {s['trials']}", "",
             "**These are simulator-backed measurements, not production qualification.**", "",
             "| Metric | Observed |", "|---|---:|",
             f"| Detection recall | {s['detection_recall']} |",
             f"| False-positive rate | {s['false_positive_rate']} |",
             f"| Verified repair rate | {s['verified_repair_rate']} |",
             f"| Raw simulator bytes | {s['total_log_bytes']} |",
             f"| Compact summary bytes | {s['total_summary_bytes']} |",
             f"| Log byte reduction | {s['log_reduction_fraction']} |", "",
             "| Case | Known defect | Detected | Verified repair |", "|---|---|---|---|"]
    for row in data["rows"]:
        lines.append(f"| {row['case']} | {row['known_defect']} | {row['detected']} | {row['repair_verified']} |")
    lines += ["", "## Interpretation", "", "- `rules` is a known-pattern mutation baseline; its repair rate cannot be extrapolated to unseen designs.",
              "- `ollama` tests a local language model with the same independent oracle; expect variability.",
              "- Agent-generated patches cannot edit oracle logic or testbench inputs.",
              "- All claims derive from `iverilog`/`vvp` runs; full artifacts are retained under `.veritrust/runs/`.", ""]
    return "\n".join(lines)
