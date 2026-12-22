"""Optional local-only reviewer API. Install extra: pip install -e '.[api]'."""
from __future__ import annotations

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from .fixtures import all_cases
from .runner import Runner
from .workspace import ReviewError, Workspace

app = FastAPI(title="VeriTrust AI", description="Evidence-driven EDA agent qualification", version="0.1.0")
ws = Workspace()


class ReviewRequest(BaseModel):
    decision: str
    reason: str = Field(min_length=8)


class RunRequest(BaseModel):
    case_id: str
    agent: str = "rules"
    model: str = "qwen2.5-coder:3b"


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": "0.1.0"}


@app.get("/cases")
def cases() -> list[dict]:
    return [{"id": c.id, "family": c.family, "defective": c.defective,
             "fault": c.fault} for c in all_cases()]


@app.get("/runs")
def runs() -> list[dict]:
    return ws.list_runs()


@app.get("/runs/{run_id}")
def get_run(run_id: str) -> dict:
    try:
        return ws.get(run_id)
    except ReviewError as exc:
        raise HTTPException(404, str(exc)) from exc


@app.post("/runs")
def run_case(request: RunRequest) -> dict:
    try:
        return Runner(ws, model=request.model).run(request.case_id, agent=request.agent)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.post("/runs/{run_id}/review")
def review(run_id: str, request: ReviewRequest) -> dict:
    try:
        return ws.review(run_id, request.decision, request.reason)
    except ReviewError as exc:
        raise HTTPException(409, str(exc)) from exc


@app.post("/runs/{run_id}/export")
def export(run_id: str) -> dict:
    try:
        return {"file": str(ws.export(run_id))}
    except ReviewError as exc:
        raise HTTPException(409, str(exc)) from exc


@app.get("/governance")
def governance() -> dict:
    return ws.approval_stats()
