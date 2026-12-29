"""Preferences, portals, job discovery, and resume management API routes."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import re
import uuid

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.security import encrypt_secret
from app.db.database import get_db
from app.db.models import JobListing, JobPreference, PortalConnection, Resume, User
from app.db.schemas import (
    JobDiscoveryRequest,
    JobPreferenceUpdate,
    ManualJobImportRequest,
    PortalBulkToggleRequest,
    PortalConnectRequest,
    PortalToggleRequest,
    ResumeTailorRequest,
    ResumeUpdateRequest,
)
from app.portals.base import NormalizedJob, detect_fresher_friendly
from app.portals.registry import ensure_user_portals, get_adapter, search_portals_concurrently
from app.services.automation import log_audit
from app.services.dedup import compute_dedup_hash
from app.services.matcher import score_job
from app.services.notifications import create_notification
from app.services.resume_parser import build_truthful_tailoring_notes, extract_text_from_file, parse_resume_text

router = APIRouter(prefix="/api", tags=["Preferences, Portals, Jobs & Resumes"])


def _serialize_pref(pref: JobPreference) -> dict:
    return {
        "job_roles": pref.job_roles or [],
        "custom_keywords": pref.custom_keywords or [],
        "salary_min": pref.salary_min,
        "salary_max": pref.salary_max,
        "salary_period": pref.salary_period,
        "salary_currency": pref.salary_currency,
        "allow_undisclosed_salary": pref.allow_undisclosed_salary,
        "employment_types": pref.employment_types or [],
        "work_modes": pref.work_modes or [],
        "experience_levels": pref.experience_levels or [],
        "job_durations": pref.job_durations or [],
        "custom_duration": pref.custom_duration or "",
        "country": pref.country or "",
        "state": pref.state or "",
        "city": pref.city or "",
        "remote_worldwide": pref.remote_worldwide,
        "preferred_locations": pref.preferred_locations or [],
        "excluded_companies": pref.excluded_companies or [],
        "excluded_industries": pref.excluded_industries or [],
        "excluded_keywords": pref.excluded_keywords or [],
        "exclude_previously_applied": pref.exclude_previously_applied,
        "require_approval_before_submit": pref.require_approval_before_submit,
        "min_relevance_score": pref.min_relevance_score,
        "daily_application_target": pref.daily_application_target,
    }


def _serialize_portal(p: PortalConnection) -> dict:
    adapter = get_adapter(p.portal_key)
    return {
        "id": p.id,
        "portal_key": p.portal_key,
        "portal_name": p.portal_name,
        "enabled": p.enabled,
        "connection_status": p.connection_status,
        "integration_type": p.integration_type,
        "automation_supported": p.automation_supported,
        "discovery_supported": p.discovery_supported,
        "consent_granted": p.consent_granted,
        "has_credentials": bool(p.encrypted_credentials),
        "notes": p.notes or "",
        "default_url": adapter.default_url if adapter else "",
        "last_synced_at": p.last_synced_at.isoformat() if p.last_synced_at else None,
        "jobs_found_last_run": p.jobs_found_last_run or 0,
        "last_error": p.last_error or "",
    }


def _serialize_job(j: JobListing) -> dict:
    return {
        "id": j.id,
        "portal": j.portal,
        "external_id": j.external_id,
        "company_name": j.company_name,
        "job_title": j.job_title,
        "salary_raw": j.salary_raw,
        "salary_min": j.salary_min,
        "salary_max": j.salary_max,
        "salary_currency": j.salary_currency,
        "location": j.location,
        "work_mode": j.work_mode,
        "employment_type": j.employment_type,
        "experience_required": j.experience_required,
        "description": j.description,
        "application_url": j.application_url,
        "posting_date": j.posting_date,
        "tags": j.tags or [],
        "easy_apply": j.easy_apply,
        "is_fresher_friendly": j.is_fresher_friendly,
        "application_simplicity": j.application_simplicity,
        "automation_eligibility": j.automation_eligibility,
        "relevance_score": j.relevance_score,
        "score_breakdown": j.score_breakdown or {},
        "matched_skills": j.matched_skills or [],
        "missing_skills": j.missing_skills or [],
        "recommended_resume_id": j.recommended_resume_id,
        "is_duplicate": j.is_duplicate,
        "is_excluded": j.is_excluded,
        "exclusion_reason": j.exclusion_reason,
        "discovered_at": j.discovered_at.isoformat() if j.discovered_at else None,
    }


def _serialize_resume(r: Resume) -> dict:
    return {
        "id": r.id,
        "title": r.title,
        "original_filename": r.original_filename,
        "file_type": r.file_type,
        "version_label": r.version_label,
        "is_default": r.is_default,
        "is_tailored": r.is_tailored,
        "base_resume_id": r.base_resume_id,
        "target_role": r.target_role,
        "approved_for_use": r.approved_for_use,
        "skills": r.skills or [],
        "parsed_data": r.parsed_data or {},
        "tailoring_notes": r.tailoring_notes or "",
        "extracted_preview": (r.extracted_text or "")[:500],
        "created_at": r.created_at.isoformat() if r.created_at else None,
    }


# --- Preferences ---
@router.get("/preferences")
def get_preferences(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    pref = db.query(JobPreference).filter(JobPreference.user_id == user.id).first()
    if not pref:
        pref = JobPreference(user_id=user.id)
        db.add(pref)
        db.commit()
        db.refresh(pref)
    return _serialize_pref(pref)


@router.put("/preferences")
def update_preferences(
    payload: JobPreferenceUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    pref = db.query(JobPreference).filter(JobPreference.user_id == user.id).first()
    if not pref:
        pref = JobPreference(user_id=user.id)
        db.add(pref)
        db.commit()
        db.refresh(pref)

    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(pref, k, v)
    db.commit()
    db.refresh(pref)
    log_audit(db, user.id, "preferences", "preferences_updated", "job_preference", str(pref.id))
    return _serialize_pref(pref)


# --- Portals ---
@router.get("/portals")
def list_portals(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return [_serialize_portal(p) for p in ensure_user_portals(db, user.id)]


@router.put("/portals/bulk-toggle")
def bulk_toggle_portals(
    payload: PortalBulkToggleRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    portals = ensure_user_portals(db, user.id)
    for p in portals:
        p.enabled = payload.enabled
    db.commit()
    return [_serialize_portal(p) for p in portals]


@router.put("/portals/{portal_key}/toggle")
def toggle_portal(
    portal_key: str,
    payload: PortalToggleRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ensure_user_portals(db, user.id)
    p = (
        db.query(PortalConnection)
        .filter(PortalConnection.user_id == user.id, PortalConnection.portal_key == portal_key)
        .first()
    )
    if not p:
        raise HTTPException(status_code=404, detail="Portal not found")
    p.enabled = payload.enabled
    db.commit()
    db.refresh(p)
    return _serialize_portal(p)


@router.post("/portals/{portal_key}/connect")
def connect_portal(
    portal_key: str,
    payload: PortalConnectRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ensure_user_portals(db, user.id)
    p = (
        db.query(PortalConnection)
        .filter(PortalConnection.user_id == user.id, PortalConnection.portal_key == portal_key)
        .first()
    )
    if not p:
        raise HTTPException(status_code=404, detail="Portal not found")

    if not payload.consent_granted:
        raise HTTPException(status_code=400, detail="Explicit user consent is required to store connection settings")

    creds_blob = json.dumps({
        "api_key": (payload.api_key or "").strip(),
        "feed_url": (payload.feed_url or "").strip(),
        "account_email": (payload.account_email or "").strip(),
    })
    p.encrypted_credentials = encrypt_secret(creds_blob)
    p.consent_granted = True
    if payload.notes:
        p.notes = payload.notes
    if (payload.feed_url or "").strip():
        p.connection_status = "connected"
        p.discovery_supported = True
    elif p.integration_type == "public_api":
        p.connection_status = "ready_public_api"
    else:
        p.connection_status = "connected" if payload.api_key else "assisted_only"
    db.commit()
    db.refresh(p)
    log_audit(db, user.id, "portal", "portal_connected", "portal", portal_key)
    return _serialize_portal(p)


# --- Jobs & Discovery ---
@router.get("/jobs")
def list_jobs(
    portal: str | None = None,
    min_score: float | None = None,
    fresher_only: bool = False,
    work_mode: str | None = None,
    search: str | None = None,
    include_duplicates: bool = False,
    include_excluded: bool = False,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(JobListing).filter(JobListing.user_id == user.id)
    if not include_duplicates:
        q = q.filter(JobListing.is_duplicate == False)  # noqa: E712
    if not include_excluded:
        q = q.filter(JobListing.is_excluded == False)  # noqa: E712
    if portal:
        q = q.filter(JobListing.portal.ilike(f"%{portal}%"))
    if min_score is not None:
        q = q.filter(JobListing.relevance_score >= min_score)
    if fresher_only:
        q = q.filter(JobListing.is_fresher_friendly == True)  # noqa: E712
    if work_mode:
        q = q.filter(JobListing.work_mode.ilike(f"%{work_mode}%"))
    if search:
        like = f"%{search}%"
        q = q.filter(
            (JobListing.job_title.ilike(like))
            | (JobListing.company_name.ilike(like))
            | (JobListing.location.ilike(like))
        )

    total = q.count()
    items = (
        q.order_by(JobListing.relevance_score.desc(), JobListing.discovered_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    from app.db.models import Application

    apps_by_job = {}
    if items:
        jids = [j.id for j in items]
        for a in db.query(Application).filter(Application.user_id == user.id, Application.job_id.in_(jids)).all():
            apps_by_job[a.job_id] = a

    serialized = []
    for j in items:
        data = _serialize_job(j)
        app_rec = apps_by_job.get(j.id)
        data["application_id"] = app_rec.id if app_rec else None
        data["application_status"] = app_rec.status if app_rec else None
        data["automation_state"] = app_rec.automation_state if app_rec else None
        data["already_applied"] = bool(app_rec and app_rec.automation_state == "submitted")
        data["confirmation_ref"] = app_rec.confirmation_ref if app_rec else ""
        serialized.append(data)

    return {"total": total, "items": serialized}


@router.post("/jobs/discover")
async def discover_jobs(
    payload: JobDiscoveryRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    all_portals = ensure_user_portals(db, user.id)
    if payload.portal_keys:
        target_portals = [p for p in all_portals if p.portal_key in payload.portal_keys]
    else:
        target_portals = [p for p in all_portals if p.enabled]

    if not target_portals:
        raise HTTPException(status_code=400, detail="Please enable or select at least one job portal")

    pref = db.query(JobPreference).filter(JobPreference.user_id == user.id).first()
    if not pref:
        pref = JobPreference(user_id=user.id)
        db.add(pref)
        db.commit()
        db.refresh(pref)

    resumes = db.query(Resume).filter(Resume.user_id == user.id).all()
    keywords = payload.keywords or (list(pref.job_roles or []) + list(pref.custom_keywords or []))

    discovered, report = await search_portals_concurrently(
        target_portals, keywords=keywords, limit_per_portal=payload.limit_per_portal
    )

    existing_hashes = {
        row[0]: row[1]
        for row in db.query(JobListing.dedup_hash, JobListing.id)
        .filter(JobListing.user_id == user.id)
        .all()
    }

    now = datetime.now(timezone.utc)
    new_count = 0
    dup_count = 0
    excluded_count = 0

    for norm in discovered:
        dh = compute_dedup_hash(norm.company_name, norm.job_title, norm.application_url)
        is_dup = dh in existing_hashes
        eval_res = score_job(norm, pref, resumes)

        if is_dup:
            dup_count += 1
            continue
        if eval_res["is_excluded"]:
            excluded_count += 1

        record = JobListing(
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
            is_duplicate=False,
            is_excluded=eval_res["is_excluded"],
            exclusion_reason=eval_res["exclusion_reason"],
            discovered_at=now,
        )
        db.add(record)
        existing_hashes[dh] = -1
        new_count += 1

    # Update portal sync timestamps & stats
    for p in target_portals:
        info = report.get(p.portal_key, {})
        p.last_synced_at = now
        p.jobs_found_last_run = info.get("count", 0)
        p.last_error = info.get("error", "")
        if info.get("error"):
            p.connection_status = "error"
        elif info.get("count", 0) > 0:
            p.connection_status = "connected" if p.integration_type != "public_api" else "ready_public_api"

    db.commit()

    log_audit(
        db,
        user.id,
        "discovery",
        "jobs_discovered",
        details={"new_jobs": new_count, "duplicates_skipped": dup_count, "excluded": excluded_count, "report": report},
    )
    if new_count > 0:
        create_notification(
            db,
            user.id,
            title=f"Discovered {new_count} new live jobs",
            message=f"Searched {len(target_portals)} portal(s), skipped {dup_count} duplicates, ranked by 0–100 AI relevance.",
            category="success",
        )

    return {
        "discovered_total": len(discovered),
        "new_jobs_saved": new_count,
        "duplicates_skipped": dup_count,
        "excluded_count": excluded_count,
        "portal_report": report,
    }


@router.post("/jobs/import")
def import_job_manually(
    payload: ManualJobImportRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    pref = db.query(JobPreference).filter(JobPreference.user_id == user.id).first() or JobPreference(user_id=user.id)
    resumes = db.query(Resume).filter(Resume.user_id == user.id).all()
    is_fresher = detect_fresher_friendly(payload.job_title, payload.description, payload.experience_required)

    norm = NormalizedJob(
        portal=payload.portal.strip() or "Manual Import",
        external_id=f"manual-{uuid.uuid4().hex[:10]}",
        company_name=payload.company_name.strip(),
        job_title=payload.job_title.strip(),
        application_url=payload.application_url.strip(),
        location=payload.location,
        work_mode=payload.work_mode,
        employment_type=payload.employment_type,
        experience_required=payload.experience_required,
        salary_raw=payload.salary_raw,
        description=payload.description,
        posting_date=datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        easy_apply=payload.easy_apply,
        is_fresher_friendly=is_fresher,
        application_simplicity="Easy Apply" if payload.easy_apply else "Standard",
        automation_eligibility="assisted_only",
    )
    dh = compute_dedup_hash(norm.company_name, norm.job_title, norm.application_url)
    existing = db.query(JobListing).filter(JobListing.user_id == user.id, JobListing.dedup_hash == dh).first()
    if existing:
        raise HTTPException(status_code=409, detail="This job listing already exists in your workspace (duplicate prevented)")

    eval_res = score_job(norm, pref, resumes)
    record = JobListing(
        user_id=user.id,
        dedup_hash=dh,
        portal=norm.portal,
        external_id=norm.external_id,
        company_name=norm.company_name,
        job_title=norm.job_title,
        salary_raw=norm.salary_raw,
        location=norm.location,
        work_mode=norm.work_mode,
        employment_type=norm.employment_type,
        experience_required=norm.experience_required,
        description=norm.description,
        application_url=norm.application_url,
        posting_date=norm.posting_date,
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
    db.add(record)
    db.commit()
    db.refresh(record)
    return _serialize_job(record)


# --- Resumes ---
@router.get("/resumes")
def list_resumes(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    items = db.query(Resume).filter(Resume.user_id == user.id).order_by(Resume.is_default.desc(), Resume.created_at.desc()).all()
    return [_serialize_resume(r) for r in items]


@router.post("/resumes/upload")
async def upload_resume(
    file: UploadFile = File(...),
    title: str = Form("My Resume"),
    version_label: str = Form("v1.0"),
    target_role: str = Form(""),
    is_default: bool = Form(True),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    settings.ensure_dirs()

    filename = file.filename or "resume.pdf"
    ext = Path(filename).suffix.lower().lstrip(".")
    if ext not in ("pdf", "docx", "txt"):
        raise HTTPException(status_code=400, detail="Unsupported file type. Upload PDF, DOCX, or TXT.")

    content = await file.read()
    if len(content) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(status_code=400, detail=f"File exceeds {settings.max_upload_mb} MB limit")

    safe_name = f"u{user.id}_{uuid.uuid4().hex[:10]}.{ext}"
    stored_path = settings.resumes_dir / safe_name
    stored_path.write_bytes(content)

    try:
        extracted = extract_text_from_file(stored_path, ext)
    except Exception as exc:
        extracted = f"[Text extraction warning: {exc}]"

    parsed = parse_resume_text(extracted)

    if is_default:
        db.query(Resume).filter(Resume.user_id == user.id).update({"is_default": False})

    resume = Resume(
        user_id=user.id,
        title=title.strip() or Path(filename).stem,
        original_filename=re.sub(r"[^A-Za-z0-9._ -]", "_", filename),
        stored_path=str(stored_path),
        file_type=ext,
        version_label=version_label.strip() or "v1.0",
        is_default=is_default,
        approved_for_use=True,
        target_role=target_role.strip(),
        extracted_text=extracted,
        parsed_data=parsed,
        skills=parsed.get("skills", []),
    )
    db.add(resume)
    db.commit()
    db.refresh(resume)

    # Gently fill blank candidate profile fields from parsed resume
    if not user.phone and parsed.get("phone"):
        user.phone = parsed["phone"]
    if not user.linkedin_url and parsed.get("linkedin_url"):
        user.linkedin_url = parsed["linkedin_url"]
    if not user.github_url and parsed.get("github_url"):
        user.github_url = parsed["github_url"]
    if not user.skills and parsed.get("skills"):
        user.skills = parsed["skills"]
    db.commit()

    log_audit(db, user.id, "resume", "resume_uploaded", "resume", str(resume.id), details={"filename": resume.original_filename})
    return _serialize_resume(resume)


@router.put("/resumes/{resume_id}")
def update_resume(
    resume_id: int,
    payload: ResumeUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    r = db.query(Resume).filter(Resume.id == resume_id, Resume.user_id == user.id).first()
    if not r:
        raise HTTPException(status_code=404, detail="Resume not found")
    data = payload.model_dump(exclude_unset=True)
    if data.get("is_default"):
        db.query(Resume).filter(Resume.user_id == user.id).update({"is_default": False})
    for k, v in data.items():
        setattr(r, k, v)
    db.commit()
    db.refresh(r)
    return _serialize_resume(r)


@router.post("/resumes/{resume_id}/tailor")
def tailor_resume_for_job(
    resume_id: int,
    payload: ResumeTailorRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    base = db.query(Resume).filter(Resume.id == resume_id, Resume.user_id == user.id).first()
    if not base:
        raise HTTPException(status_code=404, detail="Base resume not found")
    job = db.query(JobListing).filter(JobListing.id == payload.job_id, JobListing.user_id == user.id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Target job not found")

    advice = build_truthful_tailoring_notes(base.skills or [], job.job_title, job.description or "", job.tags or [])
    tailored = Resume(
        user_id=user.id,
        title=f"{base.title} — {job.company_name}",
        original_filename=base.original_filename,
        stored_path=base.stored_path,
        file_type=base.file_type,
        version_label=payload.version_label or f"tailored-job-{job.id}",
        is_default=False,
        is_tailored=True,
        base_resume_id=base.id,
        target_role=job.job_title,
        approved_for_use=False,  # User must review and approve before use
        extracted_text=base.extracted_text,
        parsed_data=base.parsed_data,
        skills=base.skills,
        tailoring_notes=advice["tailoring_notes"],
    )
    db.add(tailored)
    db.commit()
    db.refresh(tailored)
    log_audit(db, user.id, "resume", "resume_tailored", "resume", str(tailored.id), details={"job_id": job.id})
    return {"resume": _serialize_resume(tailored), "analysis": advice}


@router.delete("/resumes/{resume_id}")
def delete_resume(
    resume_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    r = db.query(Resume).filter(Resume.id == resume_id, Resume.user_id == user.id).first()
    if not r:
        raise HTTPException(status_code=404, detail="Resume not found")
    db.delete(r)
    db.commit()
    return {"deleted": True, "id": resume_id}
