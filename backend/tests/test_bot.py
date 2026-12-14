import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

import fitz
import httpx

from app.services import ats_applier, job_discovery
from app.services.log_service import sanitize_message


def _create_and_confirm_profile(client):
    payload = {
        "full_name": "Jane Sample",
        "email": "jane.sample@example.com",
        "phone": "+91 98765 43210",
        "city": "Bengaluru",
        "state": "Karnataka",
        "country": "India",
        "educations": [
            {
                "institution": "Sample Institute",
                "degree": "B.E.",
                "specialization": "Computer Science",
                "graduation_year": 2026,
                "notes": "",
            }
        ],
        "skills": [
            {"name": "Python", "category": "language"},
            {"name": "FastAPI", "category": "framework"},
            {"name": "SQL", "category": "database"},
            {"name": "Docker", "category": "tool"},
        ],
        "experiences": [
            {
                "company": "Acme Tech",
                "title": "Backend Intern",
                "kind": "internship",
                "start_date": "2025-05",
                "end_date": "2025-08",
                "description": "Built REST APIs using Python, FastAPI, PostgreSQL, and Docker.",
            }
        ],
        "projects": [
            {
                "name": "ApplyTracker",
                "description": "Job application tracker API",
                "technologies": "Python, FastAPI, SQLite",
                "url": "https://github.com/example/applytracker",
            }
        ],
    }
    res = client.put("/api/profile", json=payload)
    assert res.status_code == 200
    conf = client.post("/api/profile/confirm")
    assert conf.status_code == 200
    return conf.json()


def test_settings_and_zero_cost_local_ai(client):
    res = client.get("/api/settings")
    assert res.status_code == 200
    data = res.json()
    assert data["ai_provider"] == "local"
    assert data["dry_run"] is True

    test_res = client.post("/api/settings/test-ai")
    assert test_res.status_code == 200
    assert test_res.json()["ok"] is True
    assert test_res.json()["provider"] == "local"

    # API keys are masked in GET responses
    updated = client.put(
        "/api/settings",
        json={**data, "ai_provider": "gemini", "ai_api_key": "AIzaSecretTestKey12345"},
    )
    assert updated.status_code == 200
    assert updated.json()["has_ai_api_key"] is True
    assert "SecretTest" not in updated.json()["ai_api_key_preview"]


def test_manual_job_scoring_tailoring_pdf_and_dry_run_apply(client, tmp_path):
    _create_and_confirm_profile(client)

    job_res = client.post(
        "/api/jobs/import",
        json={
            "title": "Python Backend Developer",
            "company": "Example Labs",
            "location": "Remote",
            "remote": True,
            "url": "https://boards.greenhouse.io/example/jobs/123",
            "apply_url": "https://boards.greenhouse.io/example/jobs/123",
            "description": "Looking for a Python developer skilled in FastAPI, SQL, Docker, and Kubernetes.",
            "salary": "$100k",
        },
    )
    assert job_res.status_code == 201
    job = job_res.json()
    assert job["ats_type"] == "greenhouse"
    assert job["match_score"] > 50
    assert "Python" in job["matched_skills"]
    assert "FastAPI" in job["matched_skills"]
    assert "Kubernetes" in job["missing_skills"]

    # Tailor PDF resume
    tailor_res = client.post(f"/api/jobs/{job['id']}/tailor")
    assert tailor_res.status_code == 200
    tailored = tailor_res.json()
    assert tailored["filename"].endswith(".pdf")
    assert tailored["highlighted_skills"][0] in {"Python", "FastAPI", "SQL", "Docker"}

    # Download generated PDF and verify PyMuPDF can read it
    dl = client.get(f"/api/jobs/{job['id']}/tailored-resume/download")
    assert dl.status_code == 200
    assert dl.headers["content-type"] == "application/pdf"
    doc = fitz.open(stream=dl.content, filetype="pdf")
    pdf_text = "\n".join(p.get_text() for p in doc)
    doc.close()
    assert "Jane Sample" in pdf_text
    assert "Python Backend Developer" in pdf_text

    # Dry-run apply
    app_res = client.post(f"/api/jobs/{job['id']}/apply?dry_run=true")
    assert app_res.status_code == 200
    application = app_res.json()
    assert application["status"] == "dry_run"
    assert application["mode"] == "dry_run"
    assert application["answers"]["email"] == "jane.sample@example.com"


