import json
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from fastapi.responses import FileResponse
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.core.config import settings as app_settings
from app.database.session import get_db
from app.models.bot import ActivityLog, Application, Job, TailoredResume
from app.models.resume import Resume
from app.schemas.bot import (
    ActivityLogOut,
    AiTestOut,
    ApplicationOut,
    BotSettingsIn,
    BotSettingsOut,
    DashboardSummaryOut,
    DiscoverOut,
    JobOut,
    ManualJobIn,
    PlatformSessionOut,
    TailoredResumeOut,
    WorkerStatusOut,
)
from app.services import platform_sessions, profile_service
from app.services.ai_client import test_ai_connection
from app.services.ats_applier import apply_to_job
from app.services.job_discovery import discover_jobs, import_manual_job, rescore_all_jobs
from app.services.log_service import clear_logs, list_logs, log_event
from app.services.job_priority import sort_jobs_by_priority
from app.services.resume_tailor import generate_tailored_resume
from app.services.settings_service import get_or_create_settings, serialize_settings, update_settings
from app.services.worker import worker

router = APIRouter(tags=["bot"])


def _safe_list(raw: str) -> list[str]:
    try:
        data = json.loads(raw or "[]")
        return [str(x) for x in data] if isinstance(data, list) else []
    except ValueError:
        return []


def _safe_dict(raw: str) -> dict[str, str]:
    try:
        data = json.loads(raw or "{}")
        return {str(k): str(v) for k, v in data.items()} if isinstance(data, dict) else {}
    except ValueError:
        return {}


def _serialize_tailored(item: TailoredResume) -> TailoredResumeOut:
    return TailoredResumeOut(
        id=item.id,
        job_id=item.job_id,
        base_resume_id=item.base_resume_id,
        filename=item.filename,
        summary_text=item.summary_text,
        highlighted_skills=_safe_list(item.highlighted_skills),
        cover_note=item.cover_note,
        tailoring_notes=item.tailoring_notes,
        ai_provider_used=item.ai_provider_used,
        created_at=item.created_at,
    )


def _serialize_job(job: Job) -> JobOut:
    latest_tailored = job.tailored_resumes[0] if job.tailored_resumes else None
    return JobOut(
        id=job.id,
        external_id=job.external_id,
        source=job.source,
        ats_type=job.ats_type,
        title=job.title,
        company=job.company,
        location=job.location,
        remote=job.remote,
        url=job.url,
        apply_url=job.apply_url,
        description=job.description,
        tags=_safe_list(job.tags),
        salary=job.salary,
        match_score=job.match_score,
        matched_skills=_safe_list(job.matched_skills),
        missing_skills=_safe_list(job.missing_skills),
        match_summary=job.match_summary,
        status=job.status,
        posted_at=job.posted_at,
        discovered_at=job.discovered_at,
        latest_tailored_resume=_serialize_tailored(latest_tailored) if latest_tailored else None,
    )


def _serialize_application(app_row: Application) -> ApplicationOut:
    return ApplicationOut(
        id=app_row.id,
        job_id=app_row.job_id,
        job_title=app_row.job.title if app_row.job else "",
        company=app_row.job.company if app_row.job else "",
        apply_url=app_row.job.apply_url if app_row.job else "",
        tailored_resume_id=app_row.tailored_resume_id,
        tailored_resume_filename=app_row.tailored_resume.filename if app_row.tailored_resume else None,
        status=app_row.status,
        ats_type=app_row.ats_type,
        mode=app_row.mode,
        answers=_safe_dict(app_row.answers_json),
        screenshot_path=app_row.screenshot_path,
        error_message=app_row.error_message,
        submitted_at=app_row.submitted_at,
        created_at=app_row.created_at,
        updated_at=app_row.updated_at,
    )


# --- Settings ---


@router.get("/settings", response_model=BotSettingsOut)
def read_settings(db: Session = Depends(get_db)):
    return serialize_settings(get_or_create_settings(db))


@router.put("/settings", response_model=BotSettingsOut)
def save_settings(data: BotSettingsIn, db: Session = Depends(get_db)):
    updated = update_settings(db, data)
    profile = profile_service.get_profile(db)
    latest_resume = db.scalars(select(Resume).order_by(Resume.id.desc())).first()
    rescore_all_jobs(db, profile, latest_resume, updated)
    log_event(db, "settings_updated", f"Updated bot settings (mode={'dry_run' if updated.dry_run else 'live'}, ai={updated.ai_provider}).")
    return serialize_settings(updated)


@router.post("/settings/test-ai", response_model=AiTestOut)
def test_ai(db: Session = Depends(get_db)):
    bot_settings = get_or_create_settings(db)
    ok, provider, message = test_ai_connection(bot_settings)
    return AiTestOut(ok=ok, provider=provider, message=message)


# --- Platform Sessions (LinkedIn & Naukri) ---


