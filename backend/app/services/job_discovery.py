import hashlib
import json
import re
from urllib.parse import quote_plus, urlparse

import httpx
from bs4 import BeautifulSoup
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.bot import BotSettings, Job
from app.models.profile import Profile
from app.models.resume import Resume
from app.schemas.bot import ManualJobIn
from app.services.log_service import log_event
from app.services.matching_engine import apply_score_to_job
from app.services.platform_sessions import get_or_create_platform_session, persistent_browser_context, verify_platform_session

USER_AGENT = "ApplyPilot/0.2 (local job assistant)"


def clean_html(raw: str) -> str:
    if not raw:
        return ""
    if "<" not in raw:
        return re.sub(r"\s+", " ", raw).strip()
    soup = BeautifulSoup(raw, "html.parser")
    text = soup.get_text(separator="\n")
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return "\n".join(lines)


def detect_ats_type(url: str) -> str:
    low = (url or "").lower()
    if "linkedin.com" in low:
        return "linkedin"
    if "naukri.com" in low:
        return "naukri"
    if "greenhouse.io" in low:
        return "greenhouse"
    if "lever.co" in low:
        return "lever"
    if "ashbyhq.com" in low:
        return "ashby"
    if low.startswith(("http://", "https://")):
        return "external"
    return "unknown"


def parse_board_tokens(raw: str) -> list[str]:
    tokens: list[str] = []
    for item in re.split(r"[\s,]+", raw or ""):
        cleaned = item.strip().strip("/")
        if not cleaned:
            continue
        if cleaned.startswith(("http://", "https://")):
            parsed = urlparse(cleaned)
            parts = [p for p in parsed.path.split("/") if p]
            if parts:
                cleaned = parts[0]
        if cleaned and cleaned not in tokens:
            tokens.append(cleaned)
    return tokens


def _role_filter_terms(settings: BotSettings) -> list[str]:
    terms: list[str] = []
    for chunk in re.split(r"[,\n]+", settings.target_roles or ""):
        for word in re.findall(r"[a-z0-9+#.]{2,}", chunk.lower()):
            if word not in {"and", "or", "the", "for", "with", "developer", "engineer"} and word not in terms:
                terms.append(word)
        phrase = chunk.strip().lower()
        if phrase and phrase not in terms:
            terms.append(phrase)
    return terms


def _matches_role_loosely(title: str, tags: list[str], terms: list[str]) -> bool:
    if not terms:
        return True
    haystack = f"{title} {' '.join(tags)}".lower()
    return any(term in haystack for term in terms)


def fetch_remoteok(client: httpx.Client, limit: int = 30) -> list[dict]:
    resp = client.get("https://remoteok.com/api")
    resp.raise_for_status()
    data = resp.json()
    items = []
    for row in data:
        if not isinstance(row, dict) or not row.get("position"):
            continue
        url = row.get("url") or ""
        if url and url.startswith("/"):
            url = f"https://remoteok.com{url}"
        apply_url = row.get("apply_url") or url
        salary = ""
        if row.get("salary_min") or row.get("salary_max"):
            salary = f"${row.get('salary_min') or '?'} - ${row.get('salary_max') or '?'}"
        items.append(
            {
                "source": "remoteok",
                "external_id": str(row.get("id") or url),
                "title": str(row.get("position", "")).strip()[:300],
                "company": str(row.get("company", "")).strip()[:200],
                "location": str(row.get("location") or "Remote").strip()[:200],
                "remote": True,
                "url": url[:1000],
                "apply_url": apply_url[:1000],
                "description": clean_html(str(row.get("description", ""))),
                "tags": [str(t) for t in (row.get("tags") or []) if t],
                "salary": salary[:150],
                "posted_at": str(row.get("date", ""))[:100],
            }
        )
        if len(items) >= limit:
            break
    return items


