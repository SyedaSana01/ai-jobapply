"""Controlled test job application website for safe end-to-end automation verification."""

from __future__ import annotations

from datetime import datetime, timezone
import html
import uuid

from fastapi import APIRouter, File, Form, UploadFile
from fastapi.responses import HTMLResponse

router = APIRouter(tags=["Controlled Test Application Portal"])


@router.get("/test-apply", response_class=HTMLResponse)
def test_apply_form():
    return """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Controlled Test Job Application — AI JobApply Sandbox</title>
  <style>
    body { font-family: system-ui, -apple-system, sans-serif; background: #f8fafc; color: #0f172a; margin: 0; padding: 2rem; }
    .container { max-width: 640px; margin: 0 auto; background: #ffffff; border: 1px solid #e2e8f0; border-radius: 12px; padding: 2rem; box-shadow: 0 2px 10px rgba(0,0,0,0.04); }
    .badge { display: inline-block; background: #eef2ff; color: #4338ca; padding: 0.25rem 0.65rem; border-radius: 999px; font-size: 12px; font-weight: 600; margin-bottom: 0.75rem; }
    h1 { margin: 0 0 0.25rem; font-size: 1.5rem; }
    p.sub { color: #64748b; font-size: 0.9rem; margin: 0 0 1.5rem; }
    label { display: block; font-size: 0.85rem; font-weight: 600; margin: 1rem 0 0.35rem; }
    input[type="text"], input[type="email"], input[type="tel"], select, textarea {
      width: 100%; box-sizing: border-box; padding: 0.6rem 0.75rem; border: 1px solid #cbd5e1; border-radius: 8px; font-size: 0.95rem;
    }
    input[type="file"] { margin-top: 0.25rem; }
    .checkbox-row { display: flex; align-items: center; gap: 0.5rem; margin-top: 1rem; font-size: 0.9rem; }
    button[type="submit"] { margin-top: 1.5rem; width: 100%; background: #4f46e5; color: #fff; border: none; border-radius: 8px; padding: 0.75rem; font-size: 1rem; font-weight: 600; cursor: pointer; }
    button[type="submit"]:hover { background: #4338ca; }
  </style>
</head>
<body>
  <div class="container">
    <span class="badge">Safe Automation Sandbox • No Real Employer</span>
    <h1>Junior Data Analyst (Sandbox Test Role)</h1>
    <p class="sub">AI JobApply Test Portal — use this controlled application form to verify automated field detection, resume upload, submission, and confirmation tracking.</p>

    <form action="/test-apply/submit" method="POST" enctype="multipart/form-data" id="job-application-form">
      <label for="full_name">Full Name *</label>
      <input type="text" id="full_name" name="full_name" placeholder="Enter your full name" required />

      <label for="email">Email Address *</label>
      <input type="email" id="email" name="email" placeholder="you@example.com" required />

      <label for="phone">Phone Number *</label>
      <input type="tel" id="phone" name="phone" placeholder="+91 9876543210" required />

      <label for="location">Current Location</label>
      <input type="text" id="location" name="location" placeholder="City, Country" />

      <label for="experience">Experience Level *</label>
      <select id="experience" name="experience" required>
        <option value="">-- Select Experience --</option>
        <option value="fresher">Fresher (0 years)</option>
        <option value="0-1">0–1 years</option>
        <option value="1-2">1–2 years</option>
        <option value="2-3">2–3 years</option>
        <option value="3+">3+ years</option>
      </select>

      <label for="resume">Upload Resume (PDF, DOCX, or TXT) *</label>
      <input type="file" id="resume" name="resume" accept=".pdf,.docx,.txt" required />

      <label for="cover_note">Additional Notes / Cover Message</label>
      <textarea id="cover_note" name="cover_note" rows="3" placeholder="Optional note about your qualifications..."></textarea>

      <div class="checkbox-row">
        <input type="checkbox" id="authorized" name="authorized" value="yes" required />
        <label for="authorized" style="margin:0; font-weight:400;">I confirm the information provided above is accurate and truthful. *</label>
      </div>

      <button type="submit">Submit Application</button>
    </form>
  </div>
</body>
</html>"""


