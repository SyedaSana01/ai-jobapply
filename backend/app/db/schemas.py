"""Pydantic request and response schemas for AI JobApply."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from pydantic import BaseModel, ConfigDict, EmailStr, Field


# --- Auth & Profile ---
class UserRegister(BaseModel):
    email: EmailStr
    full_name: str = Field(..., min_length=2, max_length=120)
    password: str = Field(..., min_length=6, max_length=128)


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: dict[str, Any]


class CandidateProfileUpdate(BaseModel):
    full_name: str | None = None
    phone: str | None = None
    current_location: str | None = None
    linkedin_url: str | None = None
    github_url: str | None = None
    portfolio_url: str | None = None
    headline: str | None = None
    summary: str | None = None
    years_experience: float | None = Field(default=None, ge=0, le=50)
    current_salary: str | None = None
    expected_salary: str | None = None
    notice_period: str | None = None
    work_authorization: str | None = None
    education: list[dict[str, Any]] | None = None
    skills: list[str] | None = None
    approved_qa: dict[str, str] | None = None


# --- Preferences ---
class JobPreferenceUpdate(BaseModel):
    job_roles: list[str] | None = None
    custom_keywords: list[str] | None = None
    salary_min: float | None = None
    salary_max: float | None = None
    salary_period: str | None = None
    salary_currency: str | None = None
    allow_undisclosed_salary: bool | None = None
    employment_types: list[str] | None = None
    work_modes: list[str] | None = None
    experience_levels: list[str] | None = None
    job_durations: list[str] | None = None
    custom_duration: str | None = None
    country: str | None = None
    state: str | None = None
    city: str | None = None
    remote_worldwide: bool | None = None
    preferred_locations: list[str] | None = None
    excluded_companies: list[str] | None = None
    excluded_industries: list[str] | None = None
    excluded_keywords: list[str] | None = None
    exclude_previously_applied: bool | None = None
    require_approval_before_submit: bool | None = None
    min_relevance_score: int | None = Field(default=None, ge=0, le=100)
    daily_application_target: int | None = Field(default=None, ge=1, le=200)


# --- Portals ---
class PortalToggleRequest(BaseModel):
    enabled: bool


class PortalBulkToggleRequest(BaseModel):
    enabled: bool


class PortalConnectRequest(BaseModel):
    api_key: str | None = ""
    feed_url: str | None = ""
    account_email: str | None = ""
    consent_granted: bool = True
    notes: str | None = ""


# --- Jobs ---
class JobDiscoveryRequest(BaseModel):
    portal_keys: list[str] | None = None  # If omitted, uses all enabled portals
    keywords: list[str] | None = None
    limit_per_portal: int = Field(default=25, ge=1, le=100)


class ManualJobImportRequest(BaseModel):
    portal: str = "other"
    company_name: str
    job_title: str
    application_url: str
    location: str = "Not specified"
    work_mode: str = "Remote"
    employment_type: str = "Full-time"
    experience_required: str = "Not specified"
    salary_raw: str = "Undisclosed"
    description: str = ""
    easy_apply: bool = False


# --- Resumes ---
class ResumeUpdateRequest(BaseModel):
    title: str | None = None
    version_label: str | None = None
    is_default: bool | None = None
    approved_for_use: bool | None = None
    target_role: str | None = None
    skills: list[str] | None = None


class ResumeTailorRequest(BaseModel):
    job_id: int
    version_label: str | None = None


# --- Applications & Automation ---
class QueueApplicationRequest(BaseModel):
    job_ids: list[int]
    auto_approve: bool = False


class ApplicationUpdateRequest(BaseModel):
    status: str | None = None
    automation_state: str | None = None
    confirmation_ref: str | None = None
    notes: str | None = None
    approved_by_user: bool | None = None
    answers_snapshot: dict[str, Any] | None = None


class RunAutomationRequest(BaseModel):
    discover_first: bool = True
    limit: int = Field(default=10, ge=1, le=50)
    min_score: int | None = Field(default=None, ge=0, le=100)


# --- Scheduler ---
class SchedulerUpdateRequest(BaseModel):
    enabled: bool | None = None
    start_time: str | None = None
    frequency_hours: int | None = Field(default=None, ge=1, le=168)
    daily_target: int | None = Field(default=None, ge=1, le=200)
    weekdays: list[str] | None = None
    window_start: str | None = None
    window_end: str | None = None
    auto_apply: bool | None = None


# --- Notifications ---
class NotificationPrefUpdate(BaseModel):
    email_address: str | None = None
    daily_summary_email: bool | None = None
    on_apply_success: bool | None = None
    on_apply_failure: bool | None = None
    on_interview: bool | None = None
    on_shortlisted: bool | None = None
    on_manual_action: bool | None = None
