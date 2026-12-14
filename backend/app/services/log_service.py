import re

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models.bot import ActivityLog

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"(?<!\d)(?:\+?\d{1,3}[\s-]?)?(?:\d[\s-]?){9,11}\d(?!\d)")
SECRET_RE = re.compile(r"(AIza[0-9A-Za-z_-]{10,}|sk-[0-9A-Za-z_-]{10,}|Bearer\s+[0-9A-Za-z._-]+)")


def sanitize_message(message: str) -> str:
    """Strip secret tokens, emails, and phone numbers before persisting operational logs."""
    cleaned = SECRET_RE.sub("[redacted-secret]", message)
    cleaned = EMAIL_RE.sub("[redacted-email]", cleaned)
    cleaned = PHONE_RE.sub("[redacted-phone]", cleaned)
    return cleaned[:2000]


def log_event(
    db: Session,
    event: str,
    message: str,
    *,
    level: str = "info",
    job_id: int | None = None,
    commit: bool = True,
) -> ActivityLog:
    entry = ActivityLog(
        level=level,
        event=event[:80],
        message=sanitize_message(message),
        job_id=job_id,
    )
    db.add(entry)
    if commit:
        db.commit()
        db.refresh(entry)
    return entry


def list_logs(db: Session, *, level: str | None = None, limit: int = 100) -> list[ActivityLog]:
    stmt = select(ActivityLog).order_by(ActivityLog.id.desc()).limit(min(max(limit, 1), 500))
    if level:
        stmt = stmt.where(ActivityLog.level == level)
    return list(db.scalars(stmt).all())


def clear_logs(db: Session) -> None:
    db.execute(delete(ActivityLog))
    db.commit()
