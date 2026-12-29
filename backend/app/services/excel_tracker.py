"""Persistent single-workbook Excel (.xlsx) application tracker and daily backup manager."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import shutil
from typing import Any

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.models import Application, ExcelSyncLog, JobListing

TRACKER_COLUMNS = [
    "Serial Number",
    "Company Name",
    "Job Role",
    "Job Portal",
    "Application Date",
    "Application Time",
    "Salary",
    "Job Location",
    "Work Mode",
    "Employment Type",
    "Experience Required",
    "Job Application URL",
    "Application Status",
    "Resume Used",
    "Application Reference",
    "Additional Notes",
]

COLUMN_WIDTHS = [14, 24, 30, 20, 16, 14, 20, 22, 13, 16, 20, 42, 20, 26, 24, 36]

HEADER_FILL = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
HEADER_FONT = Font(color="FFFFFF", bold=True, name="Calibri", size=11)
KPI_FILL = PatternFill(start_color="EEF2FF", end_color="EEF2FF", fill_type="solid")
TITLE_FONT = Font(color="0F172A", bold=True, name="Calibri", size=16)
SUBTITLE_FONT = Font(color="475569", italic=True, name="Calibri", size=10)
THIN_BORDER = Border(
    left=Side(style="thin", color="E2E8F0"),
    right=Side(style="thin", color="E2E8F0"),
    top=Side(style="thin", color="E2E8F0"),
    bottom=Side(style="thin", color="E2E8F0"),
)

STATUS_COLORS = {
    "Applied": "DBEAFE",
    "Under Review": "FEF3C7",
    "Shortlisted": "D1FAE5",
    "Interview Scheduled": "C7D2FE",
    "Offer Received": "BBF7D0",
    "Rejected": "FEE2E2",
    "Withdrawn": "E2E8F0",
    "Application Failed": "FECACA",
}

ALL_STATUSES = [
    "Applied",
    "Under Review",
    "Shortlisted",
    "Interview Scheduled",
    "Rejected",
    "Offer Received",
    "Withdrawn",
    "Application Failed",
]


def _get_or_create_workbook(path: Path) -> Workbook:
    if path.exists():
        try:
            return load_workbook(str(path))
        except Exception:
            pass
    wb = Workbook()
    ws = wb.active
    ws.title = "Application Tracker"
    _style_tracker_header(ws)
    summary = wb.create_sheet("Dashboard Summary")
    summary.sheet_view.showGridLines = True
    wb.save(str(path))
    return wb


def _style_tracker_header(ws) -> None:
    ws.append(TRACKER_COLUMNS)
    for idx, width in enumerate(COLUMN_WIDTHS, start=1):
        cell = ws.cell(row=1, column=idx)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        ws.column_dimensions[get_column_letter(idx)].width = width
    ws.row_dimensions[1].height = 28
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(TRACKER_COLUMNS))}1"


def _rebuild_summary_sheet(wb: Workbook, tracker_rows: list[list[Any]]) -> None:
    if "Dashboard Summary" in wb.sheetnames:
        del wb["Dashboard Summary"]
    ws = wb.create_sheet("Dashboard Summary", 0)
    ws["A1"] = "AI JobApply — Application Tracker Summary"
    ws["A1"].font = TITLE_FONT
    ws.merge_cells("A1:D1")
    ws["A2"] = f"Last synchronized (UTC): {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S')}  |  Source of truth: Database"
    ws["A2"].font = SUBTITLE_FONT
    ws.merge_cells("A2:D2")

    # KPI Overview using live Excel formulas referencing 'Application Tracker'
    ws["A4"] = "Metric"
    ws["B4"] = "Count"
    for col in ("A4", "B4"):
        ws[col].fill = HEADER_FILL
        ws[col].font = HEADER_FONT
        ws[col].alignment = Alignment(horizontal="center")

    last_row = max(2, len(tracker_rows) + 1)
    ws["A5"] = "Total Tracked Applications"
    ws["B5"] = f"=COUNTA('Application Tracker'!B2:B{last_row})"
    ws["A5"].fill = KPI_FILL
    ws["B5"].fill = KPI_FILL
    ws["A5"].font = Font(bold=True)
    ws["B5"].font = Font(bold=True)

    r = 6
    for status in ALL_STATUSES:
        ws.cell(row=r, column=1, value=status).border = THIN_BORDER
        c = ws.cell(row=r, column=2, value=f'=COUNTIF(\'Application Tracker\'!M2:M{last_row},"{status}")')
        c.border = THIN_BORDER
        c.alignment = Alignment(horizontal="center")
        r += 1

    # Portal breakdown
    ws.cell(row=4, column=4, value="Job Portal").fill = HEADER_FILL
    ws.cell(row=4, column=4).font = HEADER_FONT
    ws.cell(row=4, column=5, value="Applications").fill = HEADER_FILL
    ws.cell(row=4, column=5).font = HEADER_FONT

    portals: dict[str, int] = {}
    for row in tracker_rows:
        portal = str(row[3] or "Other")
        portals[portal] = portals.get(portal, 0) + 1

    pr = 5
    if not portals:
        ws.cell(row=pr, column=4, value="No applications yet").font = SUBTITLE_FONT
    else:
        for portal_name, count in sorted(portals.items(), key=lambda x: -x[1]):
            ws.cell(row=pr, column=4, value=portal_name).border = THIN_BORDER
            c = ws.cell(row=pr, column=5, value=count)
            c.border = THIN_BORDER
            c.alignment = Alignment(horizontal="center")
            pr += 1

    ws.column_dimensions["A"].width = 30
    ws.column_dimensions["B"].width = 14
    ws.column_dimensions["C"].width = 6
    ws.column_dimensions["D"].width = 28
    ws.column_dimensions["E"].width = 15


def create_daily_backup(workbook_path: Path | None = None) -> Path | None:
    settings = get_settings()
    src = workbook_path or settings.excel_path
    if not src.exists():
        return None
    today_tag = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    backup_path = settings.backups_dir / f"AI_JobApply_Tracker_{today_tag}.xlsx"
    shutil.copy2(src, backup_path)
    return backup_path


def sync_user_workbook(db: Session, user_id: int, action: str = "sync") -> dict[str, Any]:
    """
    Synchronize the single persistent .xlsx workbook with the database.
    Preserves all historical rows, updates statuses in place without duplicates,
    refreshes the Dashboard Summary sheet, and ensures a daily backup exists.
    """
    settings = get_settings()
    settings.ensure_dirs()
    path = settings.excel_path

    wb = _get_or_create_workbook(path)

    # Query authoritative DB records: preserve confirmed/submitted applications and active tracked statuses
    apps = (
        db.query(Application)
        .filter(
            Application.user_id == user_id,
            Application.status != "Application Failed",
        )
        .order_by(Application.serial_number.asc(), Application.id.asc())
        .all()
    )
    # Only include records that have been confirmed submitted or explicitly moved past draft validation
    apps = [a for a in apps if a.automation_state == "submitted" or a.status in ("Applied", "Shortlisted", "Interview Scheduled", "Rejected", "Offer Received", "Withdrawn")]

    jobs_by_id = {
        j.id: j
        for j in db.query(JobListing)
        .filter(JobListing.id.in_([a.job_id for a in apps]))
        .all()
    } if apps else {}

    # Rebuild Application Tracker sheet cleanly from authoritative DB (no duplicate rows, preserves full history)
    if "Application Tracker" in wb.sheetnames:
        del wb["Application Tracker"]
    ws = wb.create_sheet("Application Tracker")
    _style_tracker_header(ws)

    tracker_rows: list[list[Any]] = []
    for row_idx, app in enumerate(apps, start=2):
        job = jobs_by_id.get(app.job_id)
        row_data = [
            app.serial_number,
            job.company_name if job else "Unknown",
            job.job_title if job else "Unknown",
            job.portal if job else "Unknown",
            app.applied_date,
            app.applied_time,
            job.salary_raw if job else "Undisclosed",
            job.location if job else "Not specified",
            job.work_mode if job else "Unknown",
            job.employment_type if job else "Full-time",
            job.experience_required if job else "Not specified",
            job.application_url if job else "",
            app.status,
            app.resume_used_label or "Default Resume",
            app.confirmation_ref or "",
            app.notes or app.manual_reason or "",
        ]
        tracker_rows.append(row_data)
        ws.append(row_data)
        for col_idx in range(1, len(TRACKER_COLUMNS) + 1):
            c = ws.cell(row=row_idx, column=col_idx)
            c.border = THIN_BORDER
            c.alignment = Alignment(vertical="center", wrap_text=(col_idx in (2, 3, 16)))
            if col_idx == 1:
                c.alignment = Alignment(horizontal="center", vertical="center")
            elif col_idx == 12 and row_data[11]:
                c.hyperlink = row_data[11]
                c.font = Font(color="2563EB", underline="single")
            elif col_idx == 13:
                color = STATUS_COLORS.get(app.status, "F1F5F9")
                c.fill = PatternFill(start_color=color, end_color=color, fill_type="solid")
                c.alignment = Alignment(horizontal="center", vertical="center")
                c.font = Font(bold=True, size=10)
        ws.row_dimensions[row_idx].height = 22
        app.synced_to_excel = True

    ws.auto_filter.ref = f"A1:{get_column_letter(len(TRACKER_COLUMNS))}{max(1, len(tracker_rows) + 1)}"
    _rebuild_summary_sheet(wb, tracker_rows)
    wb.save(str(path))

    backup_path = create_daily_backup(path)

    log = ExcelSyncLog(
        user_id=user_id,
        filename=path.name,
        total_rows=len(tracker_rows),
        action=action,
        backup_path=str(backup_path) if backup_path else "",
        status="success",
        message=f"Synchronized {len(tracker_rows)} application record(s) to {path.name}",
    )
    db.add(log)
    db.commit()

    return {
        "filename": path.name,
        "path": str(path),
        "total_rows": len(tracker_rows),
        "backup_path": str(backup_path) if backup_path else "",
        "synced_at": datetime.now(timezone.utc).isoformat(),
    }


def list_backups() -> list[dict[str, Any]]:
    settings = get_settings()
    settings.ensure_dirs()
    files = sorted(settings.backups_dir.glob("*.xlsx"), key=lambda p: p.stat().st_mtime, reverse=True)
    return [
        {
            "filename": f.name,
            "size_bytes": f.stat().st_size,
            "modified_at": datetime.fromtimestamp(f.stat().st_mtime, tz=timezone.utc).isoformat(),
        }
        for f in files
    ]
