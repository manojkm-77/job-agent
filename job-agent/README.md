# Job Agent — Autonomous AI Job Application Platform

An autonomous platform that finds jobs, scores them against your resume, tailors your
resume and cover letter, and prepares/submits applications with a human-in-the-loop
safety pause.

> **Ethics & safety:** This tool respects `robots.txt`, uses official job-board APIs
> where available, never fabricates job listings or recruiter information, and pauses
> before final submission unless you explicitly opt into auto-submit. You are
> responsible for complying with each site's Terms of Service.

## Architecture

```
job-agent/
  jobagent/
    core/          config, logging, retry/http helpers
    database/      SQLAlchemy async models + session
    ai/            unified LLM provider (OpenAI-compatible / Gemini / offline stub)
    scrapers/      Greenhouse, Lever, Ashby, YC, Wellfound, LinkedIn, Indeed, Naukri, Internshala
    scoring/       ATS keyword / skill / experience matching + ranking
    tailoring/     resume tailoring + cover letter generation
    automation/    Playwright form-fill with pause-before-submit
    scheduler/     APScheduler hourly runs + dedup
    agents/        end-to-end orchestration pipeline
    notifications/ daily report generation
    api/           FastAPI app + endpoints
  frontend/        React + Vite + Tailwind dashboard
  tests/           pytest unit + integration
  docs/
```

## Quick start (backend)

```bash
python -m venv .venv
# Windows:  .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env         # runs offline with AI_PROVIDER=stub by default
uvicorn jobagent.api.app:app --reload
```

Open http://localhost:8000/docs for the API, and http://localhost:8000/health for a
liveness check.

## Quick start (frontend)

```bash
cd frontend
npm install
npm run dev
```

## Running tests

```bash
pytest
```

## Configuration

All configuration is via environment variables (see `.env.example`). The platform runs
fully offline out of the box (`AI_PROVIDER=stub`); set `AI_PROVIDER=openai` or `gemini`
and supply an API key to enable real LLM tailoring.