def fetch_arbeitnow(client: httpx.Client, limit: int = 30) -> list[dict]:
    resp = client.get("https://www.arbeitnow.com/api/job-board-api")
    resp.raise_for_status()
    rows = resp.json().get("data") or []
    items = []
    for row in rows[:limit]:
        url = str(row.get("url") or "")
        items.append(
            {
                "source": "arbeitnow",
                "external_id": str(row.get("slug") or url),
                "title": str(row.get("title", "")).strip()[:300],
                "company": str(row.get("company_name", "")).strip()[:200],
                "location": str(row.get("location") or ("Remote" if row.get("remote") else "")).strip()[:200],
                "remote": bool(row.get("remote", False)),
                "url": url[:1000],
                "apply_url": url[:1000],
                "description": clean_html(str(row.get("description", ""))),
                "tags": [str(t) for t in (row.get("tags") or []) if t],
                "salary": "",
                "posted_at": str(row.get("created_at", ""))[:100],
            }
        )
    return items


def fetch_remotive(client: httpx.Client, search: str = "", limit: int = 25) -> list[dict]:
    params = {"limit": limit}
    if search:
        params["search"] = search
    resp = client.get("https://remotive.com/api/remote-jobs", params=params)
    resp.raise_for_status()
    rows = resp.json().get("jobs") or []
    items = []
    for row in rows[:limit]:
        url = str(row.get("url") or "")
        items.append(
            {
                "source": "remotive",
                "external_id": str(row.get("id") or url),
                "title": str(row.get("title", "")).strip()[:300],
                "company": str(row.get("company_name", "")).strip()[:200],
                "location": str(row.get("candidate_required_location") or "Remote").strip()[:200],
                "remote": True,
                "url": url[:1000],
                "apply_url": url[:1000],
                "description": clean_html(str(row.get("description", ""))),
                "tags": [str(t) for t in (row.get("tags") or []) if t],
                "salary": str(row.get("salary") or "")[:150],
                "posted_at": str(row.get("publication_date", ""))[:100],
            }
        )
    return items


def fetch_greenhouse_board(client: httpx.Client, token: str, limit: int = 40) -> list[dict]:
    resp = client.get(f"https://boards-api.greenhouse.io/v1/boards/{token}/jobs", params={"content": "true"})
    resp.raise_for_status()
    rows = resp.json().get("jobs") or []
    items = []
    for row in rows[:limit]:
        url = str(row.get("absolute_url") or "")
        loc = ((row.get("location") or {}).get("name") or "").strip()
        items.append(
            {
                "source": "greenhouse",
                "external_id": f"{token}:{row.get('id')}",
                "title": str(row.get("title", "")).strip()[:300],
                "company": token.replace("-", " ").title()[:200],
                "location": loc[:200],
                "remote": "remote" in loc.lower(),
                "url": url[:1000],
                "apply_url": url[:1000],
                "description": clean_html(str(row.get("content", ""))),
                "tags": [d.get("name", "") for d in (row.get("departments") or []) if d.get("name")],
                "salary": "",
                "posted_at": str(row.get("updated_at", ""))[:100],
            }
        )
    return items


def fetch_lever_board(client: httpx.Client, company: str, limit: int = 40) -> list[dict]:
    resp = client.get(f"https://api.lever.co/v0/postings/{company}", params={"mode": "json"})
    resp.raise_for_status()
    rows = resp.json() or []
    items = []
    for row in rows[:limit]:
        url = str(row.get("hostedUrl") or "")
        apply_url = str(row.get("applyUrl") or url)
        cats = row.get("categories") or {}
        loc = str(cats.get("location") or "")
        workplace = str(row.get("workplaceType") or "")
        items.append(
            {
                "source": "lever",
                "external_id": f"{company}:{row.get('id')}",
                "title": str(row.get("text", "")).strip()[:300],
                "company": company.replace("-", " ").title()[:200],
                "location": loc[:200],
                "remote": "remote" in loc.lower() or "remote" in workplace.lower(),
                "url": url[:1000],
                "apply_url": apply_url[:1000],
                "description": clean_html(str(row.get("descriptionPlain") or row.get("description") or "")),
                "tags": [t for t in [cats.get("team"), cats.get("commitment")] if t],
                "salary": "",
                "posted_at": str(row.get("createdAt", ""))[:100],
            }
        )
    return items


