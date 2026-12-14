from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

AiProvider = Literal["local", "ollama", "gemini", "openai_compatible"]


class BotSettingsIn(BaseModel):
    target_roles: str = Field(
        default="Python Developer, Backend Developer, Software Engineer, Data Engineer, SQL Developer", max_length=1000
    )
    preferred_locations: str = Field(default="Remote", max_length=500)
    remote_only: bool = True
    min_match_score: float = Field(default=55.0, ge=0.0, le=100.0)
    daily_limit: int = Field(default=10, ge=1, le=200)
    poll_interval_minutes: int = Field(default=30, ge=1, le=1440)
    dry_run: bool = True
    auto_apply_enabled: bool = True
    operating_hours_start: int = Field(default=0, ge=0, le=23)
    operating_hours_end: int = Field(default=23, ge=0, le=23)
    greenhouse_boards: str = Field(default="", max_length=1000)
    lever_companies: str = Field(default="", max_length=1000)
    ashby_companies: str = Field(default="", max_length=1000)
    enable_linkedin: bool = True
    enable_naukri: bool = True
    auto_verify_sessions: bool = True
    linkedin_easy_apply_only: bool = True
    auto_pause_on_gate: bool = True
    ai_provider: AiProvider = "local"
    ai_model: str = Field(default="", max_length=120)
    ai_api_key: str | None = Field(default=None, max_length=300)
    ai_base_url: str = Field(default="http://localhost:11434", max_length=300)
    work_authorization: str = Field(default="Authorized to work", max_length=120)
    years_experience: int = Field(default=1, ge=0, le=60)
    linkedin_url: str = Field(default="", max_length=300)
    github_url: str = Field(default="", max_length=300)
    portfolio_url: str = Field(default="", max_length=300)

    @field_validator("target_roles", "preferred_locations", "greenhouse_boards", "lever_companies", "ashby_companies", "ai_model", "ai_base_url", "work_authorization", "linkedin_url", "github_url", "portfolio_url", mode="before")
    @classmethod
    def strip_text(cls, value: str | None) -> str:
        return (value or "").strip()


class BotSettingsOut(BaseModel):
    target_roles: str
    preferred_locations: str
    remote_only: bool
    min_match_score: float
    daily_limit: int
    poll_interval_minutes: int
    dry_run: bool
    auto_apply_enabled: bool
    operating_hours_start: int
    operating_hours_end: int
    greenhouse_boards: str
    lever_companies: str
    ashby_companies: str
    enable_linkedin: bool
    enable_naukri: bool
    auto_verify_sessions: bool
    linkedin_easy_apply_only: bool
    auto_pause_on_gate: bool
    ai_provider: AiProvider
    ai_model: str
    has_ai_api_key: bool
    ai_api_key_preview: str
    ai_base_url: str
    work_authorization: str
    years_experience: int
    linkedin_url: str
    github_url: str
    portfolio_url: str
    updated_at: datetime


class ManualJobIn(BaseModel):
    title: str = Field(..., min_length=2, max_length=300)
    company: str = Field(default="Unknown Company", max_length=200)
    location: str = Field(default="Remote", max_length=200)
    remote: bool = True
    url: str = Field(default="", max_length=1000)
    apply_url: str = Field(default="", max_length=1000)
    description: str = Field(..., min_length=10, max_length=50000)
    salary: str = Field(default="", max_length=150)


class TailoredResumeOut(BaseModel):
    id: int
    job_id: int
    base_resume_id: int | None
    filename: str
    summary_text: str
    highlighted_skills: list[str]
    cover_note: str
    tailoring_notes: str
    ai_provider_used: str
    created_at: datetime


class JobOut(BaseModel):
    id: int
    external_id: str
    source: str
    ats_type: str
    title: str
    company: str
    location: str
    remote: bool
    url: str
    apply_url: str
    description: str
    tags: list[str]
    salary: str
    match_score: float
    matched_skills: list[str]
    missing_skills: list[str]
    match_summary: str
    status: str
    posted_at: str
    discovered_at: datetime
    latest_tailored_resume: TailoredResumeOut | None = None


class DiscoverOut(BaseModel):
    discovered: int
    updated: int
    sources_checked: list[str]
    errors: list[str]


class ApplicationOut(BaseModel):
    id: int
    job_id: int
    job_title: str
    company: str
    apply_url: str
    tailored_resume_id: int | None
    tailored_resume_filename: str | None
    status: str
    ats_type: str
    mode: str
    answers: dict[str, str]
    screenshot_path: str
    error_message: str
    submitted_at: datetime | None
    created_at: datetime
    updated_at: datetime


class WorkerStatusOut(BaseModel):
    status: str
    current_step: str
    last_run_at: datetime | None
    last_error: str
    cycles_completed: int
    applied_today: int
    daily_limit: int
    dry_run: bool
    playwright_ready: bool
    operating_hours_start: int
    operating_hours_end: int


class ActivityLogOut(BaseModel):
    id: int
    level: str
    event: str
    message: str
    job_id: int | None
    created_at: datetime


class DashboardSummaryOut(BaseModel):
    worker: WorkerStatusOut
    jobs_total: int
    jobs_eligible: int
    applications_total: int
    applications_submitted: int
    applications_dry_run: int
    applications_needs_attention: int
    tailored_resumes_total: int
    recent_logs: list[ActivityLogOut]


class AiTestOut(BaseModel):
    ok: bool
    provider: str
    message: str


class PlatformSessionOut(BaseModel):
    platform: Literal["linkedin", "naukri"]
    connected: bool
    login_in_progress: bool
    status_note: str
    connected_at: datetime | None
    last_verified_at: datetime | None
