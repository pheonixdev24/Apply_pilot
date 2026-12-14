# ApplyPilot Bot (`applypilot-bot`)

A zero-cost-by-default local job discovery, resume tailoring, and automated application bot built on top of the ApplyPilot Phase 1 foundation.

## What works

- **Onboarding & Profile** (`My Profile & Resume`): Resume upload (PDF/DOCX), extraction, editing, and confirmation.
- **Job Discovery** (`Discovered Jobs`): Free public job feeds (RemoteOK, Arbeitnow, Remotive), configurable Greenhouse/Lever/Ashby company boards, and manual job URL/description import.
- **Application Priority**: Jobs posted within 24 hours are processed first, followed by jobs posted 1–2 days ago, then 2–7 days ago, and older listings. Match score breaks ties; listings without a usable posting date come after dated jobs.
- **Matching & Tailored PDF Resumes**: Hybrid zero-cost matching engine (skills, target roles, location, keywords) and ATS-friendly PDF generator (`storage/generated_resumes/`) with optional free local Ollama, Gemini free-tier, or OpenAI-compatible AI enrichment.
- **Automated ATS Application (`dry_run` + Live Playwright)**: Fills Greenhouse, Lever, Ashby, and standard web forms, uploads the tailored PDF, captures screenshots, and pauses safely (`needs_attention`) if a CAPTCHA, login wall, or unanswered required field is detected.
- **Background Worker & Logs** (`Agent Control`, `Activity Logs`, `Dashboard`, `Settings`): Start, pause, resume, stop, or run a single cycle with daily limits, match thresholds, and operating hours.

## Personal setup (free, local)

The built-in matching and resume tailoring use the local offline engine and need no API key. Do not configure a paid AI provider if you want to keep costs at zero. LinkedIn and Naukri sign-in happens in a visible local Chromium window; enter credentials on the site yourself. Sessions are stored in `storage/browser_profile/` on this computer.

### 1. Backend

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m playwright install chromium
alembic upgrade head
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

### 2. Frontend (in a second terminal)

```bash
cd frontend
npm ci
npm run dev
```

Open http://localhost:5173. Complete and confirm your profile, then connect LinkedIn or Naukri from Profile. Start with dry-run mode; inspect each result before enabling live applications in Settings. Leave the worker stopped while adjusting preferences. Never expose the local API or Vite server to a public network.

## Run as a macOS background service

After completing Personal setup above, install the per-user LaunchAgent:

```bash
bash service/install.sh
```

The service starts at login and restarts either process if it exits. Open http://127.0.0.1:5174. It preserves the app's existing worker controls and application mode; it does not start the job worker automatically. The Mac must remain powered on, awake, and online. Stop and remove the service with `bash service/uninstall.sh`. Logs are in `storage/logs/service*.log`.

### Backups and privacy

All personal data, generated resumes, logs, database, and browser sessions stay in this project’s `storage/` and `backend/` directories. Back up these locally and keep them private. Disconnecting a platform removes its saved site cookies. The app does not need paid API services.

## Checks

```bash
(cd backend && .venv/bin/python -m pytest -v)
(cd frontend && npm run typecheck && npm test)
```
