import json
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings as app_settings
from app.models.bot import Application, BotSettings, Job, TailoredResume
from app.models.profile import Profile
from app.services.log_service import log_event
from app.services.platform_sessions import persistent_browser_context

CAPTCHA_MARKERS = (
    "verify you are human",
    "i'm not a robot",
    "recaptcha",
    "hcaptcha",
    "cf-turnstile",
    "cloudflare",
    "captcha",
)

LOGIN_MARKERS = (
    "sign in to apply",
    "log in to apply",
    "sign in to continue",
    "create an account to apply",
)

CONFIRMATION_MARKERS = (
    "thank you for applying",
    "application submitted",
    "application has been submitted",
    "we have received your application",
    "thanks for applying",
    "your application was sent",
)


def is_playwright_ready() -> bool:
    try:
        from playwright.sync_api import sync_playwright  # noqa: F401

        cache_dir = Path.home() / "Library" / "Caches" / "ms-playwright"
        linux_cache = Path.home() / ".cache" / "ms-playwright"
        return cache_dir.exists() or linux_cache.exists()
    except Exception:
        return False


def split_name(full_name: str) -> tuple[str, str]:
    parts = [p for p in (full_name or "").strip().split() if p]
    if not parts:
        return "", ""
    if len(parts) == 1:
        return parts[0], parts[0]
    return parts[0], " ".join(parts[1:])


def build_form_answers(
    profile: Profile,
    bot_settings: BotSettings,
    job: Job,
    tailored: TailoredResume,
) -> dict[str, str]:
    first_name, last_name = split_name(profile.full_name)
    location = ", ".join(p for p in [profile.city, profile.state, profile.country] if p)
    return {
        "full_name": profile.full_name,
        "first_name": first_name,
        "last_name": last_name,
        "email": profile.email,
        "phone": profile.phone,
        "location": location,
        "linkedin_url": bot_settings.linkedin_url,
        "github_url": bot_settings.github_url,
        "portfolio_url": bot_settings.portfolio_url,
        "work_authorization": bot_settings.work_authorization,
        "years_experience": str(bot_settings.years_experience),
        "cover_note": tailored.cover_note,
        "resume_filename": tailored.filename,
        "job_title": job.title,
        "company": job.company,
    }


def _detect_gate(page_text: str, page_html: str) -> str | None:
    combined = f"{page_text}\n{page_html}".lower()
    if any(marker in combined for marker in CAPTCHA_MARKERS):
        return "CAPTCHA or anti-bot verification detected. Complete it manually in a browser."
    if any(marker in combined for marker in LOGIN_MARKERS):
        return "Login wall detected. Sign in manually to apply."
    return None


def _fill_first_matching(page, selectors: list[str], value: str) -> bool:
    if not value:
        return False
    for selector in selectors:
        try:
            locator = page.locator(selector).first
            if locator.count() > 0 and locator.is_visible():
                locator.fill(value, timeout=3000)
                return True
        except Exception:
            continue
    return False


def _upload_resume_file(page, pdf_path: Path) -> bool:
    if not pdf_path.exists():
        return False
    for selector in ['input[type="file"][name*="resume" i]', 'input[type="file"]']:
        try:
            locator = page.locator(selector).first
            if locator.count() > 0:
                locator.set_input_files(str(pdf_path), timeout=5000)
                return True
        except Exception:
            continue
    return False


