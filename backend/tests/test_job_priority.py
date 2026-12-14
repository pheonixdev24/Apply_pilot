from datetime import datetime, timedelta, timezone

from app.models.bot import Job
from app.services.job_priority import age_priority, sort_jobs_by_priority


def _job(posted_at: str, score: float = 70, job_id: int = 1) -> Job:
    return Job(id=job_id, posted_at=posted_at, match_score=score)


def test_posting_age_tiers_and_sorting():
    now = datetime(2026, 12, 14, 12, tzinfo=timezone.utc)
    jobs = [
        _job((now - timedelta(days=8)).isoformat(), 99, 1),
        _job((now - timedelta(days=3)).isoformat(), 75, 2),
        _job((now - timedelta(days=1, hours=1)).isoformat(), 80, 3),
        _job((now - timedelta(hours=2)).isoformat(), 60, 4),
        _job("", 100, 5),
    ]

    assert [age_priority(job, now=now) for job in jobs] == [3, 2, 1, 0, 4]
    assert [job.id for job in sort_jobs_by_priority(jobs, now=now)] == [4, 3, 2, 1, 5]


def test_match_score_breaks_ties_within_age_tier():
    now = datetime(2026, 12, 14, 12, tzinfo=timezone.utc)
    posted = (now - timedelta(hours=3)).isoformat()
    jobs = [_job(posted, 72, 1), _job(posted, 90, 2)]

    assert [job.id for job in sort_jobs_by_priority(jobs, now=now)] == [2, 1]
