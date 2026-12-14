import threading
import time
from contextlib import contextmanager
from datetime import datetime, timezone

from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings as app_settings
from app.database.session import SessionLocal
from app.models.bot import PlatformSession
from app.services.log_service import log_event

SUPPORTED_PLATFORMS = ("linkedin", "naukri")

PLATFORM_CONFIG = {
    "linkedin": {
        "login_url": "https://www.linkedin.com/login",
        "check_url": "https://www.linkedin.com/feed/",
        "domain_fragment": "linkedin.com",
        "auth_cookies": {"li_at"},
        "logged_in_url_markers": ("/feed", "/jobs", "/mynetwork", "/in/"),
        "login_url_markers": ("/login", "/uas/login", "/checkpoint", "/authwall"),
    },
    "naukri": {
        "login_url": "https://www.naukri.com/nlogin/login",
        "check_url": "https://www.naukri.com/mnjuser/homepage",
        "domain_fragment": "naukri.com",
        "auth_cookies": {"nauk_at", "MYNAUKRI", "NKPARAM"},
        "logged_in_url_markers": ("/mnjuser/", "/myapply"),
        "login_url_markers": ("/nlogin/", "/login"),
    },
}

_browser_lock = threading.Lock()
_active_logins: dict[str, bool] = {"linkedin": False, "naukri": False}


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def get_or_create_platform_session(db: Session, platform: str) -> PlatformSession:
    row = db.get(PlatformSession, platform)
    if row is None:
        row = PlatformSession(platform=platform, connected=False, status_note="Not connected")
        db.add(row)
        db.commit()
        db.refresh(row)
    return row


def list_platform_sessions(db: Session) -> list[dict]:
    items = []
    for platform in SUPPORTED_PLATFORMS:
        row = get_or_create_platform_session(db, platform)
        items.append(
            {
                "platform": platform,
                "connected": row.connected,
                "login_in_progress": _active_logins.get(platform, False),
                "status_note": row.status_note,
                "connected_at": row.connected_at,
                "last_verified_at": row.last_verified_at,
            }
        )
    return items


@contextmanager
def persistent_browser_context(*, headless: bool = True):
    """Open the shared persistent Chromium profile under storage/browser_profile safely."""
    from playwright.sync_api import sync_playwright

    app_settings.browser_profile_dir.mkdir(parents=True, exist_ok=True)
    with _browser_lock:
        with sync_playwright() as p:
            context = p.chromium.launch_persistent_context(
                user_data_dir=str(app_settings.browser_profile_dir),
                headless=headless,
                viewport={"width": 1280, "height": 840},
            )
            try:
                yield context
            finally:
                context.close()


def _is_context_authenticated(context, platform: str, current_url: str = "") -> bool:
    cfg = PLATFORM_CONFIG[platform]
    cookies = context.cookies()
    domain_cookies = [c for c in cookies if cfg["domain_fragment"] in (c.get("domain") or "")]
    cookie_names = {c.get("name") for c in domain_cookies if c.get("value")}
    if cookie_names & cfg["auth_cookies"]:
        return True
    low_url = (current_url or "").lower()
    if any(m in low_url for m in cfg["login_url_markers"]):
        return False
    return any(m in low_url for m in cfg["logged_in_url_markers"])


def _run_interactive_login(platform: str, session_factory: sessionmaker[Session]) -> None:
    cfg = PLATFORM_CONFIG[platform]
    try:
        with persistent_browser_context(headless=False) as context:
            page = context.pages[0] if context.pages else context.new_page()
            page.goto(cfg["login_url"], wait_until="domcontentloaded", timeout=30000)

            deadline = time.monotonic() + 240.0  # Give user 4 minutes to complete login / 2FA
            authenticated = False
            while time.monotonic() < deadline:
                if context.pages == []:
                    break
                try:
                    current_url = page.url
                except Exception:
                    break
                if _is_context_authenticated(context, platform, current_url):
                    authenticated = True
                    # Give browser a moment to flush cookies to SQLite
                    page.wait_for_timeout(1500)
                    break
                time.sleep(1.0)

        db = session_factory()
        try:
            row = get_or_create_platform_session(db, platform)
            now = _utcnow()
            row.last_verified_at = now
            if authenticated:
                row.connected = True
                row.connected_at = now
                row.status_note = "Connected via local persistent browser session"
                log_event(db, f"{platform}_connected", f"Connected {platform.title()} session successfully.", level="success")
            else:
                row.status_note = "Login window closed before sign-in completed"
                log_event(db, f"{platform}_login_incomplete", f"{platform.title()} sign-in was not completed.", level="warning")
            db.commit()
        finally:
            db.close()
    except Exception as exc:
        db = session_factory()
        try:
            row = get_or_create_platform_session(db, platform)
            row.status_note = f"Login error: {str(exc)[:220]}"
            db.commit()
            log_event(db, f"{platform}_login_error", f"{platform.title()} login failed: {exc}", level="error")
        finally:
            db.close()
    finally:
        _active_logins[platform] = False


def start_interactive_login(db: Session, platform: str, session_factory: sessionmaker[Session] = SessionLocal) -> dict:
    if platform not in SUPPORTED_PLATFORMS:
        raise ValueError(f"Unsupported platform: {platform}")
    if _active_logins.get(platform):
        return next(item for item in list_platform_sessions(db) if item["platform"] == platform)

    row = get_or_create_platform_session(db, platform)
    row.status_note = "Chromium login window opened — sign in to save your session"
    db.commit()

    _active_logins[platform] = True
    thread = threading.Thread(
        target=_run_interactive_login,
        args=(platform, session_factory),
        name=f"applypilot-login-{platform}",
        daemon=True,
    )
    thread.start()
    return next(item for item in list_platform_sessions(db) if item["platform"] == platform)


def verify_platform_session(db: Session, platform: str) -> dict:
    if platform not in SUPPORTED_PLATFORMS:
        raise ValueError(f"Unsupported platform: {platform}")
    cfg = PLATFORM_CONFIG[platform]
    row = get_or_create_platform_session(db, platform)
    try:
        with persistent_browser_context(headless=True) as context:
            page = context.new_page()
            page.goto(cfg["check_url"], wait_until="domcontentloaded", timeout=20000)
            page.wait_for_timeout(1200)
            ok = _is_context_authenticated(context, platform, page.url)
            row.last_verified_at = _utcnow()
            row.connected = ok
            if ok:
                row.connected_at = row.connected_at or row.last_verified_at
                row.status_note = "Session verified and active"
            else:
                row.status_note = "Not logged in or session expired — click Connect to sign in"
            db.commit()
    except Exception as exc:
        row.status_note = f"Verification error: {str(exc)[:220]}"
        db.commit()
    return next(item for item in list_platform_sessions(db) if item["platform"] == platform)


def disconnect_platform(db: Session, platform: str) -> dict:
    if platform not in SUPPORTED_PLATFORMS:
        raise ValueError(f"Unsupported platform: {platform}")
    cfg = PLATFORM_CONFIG[platform]
    try:
        with persistent_browser_context(headless=True) as context:
            cookies = context.cookies()
            keep = [c for c in cookies if cfg["domain_fragment"] not in (c.get("domain") or "")]
            context.clear_cookies()
            if keep:
                context.add_cookies(keep)
    except Exception:
        pass
    row = get_or_create_platform_session(db, platform)
    row.connected = False
    row.connected_at = None
    row.status_note = "Disconnected"
    db.commit()
    log_event(db, f"{platform}_disconnected", f"Disconnected {platform.title()} session.", level="info")
    return next(item for item in list_platform_sessions(db) if item["platform"] == platform)
