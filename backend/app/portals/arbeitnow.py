"""Arbeitnow public JSON API adapter (represents 'Other supported job portals')."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
import httpx

from app.portals.base import (
    BasePortalAdapter,
    NormalizedJob,
    detect_fresher_friendly,
    matches_any_keyword,
    strip_html,
)


class ArbeitnowAdapter(BasePortalAdapter):
    portal_key = "other"
    portal_name = "Other Portals (Arbeitnow)"
    integration_type = "public_api"
    discovery_supported = True
    automation_supported = False
    compliance_note = (
        "Uses Arbeitnow's public job-board JSON API for live European & remote listings. "
        "Also supports manual URL import for any additional employer career portal."
    )
    default_url = "https://www.arbeitnow.com"

    async def discover(
        self,
        keywords: list[str],
        limit: int = 25,
        credentials: dict[str, Any] | None = None,
    ) -> list[NormalizedJob]:
        headers = {"User-Agent": "AI-JobApply/1.0"}
        jobs: list[NormalizedJob] = []
        fallback_pool: list[NormalizedJob] = []

        async with httpx.AsyncClient(timeout=15.0, follow_redirects=True) as client:
            resp = await client.get("https://www.arbeitnow.com/api/job-board-api", headers=headers)
            resp.raise_for_status()
            payload = resp.json()

        items = payload.get("data", []) if isinstance(payload, dict) else []
        for item in items:
            if not isinstance(item, dict) or not item.get("title"):
                continue
            title = str(item.get("title", "")).strip()
            company = str(item.get("company_name", "Unknown Company")).strip()
            desc = strip_html(str(item.get("description", "")))
            tags = [str(t) for t in (item.get("tags") or []) if t]
            job_types = [str(t) for t in (item.get("job_types") or []) if t]
            location = str(item.get("location") or "Not specified").strip()
            remote = bool(item.get("remote", False))
            work_mode = "Remote" if remote else "On-site"
            created_at = item.get("created_at")
            posting_date = ""
            if isinstance(created_at, (int, float)):
                posting_date = datetime.fromtimestamp(int(created_at), tz=timezone.utc).strftime("%Y-%m-%d")

            is_fresher = detect_fresher_friendly(title, desc, "")
            norm = NormalizedJob(
                portal=self.portal_name,
                external_id=str(item.get("slug") or item.get("url")),
                company_name=company,
                job_title=title,
                application_url=str(item.get("url") or "https://www.arbeitnow.com"),
                location=location,
                work_mode=work_mode,
                employment_type=job_types[0] if job_types else "Full-time",
                experience_required="Fresher / Entry-level" if is_fresher else "Not specified",
                salary_raw="Undisclosed",
                description=desc,
                posting_date=posting_date,
                tags=tags[:10],
                easy_apply=False,
                is_fresher_friendly=is_fresher,
                application_simplicity="Standard",
                automation_eligibility="assisted_only",
            )

            searchable = f"{title} {company} {' '.join(tags)} {desc[:600]}"
            if matches_any_keyword(searchable, keywords):
                jobs.append(norm)
            elif len(fallback_pool) < limit:
                fallback_pool.append(norm)

            if len(jobs) >= limit:
                break

        if len(jobs) < 5 and fallback_pool:
            seen = {j.external_id for j in jobs}
            for item in fallback_pool:
                if item.external_id not in seen:
                    jobs.append(item)
                if len(jobs) >= limit:
                    break

        return jobs[:limit]