def fetch_ashby_board(client: httpx.Client, company: str, limit: int = 40) -> list[dict]:
    resp = client.get(f"https://api.ashbyhq.com/posting-api/job-board/{company}")
    resp.raise_for_status()
    rows = resp.json().get("jobs") or []
    items = []
    for row in rows[:limit]:
        url = str(row.get("jobUrl") or row.get("applyUrl") or "")
        apply_url = str(row.get("applyUrl") or url)
        loc = str(row.get("location") or "")
        items.append(
            {
                "source": "ashby",
                "external_id": f"{company}:{row.get('id') or url}",
                "title": str(row.get("title", "")).strip()[:300],
                "company": company.replace("-", " ").title()[:200],
                "location": loc[:200],
                "remote": bool(row.get("isRemote")) or "remote" in loc.lower(),
                "url": url[:1000],
                "apply_url": apply_url[:1000],
                "description": clean_html(str(row.get("descriptionPlain") or row.get("descriptionHtml") or "")),
                "tags": [t for t in [row.get("department"), row.get("employmentType")] if t],
                "salary": "",
                "posted_at": str(row.get("publishedAt", ""))[:100],
            }
        )
    return items


def fetch_linkedin_jobs(db: Session, settings: BotSettings, limit: int = 15) -> list[dict]:
    session_row = get_or_create_platform_session(db, "linkedin")
    if not session_row.connected:
        return []

    role = re.split(r"[,\n]+", settings.target_roles or "Software Engineer")[0].strip() or "Software Engineer"
    loc = re.split(r"[,\n]+", settings.preferred_locations or "")[0].strip()
    url = f"https://www.linkedin.com/jobs/search/?keywords={quote_plus(role)}"
    if settings.linkedin_easy_apply_only:
        url += "&f_AL=true"
    if loc and loc.lower() != "remote":
        url += f"&location={quote_plus(loc)}"
    elif settings.remote_only:
        url += "&f_WT=2"

    items: list[dict] = []
    with persistent_browser_context(headless=True) as context:
        page = context.new_page()
        page.goto(url, wait_until="domcontentloaded", timeout=25000)
        page.wait_for_timeout(2000)
        if any(m in page.url.lower() for m in ("/login", "/uas/login", "/authwall", "/checkpoint")):
            session_row.connected = False
            session_row.status_note = "LinkedIn session expired — reconnect in Profile or Settings"
            db.commit()
            raise RuntimeError("LinkedIn session expired")

        cards = page.evaluate(
            """(maxItems) => {
                const results = [];
                const nodes = document.querySelectorAll('li[data-occludable-job-id], div.job-card-container');
                for (const node of nodes) {
                    const link = node.querySelector('a[href*="/jobs/view/"]');
                    const titleEl = node.querySelector('.job-card-list__title, a[href*="/jobs/view/"] strong, a[href*="/jobs/view/"]');
                    const compEl = node.querySelector('.job-card-container__primary-description, .artdeco-entity-lockup__subtitle');
                    const locEl = node.querySelector('.job-card-container__metadata-wrapper li, .artdeco-entity-lockup__caption');
                    const href = link ? link.href.split('?')[0] : '';
                    const idAttr = node.getAttribute('data-occludable-job-id') || (href.match(/\\/jobs\\/view\\/(\\d+)/) || [])[1] || '';
                    const title = titleEl ? titleEl.innerText.trim() : '';
                    if (!title || !href) continue;
                    results.push({
                        id: idAttr || href,
                        title,
                        company: compEl ? compEl.innerText.trim() : 'LinkedIn Employer',
                        location: locEl ? locEl.innerText.trim() : '',
                        url: href,
                    });
                    if (results.length >= maxItems) break;
                }
                return results;
            }""",
            limit,
        )
        for card in cards:
            items.append(
                {
                    "source": "linkedin",
                    "external_id": str(card["id"]),
                    "title": card["title"][:300],
                    "company": card["company"][:200],
                    "location": card["location"][:200],
                    "remote": "remote" in (card["location"] or "").lower(),
                    "url": card["url"][:1000],
                    "apply_url": card["url"][:1000],
                    "description": f"{card['title']} at {card['company']} ({card['location']}). Discovered via LinkedIn Easy Apply search.",
                    "tags": ["Easy Apply"],
                    "salary": "",
                    "posted_at": "",
                }
            )
    return items


