"""Resume upload parsing (PDF, DOCX, TXT) and truthful tailoring advisor."""

from __future__ import annotations

from pathlib import Path
import re
from typing import Any

from pypdf import PdfReader
from docx import Document

KNOWN_SKILLS = [
    "python", "sql", "excel", "power bi", "tableau", "google sheets", "data analysis",
    "business analysis", "statistics", "r", "pandas", "numpy", "looker", "crm", "salesforce",
    "hubspot", "hr", "recruitment", "talent acquisition", "onboarding", "employee engagement",
    "hris", "payroll", "sourcing", "interviewing", "ats", "communication", "negotiation",
    "marketing", "seo", "sem", "google analytics", "social media", "content writing",
    "copywriting", "email marketing", "lead generation", "sales", "business development",
    "customer success", "zendesk", "freshdesk", "operations", "project management",
    "jira", "notion", "agile", "scrum", "stakeholder management", "reporting", "dashboarding",
    "presentation", "powerpoint", "canva", "figma", "javascript", "typescript", "react",
    "next.js", "fastapi", "node.js", "html", "css", "git", "aws", "postgresql", "mysql",
    "mongodb", "machine learning", "nlp", "research", "financial modeling", "sap", "tally",
]


def extract_text_from_file(file_path: Path, file_type: str) -> str:
    ft = file_type.lower().lstrip(".")
    if ft == "pdf":
        reader = PdfReader(str(file_path))
        pages = [page.extract_text() or "" for page in reader.pages]
        return "\n".join(pages).strip()
    if ft in ("docx", "doc"):
        doc = Document(str(file_path))
        parts = [p.text for p in doc.paragraphs if p.text.strip()]
        for table in doc.tables:
            for row in table.rows:
                parts.append(" | ".join(cell.text.strip() for cell in row.cells if cell.text.strip()))
        return "\n".join(parts).strip()
    return file_path.read_text(encoding="utf-8", errors="ignore").strip()


def parse_resume_text(text: str) -> dict[str, Any]:
    email_match = re.search(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", text)
    phone_match = re.search(r"(\+?\d{1,3}[\s-]?)?\(?\d{3,5}\)?[\s-]?\d{3,5}[\s-]?\d{3,5}", text)
    linkedin_match = re.search(r"https?://(?:www\.)?linkedin\.com/in/[A-Za-z0-9_-]+", text, re.I)
    github_match = re.search(r"https?://(?:www\.)?github\.com/[A-Za-z0-9_-]+", text, re.I)

    low = text.lower()
    found_skills = []
    for skill in KNOWN_SKILLS:
        pattern = r"\b" + re.escape(skill) + r"\b"
        if re.search(pattern, low):
            found_skills.append(skill.title() if len(skill) > 3 else skill.upper())

    exp_years = 0.0
    exp_match = re.search(r"(\d+(?:\.\d+)?)\+?\s*years?\s+(?:of\s+)?experience", low)
    if exp_match:
        try:
            exp_years = float(exp_match.group(1))
        except ValueError:
            exp_years = 0.0

    education_keywords = ["b.tech", "b.e", "bachelor", "bba", "b.com", "b.sc", "mba", "m.tech", "master", "bca", "mca"]
    edu_lines = [
        line.strip()[:120]
        for line in text.splitlines()
        if any(k in line.lower() for k in education_keywords)
    ][:4]

    summary = " ".join(line.strip() for line in text.splitlines()[:4] if line.strip())[:400]

    return {
        "email": email_match.group(0) if email_match else "",
        "phone": phone_match.group(0).strip() if phone_match else "",
        "linkedin_url": linkedin_match.group(0) if linkedin_match else "",
        "github_url": github_match.group(0) if github_match else "",
        "skills": sorted(set(found_skills)),
        "experience_years": exp_years,
        "education_lines": edu_lines,
        "summary": summary,
        "word_count": len(text.split()),
    }


def build_truthful_tailoring_notes(base_skills: list[str], job_title: str, job_description: str, job_tags: list[str]) -> dict[str, Any]:
    """
    Compare existing verified resume skills against job description.
    Never fabricates new qualifications — only highlights verified matches to emphasize
    and flags genuine gaps for the user to review honestly.
    """
    jd_low = f"{job_title} {job_description} {' '.join(job_tags or [])}".lower()
    verified_matches = [s for s in base_skills if s.lower() in jd_low]
    jd_skills = [
        s.title() if len(s) > 3 else s.upper()
        for s in KNOWN_SKILLS
        if re.search(r"\b" + re.escape(s) + r"\b", jd_low)
    ]
    base_low = {s.lower() for s in base_skills}
    skill_gaps = [s for s in jd_skills if s.lower() not in base_low][:10]

    notes = (
        f"Truthful Tailoring Plan for '{job_title}':\n"
        f"- Emphasize verified matching skills: {', '.join(verified_matches) if verified_matches else 'Transferable fundamentals from your base resume'}.\n"
        f"- Reorder summary & bullet points to align with '{job_title}' responsibilities.\n"
        f"- Genuine skill gaps detected (DO NOT fabricate; review before applying): {', '.join(skill_gaps) if skill_gaps else 'None detected'}."
    )
    return {
        "verified_matches": verified_matches,
        "skill_gaps": skill_gaps,
        "tailoring_notes": notes,
    }
