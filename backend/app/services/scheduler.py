"""APScheduler background daily scheduler for automated job discovery & queue processing."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from apscheduler.schedulers.background import BackgroundScheduler

from app.db.database import SessionLocal
from app.db.models import JobListing, JobPreference, PortalConnection, Resume, SchedulerConfig, User
from app.portals.registry import ensure_user_portals, search_portals_concurrently
from app.services.automation import log_audit, run_automation_batch
from app.services.dedup import compute_dedup_hash
from app.services.matcher import score_job
from app.services.notifications import create_notification

_scheduler = BackgroundScheduler(timezone="UTC")


def _execute_scheduled_cycle(user_id: int) -> None:
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.id == user_id).first()
        cfg = db.query(SchedulerConfig).filter(SchedulerConfig.user_id == user_id).first()
        if not user or not cfg or not cfg.enabled:
            return

        now = datetime.now(timezone.utc)
        weekday_short = now.strftime("%a")
        if cfg.weekdays and weekday_short not in cfg.weekdays:
            return

        portals = [p for p in ensure_user_portals(db, user.id) if p.enabled]
        pref = db.query(JobPreference).filter(JobPreference.user_id == user.id).first()
        if not pref:
            return
        resumes = db.query(Resume).filter(Resume.user_id == user.id).all()
        keywords = list(pref.job_roles or []) + list(pref.custom_keywords or [])

        discovered, _report = asyncio.run(search_portals_concurrently(portals, keywords, limit_per_portal=20))
        existing_hashes = {
            h: j_id
            for j_id, h in db.query(JobListing.id, JobListing.dedup_hash).filter(JobListing.user_id == user.id).all()
        }
        new_count = 0
        for norm in discovered:
            dh = compute_dedup_hash(norm.company_name, norm.job_title, norm.application_url)
            if dh in existing_hashes:
                continue
            eval_res = score_job(norm, pref, resumes)
            db.add(
                JobListing(
                    user_id=user.id,
                    dedup_hash=dh,
                    portal=norm.portal,
                    external_id=norm.external_id,
                    company_name=norm.company_name,
                    job_title=norm.job_title,
                    salary_raw=norm.salary_raw,
                    salary_min=norm.salary_min,
                    salary_max=norm.salary_max,
                    salary_currency=norm.salary_currency,
                    location=norm.location,
                    work_mode=norm.work_mode,
                    employment_type=norm.employment_type,
                    experience_required=norm.experience_required,
                    description=norm.description,
                    application_url=norm.application_url,
                    posting_date=norm.posting_date,
                    tags=norm.tags,
                    easy_apply=norm.easy_apply,
                    is_fresher_friendly=norm.is_fresher_friendly,
                    application_simplicity=norm.application_simplicity,
                    automation_eligibility=norm.automation_eligibility,
                    relevance_score=eval_res["relevance_score"],
                    score_breakdown=eval_res["score_breakdown"],
                    matched_skills=eval_res["matched_skills"],
                    missing_skills=eval_res["missing_skills"],
                    recommended_resume_id=eval_res["recommended_resume_id"],
                    is_excluded=eval_res["is_excluded"],
                    exclusion_reason=eval_res["exclusion_reason"],
                )
            )
            existing_hashes[dh] = -1
            new_count += 1
        db.commit()

        if cfg.auto_apply:
            run_automation_batch(db, user, limit=min(cfg.daily_target, 25), run_type="scheduled")

        cfg.last_run_at = now
        cfg.next_run_at = now + timedelta(hours=cfg.frequency_hours)
        db.commit()

        log_audit(db, user.id, "scheduler", "scheduled_run_completed", details={"new_jobs": new_count})
        create_notification(
            db,
            user.id,
            title="Scheduled daily discovery completed",
            message=f"Discovered {new_count} new unique job listings across {len(portals)} enabled portals.",
            category="summary",
        )
    except Exception as exc:
        log_audit(db, user_id, "scheduler", "scheduled_run_failed", level="error", details={"error": str(exc)})
    finally:
        db.close()


def sync_user_schedule(cfg: SchedulerConfig) -> None:
    job_id = f"user-scheduler-{cfg.user_id}"
    if _scheduler.get_job(job_id):
        _scheduler.remove_job(job_id)

    if cfg.enabled:
        now = datetime.now(timezone.utc)
        _scheduler.add_job(
            _execute_scheduled_cycle,
            "interval",
            hours=max(1, int(cfg.frequency_hours or 24)),
            id=job_id,
            args=[cfg.user_id],
            replace_existing=True,
        )
        cfg.next_run_at = now + timedelta(hours=max(1, int(cfg.frequency_hours or 24)))
    else:
        cfg.next_run_at = None


def start_scheduler() -> None:
    if not _scheduler.running:
        _scheduler.start()
        db = SessionLocal()
        try:
            for cfg in db.query(SchedulerConfig).filter(SchedulerConfig.enabled == True).all():  # noqa: E712
                sync_user_schedule(cfg)
            db.commit()
        finally:
            db.close()


def stop_scheduler() -> None:
    if _scheduler.running:
        _scheduler.shutdown(wait=False)
