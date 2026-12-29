"""Base interface and normalized data structure for job portal integration adapters."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
import re
from typing import Any

from bs4 import BeautifulSoup


def strip_html(raw: str) -> str:
    if not raw:
        return ""
    soup = BeautifulSoup(raw, "html.parser")
    text = soup.get_text(separator=" ", strip=True)
    return re.sub(r"\s+", " ", text)[:4000]


@dataclass
class NormalizedJob:
    portal: str
    external_id: str
    company_name: str
    job_title: str
    application_url: str
    location: str = "Not specified"
    work_mode: str = "Remote"
    employment_type: str = "Full-time"
    experience_required: str = "Not specified"
    salary_raw: str = "Undisclosed"
    salary_min: float | None = None
    salary_max: float | None = None
    salary_currency: str = ""
    description: str = ""
    posting_date: str = ""
    tags: list[str] = field(default_factory=list)
    easy_apply: bool = False
    is_fresher_friendly: bool = False
    application_simplicity: str = "Standard"
    automation_eligibility: str = "assisted_only"
    is_mock_data: bool = False


class BasePortalAdapter(ABC):
    portal_key: str
    portal_name: str
    integration_type: str  # public_api | rss_feed | official_api | assisted_workflow
    discovery_supported: bool
    automation_supported: bool
    compliance_note: str
    default_url: str

    @abstractmethod
    async def discover(
        self,
        keywords: list[str],
        limit: int = 25,
        credentials: dict[str, Any] | None = None,
    ) -> list[NormalizedJob]:
        """Discover job listings matching optional keywords."""

    def get_metadata(self) -> dict[str, Any]:
        return {
            "portal_key": self.portal_key,
            "portal_name": self.portal_name,
            "integration_type": self.integration_type,
            "discovery_supported": self.discovery_supported,
            "automation_supported": self.automation_supported,
            "compliance_note": self.compliance_note,
            "default_url": self.default_url,
        }


def detect_fresher_friendly(title: str, description: str, experience: str) -> bool:
    blob = f"{title} {description} {experience}".lower()
    patterns = [
        r"\bfresher\b",
        r"\bentry[\s-]?level\b",
        r"\bgraduate\b",
        r"\btrainee\b",
        r"\bintern\b",
        r"\b0\s*[-–to]+\s*[12]\s*years?\b",
        r"\bjunior\b",
        r"\bassociate\b",
        r"\bno experience\b",
    ]
    return any(re.search(p, blob) for p in patterns)


def matches_any_keyword(blob: str, keywords: list[str]) -> bool:
    if not keywords:
        return True
    low = blob.lower()
    for kw in keywords:
        k = kw.strip().lower()
        if not k:
            continue
        if k in low:
            return True
        # Match individual meaningful words if phrase is multi-word
        parts = [p for p in k.split() if len(p) >= 3]
        if len(parts) > 1 and all(p in low for p in parts):
            return True
    return False
