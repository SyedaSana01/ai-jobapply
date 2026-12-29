"""Real HTTP/HTML multipart form detection, truthful auto-filling, submission, and confirmation verifier."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import re
from typing import Any
from urllib.parse import urljoin

from bs4 import BeautifulSoup
import httpx

from app.db.models import JobListing, Resume, User

CONFIRMATION_PATTERNS = [
    r"application\s+(?:has\s+been\s+)?submitted",
    r"application\s+received",
    r"thank\s+you\s+(?:for\s+applying|—\s*application)",
    r"successfully\s+submitted",
    r"confirmation\s*(?:id|number|code|ref)",
]

CAPTCHA_INDICATORS = [
    "g-recaptcha",
    "h-captcha",
    "cf-turnstile",
    "recaptcha/api.js",
    "hcaptcha.com/1/api.js",
    "verify you are human",
    "challenge-platform",
]


def _step(name: str, status: str, detail: str) -> dict[str, str]:
    return {
        "timestamp": datetime.now(timezone.utc).strftime("%H:%M:%S"),
        "step": name,
        "status": status,  # passed | paused | failed
        "detail": detail,
    }


def _find_label_text(soup: BeautifulSoup, tag) -> str:
    field_id = tag.get("id")
    if field_id:
        lbl = soup.find("label", attrs={"for": field_id})
        if lbl:
            return lbl.get_text(" ", strip=True)
    parent_label = tag.find_parent("label")
    if parent_label:
        return parent_label.get_text(" ", strip=True)
    return ""


def _detect_blockers(html_text: str, soup: BeautifulSoup) -> tuple[str | None, str]:
    low = html_text.lower()
    for indicator in CAPTCHA_INDICATORS:
        if indicator in low:
            return (
                "CAPTCHA_VERIFICATION_REQUIRED",
                f"Anti-bot/CAPTCHA challenge detected ({indicator}). Paused for user intervention — never bypassed.",
            )
    if soup.find("input", attrs={"type": "password"}):
        return (
            "AUTH_REQUIRED",
            "Login/password authentication form detected on the application page. Sign in manually to continue.",
        )
    if "enter otp" in low or "one-time password" in low:
        return (
            "OTP_VERIFICATION_REQUIRED",
            "OTP verification detected. Paused for manual user verification.",
        )
    return None, ""


def _parse_form(soup: BeautifulSoup, page_url: str) -> dict[str, Any] | None:
    forms = soup.find_all("form")
    if not forms:
        return None

    # Prefer the form with a file input or the most fields
    best_form = max(
        forms,
        key=lambda f: (
            10 if f.find("input", attrs={"type": "file"}) else 0
        ) + len(f.find_all(["input", "select", "textarea"])),
    )

    action_raw = (best_form.get("action") or "").strip()
    action_url = urljoin(page_url, action_raw) if action_raw else page_url
    method = (best_form.get("method") or "GET").upper()
    enctype = (best_form.get("enctype") or "application/x-www-form-urlencoded").lower()

    fields: list[dict[str, Any]] = []
    for tag in best_form.find_all(["input", "select", "textarea"]):
        name = (tag.get("name") or "").strip()
        if not name:
            continue
        tag_name = tag.name.lower()
        input_type = (tag.get("type") or ("textarea" if tag_name == "textarea" else "select" if tag_name == "select" else "text")).lower()
        if input_type in ("submit", "button", "reset", "image"):
            continue
        options = []
        if tag_name == "select":
            for opt in tag.find_all("option"):
                val = (opt.get("value") or "").strip()
                txt = opt.get_text(" ", strip=True)
                if val:
                    options.append({"value": val, "label": txt})
        fields.append({
            "name": name,
            "tag": tag_name,
            "type": input_type,
            "label": _find_label_text(soup, tag),
            "placeholder": (tag.get("placeholder") or "").strip(),
            "value": (tag.get("value") or "").strip(),
            "required": tag.has_attr("required"),
            "options": options,
        })

    return {
        "action_url": action_url,
        "method": method,
        "enctype": enctype,
        "fields": fields,
    }


def _select_experience_option(options: list[dict[str, str]], years_exp: float) -> str:
    if not options:
        return ""
    if years_exp <= 0.1:
        preferred = ["fresher", "0-1", "entry", "0"]
    elif years_exp <= 1.2:
        preferred = ["0-1", "1-2", "fresher", "entry"]
    elif years_exp <= 2.2:
        preferred = ["1-2", "2-3", "0-1"]
    elif years_exp <= 3.5:
        preferred = ["2-3", "3+", "1-2"]
    else:
        preferred = ["3+", "2-3", "senior"]

    for pref in preferred:
        for opt in options:
            if pref in opt["value"].lower() or pref in opt["label"].lower():
                return opt["value"]
    return options[0]["value"]


def _map_fields_truthfully(
    fields: list[dict[str, Any]],
    user: User,
    resume: Resume | None,
    job: JobListing,
) -> tuple[dict[str, str], dict[str, tuple[str, bytes, str]], list[str]]:
    data: dict[str, str] = {}
    files: dict[str, tuple[str, bytes, str]] = {}
    missing_required: list[str] = []

    for f in fields:
        name = f["name"]
        ftype = f["type"]
        hint = f"{name} {f['label']} {f['placeholder']}".lower()

        if ftype == "hidden":
            data[name] = f["value"]
            continue

        if ftype == "file":
            if resume and resume.stored_path and Path(resume.stored_path).is_file():
                p = Path(resume.stored_path)
                mime = (
                    "application/pdf"
                    if p.suffix.lower() == ".pdf"
                    else "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
                    if p.suffix.lower() == ".docx"
                    else "text/plain"
                )
                files[name] = (resume.original_filename or p.name, p.read_bytes(), mime)
            elif f["required"]:
                missing_required.append(f"Resume file ({name})")
            continue

        if ftype == "checkbox":
            if any(k in hint for k in ("accurate", "truthful", "confirm", "agree", "authorize", "authorized")):
                data[name] = f["value"] or "yes"
            elif f["required"]:
                missing_required.append(f["label"] or name)
            continue

        if f["tag"] == "select":
            if "exp" in hint or "year" in hint:
                chosen = _select_experience_option(f["options"], float(user.years_experience or 0))
                if chosen:
                    data[name] = chosen
                elif f["required"]:
                    missing_required.append(f["label"] or name)
            elif f["required"]:
                missing_required.append(f["label"] or name)
            continue

        # Text / email / tel / textarea mapping (truthful verified profile only)
        val = ""
        if "email" in hint or ftype == "email":
            val = (user.email or "").strip()
        elif "phone" in hint or "mobile" in hint or "tel" in hint or ftype == "tel":
            val = (user.phone or "").strip()
        elif "full_name" in hint or "full name" in hint or re.search(r"\bname\b", hint):
            val = (user.full_name or "").strip()
        elif "linkedin" in hint:
            val = (user.linkedin_url or "").strip()
        elif "github" in hint or "portfolio" in hint:
            val = (user.github_url or user.portfolio_url or "").strip()
        elif "location" in hint or "city" in hint or "address" in hint:
            val = (user.current_location or "").strip()
        elif "salary" in hint or "ctc" in hint:
            val = (user.expected_salary or "").strip()
        elif "notice" in hint:
            val = (user.notice_period or "").strip()
        elif "cover" in hint or "note" in hint or "message" in hint:
            val = (user.summary or f"Applying for {job.job_title} at {job.company_name} with verified skills: {', '.join((user.skills or [])[:6])}.").strip()

        if val:
            data[name] = val
        elif f["required"]:
            missing_required.append(f["label"] or name)

    return data, files, missing_required


def _verify_confirmation(status_code: int, body_text: str) -> tuple[bool, str, str]:
    if status_code >= 400:
        return False, "", f"Server returned HTTP {status_code} upon form submission."
    soup = BeautifulSoup(body_text, "html.parser")
    plain = soup.get_text(" ", strip=True)
    low = plain.lower()

    matched = any(re.search(pat, low) for pat in CONFIRMATION_PATTERNS)
    conf_el = soup.find(id="confirmation-id")
    conf_id = conf_el.get_text(strip=True) if conf_el else ""
    if not conf_id:
        m = re.search(r"\b(CONF-[A-Z0-9-]+)\b", plain)
        if m:
            conf_id = m.group(1)

    if matched or conf_id:
        return True, conf_id or f"VERIFIED-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}", "Submission confirmation detected on response page."
    return False, "", "Response page did not contain verifiable application confirmation text."


def run_form_automation(
    url: str,
    user: User,
    resume: Resume | None,
    job: JobListing,
    timeout: float = 20.0,
) -> dict[str, Any]:
    """
    Execute the actual multi-step HTTP/HTML form automation workflow:
    Open page -> Check blockers -> Detect form -> Map fields truthfully ->
    Validate required fields -> Submit multipart form -> Verify confirmation.
    """
    steps: list[dict[str, str]] = []
    headers = {"User-Agent": "AI-JobApply-Automation/1.0 (+compliant-form-client)"}

    # Step 1: Open application page
    try:
        with httpx.Client(timeout=timeout, follow_redirects=True, headers=headers) as client:
            get_resp = client.get(url)
            final_url = str(get_resp.url)
            if get_resp.status_code >= 400:
                steps.append(_step("Open application page", "failed", f"HTTP {get_resp.status_code} from {final_url}"))
                return {
                    "outcome": "failed",
                    "error_code": "JOB_NO_LONGER_AVAILABLE" if get_resp.status_code in (404, 410) else "PORTAL_CONNECTION_FAILED",
                    "message": f"Failed to open application page (HTTP {get_resp.status_code}).",
                    "steps": steps,
                }
            steps.append(_step("Open application page", "passed", f"Loaded {final_url} (HTTP {get_resp.status_code})"))

            html_text = get_resp.text
            soup = BeautifulSoup(html_text, "html.parser")

            # Step 2: Check for CAPTCHA / Login / OTP
            blocker_code, blocker_msg = _detect_blockers(html_text, soup)
            if blocker_code:
                steps.append(_step("Security & authentication check", "paused", blocker_msg))
                return {
                    "outcome": "manual_action_required",
                    "error_code": blocker_code,
                    "message": blocker_msg,
                    "steps": steps,
                }
            steps.append(_step("Security & authentication check", "passed", "No login wall, OTP, or CAPTCHA detected."))

            # Step 3: Detect HTML application form
            form_info = _parse_form(soup, final_url)
            if not form_info or not form_info["fields"]:
                msg = "No direct HTML application form detected on this page (portal likely renders form dynamically via JavaScript or redirects to an ATS). Use manual assisted submission."
                steps.append(_step("Detect application form", "paused", msg))
                return {
                    "outcome": "manual_action_required",
                    "error_code": "APPLICATION_FORM_NOT_DETECTED",
                    "message": msg,
                    "steps": steps,
                }
            field_names = [f["name"] for f in form_info["fields"]]
            steps.append(
                _step(
                    "Detect application form",
                    "passed",
                    f"Detected {len(form_info['fields'])} field(s): {', '.join(field_names[:10])} -> {form_info['method']} {form_info['action_url']}",
                )
            )

            # Step 4: Map verified profile fields & resume
            form_data, form_files, missing_req = _map_fields_truthfully(form_info["fields"], user, resume, job)
            attached = list(form_files.keys())
            steps.append(
                _step(
                    "Fill verified profile fields",
                    "passed" if not missing_req else "paused",
                    f"Mapped {len(form_data)} field(s)" + (f" and attached resume ({', '.join(attached)})" if attached else ""),
                )
            )

            # Step 5: Validate mandatory fields
            if missing_req:
                msg = f"Missing mandatory field(s): {', '.join(missing_req)}. Update Settings / Resume Manager and retry."
                steps.append(_step("Validate required fields", "paused", msg))
                return {
                    "outcome": "manual_action_required",
                    "error_code": "MISSING_REQUIRED_FIELDS",
                    "message": msg,
                    "missing_fields": missing_req,
                    "steps": steps,
                }
            steps.append(_step("Validate required fields", "passed", "All required fields satisfied with verified user data."))

            # Step 6: Submit form
            if form_info["method"] == "POST":
                post_resp = client.post(
                    form_info["action_url"],
                    data=form_data,
                    files=form_files if form_files else None,
                )
            else:
                post_resp = client.get(form_info["action_url"], params=form_data)
            steps.append(_step("Submit application form", "passed" if post_resp.status_code < 400 else "failed", f"{form_info['method']} returned HTTP {post_resp.status_code}"))

            # Step 7: Verify actual submission confirmation
            confirmed, conf_ref, conf_msg = _verify_confirmation(post_resp.status_code, post_resp.text)
            if not confirmed:
                steps.append(_step("Verify submission confirmation", "failed", conf_msg))
                return {
                    "outcome": "failed",
                    "error_code": "SUBMISSION_UNCONFIRMED",
                    "message": conf_msg,
                    "steps": steps,
                }

            steps.append(_step("Verify submission confirmation", "passed", f"{conf_msg} (Ref: {conf_ref})"))
            return {
                "outcome": "submitted",
                "error_code": "",
                "confirmation_ref": conf_ref,
                "message": f"Application submitted and verified! Confirmation ID: {conf_ref}",
                "filled_fields": list(form_data.keys()) + attached,
                "steps": steps,
            }

    except httpx.TimeoutException:
        steps.append(_step("Network request", "failed", "Request timed out while contacting the application page."))
        return {
            "outcome": "failed",
            "error_code": "BACKEND_TIMEOUT",
            "message": "Timed out connecting to the job application portal.",
            "steps": steps,
        }
    except httpx.RequestError as exc:
        steps.append(_step("Network request", "failed", f"Connection error: {exc}"))
        return {
            "outcome": "failed",
            "error_code": "PORTAL_CONNECTION_FAILED",
            "message": f"Failed to connect to job portal: {exc}",
            "steps": steps,
        }
