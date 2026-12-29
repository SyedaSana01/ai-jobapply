"""SQLAlchemy ORM models for AI JobApply."""

from __future__ import annotations

from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from app.db.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), unique=True, index=True, nullable=False)
    full_name = Column(String(255), nullable=False)
    hashed_password = Column(String(512), nullable=False)
    role = Column(String(50), default="user", nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=utcnow, nullable=False)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    # Verified candidate profile used for truthful autofill
    phone = Column(String(50), default="")
    current_location = Column(String(255), default="")
    linkedin_url = Column(String(512), default="")
    github_url = Column(String(512), default="")
    portfolio_url = Column(String(512), default="")
    headline = Column(String(255), default="")
    summary = Column(Text, default="")
    years_experience = Column(Float, default=0.0)
    current_salary = Column(String(100), default="")
    expected_salary = Column(String(100), default="")
    notice_period = Column(String(100), default="Immediate")
    work_authorization = Column(String(100), default="")
    education = Column(JSON, default=list)
    skills = Column(JSON, default=list)
    approved_qa = Column(JSON, default=dict)  # Standard question -> verified user answer

    preferences = relationship("JobPreference", back_populates="user", uselist=False, cascade="all, delete-orphan")
    scheduler = relationship("SchedulerConfig", back_populates="user", uselist=False, cascade="all, delete-orphan")
    notification_prefs = relationship(
        "NotificationPreference", back_populates="user", uselist=False, cascade="all, delete-orphan"
    )
    portals = relationship("PortalConnection", back_populates="user", cascade="all, delete-orphan")
    resumes = relationship("Resume", back_populates="user", cascade="all, delete-orphan")
    applications = relationship("Application", back_populates="user", cascade="all, delete-orphan")


class JobPreference(Base):
    __tablename__ = "job_preferences"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)

    # Roles & keywords
    job_roles = Column(JSON, default=lambda: ["Business Analyst", "Data Analyst", "HR Executive"])
    custom_keywords = Column(JSON, default=list)

    # Salary
    salary_min = Column(Float, nullable=True)
    salary_max = Column(Float, nullable=True)
    salary_period = Column(String(20), default="annual")  # annual | monthly
    salary_currency = Column(String(10), default="INR")
    allow_undisclosed_salary = Column(Boolean, default=True)

    # Employment & work mode
    employment_types = Column(JSON, default=lambda: ["Full-time", "Internship"])
    work_modes = Column(JSON, default=lambda: ["Remote", "Hybrid", "On-site"])
    experience_levels = Column(JSON, default=lambda: ["Fresher", "Entry-level", "0-1 years"])
    job_durations = Column(JSON, default=lambda: ["Permanent", "Internship duration"])
    custom_duration = Column(String(100), default="")

    # Locations
    country = Column(String(100), default="India")
    state = Column(String(100), default="")
    city = Column(String(100), default="")
    remote_worldwide = Column(Boolean, default=True)
    preferred_locations = Column(JSON, default=list)

    # Exclusions
    excluded_companies = Column(JSON, default=list)
    excluded_industries = Column(JSON, default=list)
    excluded_keywords = Column(JSON, default=list)
    exclude_previously_applied = Column(Boolean, default=True)

    # Automation preferences
    require_approval_before_submit = Column(Boolean, default=True)
    min_relevance_score = Column(Integer, default=45)
    daily_application_target = Column(Integer, default=50)

    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)
    user = relationship("User", back_populates="preferences")


class PortalConnection(Base):
    __tablename__ = "portal_connections"
    __table_args__ = (UniqueConstraint("user_id", "portal_key", name="uq_user_portal"),)

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    portal_key = Column(String(64), index=True, nullable=False)
    portal_name = Column(String(100), nullable=False)
    enabled = Column(Boolean, default=True, nullable=False)
    connection_status = Column(String(50), default="disconnected", nullable=False)  # connected | disconnected | ready_public_api | assisted_only | error
    integration_type = Column(String(64), default="public_api", nullable=False)  # public_api | official_api | rss_feed | assisted_workflow
    automation_supported = Column(Boolean, default=False, nullable=False)
    discovery_supported = Column(Boolean, default=False, nullable=False)
    consent_granted = Column(Boolean, default=False, nullable=False)
    encrypted_credentials = Column(Text, default="")  # Fernet-encrypted JSON (api_key, feed_url, session notes)
    notes = Column(Text, default="")
    last_synced_at = Column(DateTime, nullable=True)
    jobs_found_last_run = Column(Integer, default=0)
    last_error = Column(Text, default="")
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    user = relationship("User", back_populates="portals")


