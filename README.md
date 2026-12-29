# AI JobApply

A full-stack, real-time AI-powered Job Search, Relevance Scoring, Compliant Application Automation, and Continuous Excel Tracking platform.

## Architecture

- **Frontend (`frontend/`)**: Next.js 14 (App Router), React, TypeScript, Tailwind CSS, Recharts, Lucide icons. Light/dark themes with 10-section SaaS sidebar navigation.
- **Backend (`backend/`)**: FastAPI, SQLAlchemy 2.0 (SQLite WAL by default; PostgreSQL via `DATABASE_URL`), `openpyxl`, `pypdf`, `python-docx`, `APScheduler`, `cryptography` (Fernet), `httpx`.
- **Storage (`data/`)**: Persistent database, uploaded resumes, single continuously updated `AI_JobApply_Tracker.xlsx`, and daily `.xlsx` backups.

## Supported Job Portals & Compliance

| Portal | Integration Type | Live Discovery | Automated Apply |
| --- | --- | --- | --- |
| Remote OK | Public JSON API (`remoteok.com/api`) | Yes (live) | Assisted (employer URL) |
| Himalayas | Public JSON API (`himalayas.app/jobs/api`) | Yes (live) | Assisted (employer URL) |
| Other (Arbeitnow) | Public JSON API (`arbeitnow.com/api/job-board-api`) | Yes (live) | Assisted (employer URL) |
| Naukri, LinkedIn, Indeed, Wellfound, Foundit, Internshala, Glassdoor | Compliant Assisted + optional user-supplied RSS/Atom feed | Feed/Manual Import | Assisted (no bot/CAPTCHA bypass) |

## Quick Start

### 1. Backend (FastAPI)
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

### 2. Frontend (Next.js)
```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:3000 (API docs at http://localhost:8000/docs).

## Deployment Notes
- Set `DATABASE_URL` to managed PostgreSQL (e.g. Cloud SQL / Supabase / Neon).
- Set strong `SECRET_KEY` and `ENCRYPTION_KEY` (Fernet key).
- Mount persistent storage for `data/resumes`, `data/excel`, and `data/backups` (or attach object storage).
- Optionally configure `SMTP_*` variables for email notifications and `OPENAI_API_KEY` / `GEMINI_API_KEY` for LLM extensions.
