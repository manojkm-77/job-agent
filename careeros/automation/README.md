# Automation Directory

Browser automation system powered by Playwright. The agent applies to jobs on
supported Applicant Tracking Systems (ATS) and pauses for manual review when a
CAPTCHA or multi-step flow requires human input. CAPTCHAs are never bypassed.

## Supported platforms

- Greenhouse
- Lever
- Ashby
- Workday (partial — multi-step flows pause for manual completion)

## Capabilities

- Login / navigate to the apply page
- Upload resume and cover letter
- Fill application forms using label/name heuristics
- Detect CAPTCHA (reCAPTCHA, hCaptcha, generic) and pause for manual review
- Save screenshots to `screenshots/`
- Stream structured logs

## Layout

- `schemas.py` — request/status/log/history models
- `store.py` — in-memory run state, log buffer, SSE pub/sub, history
- `session.py` — Playwright browser session wrapper (lazy import)
- `captcha.py` — CAPTCHA detection (page + pure text matching)
- `context.py` — `ApplyContext` decoupling platforms from the store
- `platforms/` — per-platform strategies + auto-detection
- `manager.py` — `AutomationManager` orchestration (start/stop/resume)

## API

All routes are mounted under `/api/v1/automation`:

- `POST /start` — begin a run (returns status immediately; runs in background)
- `GET /status` — current run status
- `GET /logs` — buffered logs
- `GET /history` — application history
- `GET /stream` — Server-Sent Events (live status + logs)
- `POST /stop` — request stop / cancel
- `POST /resume` — resume after manual review

The dashboard is available at `/frontend/automation.html` when the backend
serves the `frontend/` directory.

## Install browsers

```
pip install -r backend/requirements.txt
playwright install chromium
```
