"""LinkedIn compliant integration module."""

from app.portals.assisted import CompliantAssistedAdapter


class LinkedInAdapter(CompliantAssistedAdapter):
    portal_key = "linkedin"
    portal_name = "LinkedIn"
    compliance_note = (
        "LinkedIn Terms strictly prohibit unauthorized bots and scraping. "
        "Use LinkedIn Easy Apply manually with AI-matched resume & approved Q&A answers, then track & sync to Excel."
    )
    default_url = "https://www.linkedin.com/jobs"