def _apply_linkedin_easy_apply(page, answers: dict[str, str], pdf_path: Path, screenshot_file: Path) -> tuple[str, str, str]:
    if any(m in page.url.lower() for m in ("/login", "/uas/login", "/authwall", "/checkpoint")):
        screenshot_file.parent.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(screenshot_file), full_page=True)
        return "needs_attention", "LinkedIn session expired or verification required. Reconnect LinkedIn.", screenshot_file.name

    easy_btn = page.locator('button.jobs-apply-button:has-text("Easy Apply"), button[aria-label*="Easy Apply" i]').first
    if easy_btn.count() == 0 or not easy_btn.is_visible():
        screenshot_file.parent.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(screenshot_file), full_page=True)
        return "needs_attention", "No LinkedIn Easy Apply button found (may require external company apply).", screenshot_file.name

    easy_btn.click(timeout=5000)
    page.wait_for_timeout(1200)

    for _step in range(7):
        _fill_first_matching(page, ['input[id*="phone" i]', 'input[name*="phone" i]'], answers["phone"])
        _fill_first_matching(page, ['input[id*="email" i]', 'input[type="email"]'], answers["email"])
        _upload_resume_file(page, pdf_path)

        submit_btn = page.locator('button[aria-label*="Submit application" i], button:has-text("Submit application")').first
        if submit_btn.count() > 0 and submit_btn.is_visible():
            submit_btn.click(timeout=5000)
            page.wait_for_timeout(1800)
            screenshot_file.parent.mkdir(parents=True, exist_ok=True)
            page.screenshot(path=str(screenshot_file), full_page=True)
            post_text = (page.inner_text("body") if page.locator("body").count() > 0 else "").lower()
            if any(m in post_text for m in (*CONFIRMATION_MARKERS, "your application was sent")):
                return "submitted", "", screenshot_file.name
            return "needs_attention", "Clicked LinkedIn Submit; verify status via screenshot.", screenshot_file.name

        review_btn = page.locator('button[aria-label*="Review" i], button:has-text("Review")').first
        if review_btn.count() > 0 and review_btn.is_visible():
            review_btn.click(timeout=4000)
            page.wait_for_timeout(900)
            continue

        next_btn = page.locator('button[aria-label*="Continue to next step" i], button:has-text("Next")').first
        if next_btn.count() > 0 and next_btn.is_visible():
            next_btn.click(timeout=4000)
            page.wait_for_timeout(900)
            continue
        break

    screenshot_file.parent.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=str(screenshot_file), full_page=True)
    return "needs_attention", "LinkedIn Easy Apply stopped on a custom question step.", screenshot_file.name


def _apply_naukri(page, answers: dict[str, str], pdf_path: Path, screenshot_file: Path) -> tuple[str, str, str]:
    if "/nlogin/" in page.url.lower():
        screenshot_file.parent.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(screenshot_file), full_page=True)
        return "needs_attention", "Naukri session expired. Reconnect Naukri in Profile or Settings.", screenshot_file.name

    company_btn = page.locator('button:has-text("Apply on company site")').first
    if company_btn.count() > 0 and company_btn.is_visible():
        screenshot_file.parent.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(screenshot_file), full_page=True)
        return "needs_attention", "Naukri listing redirects to an external company site.", screenshot_file.name

    apply_btn = page.locator('#apply-button, button:has-text("Apply")').first
    if apply_btn.count() == 0 or not apply_btn.is_visible():
        screenshot_file.parent.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(screenshot_file), full_page=True)
        return "needs_attention", "Could not find Naukri Apply button on job page.", screenshot_file.name

    apply_btn.click(timeout=5000)
    page.wait_for_timeout(2000)
    post_text = (page.inner_text("body") if page.locator("body").count() > 0 else "").lower()
    screenshot_file.parent.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=str(screenshot_file), full_page=True)
    if any(m in post_text for m in (*CONFIRMATION_MARKERS, "applied successfully", "already applied")):
        return "submitted", "", screenshot_file.name
    return "needs_attention", "Naukri opened a follow-up questionnaire or chatbot; finish manually.", screenshot_file.name


