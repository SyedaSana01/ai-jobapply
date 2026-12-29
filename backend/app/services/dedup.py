"""Cross-portal job deduplication utilities."""

from __future__ import annotations

import hashlib
import re
from urllib.parse import urlparse, urlunparse


def normalize_text(value: str) -> str:
    if not value:
        return ""
    value = value.lower().strip()
    value = re.sub(r"\b(pvt|ltd|inc|llc|corp|corporation|limited|private|technologies|tech)\b\.?", "", value)
    value = re.sub(r"[^a-z0-9\s]", " ", value)
    return re.sub(r"\s+", " ", value).strip()


def canonical_url(url: str) -> str:
    try:
        parsed = urlparse(url.strip())
        path = parsed.path.rstrip("/").lower()
        return urlunparse((parsed.scheme.lower(), parsed.netloc.lower(), path, "", "", ""))
    except Exception:
        return url.strip().lower()


def compute_dedup_hash(company_name: str, job_title: str, application_url: str = "") -> str:
    norm_company = normalize_text(company_name)
    norm_title = normalize_text(job_title)
    key = f"{norm_company}|{norm_title}"
    if not norm_company and not norm_title:
        key = canonical_url(application_url)
    return hashlib.sha256(key.encode("utf-8")).hexdigest()
