"""Compliant application automation engine with strict safety rules and audit logging."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from sqlalchemy import func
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


def queue_job_application(
    db: Session,
    user: User,
    job: JobListing,
    auto_approve: bool = False,
) -> tuple[Application, str]:
    """
    Create or return an application record for a job following strict anti-duplicate
    and compliance rules. Never marks an application as submitted without confirmation.
    """
    existing = (
        db.query(Application)
        .filter(Application.user_id == user.id, Application.job_id == job.id)
        .first()
    )
    if existing:
        return existing, "already_submitted"

    pref = db.query(JobPreference).filter(JobPreference.user_id == user.id).first()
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

    missing_fields = detect_missing_profile_fields(user, resume)
    require_approval = bool(pref.require_approval_before_submit) if pref else True
    if auto_approve:
        require_approval = False

    now = datetime.now(timezone.utc)
    if missing_fields:
        state = "manual_action_required"
        status = "Application Failed"
        reason = f"Missing verified profile details: {', '.join(missing_fields)}. Fill these in Settings / Resume Manager before submitting."
    elif job.automation_eligibility != "permitted":
        state = "manual_action_required"
        status = "Under Review"
        reason = (
            f"{job.portal} requires compliant user-verified submission on the official employer portal "
            "(AI JobApply never bypasses CAPTCHA, OTP, login walls, or portal terms). "
            "Your resume and verified answers are prepared — open the application link and click 'Confirm Submitted' once sent."
        )
    elif require_approval:
        state = "pending"
        status = "Under Review"
        reason = "Awaiting user approval before submission."
    else:
        state = "queued"
        status = "Under Review"
        reason = "Queued for compliant submission."

    app_record = Application(
        user_id=user.id,
        job_id=job.id,
        resume_id=resume.id if resume else None,
        serial_number=next_serial_number(db, user.id),
        status=status,
        automation_state=state,
        applied_date=now.strftime("%Y-%m-%d"),
        applied_time=now.strftime("%H:%M:%S"),
        requires_approval=require_approval,
        approved_by_user=auto_approve and not missing_fields,
        manual_reason=reason,
        missing_fields=missing_fields,
        answers_snapshot=build_verified_answers_snapshot(user, job),
        resume_used_label=f"{resume.title} ({resume.version_label})" if resume else "None selected",
        notes=reason,
    )
    db.add(app_record)
    db.commit()
    db.refresh(app_record)

    sync_user_workbook(db, user.id, action="append")
    log_audit(
        db,
        user.id,
        "automation",
        f"queued_{state}",
        "application",
        str(app_record.id),
        details={"job_id": job.id, "portal": job.portal, "company": job.company_name, "missing_fields": missing_fields},
    )

    if state == "manual_action_required":
        create_notification(
            db,
            user.id,
            title=f"Manual action required: {job.company_name}",
            message=f"{job.job_title} ({job.portal}): {reason}",
            category="manual_action",
            meta={"application_id": app_record.id, "job_id": job.id},
        )
    return app_record, state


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
        _app, outcome = queue_job_application(db, user, job, auto_approve=False)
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
    }
    db.commit()
    db.refresh(run)

    sync_user_workbook(db, user.id, action="sync")
    create_notification(
        db,
        user.id,
        title="Automation batch completed",
        message=(
            f"Evaluated {len(candidates)} matched jobs and prepared {len(eligible)} applications "
            f"({run.manual_actions} require your verified submission/action). Excel tracker updated."
        ),
        category="summary",
        meta={"run_id": run.id},
    )
    return run