def _submit_with_playwright(
    job: Job,
    answers: dict[str, str],
    pdf_path: Path,
    screenshot_file: Path,
) -> tuple[str, str, str]:
    """Run headless Chromium to fill and submit an ATS application.

    Returns (status, error_message, screenshot_filename).
    """
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return "needs_attention", "Playwright is not installed in the backend virtualenv.", ""

    screenshot_name = ""
    if job.ats_type in ("linkedin", "naukri"):
        try:
            with persistent_browser_context(headless=True) as context:
                page = context.new_page()
                page.goto(job.apply_url, wait_until="domcontentloaded", timeout=25000)
                page.wait_for_timeout(1500)
                body_text = page.inner_text("body") if page.locator("body").count() > 0 else ""
                gate = _detect_gate(body_text, page.content())
                if gate:
                    screenshot_file.parent.mkdir(parents=True, exist_ok=True)
                    page.screenshot(path=str(screenshot_file), full_page=True)
                    return "needs_attention", gate, screenshot_file.name
                if job.ats_type == "linkedin":
                    return _apply_linkedin_easy_apply(page, answers, pdf_path, screenshot_file)
                return _apply_naukri(page, answers, pdf_path, screenshot_file)
        except Exception as exc:
            return "failed", f"Platform automation error: {str(exc)[:300]}", screenshot_name

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context()
        page = context.new_page()
        try:
            page.goto(job.apply_url, wait_until="domcontentloaded", timeout=25000)
            page.wait_for_timeout(1200)

            body_text = page.inner_text("body") if page.locator("body").count() > 0 else ""
            html = page.content()
            gate = _detect_gate(body_text, html)
            if gate:
                screenshot_file.parent.mkdir(parents=True, exist_ok=True)
                page.screenshot(path=str(screenshot_file), full_page=True)
                return "needs_attention", gate, screenshot_file.name

            # Common ATS field filling across Greenhouse, Lever, Ashby, and generic forms
            _fill_first_matching(page, ["#first_name", 'input[name="first_name"]', 'input[autocomplete="given-name"]'], answers["first_name"])
            _fill_first_matching(page, ["#last_name", 'input[name="last_name"]', 'input[autocomplete="family-name"]'], answers["last_name"])
            _fill_first_matching(page, ['input[name="name"]', 'input[placeholder*="Full name" i]', 'input[aria-label*="Full Name" i]'], answers["full_name"])
            _fill_first_matching(page, ["#email", 'input[name="email"]', 'input[type="email"]'], answers["email"])
            _fill_first_matching(page, ["#phone", 'input[name="phone"]', 'input[type="tel"]'], answers["phone"])
            _fill_first_matching(page, ['input[name="location"]', 'input[placeholder*="Location" i]'], answers["location"])
            _fill_first_matching(page, ['input[name*="linkedin" i]', 'input[placeholder*="LinkedIn" i]'], answers["linkedin_url"])
            _fill_first_matching(page, ['input[name*="github" i]', 'input[placeholder*="GitHub" i]'], answers["github_url"])
            _fill_first_matching(page, ['input[name*="portfolio" i]', 'input[name*="website" i]', 'input[name="urls[Portfolio]"]'], answers["portfolio_url"])
            _fill_first_matching(page, ['textarea[name="comments"]', 'textarea[name*="cover" i]', "textarea"], answers["cover_note"])
            uploaded = _upload_resume_file(page, pdf_path)

            # Check for remaining unfilled required inputs before attempting submit
            missing_required = page.evaluate(
                """() => {
                    const missing = [];
                    document.querySelectorAll('input[required], textarea[required], select[required], [aria-required="true"]').forEach(el => {
                        if (el.type === 'hidden' || el.type === 'file' || el.offsetParent === null) return;
                        if (!el.value || !el.value.trim()) {
                            missing.push(el.getAttribute('aria-label') || el.name || el.id || 'required field');
                        }
                    });
                    return missing.slice(0, 6);
                }"""
            )
            if missing_required:
                screenshot_file.parent.mkdir(parents=True, exist_ok=True)
                page.screenshot(path=str(screenshot_file), full_page=True)
                return (
                    "needs_attention",
                    f"Form has unanswered required fields: {', '.join(missing_required)}",
                    screenshot_file.name,
                )

            submit_btn = None
            for sel in [
                'button[type="submit"]',
                'input[type="submit"]',
                'button:has-text("Submit Application")',
                'button:has-text("Submit application")',
                'button:has-text("Apply")',
            ]:
                loc = page.locator(sel).first
                if loc.count() > 0 and loc.is_visible():
                    submit_btn = loc
                    break

            if submit_btn is None:
                screenshot_file.parent.mkdir(parents=True, exist_ok=True)
                page.screenshot(path=str(screenshot_file), full_page=True)
                return (
                    "needs_attention",
                    f"Could not find a submit button on {job.ats_type} page (resume uploaded={uploaded}).",
                    screenshot_file.name,
                )

            submit_btn.click(timeout=5000)
            page.wait_for_timeout(2000)

            post_text = (page.inner_text("body") if page.locator("body").count() > 0 else "").lower()
            post_html = page.content().lower()
            gate_after = _detect_gate(post_text, post_html)
            screenshot_file.parent.mkdir(parents=True, exist_ok=True)
            page.screenshot(path=str(screenshot_file), full_page=True)
            screenshot_name = screenshot_file.name

            if gate_after:
                return "needs_attention", gate_after, screenshot_name
            if any(marker in post_text for marker in CONFIRMATION_MARKERS):
                return "submitted", "", screenshot_name
            return (
                "needs_attention",
                "Form submitted click completed, but confirmation message was not detected. Verify via screenshot.",
                screenshot_name,
            )
        except Exception as exc:
            try:
                screenshot_file.parent.mkdir(parents=True, exist_ok=True)
                page.screenshot(path=str(screenshot_file), full_page=True)
                screenshot_name = screenshot_file.name
            except Exception:
                pass
            return "failed", f"Browser automation error: {str(exc)[:300]}", screenshot_name
        finally:
            context.close()
            browser.close()


