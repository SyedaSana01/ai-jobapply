"""End-to-end verification tests for AI JobApply application submission workflow."""

import io
import openpyxl
from fastapi.testclient import TestClient

from app.main import app


def run_tests():
    client = TestClient(app)

    # 1. Expired / missing auth
    unauth = client.post("/api/applications/queue", json={"job_ids": [1]})
    assert unauth.status_code == 401, f"Expected 401, got {unauth.status_code}"
    bad_tok = client.post(
        "/api/applications/queue",
        headers={"Authorization": "Bearer invalid.jwt.token"},
        json={"job_ids": [1]},
    )
    assert bad_tok.status_code == 401, f"Expected 401 for bad token, got {bad_tok.status_code}"
    print("[PASS] Missing / expired auth returns 401")

    # Register isolated test user
    email = "submission-test@example.com"
    reg = client.post(
        "/api/auth/register",
        json={"full_name": "Test Candidate", "email": email, "password": "Password123!"},
    )
    if reg.status_code == 400:
        reg = client.post("/api/auth/login", json={"email": email, "password": "Password123!"})
    assert reg.status_code in (200, 201), reg.text
    token = reg.json()["access_token"]
    h = {"Authorization": f"Bearer {token}"}

    # 2. Empty job_ids -> 400
    empty_q = client.post("/api/applications/queue", headers=h, json={"job_ids": []})
    assert empty_q.status_code == 400, f"Expected 400, got {empty_q.status_code}"
    print("[PASS] Empty job_ids returns 400")

    # 3. Invalid job ID -> 404
    bad_q = client.post("/api/applications/queue", headers=h, json={"job_ids": [999999]})
    assert bad_q.status_code == 404, f"Expected 404, got {bad_q.status_code}"
    print("[PASS] Invalid job ID returns 404")

    # 4. Import valid test job
    imp = client.post(
        "/api/jobs/import",
        headers=h,
        json={
            "portal": "Other",
            "company_name": "Safe Test Sandbox Corp",
            "job_title": "Test QA Analyst",
            "application_url": "https://example.com/safe-test-apply",
            "location": "Remote",
            "work_mode": "Remote",
            "employment_type": "Full-time",
            "experience_required": "0-1 years",
            "salary_raw": "Undisclosed",
            "description": "Authorized test job for automated verification only.",
        },
    )
    if imp.status_code == 409:
        jid = client.get("/api/jobs", headers=h).json()["items"][0]["id"]
    else:
        assert imp.status_code == 200, imp.text
        jid = imp.json()["id"]

    # 5. Missing user info -> manual_action_required (NOT 'Application Failed'), NOT in Excel
    q1 = client.post("/api/applications/queue", headers=h, json={"job_ids": [jid]})
    assert q1.status_code == 200, q1.text
    r1 = q1.json()["results"][0]
    assert r1["automation_state"] == "manual_action_required", r1
    assert r1["status"] == "Under Review", f"Should not prematurely mark Application Failed: {r1}"
    assert r1["error_code"] == "MISSING_REQUIRED_FIELDS", r1
    assert not r1["synced_to_excel"], "Unverified missing-field record must NOT sync to Excel"
    app_id = r1["application_id"]
    print("[PASS] Missing user info -> manual_action_required + Under Review + NOT synced to Excel")

    # 6. Confirm before filling required fields -> blocked with 400
    c_fail = client.post(f"/api/applications/{app_id}/confirm", headers=h, json={"confirmation_ref": "TEST-EARLY"})
    assert c_fail.status_code == 400, f"Expected 400 when profile incomplete, got {c_fail.status_code}"
    print("[PASS] Confirm submission blocked when required fields missing")

    # 7. Duplicate queue -> already_submitted + DUPLICATE_APPLICATION
    dup = client.post("/api/applications/queue", headers=h, json={"job_ids": [jid]})
    assert dup.status_code == 200, dup.text
    r_dup = dup.json()["results"][0]
    assert r_dup["automation_state"] == "already_submitted", r_dup
    assert r_dup["error_code"] == "DUPLICATE_APPLICATION", r_dup
    print("[PASS] Duplicate application prevented with structured DUPLICATE_APPLICATION code")

    # 8. Fill profile + upload resume + Retry readiness
    client.put(
        "/api/profile",
        headers=h,
        json={"phone": "+919876543210", "current_location": "Bengaluru, India", "skills": ["Excel", "SQL"]},
    ).raise_for_status()
    client.post(
        "/api/resumes/upload",
        headers=h,
        files={"file": ("test_cv.txt", b"Test Candidate\nExcel SQL Analysis", "text/plain")},
        data={"title": "Test CV", "version_label": "v1.0", "target_role": "QA Analyst"},
    ).raise_for_status()
    ret = client.post(f"/api/applications/{app_id}/retry", headers=h)
    assert ret.status_code == 200, ret.text
    assert ret.json()["missing_fields"] == [], ret.json()
    assert ret.json()["error_code"] == "PORTAL_AUTOMATION_UNSUPPORTED", ret.json()
    print("[PASS] Retry cleared missing fields and surfaced PORTAL_AUTOMATION_UNSUPPORTED")

    # 9. Confirm verified submission -> Applied + Excel synced
    conf = client.post(
        f"/api/applications/{app_id}/confirm",
        headers=h,
        json={"confirmation_ref": "SANDBOX-CONF-001", "notes": "Verified test submission."},
    )
    assert conf.status_code == 200, conf.text
    assert conf.json()["application"]["status"] == "Applied"
    assert conf.json()["application"]["automation_state"] == "submitted"
    assert conf.json()["application"]["synced_to_excel"] is True

    # 10. Confirm duplicate -> 409
    conf_dup = client.post(f"/api/applications/{app_id}/confirm", headers=h, json={"confirmation_ref": "DUP-2"})
    assert conf_dup.status_code == 409, f"Expected 409 on duplicate confirm, got {conf_dup.status_code}"

    # 11. Verify Excel workbook contains exactly the 1 verified application
    xl = client.get("/api/excel/download", headers=h)
    assert xl.status_code == 200
    wb = openpyxl.load_workbook(io.BytesIO(xl.content))
    ws = wb["Application Tracker"]
    assert ws.max_row == 2, f"Expected 1 data row in Excel (header + 1), got {ws.max_row - 1}"
    assert ws.cell(row=2, column=13).value == "Applied"
    print("[PASS] Verified submission synced to Excel (exact 1 row, status=Applied)")

    print("ALL 11 SUBMISSION WORKFLOW TESTS PASSED!")


if __name__ == "__main__":
    run_tests()
