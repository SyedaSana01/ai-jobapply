"""Remote OK public JSON API adapter (real live job discovery)."""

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


class RemoteOKAdapter(BasePortalAdapter):
    portal_key = "remoteok"
    portal_name = "Remote OK"
    integration_type = "public_api"
    discovery_supported = True
    automation_supported = False
    compliance_note = (
        "Uses Remote OK's public JSON API for live job discovery. "
        "Applications open directly on the employer URL (assisted workflow — no unattended form scraping)."
    )
    default_url = "https://remoteok.com"

    async def discover(
        self,
        keywords: list[str],
        limit: int = 25,
        credentials: dict[str, Any] | None = None,
    ) -> list[NormalizedJob]:
        headers = {
            "User-Agent": "AI-JobApply/1.0 (https://github.com/ai-jobapply; job discovery client)"
        }
        jobs: list[NormalizedJob] = []
        async with httpx.AsyncClient(timeout=15.0, follow_redirects=True) as client:
            resp = await client.get("https://remoteok.com/api", headers=headers)
            resp.raise_for_status()
            data = resp.json()

        if not isinstance(data, list):
            return []

        fallback_pool: list[NormalizedJob] = []
        for item in data:
            if not isinstance(item, dict) or not item.get("position"):
                continue
            title = str(item.get("position", "")).strip()
            company = str(item.get("company", "Unknown Company")).strip()
            desc = strip_html(str(item.get("description", "")))
            tags = [str(t) for t in (item.get("tags") or []) if t]
            location = str(item.get("location") or "Remote Worldwide").strip()

            sal_min = item.get("salary_min")
            sal_max = item.get("salary_max")
            sal_raw = "Undisclosed"
            sal_currency = ""
            if sal_min or sal_max:
                sal_currency = "USD"
                lo = f"${int(sal_min):,}" if sal_min else ""
                hi = f"${int(sal_max):,}" if sal_max else ""
                sal_raw = f"{lo} - {hi} / yr".strip(" -")

            epoch = item.get("epoch")
            posting_date = ""
            if epoch:
                try:
                    posting_date = datetime.fromtimestamp(int(epoch), tz=timezone.utc).strftime("%Y-%m-%d")
                except Exception:
                    posting_date = str(item.get("date", ""))[:10]
            elif item.get("date"):
                posting_date = str(item.get("date"))[:10]

            apply_url = str(item.get("apply_url") or item.get("url") or "https://remoteok.com").strip()
            is_fresher = detect_fresher_friendly(title, desc, "")
            norm = NormalizedJob(
                portal=self.portal_name,
                external_id=str(item.get("id", "")),
                company_name=company,
                job_title=title,
                application_url=apply_url,
                location=location or "Remote Worldwide",
                work_mode="Remote",
                employment_type="Full-time",
                experience_required="Fresher / Entry-level" if is_fresher else "Not specified",
                salary_raw=sal_raw,
                salary_min=float(sal_min) if sal_min else None,
                salary_max=float(sal_max) if sal_max else None,
                salary_currency=sal_currency,
                description=desc,
                posting_date=posting_date,
                tags=tags[:12],
                easy_apply=False,
                is_fresher_friendly=is_fresher,
                application_simplicity="Simple" if "apply_url" in item else "External",
                automation_eligibility="assisted_only",
            )

            searchable = f"{title} {company} {' '.join(tags)} {desc[:600]}"
            if matches_any_keyword(searchable, keywords):
                jobs.append(norm)
            elif len(fallback_pool) < limit:
                fallback_pool.append(norm)

            if len(jobs) >= limit:
                break

        # If strict keyword match returned very few live listings, return recent live listings so user sees fresh market data
        if len(jobs) < 5 and fallback_pool:
            seen_ids = {j.external_id for j in jobs}
            for item in fallback_pool:
                if item.external_id not in seen_ids:
                    jobs.append(item)
                if len(jobs) >= limit:
                    break

        return jobs[:limit]