def apply_to_job(
    db: Session,
    job: Job,
    profile: Profile,
    bot_settings: BotSettings,
    tailored: TailoredResume,
    *,
    force_dry_run: bool | None = None,
) -> Application:
    """Create and execute (or dry-run) an application for a job."""
    already_submitted = db.scalars(
        select(Application).where(Application.job_id == job.id, Application.status == "submitted")
    ).first()
    if already_submitted is not None:
        return already_submitted

    dry_run = bot_settings.dry_run if force_dry_run is None else force_dry_run
    answers = build_form_answers(profile, bot_settings, job, tailored)
    mode = "dry_run" if dry_run else "live"

    app_record = Application(
        job_id=job.id,
        tailored_resume_id=tailored.id,
        status="queued",
        ats_type=job.ats_type,
        mode=mode,
        answers_json=json.dumps(answers),
    )
    db.add(app_record)
    db.commit()
    db.refresh(app_record)

    if dry_run:
        app_record.status = "dry_run"
        job.status = "dry_run_ready"
        db.commit()
        db.refresh(app_record)
        log_event(
            db,
            "application_dry_run",
            f"Prepared dry-run application for '{job.title}' at {job.company} ({job.ats_type}).",
            level="info",
            job_id=job.id,
        )
        return app_record

    if not job.apply_url or not job.apply_url.startswith(("http://", "https://")):
        app_record.status = "needs_attention"
        app_record.error_message = "Job has no valid http/https apply URL."
        job.status = "needs_attention"
        db.commit()
        db.refresh(app_record)
        log_event(
            db,
            "application_needs_attention",
            f"Skipped '{job.title}' at {job.company}: missing valid apply URL.",
            level="warning",
            job_id=job.id,
        )
        return app_record

    pdf_path = app_settings.generated_resumes_dir / tailored.filename
    screenshot_file = app_settings.logs_dir / f"application_{app_record.id}.png"
    status, error_msg, screenshot_name = _submit_with_playwright(job, answers, pdf_path, screenshot_file)

    app_record.status = status
    app_record.error_message = error_msg
    app_record.screenshot_path = screenshot_name
    if status == "submitted":
        app_record.submitted_at = datetime.now(timezone.utc)
        job.status = "applied"
        log_event(
            db,
            "application_submitted",
            f"Submitted application for '{job.title}' at {job.company} via {job.ats_type}.",
            level="success",
            job_id=job.id,
            commit=False,
        )
    elif status == "needs_attention":
        job.status = "needs_attention"
        log_event(
            db,
            "application_needs_attention",
            f"'{job.title}' at {job.company} needs attention: {error_msg}",
            level="warning",
            job_id=job.id,
            commit=False,
        )
    else:
        job.status = "failed"
        log_event(
            db,
            "application_failed",
            f"Failed applying to '{job.title}' at {job.company}: {error_msg}",
            level="error",
            job_id=job.id,
            commit=False,
        )

    db.commit()
    db.refresh(app_record)
    return app_record
