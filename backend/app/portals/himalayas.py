"""Himalayas public JSON API adapter (real live job discovery)."""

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


class HimalayasAdapter(BasePortalAdapter):
    portal_key = "himalayas"
    portal_name = "Himalayas"
    integration_type = "public_api"
    discovery_supported = True
    automation_supported = False
    compliance_note = (
        "Uses Himalayas' official public jobs JSON API for live remote job discovery. "
        "Applications redirect cleanly to the verified employer application link."
    )
    default_url = "https://himalayas.app/jobs"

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
            resp = await client.get(f"https://himalayas.app/jobs/api?limit={min(max(limit * 2, 30), 100)}", headers=headers)
            resp.raise_for_status()
            payload = resp.json()

        items = payload.get("jobs", []) if isinstance(payload, dict) else []
        for item in items:
            if not isinstance(item, dict) or not item.get("title"):
                continue
            title = str(item.get("title", "")).strip()
            company = str(item.get("companyName", "Unknown Company")).strip()
            desc = strip_html(str(item.get("description") or item.get("excerpt") or ""))
            categories = [str(c) for c in (item.get("categories") or []) if c]
            seniority = [str(s) for s in (item.get("seniority") or []) if s]
            exp_str = ", ".join(seniority) if seniority else "Not specified"

            locs = item.get("locationRestrictions") or []
            location = ", ".join(str(l) for l in locs[:3]) if isinstance(locs, list) and locs else "Remote Worldwide"

            sal_min = item.get("minSalary")
            sal_max = item.get("maxSalary")
            currency = str(item.get("currency") or "USD")
            sal_raw = "Undisclosed"
            if sal_min or sal_max:
                lo = f"{currency} {int(sal_min):,}" if sal_min else ""
                hi = f"{currency} {int(sal_max):,}" if sal_max else ""
                sal_raw = f"{lo} - {hi} / yr".strip(" -")

            pub_date = item.get("pubDate")
            posting_date = ""
            if isinstance(pub_date, (int, float)):
                posting_date = datetime.fromtimestamp(int(pub_date), tz=timezone.utc).strftime("%Y-%m-%d")
            elif pub_date:
                posting_date = str(pub_date)[:10]

            apply_url = str(item.get("applicationLink") or item.get("guid") or "https://himalayas.app/jobs").strip()
            is_fresher = detect_fresher_friendly(title, desc, exp_str)

            norm = NormalizedJob(
                portal=self.portal_name,
                external_id=str(item.get("guid") or apply_url),
                company_name=company,
                job_title=title,
                application_url=apply_url,
                location=location,
                work_mode="Remote",
                employment_type=str(item.get("employmentType") or "Full-time"),
                experience_required=exp_str,
                salary_raw=sal_raw,
                salary_min=float(sal_min) if sal_min else None,
                salary_max=float(sal_max) if sal_max else None,
                salary_currency=currency if (sal_min or sal_max) else "",
                description=desc,
                posting_date=posting_date,
                tags=categories[:10],
                easy_apply=False,
                is_fresher_friendly=is_fresher,
                application_simplicity="Simple",
                automation_eligibility="assisted_only",
            )

            searchable = f"{title} {company} {' '.join(categories)} {desc[:600]}"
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
