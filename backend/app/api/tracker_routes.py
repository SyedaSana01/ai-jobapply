"""Dashboard, applications, automation, Excel tracker, scheduler, notifications, and audit log routes."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.db.database import get_db
from app.db.models import (
    Application,
    AuditLog,
    AutomationRun,
    ExcelSyncLog,
    JobListing,
    Notification,
    NotificationPreference,
    SchedulerConfig,
    User,
)
from app.db.schemas import (
    ApplicationUpdateRequest,
    NotificationPrefUpdate,
    QueueApplicationRequest,
    RunAutomationRequest,
    SchedulerUpdateRequest,
)
from sqlalchemy.exc import SQLAlchemyError
from app.services.automation import (
    confirm_application_submission,
    execute_real_application,
    log_audit,
    queue_job_application,
    retry_application_readiness,
    run_automation_batch,
)
from app.services.dedup import compute_dedup_hash
from app.services.excel_tracker import ALL_STATUSES, create_daily_backup, list_backups, sync_user_workbook
from app.services.notifications import create_notification
from app.services.playwright_adapter import get_playwright_status
from app.services.scheduler import sync_user_schedule

router = APIRouter(prefix="/api", tags=["Dashboard, Automation, Excel & Scheduler"])


def _serialize_application(a: Application, job: JobListing | None) -> dict:
    return {
        "id": a.id,
        "serial_number": a.serial_number,
        "job_id": a.job_id,
        "resume_id": a.resume_id,
        "company_name": job.company_name if job else "Unknown",
        "job_role": job.job_title if job else "Unknown",
        "portal": job.portal if job else "Unknown",
        "salary": job.salary_raw if job else "Undisclosed",
        "location": job.location if job else "Not specified",
        "work_mode": job.work_mode if job else "Unknown",
        "employment_type": job.employment_type if job else "Full-time",
        "experience_required": job.experience_required if job else "Not specified",
        "application_url": job.application_url if job else "",
        "status": a.status,
        "automation_state": a.automation_state,
        "applied_date": a.applied_date,
        "applied_time": a.applied_time,
        "confirmation_ref": a.confirmation_ref or "",
        "requires_approval": a.requires_approval,
        "approved_by_user": a.approved_by_user,
        "manual_reason": a.manual_reason or "",
        "missing_fields": a.missing_fields or [],
        "answers_snapshot": a.answers_snapshot or {},
        "resume_used_label": a.resume_used_label or "Default Resume",
        "notes": a.notes or "",
        "synced_to_excel": a.synced_to_excel,
        "updated_at": a.updated_at.isoformat() if a.updated_at else None,
    }


# --- Dashboard ---
@router.get("/dashboard")
def get_dashboard(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    jobs_q = db.query(JobListing).filter(JobListing.user_id == user.id, JobListing.is_duplicate == False)  # noqa: E712
    total_jobs = jobs_q.count()
    relevant_jobs = jobs_q.filter(JobListing.is_excluded == False, JobListing.relevance_score >= 45).count()  # noqa: E712

    apps = db.query(Application).filter(Application.user_id == user.id).all()
    jobs_by_id = {
        j.id: j for j in db.query(JobListing).filter(JobListing.id.in_([a.job_id for a in apps])).all()
    } if apps else {}

    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    week_ago = (datetime.now(timezone.utc) - timedelta(days=7)).strftime("%Y-%m-%d")
    month_ago = (datetime.now(timezone.utc) - timedelta(days=30)).strftime("%Y-%m-%d")

    submitted_total = sum(1 for a in apps if a.automation_state == "submitted" or a.status == "Applied")
    pending_total = sum(1 for a in apps if a.automation_state in ("pending", "queued", "manual_action_required"))
    failed_total = sum(1 for a in apps if a.automation_state == "failed" or a.status == "Application Failed")
    shortlisted_total = sum(1 for a in apps if a.status == "Shortlisted")
    interviews_total = sum(1 for a in apps if a.status == "Interview Scheduled")
    offers_total = sum(1 for a in apps if a.status == "Offer Received")

    daily_count = sum(1 for a in apps if a.applied_date == today)
    weekly_count = sum(1 for a in apps if a.applied_date >= week_ago)
    monthly_count = sum(1 for a in apps if a.applied_date >= month_ago)

    portal_counts: dict[str, int] = {}
    status_counts: dict[str, int] = {s: 0 for s in ALL_STATUSES}
    for a in apps:
        j = jobs_by_id.get(a.job_id)
        pname = j.portal if j else "Other"
        portal_counts[pname] = portal_counts.get(pname, 0) + 1
        status_counts[a.status] = status_counts.get(a.status, 0) + 1

    # 7-day timeline
    timeline = []
    for i in range(6, -1, -1):
        d = (datetime.now(timezone.utc) - timedelta(days=i)).strftime("%Y-%m-%d")
        timeline.append({
            "date": d[5:],
            "applications": sum(1 for a in apps if a.applied_date == d),
        })

    recent = sorted(apps, key=lambda x: x.created_at or datetime.min, reverse=True)[:10]
    return {
        "kpis": {
            "total_jobs_discovered": total_jobs,
            "relevant_jobs_identified": relevant_jobs,
            "total_applications_submitted": submitted_total,
            "total_tracked": len(apps),
            "applications_pending": pending_total,
            "applications_failed": failed_total,
            "shortlisted": shortlisted_total,
            "interviews_scheduled": interviews_total,
            "offers_received": offers_total,
            "daily_application_count": daily_count,
            "weekly_application_count": weekly_count,
            "monthly_application_count": monthly_count,
        },
        "platform_distribution": [{"portal": k, "count": v} for k, v in sorted(portal_counts.items(), key=lambda x: -x[1])],
        "status_distribution": [{"status": k, "count": v} for k, v in status_counts.items() if v > 0],
        "daily_timeline": timeline,
        "recent_applications": [_serialize_application(a, jobs_by_id.get(a.job_id)) for a in recent],
    }


# --- Applications ---
@router.get("/applications")
def list_applications(
    status: str | None = None,
    portal: str | None = None,
    search: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Application).filter(Application.user_id == user.id)
    if status:
        q = q.filter(Application.status == status)
    if date_from:
        q = q.filter(Application.applied_date >= date_from)
    if date_to:
        q = q.filter(Application.applied_date <= date_to)

    apps = q.order_by(Application.serial_number.desc()).all()
    jobs_by_id = {
        j.id: j for j in db.query(JobListing).filter(JobListing.id.in_([a.job_id for a in apps])).all()
    } if apps else {}

    serialized = [_serialize_application(a, jobs_by_id.get(a.job_id)) for a in apps]
    if portal:
        serialized = [s for s in serialized if portal.lower() in s["portal"].lower()]
    if search:
        sl = search.lower()
        serialized = [s for s in serialized if sl in s["company_name"].lower() or sl in s["job_role"].lower()]

    total = len(serialized)
    return {"total": total, "items": serialized[offset : offset + limit], "statuses": ALL_STATUSES}


@router.post("/applications/queue")
def queue_applications(
    payload: QueueApplicationRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not payload.job_ids:
        raise HTTPException(status_code=400, detail="Please select at least one valid job to apply.")

    results = []
    errors = []
    for jid in payload.job_ids:
        job = db.query(JobListing).filter(JobListing.id == jid, JobListing.user_id == user.id).first()
        if not job:
            errors.append({
                "job_id": jid,
                "error_code": "INVALID_JOB_ID",
                "message": f"Job ID {jid} was not found in your workspace.",
            })
            continue

        app_rec, state, meta = queue_job_application(db, user, job, auto_approve=payload.auto_approve)
        results.append({
            "job_id": jid,
            "company_name": job.company_name,
            "job_title": job.job_title,
            "portal": job.portal,
            "application_url": job.application_url,
            "application_id": app_rec.id if app_rec else None,
            "automation_state": state,
            "status": app_rec.status if app_rec else "Application Failed",
            "error_code": meta.get("error_code", ""),
            "message": meta.get("message", ""),
            "missing_fields": meta.get("missing_fields", []),
            "synced_to_excel": app_rec.synced_to_excel if app_rec else False,
        })

    if not results and errors:
        raise HTTPException(status_code=404, detail=errors[0]["message"])

    return {
        "queued": len([r for r in results if r["automation_state"] != "failed"]),
        "results": results,
        "errors": errors,
    }


@router.post("/applications/{app_id}/retry")
def retry_application(
    app_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    a = db.query(Application).filter(Application.id == app_id, Application.user_id == user.id).first()
    if not a:
        raise HTTPException(status_code=404, detail="Application record not found.")

    a, meta = retry_application_readiness(db, user, a)
    job = db.query(JobListing).filter(JobListing.id == a.job_id).first()
    return {
        "application": _serialize_application(a, job),
        "error_code": meta.get("error_code", ""),
        "message": meta.get("message", ""),
        "missing_fields": meta.get("missing_fields", []),
    }


@router.post("/applications/{app_id}/confirm")
def confirm_application(
    app_id: int,
    payload: ApplicationUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    a = db.query(Application).filter(Application.id == app_id, Application.user_id == user.id).first()
    if not a:
        raise HTTPException(status_code=404, detail="Application record not found.")

    ok, err_code, message, a = confirm_application_submission(
        db,
        user,
        a,
        confirmation_ref=payload.confirmation_ref or "",
        notes=payload.notes or "",
    )
    if not ok:
        status_code = 409 if err_code == "DUPLICATE_APPLICATION" else 400
        raise HTTPException(status_code=status_code, detail=message)

    job = db.query(JobListing).filter(JobListing.id == a.job_id).first()
    return {
        "message": message,
        "application": _serialize_application(a, job),
    }


@router.put("/applications/{app_id}")
def update_application(
    app_id: int,
    payload: ApplicationUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    a = db.query(Application).filter(Application.id == app_id, Application.user_id == user.id).first()
    if not a:
        raise HTTPException(status_code=404, detail="Application record not found.")

    old_status = a.status
    data = payload.model_dump(exclude_unset=True)
    if data.get("status") and data["status"] not in ALL_STATUSES:
        raise HTTPException(status_code=400, detail=f"Invalid status. Allowed: {', '.join(ALL_STATUSES)}")

    # Strict confirmation rule: route submitted transitions through confirm_application_submission
    if data.get("automation_state") == "submitted":
        ok, err_code, msg, a = confirm_application_submission(
            db,
            user,
            a,
            confirmation_ref=data.get("confirmation_ref") or "",
            notes=data.get("notes") or "",
        )
        if not ok:
            status_code = 409 if err_code == "DUPLICATE_APPLICATION" else 400
            raise HTTPException(status_code=status_code, detail=msg)
        job = db.query(JobListing).filter(JobListing.id == a.job_id).first()
        return _serialize_application(a, job)

    try:
        for k, v in data.items():
            setattr(a, k, v)
        db.commit()
        db.refresh(a)
    except SQLAlchemyError as exc:
        db.rollback()
        log_audit(db, user.id, "application", "application_update_db_error", "application", str(app_id), level="error", details={"error": str(exc)})
        raise HTTPException(status_code=500, detail="Database error while updating application status.")

    if a.status != "Application Failed":
        sync_user_workbook(db, user.id, action="update")

    job = db.query(JobListing).filter(JobListing.id == a.job_id).first()
    if data.get("status") and data["status"] != old_status:
        cat = "interview" if a.status == "Interview Scheduled" else "shortlisted" if a.status == "Shortlisted" else "success" if a.status == "Applied" else "info"
        create_notification(
            db,
            user.id,
            title=f"Status updated: {a.status}",
            message=f"{job.company_name if job else 'Job'} — {job.job_title if job else ''} moved from '{old_status}' to '{a.status}'.",
            category=cat,
        )
    log_audit(db, user.id, "application", "application_updated", "application", str(a.id), details=data)
    return _serialize_application(a, job)


# --- Automation ---
@router.post("/automation/run")
def trigger_automation_run(
    payload: RunAutomationRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    run = run_automation_batch(db, user, limit=payload.limit, min_score=payload.min_score, run_type="manual")
    return {
        "id": run.id,
        "status": run.status,
        "jobs_matched": run.jobs_matched,
        "applications_attempted": run.applications_attempted,
        "applications_submitted": run.applications_submitted,
        "manual_actions": run.manual_actions,
        "failures": run.failures,
        "summary": run.summary,
        "started_at": run.started_at.isoformat() if run.started_at else None,
        "completed_at": run.completed_at.isoformat() if run.completed_at else None,
    }


@router.get("/automation/runs")
def list_automation_runs(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    runs = (
        db.query(AutomationRun)
        .filter(AutomationRun.user_id == user.id)
        .order_by(AutomationRun.started_at.desc())
        .limit(25)
        .all()
    )
    return [
        {
            "id": r.id,
            "run_type": r.run_type,
            "status": r.status,
            "jobs_matched": r.jobs_matched,
            "applications_attempted": r.applications_attempted,
            "applications_submitted": r.applications_submitted,
            "manual_actions": r.manual_actions,
            "failures": r.failures,
            "summary": r.summary or {},
            "started_at": r.started_at.isoformat() if r.started_at else None,
            "completed_at": r.completed_at.isoformat() if r.completed_at else None,
        }
        for r in runs
    ]


@router.post("/applications/apply-now")
def apply_now(
    payload: dict,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    job_id = payload.get("job_id")
    if not job_id:
        raise HTTPException(status_code=400, detail="job_id is required.")
    job = db.query(JobListing).filter(JobListing.id == int(job_id), JobListing.user_id == user.id).first()
    if not job:
        raise HTTPException(status_code=404, detail=f"Job ID {job_id} was not found in your workspace.")
    return execute_real_application(db, user, job)


@router.post("/automation/seed-test-job")
def seed_controlled_test_job(
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Create or return a safe sandbox job pointing to the built-in /test-apply portal."""
    base_url = str(request.base_url).rstrip("/")
    # Cloud Run terminates TLS at load balancer; honor x-forwarded-proto
    fwd_proto = request.headers.get("x-forwarded-proto")
    if fwd_proto == "https" and base_url.startswith("http://"):
        base_url = "https://" + base_url[len("http://"):]
    test_url = f"{base_url}/test-apply"
    dh = compute_dedup_hash("AI JobApply Sandbox", "Junior Data Analyst (Sandbox Test Role)", test_url)

    existing = db.query(JobListing).filter(JobListing.user_id == user.id, JobListing.dedup_hash == dh).first()
    if existing:
        existing.application_url = test_url
        existing.automation_eligibility = "permitted"
        db.commit()
        db.refresh(existing)
        return {"id": existing.id, "job_title": existing.job_title, "company_name": existing.company_name, "application_url": existing.application_url}

    job = JobListing(
        user_id=user.id,
        dedup_hash=dh,
        portal="Sandbox Test Portal",
        external_id="sandbox-test-apply-001",
        company_name="AI JobApply Sandbox",
        job_title="Junior Data Analyst (Sandbox Test Role)",
        salary_raw="Sandbox Test (No Real Employer)",
        location="Remote",
        work_mode="Remote",
        employment_type="Full-time",
        experience_required="Fresher / 0-1 years",
        description="Controlled local/live test form with Name, Email, Phone, Experience dropdown, Resume upload, and Confirmation page.",
        application_url=test_url,
        posting_date=datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        easy_apply=True,
        is_fresher_friendly=True,
        application_simplicity="Easy Apply",
        automation_eligibility="permitted",
        relevance_score=100.0,
        is_mock_data=True,
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    log_audit(db, user.id, "automation", "sandbox_test_job_created", "job", str(job.id), details={"url": test_url})
    return {"id": job.id, "job_title": job.job_title, "company_name": job.company_name, "application_url": job.application_url}


@router.get("/automation/monitor")
def get_automation_monitor(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    total_jobs = db.query(JobListing).filter(JobListing.user_id == user.id, JobListing.is_duplicate == False).count()  # noqa: E712
    matching_jobs = db.query(JobListing).filter(
        JobListing.user_id == user.id,
        JobListing.is_duplicate == False,  # noqa: E712
        JobListing.is_excluded == False,  # noqa: E712
        JobListing.relevance_score >= 45,
    ).count()
    apps = db.query(Application).filter(Application.user_id == user.id).all()
    sched = db.query(SchedulerConfig).filter(SchedulerConfig.user_id == user.id).first()
    last_run = (
        db.query(AutomationRun)
        .filter(AutomationRun.user_id == user.id)
        .order_by(AutomationRun.started_at.desc())
        .first()
    )
    logs = (
        db.query(AuditLog)
        .filter(AuditLog.user_id == user.id)
        .order_by(AuditLog.created_at.desc())
        .limit(40)
        .all()
    )
    from app.db.models import AutomationTask
    tasks = (
        db.query(AutomationTask)
        .filter(AutomationTask.user_id == user.id)
        .order_by(AutomationTask.started_at.desc())
        .limit(25)
        .all()
    )
    pw = get_playwright_status()
    return {
        "engine_status": "operational",
        "active_engine": "http_multipart_form_automation",
        "playwright": pw,
        "worker_status": "in_process_apscheduler_running" if (sched and sched.enabled) else "standby",
        "deployment_note": (
            "Cloud Run Starter Tier runs an in-process scheduler inside a single scale-to-zero instance "
            "(--max=1). For guaranteed 24/7 background execution independent of idle scale-down, upgrade "
            "and move the worker to Cloud Run Jobs / Cloud Tasks or Celery + Redis with managed PostgreSQL."
        ),
        "metrics": {
            "jobs_discovered": total_jobs,
            "matching_jobs": matching_jobs,
            "in_progress": sum(1 for a in apps if a.automation_state in ("queued", "in_progress", "pending")),
            "submitted": sum(1 for a in apps if a.automation_state == "submitted"),
            "failed": sum(1 for a in apps if a.automation_state == "failed" or a.status == "Application Failed"),
            "manual_action_required": sum(1 for a in apps if a.automation_state == "manual_action_required"),
            "total_retries": sum(t.retry_count or 0 for t in tasks),
            "tasks_queued": len(tasks),
        },
        "last_execution": last_run.started_at.isoformat() if last_run and last_run.started_at else None,
        "next_scheduled_execution": sched.next_run_at.isoformat() if sched and sched.next_run_at else None,
        "daily_target": sched.daily_target if sched else 50,
        "tasks": [
            {
                "task_id": t.task_id,
                "job_id": t.job_id,
                "platform": t.platform,
                "current_stage": t.current_stage,
                "final_status": t.final_status,
                "retry_count": t.retry_count,
                "error_code": t.error_code or "",
                "error_message": t.error_message or "",
                "started_at": t.started_at.isoformat() if t.started_at else None,
                "completed_at": t.completed_at.isoformat() if t.completed_at else None,
            }
            for t in tasks
        ],
        "activity_log": [
            {
                "id": l.id,
                "timestamp": l.created_at.isoformat() if l.created_at else None,
                "category": l.category,
                "action": l.action,
                "level": l.level,
                "details": l.details or {},
            }
            for l in logs
        ],
    }


@router.get("/automation/monitor/stream")
async def stream_automation_monitor(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Server-Sent Events (SSE) snapshot stream for real-time Automation Monitor updates."""
    import asyncio
    import json
    from fastapi.responses import StreamingResponse

    async def event_gen():
        payload = get_automation_monitor(user=user, db=db)
        yield f"data: {json.dumps(payload)}\n\n"
        await asyncio.sleep(0.1)

    return StreamingResponse(event_gen(), media_type="text/event-stream")


# --- Excel Reports ---
@router.get("/excel/status")
def get_excel_status(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    settings = get_settings()
    path = settings.excel_path
    total_apps = db.query(Application).filter(Application.user_id == user.id).count()
    logs = (
        db.query(ExcelSyncLog)
        .filter(ExcelSyncLog.user_id == user.id)
        .order_by(ExcelSyncLog.synced_at.desc())
        .limit(15)
        .all()
    )
    return {
        "filename": path.name,
        "exists": path.exists(),
        "size_bytes": path.stat().st_size if path.exists() else 0,
        "total_records": total_apps,
        "backups": list_backups()[:10],
        "sync_logs": [
            {
                "id": l.id,
                "action": l.action,
                "total_rows": l.total_rows,
                "status": l.status,
                "message": l.message,
                "synced_at": l.synced_at.isoformat() if l.synced_at else None,
            }
            for l in logs
        ],
    }


@router.post("/excel/sync")
def manual_excel_sync(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return sync_user_workbook(db, user.id, action="manual_sync")


@router.post("/excel/backup")
def manual_excel_backup(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    bp = create_daily_backup()
    if not bp:
        sync_user_workbook(db, user.id, action="backup")
        bp = create_daily_backup()
    return {"backup_file": bp.name if bp else "", "backups": list_backups()[:10]}


@router.get("/excel/download")
def download_excel(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    settings = get_settings()
    if not settings.excel_path.exists():
        sync_user_workbook(db, user.id, action="download")
    return FileResponse(
        path=str(settings.excel_path),
        filename=settings.excel_filename,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


# --- Scheduler ---
@router.get("/scheduler")
def get_scheduler(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    cfg = db.query(SchedulerConfig).filter(SchedulerConfig.user_id == user.id).first()
    if not cfg:
        cfg = SchedulerConfig(user_id=user.id)
        db.add(cfg)
        db.commit()
        db.refresh(cfg)
    return {
        "enabled": cfg.enabled,
        "start_time": cfg.start_time,
        "frequency_hours": cfg.frequency_hours,
        "daily_target": cfg.daily_target,
        "weekdays": cfg.weekdays or [],
        "window_start": cfg.window_start,
        "window_end": cfg.window_end,
        "auto_apply": cfg.auto_apply,
        "last_run_at": cfg.last_run_at.isoformat() if cfg.last_run_at else None,
        "next_run_at": cfg.next_run_at.isoformat() if cfg.next_run_at else None,
    }


@router.put("/scheduler")
def update_scheduler(
    payload: SchedulerUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cfg = db.query(SchedulerConfig).filter(SchedulerConfig.user_id == user.id).first()
    if not cfg:
        cfg = SchedulerConfig(user_id=user.id)
        db.add(cfg)
        db.commit()
        db.refresh(cfg)

    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(cfg, k, v)
    sync_user_schedule(cfg)
    db.commit()
    db.refresh(cfg)
    log_audit(db, user.id, "scheduler", "scheduler_updated", details={"enabled": cfg.enabled, "frequency_hours": cfg.frequency_hours})
    return get_scheduler(user, db)


# --- Notifications & Audit Logs ---
@router.get("/notifications")
def list_notifications(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    items = (
        db.query(Notification)
        .filter(Notification.user_id == user.id)
        .order_by(Notification.created_at.desc())
        .limit(50)
        .all()
    )
    prefs = db.query(NotificationPreference).filter(NotificationPreference.user_id == user.id).first()
    return {
        "unread_count": sum(1 for n in items if not n.is_read),
        "items": [
            {
                "id": n.id,
                "title": n.title,
                "message": n.message,
                "category": n.category,
                "is_read": n.is_read,
                "created_at": n.created_at.isoformat() if n.created_at else None,
            }
            for n in items
        ],
        "preferences": {
            "email_address": prefs.email_address if prefs else user.email,
            "daily_summary_email": prefs.daily_summary_email if prefs else True,
            "on_apply_success": prefs.on_apply_success if prefs else True,
            "on_apply_failure": prefs.on_apply_failure if prefs else True,
            "on_interview": prefs.on_interview if prefs else True,
            "on_shortlisted": prefs.on_shortlisted if prefs else True,
            "on_manual_action": prefs.on_manual_action if prefs else True,
        },
    }


@router.post("/notifications/read-all")
def mark_all_notifications_read(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    db.query(Notification).filter(Notification.user_id == user.id, Notification.is_read == False).update({"is_read": True})  # noqa: E712
    db.commit()
    return {"ok": True}


@router.put("/notifications/preferences")
def update_notification_prefs(
    payload: NotificationPrefUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    prefs = db.query(NotificationPreference).filter(NotificationPreference.user_id == user.id).first()
    if not prefs:
        prefs = NotificationPreference(user_id=user.id, email_address=user.email)
        db.add(prefs)
        db.commit()
        db.refresh(prefs)
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(prefs, k, v)
    db.commit()
    return {"ok": True}


@router.get("/audit-logs")
def list_audit_logs(
    limit: int = Query(default=50, ge=1, le=200),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    logs = (
        db.query(AuditLog)
        .filter(AuditLog.user_id == user.id)
        .order_by(AuditLog.created_at.desc())
        .limit(limit)
        .all()
    )
    return [
        {
            "id": l.id,
            "category": l.category,
            "action": l.action,
            "level": l.level,
            "entity_type": l.entity_type,
            "entity_id": l.entity_id,
            "details": l.details or {},
            "created_at": l.created_at.isoformat() if l.created_at else None,
        }
        for l in logs
    ]
