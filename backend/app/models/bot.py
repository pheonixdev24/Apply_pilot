from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class BotSettings(Base):
    """Singleton configuration for job discovery, matching, AI provider, and auto-apply rules."""

    __tablename__ = "bot_settings"

    id: Mapped[int] = mapped_column(primary_key=True)
    target_roles: Mapped[str] = mapped_column(
        Text, default="Python Developer, Backend Developer, Software Engineer, Data Engineer, SQL Developer"
    )
    preferred_locations: Mapped[str] = mapped_column(Text, default="Remote")
    remote_only: Mapped[bool] = mapped_column(Boolean, default=True)
    min_match_score: Mapped[float] = mapped_column(Float, default=55.0)
    daily_limit: Mapped[int] = mapped_column(Integer, default=10)
    poll_interval_minutes: Mapped[int] = mapped_column(Integer, default=30)
    dry_run: Mapped[bool] = mapped_column(Boolean, default=True)
    auto_apply_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    operating_hours_start: Mapped[int] = mapped_column(Integer, default=0)
    operating_hours_end: Mapped[int] = mapped_column(Integer, default=23)
    greenhouse_boards: Mapped[str] = mapped_column(Text, default="")
    lever_companies: Mapped[str] = mapped_column(Text, default="")
    ashby_companies: Mapped[str] = mapped_column(Text, default="")
    enable_linkedin: Mapped[bool] = mapped_column(Boolean, default=True)
    enable_naukri: Mapped[bool] = mapped_column(Boolean, default=True)
    auto_verify_sessions: Mapped[bool] = mapped_column(Boolean, default=True)
    linkedin_easy_apply_only: Mapped[bool] = mapped_column(Boolean, default=True)
    auto_pause_on_gate: Mapped[bool] = mapped_column(Boolean, default=True)
    ai_provider: Mapped[str] = mapped_column(String(30), default="local")
    ai_model: Mapped[str] = mapped_column(String(120), default="")
    ai_api_key: Mapped[str] = mapped_column(String(300), default="")
    ai_base_url: Mapped[str] = mapped_column(String(300), default="http://localhost:11434")
    work_authorization: Mapped[str] = mapped_column(String(120), default="Authorized to work")
    years_experience: Mapped[int] = mapped_column(Integer, default=1)
    linkedin_url: Mapped[str] = mapped_column(String(300), default="")
    github_url: Mapped[str] = mapped_column(String(300), default="")
    portfolio_url: Mapped[str] = mapped_column(String(300), default="")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class Job(Base):
    """Discovered or manually imported job opening with match analysis."""

    __tablename__ = "jobs"
    __table_args__ = (UniqueConstraint("source", "external_id", name="uq_job_source_external_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    external_id: Mapped[str] = mapped_column(String(255), index=True)
    source: Mapped[str] = mapped_column(String(50), index=True)
    ats_type: Mapped[str] = mapped_column(String(30), default="unknown")
    title: Mapped[str] = mapped_column(String(300))
    company: Mapped[str] = mapped_column(String(200), default="")
    location: Mapped[str] = mapped_column(String(200), default="")
    remote: Mapped[bool] = mapped_column(Boolean, default=False)
    url: Mapped[str] = mapped_column(String(1000), default="")
    apply_url: Mapped[str] = mapped_column(String(1000), default="")
    description: Mapped[str] = mapped_column(Text, default="")
    tags: Mapped[str] = mapped_column(Text, default="[]")
    salary: Mapped[str] = mapped_column(String(150), default="")
    match_score: Mapped[float] = mapped_column(Float, default=0.0, index=True)
    matched_skills: Mapped[str] = mapped_column(Text, default="[]")
    missing_skills: Mapped[str] = mapped_column(Text, default="[]")
    match_summary: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(30), default="discovered", index=True)
    posted_at: Mapped[str] = mapped_column(String(100), default="")
    discovered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    tailored_resumes: Mapped[list["TailoredResume"]] = relationship(
        back_populates="job", cascade="all, delete-orphan", order_by="TailoredResume.id.desc()"
    )
    applications: Mapped[list["Application"]] = relationship(
        back_populates="job", cascade="all, delete-orphan", order_by="Application.id.desc()"
    )


class TailoredResume(Base):
    """Job-specific tailored PDF resume and cover note generated from profile and base resume."""

    __tablename__ = "tailored_resumes"

    id: Mapped[int] = mapped_column(primary_key=True)
    job_id: Mapped[int] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), index=True)
    base_resume_id: Mapped[int | None] = mapped_column(ForeignKey("resumes.id", ondelete="SET NULL"), nullable=True)
    filename: Mapped[str] = mapped_column(String(255))
    summary_text: Mapped[str] = mapped_column(Text, default="")
    highlighted_skills: Mapped[str] = mapped_column(Text, default="[]")
    cover_note: Mapped[str] = mapped_column(Text, default="")
    tailoring_notes: Mapped[str] = mapped_column(Text, default="")
    ai_provider_used: Mapped[str] = mapped_column(String(30), default="local")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    job: Mapped[Job] = relationship(back_populates="tailored_resumes")


class Application(Base):
    """Submitted or dry-run job application attempt."""

    __tablename__ = "applications"

    id: Mapped[int] = mapped_column(primary_key=True)
    job_id: Mapped[int] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), index=True)
    tailored_resume_id: Mapped[int | None] = mapped_column(
        ForeignKey("tailored_resumes.id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[str] = mapped_column(String(30), default="queued", index=True)
    ats_type: Mapped[str] = mapped_column(String(30), default="unknown")
    mode: Mapped[str] = mapped_column(String(20), default="dry_run")
    answers_json: Mapped[str] = mapped_column(Text, default="{}")
    screenshot_path: Mapped[str] = mapped_column(String(500), default="")
    error_message: Mapped[str] = mapped_column(Text, default="")
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    job: Mapped[Job] = relationship(back_populates="applications")
    tailored_resume: Mapped[TailoredResume | None] = relationship()


class WorkerState(Base):
    """Persisted state for the background automation worker."""

    __tablename__ = "worker_state"

    id: Mapped[int] = mapped_column(primary_key=True)
    status: Mapped[str] = mapped_column(String(30), default="idle")
    current_step: Mapped[str] = mapped_column(String(300), default="")
    last_run_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_error: Mapped[str] = mapped_column(Text, default="")
    cycles_completed: Mapped[int] = mapped_column(Integer, default=0)
    applied_today: Mapped[int] = mapped_column(Integer, default=0)
    applied_today_date: Mapped[str] = mapped_column(String(20), default="")


class ActivityLog(Base):
    """Sanitized operational events from discovery, tailoring, and application runs."""

    __tablename__ = "activity_logs"

    id: Mapped[int] = mapped_column(primary_key=True)
    level: Mapped[str] = mapped_column(String(20), default="info", index=True)
    event: Mapped[str] = mapped_column(String(80), index=True)
    message: Mapped[str] = mapped_column(Text)
    job_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


class PlatformSession(Base):
    """Tracks persistent local browser login state for authenticated platforms (LinkedIn, Naukri)."""

    __tablename__ = "platform_sessions"

    platform: Mapped[str] = mapped_column(String(30), primary_key=True)
    connected: Mapped[bool] = mapped_column(Boolean, default=False)
    status_note: Mapped[str] = mapped_column(String(300), default="Not connected")
    connected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
