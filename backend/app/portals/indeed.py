"""Indeed compliant integration module (supports authorized RSS feed URL)."""

from app.portals.assisted import CompliantAssistedAdapter


class IndeedAdapter(CompliantAssistedAdapter):
    portal_key = "indeed"
    portal_name = "Indeed"
    compliance_note = (
        "Indeed uses CAPTCHA/bot protection and requires Publisher API approval for automated querying. "
        "Supply an authorized RSS/feed URL for live sync or use Assisted Application + Excel Tracker."
    )
    default_url = "https://in.indeed.com"
