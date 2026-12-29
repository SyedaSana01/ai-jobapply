"""AI-powered 0-100 job relevance scoring, exclusion filtering, and resume matching engine."""

from __future__ import annotations

from datetime import datetime, timezone
import re
from typing import Any

from app.db.models import JobPreference, Resume
from app.portals.base import NormalizedJob


def _score_role_relevance(job: NormalizedJob, pref: JobPreference) -> tuple[float, list[str]]:
    """0-30 points for role & keyword alignment."""
    roles = [r.strip().lower() for r in (pref.job_roles or []) if r.strip()]
    kws = [k.strip().lower() for k in (pref.custom_keywords or []) if k.strip()]
    targets = roles + kws
    if not targets:
        return 22.0, []

    title = job.job_title.lower()
    body = f"{job.description} {' '.join(job.tags or [])}".lower()
    matched = []
    best = 0.0

    for target in targets:
        if target in title:
            matched.append(target)
            best = max(best, 30.0)
        elif target in body:
            matched.append(target)
            best = max(best, 20.0)
        else:
            words = [w for w in target.split() if len(w) >= 3]
            if words:
                title_hits = sum(1 for w in words if w in title)
                body_hits = sum(1 for w in words if w in body)
                if title_hits > 0:
                    ratio = title_hits / len(words)
                    best = max(best, 10.0 + 18.0 * ratio)
                    matched.append(target)
                elif body_hits > 0:
                    ratio = body_hits / len(words)
                    best = max(best, 6.0 + 12.0 * ratio)
    return round(min(30.0, best), 1), sorted(set(matched))[:8]


def _score_salary(job: NormalizedJob, pref: JobPreference) -> float:
    """0-15 points for salary suitability."""
    if job.salary_min is None and job.salary_max is None:
        return 10.0 if pref.allow_undisclosed_salary else 2.0

    if pref.salary_min is None and pref.salary_max is None:
        return 13.0

    # Rough annualization & currency conversion (best-effort comparison)
    job_val = job.salary_max or job.salary_min or 0.0
    job_curr = (job.salary_currency or pref.salary_currency or "USD").upper()
    pref_curr = (pref.salary_currency or "INR").upper()
    if job_curr == "USD" and pref_curr == "INR":
        job_val *= 84.0
    elif job_curr == "INR" and pref_curr == "USD":
        job_val /= 84.0
    elif job_curr == "EUR" and pref_curr == "INR":
        job_val *= 91.0

    pref_min = float(pref.salary_min or 0.0)
    if pref.salary_period == "monthly":
        pref_min *= 12.0

    if pref_min <= 0:
        return 13.0
    if job_val >= pref_min:
        return 15.0
    ratio = max(0.0, job_val / pref_min)
    return round(ratio * 12.0, 1)


def _score_experience(job: NormalizedJob, pref: JobPreference) -> float:
    """0-15 points for experience compatibility (boosts fresher-friendly roles)."""
    levels = [l.lower() for l in (pref.experience_levels or [])]
    wants_fresher = any(k in " ".join(levels) for k in ("fresher", "entry", "0-1", "0–1", "intern"))
    exp_text = f"{job.experience_required} {job.job_title}".lower()

    if job.is_fresher_friendly and wants_fresher:
        return 15.0
    if any(k in exp_text for k in ("senior", "staff", "principal", "director", "vp ", "head of", "lead ")) and wants_fresher:
        return 3.0
    if "not specified" in exp_text:
        return 10.0
    return 11.0


def _score_location(job: NormalizedJob, pref: JobPreference) -> float:
    """0-15 points for work mode & geographic preference."""
    modes = [m.lower() for m in (pref.work_modes or [])]
    job_mode = (job.work_mode or "").lower()
    job_loc = (job.location or "").lower()

    if job_mode == "remote" and ("remote" in modes or pref.remote_worldwide):
        return 15.0
    if job_mode in modes:
        score = 11.0
    elif not modes:
        score = 10.0
    else:
        score = 5.0

    preferred = [pref.city or "", pref.state or "", pref.country or ""] + list(pref.preferred_locations or [])
    preferred = [p.strip().lower() for p in preferred if p and p.strip()]
    if any(p in job_loc for p in preferred) or "worldwide" in job_loc or "anywhere" in job_loc:
        score = min(15.0, score + 4.0)
    return round(score, 1)


def _score_employment_type(job: NormalizedJob, pref: JobPreference) -> float:
    """0-10 points for employment type alignment."""
    prefs = [e.lower() for e in (pref.employment_types or [])]
    if not prefs:
        return 8.0
    jt = (job.employment_type or "").lower()
    if any(p in jt or jt in p for p in prefs):
        return 10.0
    return 4.0


