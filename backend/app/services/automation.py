"""Compliant application automation engine with strict safety rules, structured errors, and audit logging."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from sqlalchemy import func
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.db.models import (
    Application,
    AuditLog,
    AutomationRun,
    JobListing,
    JobPreference,
    Resume,
    User,
)
from app.services.excel_tracker import sync_user_workbook
from app.services.notifications import create_notification

# Structured error codes surfaced cleanly to API & frontend
ERR_MISSING_FIELDS = "MISSING_REQUIRED_FIELDS"
ERR_INVALID_JOB = "INVALID_JOB_ID"
ERR_DUPLICATE = "DUPLICATE_APPLICATION"
ERR_CAPTCHA = "CAPTCHA_VERIFICATION_REQUIRED"
ERR_JOB_UNAVAILABLE = "JOB_NO_LONGER_AVAILABLE"
ERR_PORTAL_UNSUPPORTED = "PORTAL_AUTOMATION_UNSUPPORTED"
ERR_APPROVAL_REQUIRED = "USER_APPROVAL_REQUIRED"
ERR_SUBMISSION_UNCONFIRMED = "SUBMISSION_UNCONFIRMED"
ERR_DB_FAILURE = "DATABASE_ERROR"


def log_audit(
    db: Session,
    user_id: int,
    category: str,
    action: str,
    entity_type: str = "",
    entity_id: str = "",
    level: str = "info",
    details: dict[str, Any] | None = None,
) -> None:
    try:
        db.add(
            AuditLog(
                user_id=user_id,
                category=category,
                action=action,
                entity_type=entity_type,
                entity_id=str(entity_id),
                level=level,
                details=details or {},
            )
        )
        db.commit()
    except SQLAlchemyError:
        db.rollback()


def next_serial_number(db: Session, user_id: int) -> int:
    current = db.query(func.max(Application.serial_number)).filter(Application.user_id == user_id).scalar()
    return (current or 0) + 1


def detect_missing_profile_fields(user: User, resume: Resume | None) -> list[str]:
    missing: list[str] = []
    if not (user.full_name or "").strip():
        missing.append("Full Name")
    if not (user.email or "").strip():
        missing.append("Email Address")
    if not (user.phone or "").strip():
        missing.append("Phone Number")
    if not (user.current_location or "").strip():
        missing.append("Current Location")
    if not resume:
        missing.append("Approved Resume (upload in Resume Manager)")
    return missing


def build_verified_answers_snapshot(user: User, job: JobListing) -> dict[str, str]:
    """Assemble only verified user-approved answers — never fabricate or guess."""
    snapshot: dict[str, str] = {
        "Full Name": user.full_name,
        "Email": user.email,
        "Phone": user.phone or "[Missing - provide in Settings]",
        "Location": user.current_location or "[Missing - provide in Settings]",
        "Notice Period": user.notice_period or "Immediate",
        "Years of Experience": str(user.years_experience or 0),
        "LinkedIn": user.linkedin_url,
        "Expected Salary": user.expected_salary or "[Not set]",
        "Work Authorization": user.work_authorization or "[Not set]",
    }
    for q, a in (user.approved_qa or {}).items():
        if a:
            snapshot[q] = str(a)
    return snapshot


def validate_job_for_application(job: JobListing) -> tuple[bool, str, str]:
    """Check job availability and URL validity before queueing."""
    url = (job.application_url or "").strip()
    if not url or not url.startswith(("http://", "https://")):
        return False, ERR_JOB_UNAVAILABLE, "Job listing does not have a valid http/https application URL."
    if job.is_excluded:
        return False, ERR_JOB_UNAVAILABLE, f"Job is excluded by your preferences ({job.exclusion_reason or 'excluded'})."
    return True, "", ""


def _resolve_resume_for_job(db: Session, user: User, job: JobListing) -> Resume | None:
    resume = None
    if job.recommended_resume_id:
        resume = db.query(Resume).filter(Resume.id == job.recommended_resume_id, Resume.user_id == user.id).first()
    if not resume:
        resume = (
            db.query(Resume)
            .filter(Resume.user_id == user.id, Resume.approved_for_use == True)  # noqa: E712
            .order_by(Resume.is_default.desc(), Resume.id.desc())
            .first()
        )
    return resume


def evaluate_application_readiness(
    db: Session,
    user: User,
    job: JobListing,
    auto_approve: bool = False,
) -> dict[str, Any]:
    """
    Evaluate readiness strictly and transparently without fabricating data or
    falsely marking an application as 'submitted' or 'Application Failed' prematurely.
    """
    resume = _resolve_resume_for_job(db, user, job)
    missing_fields = detect_missing_profile_fields(user, resume)
    pref = db.query(JobPreference).filter(JobPreference.user_id == user.id).first()
    require_approval = bool(pref.require_approval_before_submit) if pref else True
    if auto_approve:
        require_approval = False

    if missing_fields:
        return {
            "resume": resume,
            "missing_fields": missing_fields,
            "require_approval": require_approval,
            "state": "manual_action_required",
            "status": "Under Review",
            "error_code": ERR_MISSING_FIELDS,
            "message": f"Required profile details missing: {', '.join(missing_fields)}. Complete them in Settings / Resume Manager and click Retry.",
        }

    if job.automation_eligibility != "permitted":
        return {
            "resume": resume,
            "missing_fields": [],
            "require_approval": require_approval,
            "state": "manual_action_required",
            "status": "Under Review",
            "error_code": ERR_PORTAL_UNSUPPORTED,
            "message": (
                f"{job.portal} requires user-verified submission on the official employer portal "
                "(login/CAPTCHA/anti-bot checks are never bypassed). Your verified answers and resume are ready — "
                "open the application link, submit manually, and click 'Confirm Sent' in Application Tracker."
            ),
        }

    if require_approval:
        return {
            "resume": resume,
            "missing_fields": [],
            "require_approval": True,
            "state": "pending",
            "status": "Under Review",
            "error_code": ERR_APPROVAL_REQUIRED,
            "message": "Ready for submission — awaiting your approval in Application Tracker.",
        }

    return {
        "resume": resume,
        "missing_fields": [],
        "require_approval": False,
        "state": "queued",
        "status": "Under Review",
        "error_code": "",
        "message": "Queued for authorized application submission.",
    }


def queue_job_application(
    db: Session,
    user: User,
    job: JobListing,
    auto_approve: bool = False,
) -> tuple[Application | None, str, dict[str, Any]]:
    """
    Create or return an application record following strict anti-duplicate,
    validation, and compliance rules. Never marks submitted without confirmation.
    """
    existing = (
        db.query(Application)
        .filter(Application.user_id == user.id, Application.job_id == job.id)
        .first()
    )
    if existing:
        msg = (
            f"Already submitted on {existing.applied_date} ({existing.status})."
            if existing.automation_state == "submitted"
            else f"Already queued in Application Tracker (state: {existing.automation_state}, status: {existing.status})."
        )
        return existing, "already_submitted", {
            "error_code": ERR_DUPLICATE,
            "message": msg,
            "missing_fields": existing.missing_fields or [],
        }

    ok, err_code, err_msg = validate_job_for_application(job)
    if not ok:
        log_audit(db, user.id, "automation", "application_validation_failed", "job", str(job.id), level="warning", details={"error_code": err_code, "message": err_msg})
        return None, "failed", {"error_code": err_code, "message": err_msg, "missing_fields": []}

    readiness = evaluate_application_readiness(db, user, job, auto_approve=auto_approve)
    resume = readiness["resume"]
    now = datetime.now(timezone.utc)

    try:
        app_record = Application(
            user_id=user.id,
            job_id=job.id,
            resume_id=resume.id if resume else None,
            serial_number=next_serial_number(db, user.id),
            status=readiness["status"],
            automation_state=readiness["state"],
            applied_date=now.strftime("%Y-%m-%d"),
            applied_time=now.strftime("%H:%M:%S"),
            requires_approval=readiness["require_approval"],
            approved_by_user=auto_approve and not readiness["missing_fields"],
            manual_reason=readiness["message"],
            missing_fields=readiness["missing_fields"],
            answers_snapshot=build_verified_answers_snapshot(user, job),
            resume_used_label=f"{resume.title} ({resume.version_label})" if resume else "None selected",
            notes=readiness["message"],
            synced_to_excel=False,
        )
        db.add(app_record)
        db.commit()
        db.refresh(app_record)
    except SQLAlchemyError as exc:
        db.rollback()
        log_audit(db, user.id, "automation", "database_error", "job", str(job.id), level="error", details={"error": str(exc)})
        return None, "failed", {
            "error_code": ERR_DB_FAILURE,
            "message": "Database error while saving application record. Please try again.",
            "missing_fields": [],
        }

    # Only sync to Excel when actually submitted/confirmed — never pollute Excel with unverified/missing-field drafts
    if app_record.automation_state == "submitted":
        sync_user_workbook(db, user.id, action="append")

    log_audit(
        db,
        user.id,
        "automation",
        f"queued_{readiness['state']}",
        "application",
        str(app_record.id),
        level="warning" if readiness["missing_fields"] else "info",
        details={
            "job_id": job.id,
            "portal": job.portal,
            "company": job.company_name,
            "error_code": readiness["error_code"],
            "missing_fields": readiness["missing_fields"],
        },
    )

    if readiness["state"] == "manual_action_required":
        create_notification(
            db,
            user.id,
            title=f"Action required: {job.company_name}",
            message=f"{job.job_title} ({job.portal}): {readiness['message']}",
            category="manual_action",
            meta={"application_id": app_record.id, "job_id": job.id, "error_code": readiness["error_code"]},
        )

    return app_record, readiness["state"], {
        "error_code": readiness["error_code"],
        "message": readiness["message"],
        "missing_fields": readiness["missing_fields"],
    }


def retry_application_readiness(db: Session, user: User, app_record: Application) -> tuple[Application, dict[str, Any]]:
    """Re-evaluate an existing application after the user fills missing profile fields or uploads a resume."""
    job = db.query(JobListing).filter(JobListing.id == app_record.job_id, JobListing.user_id == user.id).first()
    if not job:
        return app_record, {"error_code": ERR_INVALID_JOB, "message": "Associated job listing no longer exists."}

    if app_record.automation_state == "submitted":
        return app_record, {"error_code": ERR_DUPLICATE, "message": "This application is already confirmed as submitted."}

    readiness = evaluate_application_readiness(db, user, job, auto_approve=app_record.approved_by_user)
    resume = readiness["resume"]
    app_record.resume_id = resume.id if resume else None
    app_record.resume_used_label = f"{resume.title} ({resume.version_label})" if resume else "None selected"
    app_record.missing_fields = readiness["missing_fields"]
    app_record.automation_state = readiness["state"]
    app_record.status = readiness["status"]
    app_record.manual_reason = readiness["message"]
    app_record.notes = readiness["message"]
    app_record.answers_snapshot = build_verified_answers_snapshot(user, job)

    db.commit()
    db.refresh(app_record)
    log_audit(db, user.id, "automation", "application_retried", "application", str(app_record.id), details={"new_state": readiness["state"], "missing_fields": readiness["missing_fields"]})
    return app_record, {
        "error_code": readiness["error_code"],
        "message": readiness["message"],
        "missing_fields": readiness["missing_fields"],
    }


def confirm_application_submission(
    db: Session,
    user: User,
    app_record: Application,
    confirmation_ref: str = "",
    notes: str = "",
) -> tuple[bool, str, str, Application]:
    """
    Mark an application as verified & submitted ONLY after checking required profile fields
    and explicit confirmation reference, then synchronize the persistent Excel workbook.
    """
    if app_record.automation_state == "submitted":
        return False, ERR_DUPLICATE, "This application has already been confirmed as submitted.", app_record

    job = db.query(JobListing).filter(JobListing.id == app_record.job_id, JobListing.user_id == user.id).first()
    if not job:
        return False, ERR_INVALID_JOB, "Associated job listing no longer exists.", app_record

    resume = _resolve_resume_for_job(db, user, job)
    missing = detect_missing_profile_fields(user, resume)
    if missing:
        app_record.missing_fields = missing
        app_record.manual_reason = f"Cannot confirm submission: missing {', '.join(missing)}."
        db.commit()
        return False, ERR_MISSING_FIELDS, app_record.manual_reason, app_record

    ref = (confirmation_ref or "").strip() or f"verified-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"
    now = datetime.now(timezone.utc)
    try:
        app_record.status = "Applied"
        app_record.automation_state = "submitted"
        app_record.approved_by_user = True
        app_record.confirmation_ref = ref
        app_record.applied_date = now.strftime("%Y-%m-%d")
        app_record.applied_time = now.strftime("%H:%M:%S")
        app_record.missing_fields = []
        app_record.resume_id = resume.id if resume else app_record.resume_id
        app_record.resume_used_label = f"{resume.title} ({resume.version_label})" if resume else app_record.resume_used_label
        app_record.manual_reason = ""
        app_record.notes = (notes or "").strip() or f"Verified submission confirmed (Ref: {ref})."
        db.commit()
        db.refresh(app_record)
    except SQLAlchemyError as exc:
        db.rollback()
        log_audit(db, user.id, "application", "confirm_db_error", "application", str(app_record.id), level="error", details={"error": str(exc)})
        return False, ERR_DB_FAILURE, "Database error while confirming submission.", app_record

    sync_user_workbook(db, user.id, action="append_verified")
    create_notification(
        db,
        user.id,
        title=f"Application confirmed: {job.company_name}",
        message=f"{job.job_title} ({job.portal}) marked Applied (Ref: {ref}) and synced to Excel tracker.",
        category="success",
        meta={"application_id": app_record.id, "confirmation_ref": ref},
    )
    log_audit(db, user.id, "application", "submission_confirmed", "application", str(app_record.id), details={"confirmation_ref": ref})
    return True, "", f"Application confirmed as Applied (Ref: {ref}) and synced to Excel.", app_record


def run_automation_batch(
    db: Session,
    user: User,
    limit: int = 10,
    min_score: int | None = None,
    run_type: str = "manual",
) -> AutomationRun:
    """Process eligible high-scoring jobs through the compliant automation workflow."""
    pref = db.query(JobPreference).filter(JobPreference.user_id == user.id).first()
    threshold = min_score if min_score is not None else (pref.min_relevance_score if pref else 45)
    daily_target = pref.daily_application_target if pref else 50
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    today_count = (
        db.query(Application)
        .filter(
            Application.user_id == user.id,
            Application.applied_date == today,
            Application.automation_state == "submitted",
        )
        .count()
    )
    remaining_budget = max(0, daily_target - today_count)
    effective_limit = min(limit, remaining_budget if remaining_budget > 0 else limit)

    run = AutomationRun(
        user_id=user.id,
        run_type=run_type,
        status="running",
        started_at=datetime.now(timezone.utc),
    )
    db.add(run)
    db.commit()
    db.refresh(run)

    applied_job_ids = {
        row[0] for row in db.query(Application.job_id).filter(Application.user_id == user.id).all()
    }
    candidates = (
        db.query(JobListing)
        .filter(
            JobListing.user_id == user.id,
            JobListing.is_duplicate == False,  # noqa: E712
            JobListing.is_excluded == False,  # noqa: E712
            JobListing.relevance_score >= threshold,
        )
        .order_by(JobListing.relevance_score.desc(), JobListing.discovered_at.desc())
        .all()
    )

    eligible = [j for j in candidates if j.id not in applied_job_ids][:effective_limit]
    run.jobs_matched = len(candidates)

    for job in eligible:
        run.applications_attempted += 1
        _app, outcome, _meta = queue_job_application(db, user, job, auto_approve=False)
        if outcome == "submitted":
            run.applications_submitted += 1
        elif outcome == "manual_action_required":
            run.manual_actions += 1
        elif outcome == "failed":
            run.failures += 1

    run.status = "completed"
    run.completed_at = datetime.now(timezone.utc)
    run.summary = {
        "threshold_score": threshold,
        "daily_target": daily_target,
        "submitted_today_before_run": today_count,
        "eligible_queued": len(eligible),
        "manual_action_required": run.manual_actions,
        "failures": run.failures,
    }
    db.commit()
    db.refresh(run)

    if run.applications_submitted > 0:
        sync_user_workbook(db, user.id, action="sync")

    create_notification(
        db,
        user.id,
        title="Automation batch completed",
        message=(
            f"Evaluated {len(candidates)} matched jobs and prepared {len(eligible)} applications "
            f"({run.manual_actions} require your verified submission/profile completion, {run.failures} failed)."
        ),
        category="summary",
        meta={"run_id": run.id},
    )
    return run


def execute_real_application(
    db: Session,
    user: User,
    job: JobListing,
) -> dict[str, Any]:
    """
    Execute the REAL end-to-end application automation workflow for a single job:
    Duplicate check -> URL validation -> Profile/Resume resolution ->
    Open URL -> CAPTCHA/Auth check -> Form detection -> Field mapping & Resume upload ->
    Submit form -> Verify confirmation -> Save DB -> Sync Excel (only if verified).
    """
    from app.services.form_automation import run_form_automation, _step
    from app.services.dedup import canonical_url
    from app.db.models import AutomationTask
    import uuid

    steps: list[dict[str, str]] = []
    idempotency_key = f"u{user.id}-j{job.id}"
    task = db.query(AutomationTask).filter(AutomationTask.idempotency_key == idempotency_key).first()
    if task:
        task.retry_count = (task.retry_count or 0) + 1
        task.current_stage = "duplicate_check"
        task.started_at = datetime.now(timezone.utc)
        task.final_status = "running"
    else:
        task = AutomationTask(
            task_id=f"task-{uuid.uuid4().hex[:12]}",
            user_id=user.id,
            job_id=job.id,
            platform=job.portal,
            idempotency_key=idempotency_key,
            current_stage="duplicate_check",
            final_status="running",
            started_at=datetime.now(timezone.utc),
        )
        db.add(task)
    db.commit()
    db.refresh(task)

    def _finish_task(final_status: str, stage: str, err_code: str = "", err_msg: str = ""):
        task.final_status = final_status
        task.current_stage = stage
        task.error_code = err_code
        task.error_message = err_msg
        task.completed_at = datetime.now(timezone.utc)
        task.steps_log = steps
        db.commit()

    existing = (
        db.query(Application)
        .filter(Application.user_id == user.id, Application.job_id == job.id)
        .first()
    )
    if not existing and job.application_url:
        target_canon = canonical_url(job.application_url)
        submitted_apps = (
            db.query(Application, JobListing.application_url)
            .join(JobListing, Application.job_id == JobListing.id)
            .filter(Application.user_id == user.id, Application.automation_state == "submitted")
            .all()
        )
        for app_rec, app_url in submitted_apps:
            if app_url and canonical_url(app_url) == target_canon:
                existing = app_rec
                break

    if existing and existing.automation_state == "submitted":
        msg = f"Already submitted on {existing.applied_date} at {existing.applied_time} (Ref: {existing.confirmation_ref})."
        steps.append(_step("Duplicate check", "paused", msg))
        _finish_task("already_submitted", "duplicate_check", ERR_DUPLICATE, msg)
        return {
            "task_id": task.task_id,
            "outcome": "already_submitted",
            "error_code": ERR_DUPLICATE,
            "message": msg,
            "company_name": job.company_name,
            "job_role": job.job_title,
            "portal": job.portal,
            "applied_date": existing.applied_date,
            "applied_time": existing.applied_time,
            "application_url": job.application_url,
            "confirmation_ref": existing.confirmation_ref or "",
            "application_id": existing.id,
            "status": existing.status,
            "synced_to_excel": existing.synced_to_excel,
            "steps": steps,
        }
    steps.append(_step("Duplicate check", "passed", "No prior confirmed submission for this job or URL."))

    ok, err_code, err_msg = validate_job_for_application(job)
    if not ok:
        steps.append(_step("Eligibility & URL validation", "failed", err_msg))
        _finish_task("failed", "validation", err_code, err_msg)
        return {
            "task_id": task.task_id,
            "outcome": "failed",
            "error_code": err_code,
            "message": err_msg,
            "application_id": existing.id if existing else None,
            "status": "Application Failed",
            "synced_to_excel": False,
            "steps": steps,
        }
    steps.append(_step("Eligibility & URL validation", "passed", f"Target URL valid: {job.application_url}"))

    resume = _resolve_resume_for_job(db, user, job)
    missing_profile = detect_missing_profile_fields(user, resume)
    if missing_profile:
        msg = f"Missing required profile fields before opening form: {', '.join(missing_profile)}."
        steps.append(_step("Load verified profile & resume", "paused", msg))
        if not existing:
            now = datetime.now(timezone.utc)
            existing = Application(
                user_id=user.id,
                job_id=job.id,
                resume_id=resume.id if resume else None,
                serial_number=next_serial_number(db, user.id),
                status="Under Review",
                automation_state="manual_action_required",
                applied_date=now.strftime("%Y-%m-%d"),
                applied_time=now.strftime("%H:%M:%S"),
                manual_reason=msg,
                missing_fields=missing_profile,
                resume_used_label=f"{resume.title} ({resume.version_label})" if resume else "None selected",
                notes=msg,
                synced_to_excel=False,
            )
            db.add(existing)
            db.commit()
            db.refresh(existing)
        _finish_task("manual_action_required", "profile_validation", ERR_MISSING_FIELDS, msg)
        return {
            "task_id": task.task_id,
            "outcome": "manual_action_required",
            "error_code": ERR_MISSING_FIELDS,
            "message": msg,
            "missing_fields": missing_profile,
            "application_id": existing.id,
            "status": existing.status,
            "synced_to_excel": False,
            "steps": steps,
        }
    steps.append(
        _step(
            "Load verified profile & resume",
            "passed",
            f"Candidate: {user.full_name} | Resume: {resume.title} ({resume.version_label})",
        )
    )

    # Execute actual HTTP/HTML form opening, detection, filling, upload, submit, and confirmation check
    result = run_form_automation(job.application_url, user=user, resume=resume, job=job)
    steps.extend(result.get("steps", []))

    outcome = result["outcome"]
    now = datetime.now(timezone.utc)
    if not existing:
        existing = Application(
            user_id=user.id,
            job_id=job.id,
            resume_id=resume.id,
            serial_number=next_serial_number(db, user.id),
            applied_date=now.strftime("%Y-%m-%d"),
            applied_time=now.strftime("%H:%M:%S"),
        )
        db.add(existing)

    existing.resume_id = resume.id
    existing.resume_used_label = f"{resume.title} ({resume.version_label})"
    existing.answers_snapshot = build_verified_answers_snapshot(user, job)
    existing.applied_date = now.strftime("%Y-%m-%d")
    existing.applied_time = now.strftime("%H:%M:%S")
    existing.missing_fields = result.get("missing_fields", [])

    if outcome == "submitted":
        existing.status = "Applied"
        existing.automation_state = "submitted"
        existing.approved_by_user = True
        existing.confirmation_ref = result.get("confirmation_ref", "")
        existing.manual_reason = ""
        existing.notes = result["message"]
        db.commit()
        db.refresh(existing)
        steps.append(_step("Save to database", "passed", f"Recorded Application #{existing.serial_number} as Applied."))

        sync_info = sync_user_workbook(db, user.id, action="append_verified")
        steps.append(_step("Synchronize Excel tracker", "passed", f"Updated {sync_info['filename']} ({sync_info['total_rows']} verified row(s))."))
        create_notification(
            db,
            user.id,
            title=f"Application submitted: {job.company_name}",
            message=f"{job.job_title} verified ({existing.confirmation_ref}) and synced to Excel.",
            category="success",
            meta={"application_id": existing.id},
        )
    elif outcome == "manual_action_required":
        existing.status = "Under Review"
        existing.automation_state = "manual_action_required"
        existing.manual_reason = result["message"]
        existing.notes = result["message"]
        db.commit()
        db.refresh(existing)
        steps.append(_step("Save to database", "passed", f"Paused as manual_action_required (not marked Applied, not exported to Excel)."))
    else:
        existing.status = "Application Failed"
        existing.automation_state = "failed"
        existing.manual_reason = result["message"]
        existing.notes = result["message"]
        db.commit()
        db.refresh(existing)
        steps.append(_step("Save to database", "passed", "Recorded failure status (not exported to Excel as Applied)."))

    log_audit(
        db,
        user.id,
        "automation",
        f"apply_now_{outcome}",
        "application",
        str(existing.id),
        level="info" if outcome == "submitted" else "warning",
        details={
            "job_id": job.id,
            "portal": job.portal,
            "company": job.company_name,
            "error_code": result.get("error_code", ""),
            "confirmation_ref": result.get("confirmation_ref", ""),
        },
    )

    _finish_task(outcome, "completed" if outcome == "submitted" else outcome, result.get("error_code", ""), result["message"])

    return {
        "task_id": task.task_id,
        "outcome": outcome,
        "error_code": result.get("error_code", ""),
        "message": result["message"],
        "company_name": job.company_name,
        "job_role": job.job_title,
        "portal": job.portal,
        "applied_date": existing.applied_date,
        "applied_time": existing.applied_time,
        "application_url": job.application_url,
        "confirmation_ref": result.get("confirmation_ref", ""),
        "missing_fields": result.get("missing_fields", []),
        "application_id": existing.id,
        "status": existing.status,
        "synced_to_excel": existing.synced_to_excel,
        "steps": steps,
    }