class Resume(Base):
    __tablename__ = "resumes"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    title = Column(String(255), nullable=False)
    original_filename = Column(String(255), nullable=False)
    stored_path = Column(String(512), nullable=False)
    file_type = Column(String(20), nullable=False)  # pdf | docx | txt
    version_label = Column(String(50), default="v1.0")
    is_default = Column(Boolean, default=False, nullable=False)
    is_tailored = Column(Boolean, default=False, nullable=False)
    base_resume_id = Column(Integer, ForeignKey("resumes.id", ondelete="SET NULL"), nullable=True)
    target_role = Column(String(255), default="")
    approved_for_use = Column(Boolean, default=True, nullable=False)

    extracted_text = Column(Text, default="")
    parsed_data = Column(JSON, default=dict)  # email, phone, skills, education, experience_years, summary
    skills = Column(JSON, default=list)
    tailoring_notes = Column(Text, default="")

    created_at = Column(DateTime, default=utcnow, nullable=False)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    user = relationship("User", back_populates="resumes")


class JobListing(Base):
    __tablename__ = "job_listings"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    dedup_hash = Column(String(64), index=True, nullable=False)

    portal = Column(String(64), index=True, nullable=False)
    external_id = Column(String(255), default="", index=True)
    company_name = Column(String(255), index=True, nullable=False)
    job_title = Column(String(255), index=True, nullable=False)
    salary_raw = Column(String(255), default="Undisclosed")
    salary_min = Column(Float, nullable=True)
    salary_max = Column(Float, nullable=True)
    salary_currency = Column(String(10), default="")
    location = Column(String(255), default="Not specified")
    work_mode = Column(String(50), default="Remote")  # Remote | Hybrid | On-site | Unknown
    employment_type = Column(String(50), default="Full-time")
    experience_required = Column(String(100), default="Not specified")
    description = Column(Text, default="")
    application_url = Column(String(1024), nullable=False)
    posting_date = Column(String(100), default="")
    tags = Column(JSON, default=list)

    easy_apply = Column(Boolean, default=False)
    is_fresher_friendly = Column(Boolean, default=False)
    application_simplicity = Column(String(30), default="Standard")  # Simple | Easy Apply | Standard | External
    automation_eligibility = Column(String(50), default="assisted_only")  # permitted | assisted_only | manual_required

    relevance_score = Column(Float, default=0.0, index=True)
    score_breakdown = Column(JSON, default=dict)
    matched_skills = Column(JSON, default=list)
    missing_skills = Column(JSON, default=list)
    recommended_resume_id = Column(Integer, ForeignKey("resumes.id", ondelete="SET NULL"), nullable=True)

    is_duplicate = Column(Boolean, default=False, index=True)
    duplicate_of_id = Column(Integer, ForeignKey("job_listings.id", ondelete="SET NULL"), nullable=True)
    is_excluded = Column(Boolean, default=False)
    exclusion_reason = Column(String(255), default="")
    is_mock_data = Column(Boolean, default=False)

    discovered_at = Column(DateTime, default=utcnow, nullable=False)


class Application(Base):
    __tablename__ = "applications"
    __table_args__ = (UniqueConstraint("user_id", "job_id", name="uq_user_job_application"),)

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    job_id = Column(Integer, ForeignKey("job_listings.id", ondelete="CASCADE"), nullable=False, index=True)
    resume_id = Column(Integer, ForeignKey("resumes.id", ondelete="SET NULL"), nullable=True)

    serial_number = Column(Integer, nullable=False, index=True)
    # Tracker statuses
    status = Column(String(50), default="Applied", nullable=False, index=True)
    # Detailed automation state machine
    automation_state = Column(String(50), default="pending", nullable=False, index=True)
    # submitted | pending | failed | manual_action_required | already_submitted | queued | in_progress

    applied_date = Column(String(20), nullable=False)  # YYYY-MM-DD
    applied_time = Column(String(20), nullable=False)  # HH:MM:SS
    confirmation_ref = Column(String(255), default="")
    requires_approval = Column(Boolean, default=False)
    approved_by_user = Column(Boolean, default=False)
    manual_reason = Column(Text, default="")
    missing_fields = Column(JSON, default=list)
    answers_snapshot = Column(JSON, default=dict)
    resume_used_label = Column(String(255), default="")
    notes = Column(Text, default="")
    synced_to_excel = Column(Boolean, default=False)

    created_at = Column(DateTime, default=utcnow, nullable=False)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    user = relationship("User", back_populates="applications")
    job = relationship("JobListing")
    resume = relationship("Resume")


