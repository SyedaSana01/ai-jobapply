"""Naukri compliant integration module."""

from app.portals.assisted import CompliantAssistedAdapter


class NaukriAdapter(CompliantAssistedAdapter):
    portal_key = "naukri"
    portal_name = "Naukri"
    compliance_note = (
        "Naukri restricts automated scraping and unattended applications behind login/OTP/anti-bot checks. "
        "Connect an authorized RSS/feed URL or use Manual Job Import + AI Resume Matching & Assisted Tracker."
    )
    default_url = "https://www.naukri.com"