def _score_simplicity(job: NormalizedJob) -> float:
    """0-8 points for Easy Apply / simple application workflow."""
    if job.easy_apply:
        return 8.0
    if job.application_simplicity == "Simple":
        return 6.5
    if job.application_simplicity == "Standard":
        return 5.0
    return 3.5


def _score_freshness(job: NormalizedJob) -> float:
    """0-7 points for posting freshness."""
    if not job.posting_date:
        return 3.5
    try:
        dt = datetime.strptime(job.posting_date[:10], "%Y-%m-%d").replace(tzinfo=timezone.utc)
        days = max(0, (datetime.now(timezone.utc) - dt).days)
        if days <= 1:
            return 7.0
        if days <= 3:
            return 6.0
        if days <= 7:
            return 5.0
        if days <= 14:
            return 3.5
        if days <= 30:
            return 2.0
        return 1.0
    except Exception:
        return 3.5


def check_exclusions(job: NormalizedJob, pref: JobPreference) -> tuple[bool, str]:
    company_low = job.company_name.lower()
    title_low = job.job_title.lower()
    desc_low = job.description.lower()

    for c in (pref.excluded_companies or []):
        cl = c.strip().lower()
        if cl and cl in company_low:
            return True, f"Excluded company: {c}"

    for ind in (pref.excluded_industries or []):
        il = ind.strip().lower()
        if il and (il in desc_low or il in company_low):
            return True, f"Excluded industry: {ind}"

    for kw in (pref.excluded_keywords or []):
        kl = kw.strip().lower()
        if kl and (kl in title_low or kl in desc_low):
            return True, f"Excluded keyword: {kw}"

    return False, ""


def match_resume_to_job(job: NormalizedJob, resumes: list[Resume]) -> tuple[Resume | None, list[str], list[str], float]:
    """Select the most appropriate approved resume and compute skill overlap."""
    usable = [r for r in resumes if r.approved_for_use]
    if not usable:
        return None, [], [], 0.0

    job_text = f"{job.job_title} {job.description} {' '.join(job.tags or [])}".lower()
    best_resume = usable[0]
    best_score = -1.0
    best_matched: list[str] = []

    for r in usable:
        skills = [s.strip() for s in (r.skills or []) if s and s.strip()]
        matched = [s for s in skills if re.search(r"\b" + re.escape(s.lower()) + r"\b", job_text)]
        score = len(matched) * 10.0
        if r.target_role and r.target_role.lower() in job.job_title.lower():
            score += 20.0
        if r.is_default:
            score += 3.0
        if score > best_score:
            best_score = score
            best_resume = r
            best_matched = matched

    # Extract notable skill tags from job that aren't in the chosen resume
    resume_skills_low = {s.lower() for s in (best_resume.skills or [])}
    missing = [t for t in (job.tags or []) if t.lower() not in resume_skills_low and len(t) > 1][:6]
    return best_resume, best_matched[:10], missing, round(min(100.0, best_score), 1)


def score_job(
    job: NormalizedJob,
    pref: JobPreference,
    resumes: list[Resume],
) -> dict[str, Any]:
    """Compute complete 0-100 relevance score, breakdown, exclusions, and resume match."""
    is_excluded, exclusion_reason = check_exclusions(job, pref)

    role_pts, role_hits = _score_role_relevance(job, pref)
    salary_pts = _score_salary(job, pref)
    exp_pts = _score_experience(job, pref)
    loc_pts = _score_location(job, pref)
    emp_pts = _score_employment_type(job, pref)
    simp_pts = _score_simplicity(job)
    fresh_pts = _score_freshness(job)

    best_resume, matched_skills, missing_skills, resume_bonus_score = match_resume_to_job(job, resumes)
    total = role_pts + salary_pts + exp_pts + loc_pts + emp_pts + simp_pts + fresh_pts
    # Small boost when resume has strong skill overlap
    if matched_skills:
        total = min(100.0, total + min(5.0, len(matched_skills) * 1.2))
    total = round(max(0.0, min(100.0, total)), 1)

    return {
        "relevance_score": 0.0 if is_excluded else total,
        "is_excluded": is_excluded,
        "exclusion_reason": exclusion_reason,
        "score_breakdown": {
            "role_relevance": role_pts,
            "salary_suitability": salary_pts,
            "experience_compatibility": exp_pts,
            "location_preference": loc_pts,
            "employment_type": emp_pts,
            "application_simplicity": simp_pts,
            "posting_freshness": fresh_pts,
            "matched_keywords": role_hits,
            "resume_match_score": resume_bonus_score,
        },
        "recommended_resume_id": best_resume.id if best_resume else None,
        "matched_skills": matched_skills,
        "missing_skills": missing_skills,
    }
