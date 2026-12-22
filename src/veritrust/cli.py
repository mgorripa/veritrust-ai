"""All project workflows are accessible from one small command line."""
from __future__ import annotations

import argparse
import importlib.util
import json
import shutil
import sys
from pathlib import Path

from .benchmark import BenchmarkError, evaluate
from .fixtures import all_cases
from .runner import Runner
from .simulator import available
from .workspace import ReviewError, Workspace


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="veritrust", description="Evidence-driven qualification for RTL agents")
    p.add_argument("--workspace", default=".veritrust", help="Local artifact store (default: .veritrust)")
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("doctor", help="Check host dependencies; no external network requests")
    sub.add_parser("cases", help="List benchmark cases and fault hypotheses")
    demo = sub.add_parser("demo", help="Run a case with an independent simulator oracle")
    demo.add_argument("--case", default="fifo_full_drop", choices=[c.id for c in all_cases()])
    demo.add_argument("--agent", default="rules", choices=["rules", "none", "ollama"])
    demo.add_argument("--model", default="qwen2.5-coder:3b")
    demo.add_argument("--max-attempts", type=int, default=2, help="Bounded Ollama repair trials (1-5)")
    demo.add_argument("--graph", action="store_true", help="Orchestrate phases using LangGraph")
    demo.add_argument("--json", action="store_true", help="Print complete structured report")
    bench = sub.add_parser("benchmark", help="Run all fixture cases and publish report")
    bench.add_argument("--agent", default="rules", choices=["rules", "none", "ollama"])
    bench.add_argument("--repeats", type=int, default=1)
    bench.add_argument("--model", default="qwen2.5-coder:3b")
    bench.add_argument("--max-attempts", type=int, default=2)
    bench.add_argument("--graph", action="store_true")
    bench.add_argument("--output", type=Path, default=Path(".veritrust/benchmark.json"))
    sub.add_parser("runs", help="List retained execution artifacts")
    show = sub.add_parser("show", help="Display one complete execution report")
    show.add_argument("id")
    review = sub.add_parser("review", help="Human decision: approve or reject verified candidate")
    review.add_argument("id")
    group = review.add_mutually_exclusive_group(required=True)
    group.add_argument("--approve", action="store_true")
    group.add_argument("--reject", action="store_true")
    review.add_argument("--reason", required=True)
    export = sub.add_parser("export", help="Export a verified, explicitly approved patch")
    export.add_argument("id")
    memory = sub.add_parser("memory", help="Explain forgetting policy and audit decisions")
    memory.add_argument("operation", choices=["audit", "consolidate", "stats"])
    return p


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    ws = Workspace(args.workspace)
    try:
        if args.command == "doctor":
            items = {"python": sys.version.split()[0], "iverilog": shutil.which("iverilog"),
                     "vvp": shutil.which("vvp"), "rtl_simulation_available": available(),
                     "langgraph": importlib.util.find_spec("langgraph") is not None,
                     "fastmcp": importlib.util.find_spec("fastmcp") is not None,
                     "streamlit": importlib.util.find_spec("streamlit") is not None}
            print(json.dumps(items, indent=2))
            if not available():
                print("Install iverilog/vvp to run real simulation. See README.md.")
            return 0
        if args.command == "cases":
            for case in all_cases():
                print(f"{case.id:25} {case.family:8} {'defective' if case.defective else 'clean':9} {case.fault}")
            return 0
        if args.command == "demo":
            result = Runner(ws, args.model, args.max_attempts).run(args.case, agent=args.agent, graph=args.graph)
            if args.json:
                print(json.dumps(result, indent=2))
            else:
                print(f"Run ID: {result['run_id']} | {result['case']} | agent={args.agent}")
                print(f"Result: {result['status']} | review={result['review']['decision']}")
                if result["baseline"]:
                    print(f"Observed: {result['baseline']['failure'] or 'no failure'}")
                if result["diff"]:
                    print("\nSuggested diff:\n" + result["diff"])
                for error in result["errors"]:
                    print(f"Warning: {error}")
                print(f"Artifacts: {ws.run_dir(result['run_id'])}")
            return 2 if result["status"] == "SIMULATOR_UNAVAILABLE" else 0
        if args.command == "benchmark":
            result = evaluate(agent=args.agent, repeats=args.repeats, output=args.output,
                              runner=Runner(ws, args.model, args.max_attempts), graph=args.graph)
            print(json.dumps(result["summary"], indent=2))
            print(f"JSON: {args.output}; Markdown: {args.output.with_suffix('.md')}")
            return 0
        if args.command == "runs":
            for item in ws.list_runs():
                print(f"{item['run_id']}  {item['case']:25} {item['status']:22} {item['review']}")
            print("Approval metrics:", json.dumps(ws.approval_stats()))
            return 0
        if args.command == "show":
            print(json.dumps(ws.get(args.id), indent=2))
            return 0
        if args.command == "review":
            report = ws.review(args.id, "approve" if args.approve else "reject", args.reason)
            print(f"Review saved: {report['review']['decision']} (run {args.id})")
            return 0
        if args.command == "export":
            print(f"Approved patch exported: {ws.export(args.id)}")
            return 0
        if args.command == "memory":
            from .memory import Memory
            store = Memory(ws.root / "memory.sqlite3")
            if args.operation == "audit":
                print(json.dumps(store.audit(), indent=2))
            elif args.operation == "consolidate":
                print(json.dumps(store.consolidate(), indent=2))
            else:
                print(json.dumps(ws.approval_stats(), indent=2))
            return 0
    except (ReviewError, BenchmarkError, RuntimeError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