class AutomationRun(Base):
    __tablename__ = "automation_runs"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    run_type = Column(String(50), default="manual", nullable=False)  # manual | scheduled | discovery_only
    status = Column(String(50), default="running", nullable=False)  # running | completed | failed | partial
    started_at = Column(DateTime, default=utcnow, nullable=False)
    completed_at = Column(DateTime, nullable=True)

    portals_searched = Column(JSON, default=list)
    jobs_discovered = Column(Integer, default=0)
    duplicates_skipped = Column(Integer, default=0)
    jobs_matched = Column(Integer, default=0)
    applications_attempted = Column(Integer, default=0)
    applications_submitted = Column(Integer, default=0)
    manual_actions = Column(Integer, default=0)
    failures = Column(Integer, default=0)
    summary = Column(JSON, default=dict)
    error_log = Column(Text, default="")


class AutomationTask(Base):
    __tablename__ = "automation_tasks"

    id = Column(Integer, primary_key=True, index=True)
    task_id = Column(String(64), unique=True, index=True, nullable=False)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    job_id = Column(Integer, ForeignKey("job_listings.id", ondelete="CASCADE"), nullable=False, index=True)
    platform = Column(String(100), nullable=False)
    idempotency_key = Column(String(128), unique=True, index=True, nullable=False)
    current_stage = Column(String(100), default="queued", nullable=False)
    started_at = Column(DateTime, default=utcnow, nullable=False)
    completed_at = Column(DateTime, nullable=True)
    retry_count = Column(Integer, default=0, nullable=False)
    max_retries = Column(Integer, default=3, nullable=False)
    error_code = Column(String(64), default="")
    error_message = Column(Text, default="")
    final_status = Column(String(50), default="running", nullable=False, index=True)
    steps_log = Column(JSON, default=list)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    category = Column(String(64), index=True, nullable=False)  # auth | discovery | automation | resume | excel | portal | scheduler
    action = Column(String(120), nullable=False)
    entity_type = Column(String(64), default="")
    entity_id = Column(String(64), default="")
    level = Column(String(20), default="info")  # info | warning | error
    details = Column(JSON, default=dict)
    created_at = Column(DateTime, default=utcnow, nullable=False, index=True)


class SchedulerConfig(Base):
    __tablename__ = "scheduler_configs"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    enabled = Column(Boolean, default=False, nullable=False)
    start_time = Column(String(10), default="09:00")  # HH:MM
    frequency_hours = Column(Integer, default=24)
    daily_target = Column(Integer, default=50)
    weekdays = Column(JSON, default=lambda: ["Mon", "Tue", "Wed", "Thu", "Fri"])
    window_start = Column(String(10), default="09:00")
    window_end = Column(String(10), default="18:00")
    auto_apply = Column(Boolean, default=False)
    last_run_at = Column(DateTime, nullable=True)
    next_run_at = Column(DateTime, nullable=True)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    user = relationship("User", back_populates="scheduler")


class Notification(Base):
    __tablename__ = "notifications"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(255), nullable=False)
    message = Column(Text, nullable=False)
    category = Column(String(50), default="info", nullable=False)  # success | failure | manual_action | interview | shortlisted | summary | info
    is_read = Column(Boolean, default=False, nullable=False)
    meta = Column(JSON, default=dict)
    created_at = Column(DateTime, default=utcnow, nullable=False, index=True)


class NotificationPreference(Base):
    __tablename__ = "notification_preferences"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    email_address = Column(String(255), default="")
    daily_summary_email = Column(Boolean, default=True)
    on_apply_success = Column(Boolean, default=True)
    on_apply_failure = Column(Boolean, default=True)
    on_interview = Column(Boolean, default=True)
    on_shortlisted = Column(Boolean, default=True)
    on_manual_action = Column(Boolean, default=True)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    user = relationship("User", back_populates="notification_prefs")


class ExcelSyncLog(Base):
    __tablename__ = "excel_sync_logs"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    filename = Column(String(255), nullable=False)
    total_rows = Column(Integer, default=0)
    action = Column(String(50), default="sync")  # init | append | update | backup | download
    backup_path = Column(String(512), default="")
    status = Column(String(30), default="success")
    message = Column(Text, default="")
    synced_at = Column(DateTime, default=utcnow, nullable=False)