@router.post("/test-apply/submit", response_class=HTMLResponse)
async def test_apply_submit(
    full_name: str = Form(...),
    email: str = Form(...),
    phone: str = Form(...),
    experience: str = Form(...),
    resume: UploadFile = File(...),
    location: str = Form(""),
    cover_note: str = Form(""),
    authorized: str = Form(""),
):
    content = await resume.read()
    if not content:
        return HTMLResponse(
            "<h1>Application Submission Failed</h1><p>Uploaded resume file is empty.</p>",
            status_code=400,
        )
    if not authorized:
        return HTMLResponse(
            "<h1>Application Submission Failed</h1><p>Truthfulness authorization checkbox is required.</p>",
            status_code=400,
        )

    date_part = datetime.now(timezone.utc).strftime("%Y%m%d")
    conf_id = f"CONF-{date_part}-{uuid.uuid4().hex[:6].upper()}"
    safe_name = html.escape(full_name)
    safe_email = html.escape(email)
    safe_phone = html.escape(phone)
    safe_exp = html.escape(experience)
    safe_file = html.escape(resume.filename or "resume")
    safe_loc = html.escape(location or "Not provided")

    return HTMLResponse(
        f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <title>Application Submitted — Confirmation {conf_id}</title>
  <style>
    body {{ font-family: system-ui, -apple-system, sans-serif; background: #f0fdf4; color: #0f172a; padding: 2rem; }}
    .card {{ max-width: 600px; margin: 2rem auto; background: #fff; border: 1px solid #bbf7d0; border-radius: 12px; padding: 2rem; }}
    .ref {{ display: inline-block; background: #dcfce7; color: #166534; font-family: monospace; font-size: 1rem; font-weight: 700; padding: 0.4rem 0.75rem; border-radius: 6px; margin: 0.75rem 0; }}
    dl {{ display: grid; grid-template-columns: 140px 1fr; gap: 0.5rem 1rem; font-size: 0.9rem; margin-top: 1rem; }}
    dt {{ color: #64748b; font-weight: 600; }}
    dd {{ margin: 0; }}
  </style>
</head>
<body>
  <div class="card">
    <h1>Thank You — Application Submitted Successfully!</h1>
    <p>Your sandbox test application has been received and recorded.</p>
    <div>Confirmation ID: <span class="ref" id="confirmation-id">{conf_id}</span></div>
    <dl>
      <dt>Candidate</dt><dd>{safe_name}</dd>
      <dt>Email</dt><dd>{safe_email}</dd>
      <dt>Phone</dt><dd>{safe_phone}</dd>
      <dt>Location</dt><dd>{safe_loc}</dd>
      <dt>Experience</dt><dd>{safe_exp}</dd>
      <dt>Resume Received</dt><dd>{safe_file} ({len(content)} bytes)</dd>
    </dl>
  </div>
</body>
</html>""",
        status_code=200,
    )


@router.get("/test-apply/captcha", response_class=HTMLResponse)
def test_apply_captcha():
    """Controlled test page containing a simulated CAPTCHA marker to verify automation pauses safely."""
    return """<!DOCTYPE html>
<html lang="en"><head><meta charset="UTF-8"><title>Verification Required</title></head>
<body>
  <h1>Verify you are human</h1>
  <div class="g-recaptcha" data-sitekey="test-sandbox-key"></div>
  <p>Sandbox CAPTCHA challenge marker for automation pause testing.</p>
</body></html>"""


@router.get("/test-apply/auth", response_class=HTMLResponse)
def test_apply_auth():
    """Controlled test page containing a login form to verify automation pauses for authentication."""
    return """<!DOCTYPE html>
<html lang="en"><head><meta charset="UTF-8"><title>Sign In Required</title></head>
<body>
  <h1>Sign in to continue your application</h1>
  <form method="POST" action="/test-apply/auth">
    <input type="email" name="email" placeholder="Email" required />
    <input type="password" name="password" placeholder="Password" required />
    <button type="submit">Sign In</button>
  </form>
</body></html>"""