def fetch_naukri_jobs(db: Session, settings: BotSettings, limit: int = 15) -> list[dict]:
    session_row = get_or_create_platform_session(db, "naukri")
    if not session_row.connected:
        return []

    role = re.split(r"[,\n]+", settings.target_roles or "software-engineer")[0].strip() or "software engineer"
    slug = re.sub(r"[^a-z0-9]+", "-", role.lower()).strip("-") or "software-engineer"
    url = f"https://www.naukri.com/{slug}-jobs"

    items: list[dict] = []
    with persistent_browser_context(headless=True) as context:
        page = context.new_page()
        page.goto(url, wait_until="domcontentloaded", timeout=25000)
        page.wait_for_timeout(2000)
        if "/nlogin/" in page.url.lower():
            session_row.connected = False
            session_row.status_note = "Naukri session expired — reconnect in Profile or Settings"
            db.commit()
            raise RuntimeError("Naukri session expired")

        cards = page.evaluate(
            """(maxItems) => {
                const results = [];
                const nodes = document.querySelectorAll('div.srp-jobtuple-wrapper, article.jobTuple');
                for (const node of nodes) {
                    const link = node.querySelector('a.title');
                    const compEl = node.querySelector('a.comp-name, a.subTitle');
                    const locEl = node.querySelector('.locWdth, .loc');
                    const descEl = node.querySelector('.job-desc');
                    const tags = Array.from(node.querySelectorAll('.tags-gt li, .tag-li')).map(el => el.innerText.trim()).filter(Boolean);
                    const href = link ? link.href.split('?')[0] : '';
                    const title = link ? link.innerText.trim() : '';
                    if (!title || !href) continue;
                    results.push({
                        id: node.getAttribute('data-job-id') || href,
                        title,
                        company: compEl ? compEl.innerText.trim() : 'Naukri Employer',
                        location: locEl ? locEl.innerText.trim() : '',
                        description: descEl ? descEl.innerText.trim() : '',
                        tags,
                        url: href,
                    });
                    if (results.length >= maxItems) break;
                }
                return results;
            }""",
            limit,
        )
        for card in cards:
            items.append(
                {
                    "source": "naukri",
                    "external_id": str(card["id"]),
                    "title": card["title"][:300],
                    "company": card["company"][:200],
                    "location": card["location"][:200],
                    "remote": "remote" in (card["location"] or "").lower() or "work from home" in (card["location"] or "").lower(),
                    "url": card["url"][:1000],
                    "apply_url": card["url"][:1000],
                    "description": card["description"] or f"{card['title']} at {card['company']} ({card['location']}).",
                    "tags": card["tags"],
                    "salary": "",
                    "posted_at": "",
                }
            )
    return items


def _upsert_discovered_job(
    db: Session,
    item: dict,
    profile: Profile | None,
    latest_resume: Resume | None,
    settings: BotSettings,
) -> tuple[Job, bool]:
    existing = db.scalars(
        select(Job).where(Job.source == item["source"], Job.external_id == item["external_id"])
    ).first()
    created = existing is None
    job = existing or Job(source=item["source"], external_id=item["external_id"], title=item["title"])
    job.title = item["title"] or job.title
    job.company = item["company"]
    job.location = item["location"]
    job.remote = item["remote"]
    job.url = item["url"]
    job.apply_url = item["apply_url"] or item["url"]
    job.ats_type = detect_ats_type(job.apply_url)
    job.description = item["description"]
    job.tags = json.dumps(item.get("tags") or [])
    job.salary = item.get("salary") or ""
    job.posted_at = item.get("posted_at") or ""

    apply_score_to_job(job, profile, latest_resume, settings)
    if created:
        db.add(job)
    return job, created


