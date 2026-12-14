from sqlalchemy.orm import Session

from app.models.bot import BotSettings, WorkerState
from app.schemas.bot import BotSettingsIn, BotSettingsOut


def get_or_create_settings(db: Session) -> BotSettings:
    row = db.get(BotSettings, 1)
    if row is None:
        row = BotSettings(id=1)
        db.add(row)
        db.commit()
        db.refresh(row)
    return row


def get_or_create_worker_state(db: Session) -> WorkerState:
    row = db.get(WorkerState, 1)
    if row is None:
        row = WorkerState(id=1)
        db.add(row)
        db.commit()
        db.refresh(row)
    return row


def mask_api_key(raw: str) -> str:
    if not raw:
        return ""
    if len(raw) <= 8:
        return "*" * len(raw)
    return f"{raw[:4]}...{raw[-4:]}"


def serialize_settings(row: BotSettings) -> BotSettingsOut:
    return BotSettingsOut(
        target_roles=row.target_roles,
        preferred_locations=row.preferred_locations,
        remote_only=row.remote_only,
        min_match_score=row.min_match_score,
        daily_limit=row.daily_limit,
        poll_interval_minutes=row.poll_interval_minutes,
        dry_run=row.dry_run,
        auto_apply_enabled=row.auto_apply_enabled,
        operating_hours_start=row.operating_hours_start,
        operating_hours_end=row.operating_hours_end,
        greenhouse_boards=row.greenhouse_boards,
        lever_companies=row.lever_companies,
        ashby_companies=row.ashby_companies,
        enable_linkedin=row.enable_linkedin,
        enable_naukri=row.enable_naukri,
        auto_verify_sessions=row.auto_verify_sessions,
        linkedin_easy_apply_only=row.linkedin_easy_apply_only,
        auto_pause_on_gate=row.auto_pause_on_gate,
        ai_provider=row.ai_provider,  # type: ignore[arg-type]
        ai_model=row.ai_model,
        has_ai_api_key=bool(row.ai_api_key),
        ai_api_key_preview=mask_api_key(row.ai_api_key),
        ai_base_url=row.ai_base_url,
        work_authorization=row.work_authorization,
        years_experience=row.years_experience,
        linkedin_url=row.linkedin_url,
        github_url=row.github_url,
        portfolio_url=row.portfolio_url,
        updated_at=row.updated_at,
    )


def update_settings(db: Session, data: BotSettingsIn) -> BotSettings:
    row = get_or_create_settings(db)
    payload = data.model_dump(exclude={"ai_api_key"})
    for key, value in payload.items():
        setattr(row, key, value)
    # Preserve existing key when ai_api_key is omitted (None); clear only when explicitly sent as ""
    if data.ai_api_key is not None:
        row.ai_api_key = data.ai_api_key.strip()
    db.commit()
    db.refresh(row)
    return row
