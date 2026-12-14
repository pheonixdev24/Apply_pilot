import threading
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.database.session import SessionLocal
from app.models.bot import Application, Job, TailoredResume
from app.models.resume import Resume
from app.services import profile_service
from app.services.ats_applier import apply_to_job, is_playwright_ready
from app.services.job_discovery import discover_jobs
from app.services.log_service import log_event
from app.services.job_priority import sort_jobs_by_priority
from app.services.resume_tailor import generate_tailored_resume
from app.services.settings_service import get_or_create_settings, get_or_create_worker_state


def _today_str() -> str:
    return datetime.now().strftime("%Y-%m-%d")


def _within_operating_hours(start_hour: int, end_hour: int, hour: int | None = None) -> bool:
    now_hour = datetime.now().hour if hour is None else hour
    if start_hour <= end_hour:
        return start_hour <= now_hour <= end_hour
    return now_hour >= start_hour or now_hour <= end_hour


class BackgroundWorker:
    """In-process background automation worker with start/pause/resume/stop controls."""

    def __init__(self, session_factory: sessionmaker[Session] = SessionLocal) -> None:
        self._session_factory = session_factory
        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._wake_event = threading.Event()
        self._paused = False
        self._thread: threading.Thread | None = None

    def _sync_daily_counter(self, db: Session) -> None:
        state = get_or_create_worker_state(db)
        today = _today_str()
        if state.applied_today_date != today:
            state.applied_today = 0
            state.applied_today_date = today
            db.commit()

    def _set_state(self, db: Session, *, status: str | None = None, step: str | None = None, error: str | None = None) -> None:
        state = get_or_create_worker_state(db)
        if status is not None:
            state.status = status
        if step is not None:
            state.current_step = step[:300]
        if error is not None:
            state.last_error = error[:2000]
        db.commit()

    def run_cycle(self, db: Session, *, skip_discovery: bool = False) -> dict:
        """Execute a single discovery -> match -> tailor -> apply cycle."""
        self._sync_daily_counter(db)
        bot_settings = get_or_create_settings(db)
        state = get_or_create_worker_state(db)
        profile = profile_service.get_profile(db)

        if profile is None or not profile.confirmed:
            msg = "Profile must be saved and confirmed before the worker can run."
            self._set_state(db, status="idle" if not self.is_running else "paused", step="Waiting for confirmed profile", error=msg)
            log_event(db, "worker_blocked", msg, level="warning")
            return {"processed": 0, "applied": 0, "skipped_reason": msg}

        if not _within_operating_hours(bot_settings.operating_hours_start, bot_settings.operating_hours_end):
            msg = f"Outside operating hours ({bot_settings.operating_hours_start}:00–{bot_settings.operating_hours_end}:00)."
            self._set_state(db, step=msg)
            log_event(db, "worker_outside_hours", msg, level="info")
            return {"processed": 0, "applied": 0, "skipped_reason": msg}

        latest_resume = db.scalars(select(Resume).order_by(Resume.id.desc())).first()

        if not skip_discovery:
            self._set_state(db, step="Discovering jobs from configured feeds...", error="")
            discover_jobs(db, profile, latest_resume, bot_settings)

        processed = 0
        applied = 0

        if bot_settings.auto_apply_enabled:
            eligible_jobs = sort_jobs_by_priority(list(
                db.scalars(
                    select(Job)
                    .where(
                        Job.match_score >= bot_settings.min_match_score,
                        Job.status.in_(["discovered", "matched", "tailored"]),
                    )
                ).all()
            ))
            for job in eligible_jobs:
                if self._stop_event.is_set() or self._paused:
                    break
                db.refresh(state)
                if state.applied_today >= bot_settings.daily_limit:
                    log_event(
                        db,
                        "daily_limit_reached",
                        f"Daily limit ({bot_settings.daily_limit}) reached; pausing applications until tomorrow.",
                        level="info",
                    )
                    break

                # Avoid duplicate dry-run or live application in the same mode
                target_status = "dry_run" if bot_settings.dry_run else "submitted"
                existing_app = db.scalars(
                    select(Application).where(
                        Application.job_id == job.id,
                        Application.status.in_(["submitted", target_status]),
                    )
                ).first()
                if existing_app is not None:
                    continue

                self._set_state(db, step=f"Tailoring resume for {job.title} @ {job.company}")
                tailored = db.scalars(
                    select(TailoredResume).where(TailoredResume.job_id == job.id).order_by(TailoredResume.id.desc())
                ).first()
                if tailored is None:
                    tailored = generate_tailored_resume(db, job, profile, bot_settings)

                self._set_state(db, step=f"Applying ({'dry-run' if bot_settings.dry_run else 'live'}): {job.title} @ {job.company}")
                app_record = apply_to_job(db, job, profile, bot_settings, tailored)
                processed += 1
                if app_record.status in ("submitted", "dry_run"):
                    state.applied_today += 1
                    applied += 1
                    db.commit()

        state = get_or_create_worker_state(db)
        state.cycles_completed += 1
        state.last_run_at = datetime.now(timezone.utc)
        if not self._paused and not self._stop_event.is_set():
            state.current_step = "Idle between cycles" if self.is_running else "Idle"
        db.commit()
        return {"processed": processed, "applied": applied, "skipped_reason": ""}

    @property
    def is_running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def _loop(self) -> None:
        while not self._stop_event.is_set():
            if self._paused:
                self._wake_event.wait(timeout=1.0)
                self._wake_event.clear()
                continue

            db = self._session_factory()
            try:
                self._set_state(db, status="running", step="Starting cycle...", error="")
                self.run_cycle(db)
                bot_settings = get_or_create_settings(db)
                wait_seconds = max(60, bot_settings.poll_interval_minutes * 60)
                if not self._paused and not self._stop_event.is_set():
                    self._set_state(db, status="running", step=f"Sleeping ({bot_settings.poll_interval_minutes}m until next cycle)")
            except Exception as exc:
                self._set_state(db, status="error", step="Cycle failed", error=str(exc))
                log_event(db, "worker_error", f"Background worker cycle error: {exc}", level="error")
                wait_seconds = 60
            finally:
                db.close()

            self._wake_event.wait(timeout=wait_seconds)
            self._wake_event.clear()

        db = self._session_factory()
        try:
            self._set_state(db, status="idle", step="Stopped")
        finally:
            db.close()

    def start(self, db: Session) -> dict:
        profile = profile_service.get_profile(db)
        if profile is None or not profile.confirmed:
            raise ValueError("Confirm your profile in My Profile & Resume before starting the worker.")
        with self._lock:
            if self.is_running:
                if self._paused:
                    return self.resume(db)
                return self.status_dict(db)
            self._stop_event.clear()
            self._wake_event.clear()
            self._paused = False
            self._set_state(db, status="running", step="Starting background worker...", error="")
            log_event(db, "worker_started", "Background automation worker started.", level="info")
            self._thread = threading.Thread(target=self._loop, name="applypilot-worker", daemon=True)
            self._thread.start()
        return self.status_dict(db)

    def pause(self, db: Session) -> dict:
        with self._lock:
            self._paused = True
            self._wake_event.set()
            self._set_state(db, status="paused", step="Paused by user")
            log_event(db, "worker_paused", "Background automation worker paused.", level="info")
        return self.status_dict(db)

    def resume(self, db: Session) -> dict:
        with self._lock:
            if not self.is_running:
                return self.start(db)
            self._paused = False
            self._wake_event.set()
            self._set_state(db, status="running", step="Resuming cycle...")
            log_event(db, "worker_resumed", "Background automation worker resumed.", level="info")
        return self.status_dict(db)

    def stop(self, db: Session | None = None) -> dict:
        with self._lock:
            self._stop_event.set()
            self._paused = False
            self._wake_event.set()
            thread = self._thread
        if thread is not None and thread.is_alive():
            thread.join(timeout=3.0)
        if db is not None:
            self._set_state(db, status="idle", step="Stopped")
            log_event(db, "worker_stopped", "Background automation worker stopped.", level="info")
            return self.status_dict(db)
        return {}

    def run_once(self, db: Session) -> dict:
        profile = profile_service.get_profile(db)
        if profile is None or not profile.confirmed:
            raise ValueError("Confirm your profile in My Profile & Resume before running a cycle.")
        self._stop_event.clear()
        self._set_state(db, status="running" if self.is_running else "idle", step="Running single cycle...", error="")
        log_event(db, "worker_run_once", "Triggered single automation cycle.", level="info")
        result = self.run_cycle(db)
        if not self.is_running:
            self._set_state(db, status="idle", step="Single cycle finished")
        return result

    def status_dict(self, db: Session) -> dict:
        self._sync_daily_counter(db)
        state = get_or_create_worker_state(db)
        bot_settings = get_or_create_settings(db)
        effective_status = state.status
        if not self.is_running and state.status in ("running", "paused"):
            effective_status = "idle"
            state.status = "idle"
            db.commit()
        return {
            "status": effective_status,
            "current_step": state.current_step,
            "last_run_at": state.last_run_at,
            "last_error": state.last_error,
            "cycles_completed": state.cycles_completed,
            "applied_today": state.applied_today,
            "daily_limit": bot_settings.daily_limit,
            "dry_run": bot_settings.dry_run,
            "playwright_ready": is_playwright_ready(),
            "operating_hours_start": bot_settings.operating_hours_start,
            "operating_hours_end": bot_settings.operating_hours_end,
        }


worker = BackgroundWorker()
