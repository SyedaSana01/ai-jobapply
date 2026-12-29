"""Optional Playwright browser automation status & adapter (active when Chromium is installed in local/BYOP Docker)."""

from __future__ import annotations

import importlib.util
from typing import Any


def get_playwright_status() -> dict[str, Any]:
    spec = importlib.util.find_spec("playwright")
    if spec is None:
        return {
            "installed": False,
            "mode": "http_form_engine",
            "note": (
                "Playwright/Chromium is not bundled in this Cloud Run Starter Tier deployment "
                "(250 MiB no-build limit). Active engine uses real HTTP/HTML multipart form automation "
                "for direct HTML forms and compliant assisted handoff for JS/CAPTCHA/authenticated portals."
            ),
        }
    return {
        "installed": True,
        "mode": "playwright_available",
        "note": "Playwright Python package is installed for local/BYOP browser sessions.",
    }
