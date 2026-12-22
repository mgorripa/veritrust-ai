"""Read-only and staged verification operations exposed as genuine MCP tools.

Install optional extra: pip install -e '.[mcp]'
Launch: python -m veritrust.mcp_server
A host may call tools through the standard MCP protocol (stdio).
The CLI runs the same underlying operations directly without an MCP transport.
"""
from __future__ import annotations

from fastmcp import FastMCP

from .fixtures import all_cases, get_case
from .retrieval import compact_log, retrieve_relevant
from .runner import Runner
from .workspace import Workspace

mcp = FastMCP("VeriTrust EDA Verification")


@mcp.tool()
def list_benchmark_cases() -> list[dict]:
    """List small, reproducible RTL benchmark designs and injected faults."""
    return [{"id": c.id, "family": c.family, "fault": c.fault} for c in all_cases()]


@mcp.tool()
def retrieve_specification(case_id: str, question: str) -> list[dict]:
    """Retrieve relevant sentences from an RTL behavioral contract with source indices."""
    return retrieve_relevant(get_case(case_id).specification, question)


@mcp.tool()
def summarize_simulator_log(raw_log: str) -> dict:
    """Keep failure evidence, hash raw output and avoid flooding the model context."""
    return compact_log(raw_log)


@mcp.tool()
def verify_fixture(case_id: str) -> dict:
    """Run a predefined RTL fixture against immutable oracle vectors. No patch export."""
    report = Runner(Workspace()).run(case_id, agent="none")
    return {"run_id": report["run_id"], "case": report["case"],
            "status": report["status"], "evidence": report["baseline"]}


@mcp.tool()
def read_verification_report(run_id: str) -> dict:
    """Retrieve previous simulator evidence and pending decision (no approval capability)."""
    return Workspace().get(run_id)


if __name__ == "__main__":
    mcp.run(transport="stdio")