@router.get("/platforms", response_model=list[PlatformSessionOut])
def list_platforms(db: Session = Depends(get_db)):
    return [PlatformSessionOut(**item) for item in platform_sessions.list_platform_sessions(db)]


@router.post("/platforms/{platform}/connect", response_model=PlatformSessionOut)
def connect_platform(platform: str, db: Session = Depends(get_db)):
    try:
        return PlatformSessionOut(**platform_sessions.start_interactive_login(db, platform))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/platforms/{platform}/verify", response_model=PlatformSessionOut)
def verify_platform(platform: str, db: Session = Depends(get_db)):
    try:
        return PlatformSessionOut(**platform_sessions.verify_platform_session(db, platform))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/platforms/{platform}/disconnect", response_model=PlatformSessionOut)
def disconnect_platform(platform: str, db: Session = Depends(get_db)):
    try:
        return PlatformSessionOut(**platform_sessions.disconnect_platform(db, platform))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/settings/reset-bot-data", status_code=204)
def reset_bot_data(db: Session = Depends(get_db)):
    worker.stop(db)
    for directory in (app_settings.generated_resumes_dir, app_settings.logs_dir):
        if directory.exists():
            for file in directory.iterdir():
                if file.is_file() and file.name != ".gitkeep":
                    file.unlink(missing_ok=True)
    db.execute(delete(Application))
    db.execute(delete(TailoredResume))
    db.execute(delete(Job))
    db.execute(delete(ActivityLog))
    db.commit()
    return Response(status_code=204)


# --- Jobs & Tailoring ---


