"""Shared compliant assisted-workflow adapter supporting optional user-supplied RSS/Atom feeds."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
import xml.etree.ElementTree as ET
import httpx

from app.portals.base import (
    BasePortalAdapter,
    NormalizedJob,
    detect_fresher_friendly,
    matches_any_keyword,
    strip_html,
)


class CompliantAssistedAdapter(BasePortalAdapter):
    """
    Base adapter for job portals that prohibit unrestricted automated scraping
    or unattended form submission (or require login / OTP / CAPTCHA verification).

    If the user supplies an authorized RSS/Atom feed URL in portal connection settings,
    this adapter parses it directly. Otherwise, it preserves full compliance and directs
    users to the portal's official search page + one-click Job Import & Assisted Tracker.
    """

    integration_type = "assisted_workflow"
    discovery_supported = False
    automation_supported = False

    async def discover(
        self,
        keywords: list[str],
        limit: int = 25,
        credentials: dict[str, Any] | None = None,
    ) -> list[NormalizedJob]:
        feed_url = (credentials or {}).get("feed_url", "").strip()
        if not feed_url or not feed_url.startswith(("http://", "https://")):
            return []

        jobs: list[NormalizedJob] = []
        async with httpx.AsyncClient(timeout=15.0, follow_redirects=True) as client:
            resp = await client.get(feed_url, headers={"User-Agent": "AI-JobApply/1.0"})
            resp.raise_for_status()
            root = ET.fromstring(resp.text)

        # Support both RSS <item> and Atom <entry>
        items = root.findall(".//item") or root.findall(".//{http://www.w3.org/2005/Atom}entry")
        for idx, elem in enumerate(items):
            title = (
                elem.findtext("title")
                or elem.findtext("{http://www.w3.org/2005/Atom}title")
                or ""
            ).strip()
            if not title:
                continue
            link = (
                elem.findtext("link")
                or elem.findtext("{http://www.w3.org/2005/Atom}id")
                or ""
            ).strip()
            if not link:
                link_elem = elem.find("{http://www.w3.org/2005/Atom}link")
                if link_elem is not None:
                    link = link_elem.attrib.get("href", self.default_url)
            desc = strip_html(
                elem.findtext("description")
                or elem.findtext("{http://www.w3.org/2005/Atom}summary")
                or ""
            )
            pub = (
                elem.findtext("pubDate")
                or elem.findtext("{http://www.w3.org/2005/Atom}updated")
                or datetime.now(timezone.utc).strftime("%Y-%m-%d")
            )

            company = self.portal_name
            job_title = title
            if " - " in title:
                parts = title.split(" - ", 1)
                job_title, company = parts[0].strip(), parts[1].strip()

            is_fresher = detect_fresher_friendly(job_title, desc, "")
            norm = NormalizedJob(
                portal=self.portal_name,
                external_id=f"{self.portal_key}-rss-{idx}-{abs(hash(link))}",
                company_name=company,
                job_title=job_title,
                application_url=link or self.default_url,
                location="See listing",
                work_mode="Unknown",
                employment_type="Full-time",
                experience_required="Fresher / Entry-level" if is_fresher else "Not specified",
                salary_raw="Undisclosed",
                description=desc,
                posting_date=str(pub)[:16],
                easy_apply=False,
                is_fresher_friendly=is_fresher,
                application_simplicity="External",
                automation_eligibility="assisted_only",
            )
            if matches_any_keyword(f"{job_title} {company} {desc[:500]}", keywords):
                jobs.append(norm)
            if len(jobs) >= limit:
                break
        return jobs
