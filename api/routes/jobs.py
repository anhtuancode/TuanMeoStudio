"""Job queue endpoints and Server-Sent Events (SSE) progress stream."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import StreamingResponse

from api.db import ScheduleConflict
from api.job_manager import sse_event_generator

router = APIRouter(tags=["jobs"])


@router.get("/api/jobs")
def list_jobs(
    request: Request,
    limit: int = Query(default=50, ge=1, le=200),
    project_slug: str | None = None,
    status: str | None = None,
) -> dict[str, Any]:
    jobs = request.app.state.db.list_jobs(limit=limit, project_slug=project_slug, status=status)
    return {"jobs": jobs}


@router.delete("/api/jobs/completed")
def delete_completed_jobs(
    request: Request,
    statuses: str | None = Query(default=None),
) -> dict[str, Any]:
    parsed = [s.strip().upper() for s in statuses.split(",") if s.strip()] if statuses else None
    deleted = request.app.state.db.delete_finished_jobs(statuses=parsed)
    return {"deleted": deleted}


@router.get("/api/jobs/{job_id}")
def get_job(job_id: str, request: Request) -> dict[str, Any]:
    job = request.app.state.db.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return {"job": job}


@router.post("/api/jobs/{job_id}/cancel")
def cancel_job(job_id: str, request: Request) -> dict[str, Any]:
    job = request.app.state.job_manager.cancel(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return {"job": job}


@router.post("/api/jobs/{job_id}/resume")
def resume_job(job_id: str, request: Request) -> dict[str, Any]:
    try:
        job = request.app.state.job_manager.resume(job_id)
    except ScheduleConflict as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return {"job": job}


@router.get("/api/events/stream")
async def stream_events(request: Request) -> StreamingResponse:
    return StreamingResponse(
        sse_event_generator(request.app.state.job_manager, request),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "Connection": "keep-alive"},
    )