@router.get("/jobs", response_model=list[JobOut])
def list_jobs(
    status: str | None = Query(default=None),
    source: str | None = Query(default=None),
    min_score: float = Query(default=0.0, ge=0.0, le=100.0),
    search: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    stmt = select(Job).where(Job.match_score >= min_score)
    if status:
        stmt = stmt.where(Job.status == status)
    if source:
        stmt = stmt.where(Job.source == source)
    rows = list(db.scalars(stmt).all())
    rows = sort_jobs_by_priority(rows)
    if search:
        q = search.strip().lower()
        rows = [j for j in rows if q in j.title.lower() or q in j.company.lower() or q in j.description.lower()]
    return [_serialize_job(j) for j in rows]


@router.post("/jobs/discover", response_model=DiscoverOut)
def run_discovery(db: Session = Depends(get_db)):
    bot_settings = get_or_create_settings(db)
    profile = profile_service.get_profile(db)
    latest_resume = db.scalars(select(Resume).order_by(Resume.id.desc())).first()
    return DiscoverOut(**discover_jobs(db, profile, latest_resume, bot_settings))


@router.post("/jobs/import", response_model=JobOut, status_code=201)
def add_manual_job(data: ManualJobIn, db: Session = Depends(get_db)):
    bot_settings = get_or_create_settings(db)
    profile = profile_service.get_profile(db)
    latest_resume = db.scalars(select(Resume).order_by(Resume.id.desc())).first()
    job = import_manual_job(db, data, profile, latest_resume, bot_settings)
    return _serialize_job(job)


@router.post("/jobs/rescore")
def rescore_jobs(db: Session = Depends(get_db)):
    bot_settings = get_or_create_settings(db)
    profile = profile_service.get_profile(db)
    latest_resume = db.scalars(select(Resume).order_by(Resume.id.desc())).first()
    count = rescore_all_jobs(db, profile, latest_resume, bot_settings)
    return {"rescored": count}


@router.post("/jobs/{job_id}/tailor", response_model=TailoredResumeOut)
def tailor_job_resume(job_id: int, db: Session = Depends(get_db)):
    job = db.get(Job, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found.")
    profile = profile_service.get_profile(db)
    if profile is None or not profile.confirmed:
        raise HTTPException(status_code=400, detail="Confirm your profile before tailoring a resume.")
    bot_settings = get_or_create_settings(db)
    tailored = generate_tailored_resume(db, job, profile, bot_settings)
    log_event(db, "resume_tailored", f"Generated tailored PDF for '{job.title}' at {job.company}.", level="success", job_id=job.id)
    return _serialize_tailored(tailored)


@router.get("/jobs/{job_id}/tailored-resume/download")
def download_tailored_resume(job_id: int, db: Session = Depends(get_db)):
    tailored = db.scalars(
        select(TailoredResume).where(TailoredResume.job_id == job_id).order_by(TailoredResume.id.desc())
    ).first()
    if tailored is None:
        raise HTTPException(status_code=404, detail="No tailored resume found for this job.")
    file_path = (app_settings.generated_resumes_dir / tailored.filename).resolve()
    if not file_path.is_file():
        raise HTTPException(status_code=404, detail="Tailored PDF file is missing on disk.")
    return FileResponse(path=str(file_path), media_type="application/pdf", filename=tailored.filename)


@router.post("/jobs/{job_id}/apply", response_model=ApplicationOut)
def apply_job_now(job_id: int, dry_run: bool | None = Query(default=None), db: Session = Depends(get_db)):
    job = db.get(Job, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found.")
    profile = profile_service.get_profile(db)
    if profile is None or not profile.confirmed:
        raise HTTPException(status_code=400, detail="Confirm your profile before applying.")
    bot_settings = get_or_create_settings(db)
    tailored = db.scalars(
        select(TailoredResume).where(TailoredResume.job_id == job.id).order_by(TailoredResume.id.desc())
    ).first()
    if tailored is None:
        tailored = generate_tailored_resume(db, job, profile, bot_settings)
    app_row = apply_to_job(db, job, profile, bot_settings, tailored, force_dry_run=dry_run)
    return _serialize_application(app_row)


@router.post("/jobs/{job_id}/skip", response_model=JobOut)
def skip_job(job_id: int, db: Session = Depends(get_db)):
    job = db.get(Job, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found.")
    job.status = "skipped"
    db.commit()
    db.refresh(job)
    log_event(db, "job_skipped", f"Skipped '{job.title}' at {job.company}.", job_id=job.id)
    return _serialize_job(job)


# --- Applications ---


@router.get("/applications", response_model=list[ApplicationOut])
def list_applications(status: str | None = Query(default=None), db: Session = Depends(get_db)):
    stmt = select(Application).order_by(Application.id.desc())
    if status:
        stmt = stmt.where(Application.status == status)
    rows = list(db.scalars(stmt).all())
    return [_serialize_application(row) for row in rows]


@router.get("/applications/{app_id}/screenshot")
def get_application_screenshot(app_id: int, db: Session = Depends(get_db)):
    app_row = db.get(Application, app_id)
    if app_row is None or not app_row.screenshot_path:
        raise HTTPException(status_code=404, detail="Screenshot not found.")
    safe_name = Path(app_row.screenshot_path).name
    path = (app_settings.logs_dir / safe_name).resolve()
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Screenshot file is missing.")
    return FileResponse(path=str(path), media_type="image/png", filename=safe_name)


# --- Agent Control & Logs & Dashboard ---


@router.get("/agent/status", response_model=WorkerStatusOut)
def agent_status(db: Session = Depends(get_db)):
    return WorkerStatusOut(**worker.status_dict(db))


@router.post("/agent/start", response_model=WorkerStatusOut)
def agent_start(db: Session = Depends(get_db)):
    try:
        return WorkerStatusOut(**worker.start(db))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/agent/pause", response_model=WorkerStatusOut)
def agent_pause(db: Session = Depends(get_db)):
    return WorkerStatusOut(**worker.pause(db))


@router.post("/agent/resume", response_model=WorkerStatusOut)
def agent_resume(db: Session = Depends(get_db)):
    try:
        return WorkerStatusOut(**worker.resume(db))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/agent/stop", response_model=WorkerStatusOut)
def agent_stop(db: Session = Depends(get_db)):
    return WorkerStatusOut(**worker.stop(db))


@router.post("/agent/run-once")
def agent_run_once(db: Session = Depends(get_db)):
    try:
        result = worker.run_once(db)
        return {"result": result, "worker": worker.status_dict(db)}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/logs", response_model=list[ActivityLogOut])
def read_logs(level: str | None = Query(default=None), limit: int = Query(default=100, ge=1, le=500), db: Session = Depends(get_db)):
    return list_logs(db, level=level, limit=limit)


@router.delete("/logs", status_code=204)
def delete_logs(db: Session = Depends(get_db)):
    clear_logs(db)
    return Response(status_code=204)


@router.get("/dashboard/summary", response_model=DashboardSummaryOut)
def dashboard_summary(db: Session = Depends(get_db)):
    bot_settings = get_or_create_settings(db)
    jobs_total = db.scalar(select(func.count(Job.id))) or 0
    jobs_eligible = db.scalar(select(func.count(Job.id)).where(Job.match_score >= bot_settings.min_match_score)) or 0
    apps_total = db.scalar(select(func.count(Application.id))) or 0
    apps_submitted = db.scalar(select(func.count(Application.id)).where(Application.status == "submitted")) or 0
    apps_dry_run = db.scalar(select(func.count(Application.id)).where(Application.status == "dry_run")) or 0
    apps_attention = db.scalar(select(func.count(Application.id)).where(Application.status == "needs_attention")) or 0
    tailored_total = db.scalar(select(func.count(TailoredResume.id))) or 0
    recent = list_logs(db, limit=8)
    return DashboardSummaryOut(
        worker=WorkerStatusOut(**worker.status_dict(db)),
        jobs_total=jobs_total,
        jobs_eligible=jobs_eligible,
        applications_total=apps_total,
        applications_submitted=apps_submitted,
        applications_dry_run=apps_dry_run,
        applications_needs_attention=apps_attention,
        tailored_resumes_total=tailored_total,
        recent_logs=[ActivityLogOut.model_validate(item, from_attributes=True) for item in recent],
    )
