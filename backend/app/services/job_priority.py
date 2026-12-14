from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

from app.models.bot import Job


def _posted_datetime(value: str) -> datetime | None:
    raw = (value or "").strip()
    if not raw:
        return None
    try:
        parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        try:
            parsed = parsedate_to_datetime(raw)
        except (TypeError, ValueError, OverflowError):
            return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def age_priority(job: Job, *, now: datetime | None = None) -> int:
    """Return posting-age tier: under 1d, 1-2d, 2-7d, older, unknown."""
    posted = _posted_datetime(job.posted_at)
    if posted is None:
        return 4
    current = now or datetime.now(timezone.utc)
    if current.tzinfo is None:
        current = current.replace(tzinfo=timezone.utc)
    age_seconds = max(0.0, (current.astimezone(timezone.utc) - posted).total_seconds())
    if age_seconds < 24 * 60 * 60:
        return 0
    if age_seconds < 2 * 24 * 60 * 60:
        return 1
    if age_seconds < 7 * 24 * 60 * 60:
        return 2
    return 3


def sort_jobs_by_priority(jobs: list[Job], *, now: datetime | None = None) -> list[Job]:
    """Sort by posting-age tier, then match score, preserving stable ID order."""
    return sorted(jobs, key=lambda job: (age_priority(job, now=now), -job.match_score, job.id))
