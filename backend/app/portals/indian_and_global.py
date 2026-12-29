"""Wellfound, Foundit, Internshala, and Glassdoor compliant integration modules."""

from app.portals.assisted import CompliantAssistedAdapter


class WellfoundAdapter(CompliantAssistedAdapter):
    portal_key = "wellfound"
    portal_name = "Wellfound"
    compliance_note = (
        "Wellfound (formerly AngelList Talent) requires authenticated browser sessions for applications. "
        "Use Manual Job Import or an authorized feed URL for AI matching, resume recommendation, and tracking."
    )
    default_url = "https://wellfound.com/jobs"


class FounditAdapter(CompliantAssistedAdapter):
    portal_key = "foundit"
    portal_name = "Foundit"
    compliance_note = (
        "Foundit (formerly Monster India) restricts automated submissions behind login verification. "
        "Assisted workflow provides AI profile/Q&A preparation, resume selection, and automatic Excel sync."
    )
    default_url = "https://www.foundit.in"


class InternshalaAdapter(CompliantAssistedAdapter):
    portal_key = "internshala"
    portal_name = "Internshala"
    compliance_note = (
        "Internshala requires candidate login and custom assessment answers per internship/job. "
        "AI JobApply prepares truthful answers from your approved profile without fabricating qualifications."
    )
    default_url = "https://internshala.com/internships"


class GlassdoorAdapter(CompliantAssistedAdapter):
    portal_key = "glassdoor"
    portal_name = "Glassdoor"
    compliance_note = (
        "Glassdoor blocks automated scraping and requires user authentication for applications. "
        "Use Manual Job Import + AI Relevance Scoring + Assisted Application Tracking."
    )
    default_url = "https://www.glassdoor.co.in/Job"
