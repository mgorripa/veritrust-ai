"""Read-only, versioned test fixtures. Evaluator never accepts agent-supplied tests."""
from __future__ import annotations

import json
from dataclasses import dataclass
from importlib.resources import files

_BASE = files("veritrust").joinpath("fixtures")


@dataclass(frozen=True)
class Case:
    id: str
    family: str
    rtl: str
    defective: bool
    fault: str
    rule: str | None

    @property
    def source(self) -> str:
        return _BASE.joinpath("rtl", self.rtl).read_text(encoding="utf-8")

    @property
    def specification(self) -> str:
        return _BASE.joinpath("specs", f"{self.family}.md").read_text(encoding="utf-8")


def all_cases() -> list[Case]:
    data = json.loads(_BASE.joinpath("cases.json").read_text(encoding="utf-8"))
    return [Case(**item) for item in data]


def get_case(case_id: str) -> Case:
    for item in all_cases():
        if item.id == case_id:
            return item
    raise ValueError(f"Unknown case {case_id!r}. Run `veritrust cases` to list IDs.")
