"""Bounded tool catalog and dynamic short-list; no broad tool dump to the model."""
from __future__ import annotations

from dataclasses import asdict, dataclass

from .retrieval import terms


@dataclass(frozen=True)
class ToolInfo:
    name: str
    description: str
    risk: str
    pinned: bool = False


CATALOG: tuple[ToolInfo, ...] = (
    ToolInfo("simulate", "compile and verify hardware with deterministic RTL simulation", "read", True),
    ToolInfo("read_spec", "retrieve hardware behavior requirements and contracts", "read", True),
    ToolInfo("summarize_log", "parse large simulator outputs and surface failure evidence", "read", True),
    ToolInfo("read_memory", "revalidate previously stored troubleshooting facts", "read"),
    ToolInfo("suggest_fix", "generate a proposed minimal RTL code repair", "staged"),
    ToolInfo("validate_fix", "run independent verification on a temporary patch candidate", "staged"),
    ToolInfo("export_patch", "write an approved RTL modification to an output directory", "write"),
)


def select_tools(task: str, max_tools: int = 6) -> list[dict]:
    keywords = set(terms(task))
    essentials = [tool for tool in CATALOG if tool.pinned]
    candidates = [tool for tool in CATALOG if not tool.pinned and tool.risk != "write"]
    candidates.sort(key=lambda t: (-len(keywords.intersection(terms(t.description + ' ' + t.name.replace("_", " ")))), t.name))
    extras = [tool for tool in candidates if keywords.intersection(terms(tool.description + ' ' + tool.name.replace("_", " ")))]
    return [asdict(tool) for tool in (essentials + extras)[:max_tools]]