def test_discovery_deduplication_and_worker_run_once(client, monkeypatch):
    _create_and_confirm_profile(client)

    def fake_transport(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if "remoteok.com" in url:
            return httpx.Response(
                200,
                json=[
                    {"legal": "ok"},
                    {
                        "id": "rk-99",
                        "position": "Python FastAPI Engineer",
                        "company": "RemoteCo",
                        "location": "Remote",
                        "url": "https://remoteok.com/remote-jobs/99",
                        "apply_url": "https://jobs.lever.co/remoteco/99",
                        "description": "<p>Build APIs with Python, FastAPI, SQL, and Docker.</p>",
                        "tags": ["python", "fastapi", "docker"],
                        "date": "2026-12-14",
                    },
                ],
            )
        if "arbeitnow.com" in url:
            return httpx.Response(200, json={"data": []})
        if "remotive.com" in url:
            return httpx.Response(200, json={"jobs": []})
        return httpx.Response(404)

    real_client_cls = httpx.Client

    def mock_client_factory(*args, **kwargs):
        kwargs["transport"] = httpx.MockTransport(fake_transport)
        return real_client_cls(*args, **kwargs)

    monkeypatch.setattr(job_discovery.httpx, "Client", mock_client_factory)

    # Lower min score slightly and run single worker cycle
    current_settings = client.get("/api/settings").json()
    client.put("/api/settings", json={**current_settings, "min_match_score": 40.0, "dry_run": True})

    cycle = client.post("/api/agent/run-once")
    assert cycle.status_code == 200
    body = cycle.json()
    assert body["result"]["applied"] == 1
    assert body["worker"]["applied_today"] == 1
    assert body["worker"]["cycles_completed"] == 1

    # Running discovery again does not duplicate rk-99
    disc2 = client.post("/api/jobs/discover")
    assert disc2.status_code == 200
    assert disc2.json()["discovered"] == 0
    assert disc2.json()["updated"] == 1

    apps = client.get("/api/applications").json()
    assert len(apps) == 1
    assert apps[0]["ats_type"] == "lever"

    dash = client.get("/api/dashboard/summary").json()
    assert dash["jobs_total"] == 1
    assert dash["applications_dry_run"] == 1


def test_log_sanitization_and_captcha_detection():
    cleaned = sanitize_message("Failed for jane@example.com +91 98765 43210 with key AIzaSyAbCdEf1234567890")
    assert "jane@example.com" not in cleaned
    assert "98765" not in cleaned
    assert "AIzaSy" not in cleaned

    assert ats_applier._detect_gate("Please verify you are human to continue", "<div>cf-turnstile</div>") is not None
    assert ats_applier._detect_gate("Normal application form", "<form><input name='email'></form>") is None
    assert job_discovery.detect_ats_type("https://www.linkedin.com/jobs/view/12345") == "linkedin"
    assert job_discovery.detect_ats_type("https://www.naukri.com/job-listings-123") == "naukri"


def test_platform_sessions_endpoints(client):
    res = client.get("/api/platforms")
    assert res.status_code == 200
    items = res.json()
    assert [i["platform"] for i in items] == ["linkedin", "naukri"]
    assert all(i["connected"] is False for i in items)

    bad = client.post("/api/platforms/unknown/connect")
    assert bad.status_code == 400


def test_playwright_live_ats_form_submission(client, tmp_path):
    if not ats_applier.is_playwright_ready():
        return

    _create_and_confirm_profile(client)

    html_dir = tmp_path / "ats_site"
    html_dir.mkdir()
    (html_dir / "apply.html").write_text(
        """<!doctype html>
        <html><body>
          <form onsubmit="event.preventDefault(); document.getElementById('status').innerText='Thank you for applying! We have received your application.';">
            <input id="first_name" name="first_name" required />
            <input id="last_name" name="last_name" required />
            <input id="email" name="email" type="email" required />
            <input id="phone" name="phone" type="tel" />
            <input type="file" name="resume" />
            <textarea name="comments"></textarea>
            <button type="submit">Submit Application</button>
          </form>
          <div id="status"></div>
        </body></html>""",
        encoding="utf-8",
    )

    class QuietHandler(SimpleHTTPRequestHandler):
        def log_message(self, format, *args):
            pass

    handler = partial(QuietHandler, directory=str(html_dir))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        job = client.post(
            "/api/jobs/import",
            json={
                "title": "Python Engineer",
                "company": "LocalATS",
                "location": "Remote",
                "remote": True,
                "url": f"http://127.0.0.1:{port}/apply.html",
                "apply_url": f"http://127.0.0.1:{port}/apply.html",
                "description": "Python FastAPI SQL Docker developer needed.",
                "salary": "",
            },
        ).json()

        app_res = client.post(f"/api/jobs/{job['id']}/apply?dry_run=false")
        assert app_res.status_code == 200
        application = app_res.json()
        assert application["status"] == "submitted", application
        assert application["mode"] == "live"
        assert application["screenshot_path"].endswith(".png")
    finally:
        server.shutdown()
        server.server_close()
