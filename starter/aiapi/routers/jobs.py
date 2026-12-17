"""Long-running report jobs: start one (202) and poll its status."""
from typing import Optional
from fastapi import APIRouter, BackgroundTasks, Depends, Header, Request

from .. import services
from ..config import Settings
from ..errors import AppError
from ..providers import Provider
from ..repo import Repo
from ..schemas import JobOut, ReportIn
from ..security import Caller, require_role_limited
from .deps import get_provider, get_repo, get_settings

router = APIRouter(tags=["jobs"])
can_start = require_role_limited("editor", "admin")
can_read = require_role_limited("reader", "editor", "admin")
admin_only = require_role_limited("admin")


@router.post("/reports", response_model=JobOut, status_code=202)
def start_report(body: ReportIn, request: Request, tasks: BackgroundTasks,
                 idempotency_key: Optional[str] = Header(default=None),
                 caller: Caller = Depends(can_start), settings: Settings = Depends(get_settings),
                 repo: Repo = Depends(get_repo), provider: Provider = Depends(get_provider)):
    """Start a report. The reply is immediate; the work runs in the background."""
    job, created = services.create_report_job(repo, caller.name, body.topic, idempotency_key)
    if created:  # a repeated request must not start the work twice
        tasks.add_task(services.run_report, request.app.state.engine, settings, provider, job.id)
    return job


@router.get("/jobs/{job_id}", response_model=JobOut)
def job_status(job_id: int, caller: Caller = Depends(can_read), repo: Repo = Depends(get_repo)):
    """Poll a job: queued, running, complete or failed."""
    job = repo.get_job(job_id)
    if job is None:
        raise AppError("JOB_NOT_FOUND", "No such job", 404)
    return job


@router.post("/admin/cleanup")
def cleanup(caller: Caller = Depends(admin_only), repo: Repo = Depends(get_repo)):
    """Retention: delete finished jobs."""
    return {"deleted_jobs": repo.delete_finished_jobs()}