def discover_jobs(
    db: Session,
    profile: Profile | None,
    latest_resume: Resume | None,
    settings: BotSettings,
    *,
    http_client: httpx.Client | None = None,
) -> dict:
    """Fetch jobs from free public feeds and configured ATS boards, score, and persist."""
    sources_checked: list[str] = []
    errors: list[str] = []
    fetched_items: list[dict] = []

    first_role = ""
    if settings.target_roles:
        first_role = re.split(r"[,\n]+", settings.target_roles)[0].strip()

    own_client = http_client is None
    client = http_client or httpx.Client(timeout=15.0, headers={"User-Agent": USER_AGENT}, follow_redirects=True)
    try:
        feed_calls: list[tuple[str, callable]] = [
            ("remoteok", lambda: fetch_remoteok(client, limit=30)),
            ("arbeitnow", lambda: fetch_arbeitnow(client, limit=30)),
            ("remotive", lambda: fetch_remotive(client, search=first_role, limit=25)),
        ]
        for token in parse_board_tokens(settings.greenhouse_boards):
            feed_calls.append((f"greenhouse:{token}", lambda t=token: fetch_greenhouse_board(client, t)))
        for company in parse_board_tokens(settings.lever_companies):
            feed_calls.append((f"lever:{company}", lambda c=company: fetch_lever_board(client, c)))
        for company in parse_board_tokens(settings.ashby_companies):
            feed_calls.append((f"ashby:{company}", lambda c=company: fetch_ashby_board(client, c)))
        if settings.enable_linkedin and get_or_create_platform_session(db, "linkedin").connected:
            if settings.auto_verify_sessions:
                verify_platform_session(db, "linkedin")
            if get_or_create_platform_session(db, "linkedin").connected:
                feed_calls.append(("linkedin", lambda: fetch_linkedin_jobs(db, settings)))
        if settings.enable_naukri and get_or_create_platform_session(db, "naukri").connected:
            if settings.auto_verify_sessions:
                verify_platform_session(db, "naukri")
            if get_or_create_platform_session(db, "naukri").connected:
                feed_calls.append(("naukri", lambda: fetch_naukri_jobs(db, settings)))

        for label, fn in feed_calls:
            sources_checked.append(label)
            try:
                rows = fn()
                fetched_items.extend(rows)
            except Exception as exc:
                errors.append(f"{label}: {type(exc).__name__}")
    finally:
        if own_client:
            client.close()

    role_terms = _role_filter_terms(settings)
    discovered = 0
    updated = 0
    for item in fetched_items:
        if not item.get("title"):
            continue
        # Keep ATS board jobs unconditionally; loosely pre-filter huge global feeds if role terms exist
        if item["source"] in {"remoteok", "arbeitnow"} and role_terms:
            if not _matches_role_loosely(item["title"], item.get("tags") or [], role_terms):
                continue
        _, created = _upsert_discovered_job(db, item, profile, latest_resume, settings)
        if created:
            discovered += 1
        else:
            updated += 1

    db.commit()
    log_event(
        db,
        "jobs_discovered",
        f"Checked {len(sources_checked)} source(s): {discovered} new job(s), {updated} updated.",
        level="success" if discovered > 0 else "info",
    )
    if errors:
        log_event(
            db,
            "discovery_warnings",
            f"Some sources failed during discovery: {', '.join(errors[:6])}",
            level="warning",
        )
    return {
        "discovered": discovered,
        "updated": updated,
        "sources_checked": sources_checked,
        "errors": errors,
    }


def import_manual_job(
    db: Session,
    data: ManualJobIn,
    profile: Profile | None,
    latest_resume: Resume | None,
    settings: BotSettings,
) -> Job:
    apply_url = (data.apply_url or data.url or "").strip()
    ext_seed = apply_url or f"{data.company}:{data.title}:{data.description[:120]}"
    external_id = hashlib.sha256(ext_seed.encode("utf-8")).hexdigest()[:24]
    item = {
        "source": "manual",
        "external_id": external_id,
        "title": data.title.strip(),
        "company": data.company.strip(),
        "location": data.location.strip(),
        "remote": data.remote,
        "url": (data.url or apply_url).strip(),
        "apply_url": apply_url,
        "description": clean_html(data.description),
        "tags": [],
        "salary": data.salary.strip(),
        "posted_at": "",
    }
    job, _ = _upsert_discovered_job(db, item, profile, latest_resume, settings)
    db.commit()
    db.refresh(job)
    log_event(db, "job_imported", f"Imported manual job '{job.title}' at {job.company} (score {job.match_score}).", job_id=job.id)
    return job


def rescore_all_jobs(db: Session, profile: Profile | None, latest_resume: Resume | None, settings: BotSettings) -> int:
    jobs = list(db.scalars(select(Job)).all())
    for job in jobs:
        apply_score_to_job(job, profile, latest_resume, settings)
    db.commit()
    return len(jobs)
