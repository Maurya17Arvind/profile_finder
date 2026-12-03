import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models.enums import JobStatus, SubscriptionStatus
from app.schemas.auth import UserOut


class PlanUsage(BaseModel):
    plan_id: str
    plan_name: str
    status: SubscriptionStatus
    jobs_used: int
    jobs_limit: int
    connected_accounts_used: int
    connected_accounts_limit: int
    platforms_per_job: int
    period_start: datetime
    resets_at: datetime


class DashboardStats(BaseModel):
    discovery_jobs: int
    profiles_found: int
    profiles_confirmed: int
    profiles_pending_review: int
    active_consents: int
    connected_accounts: int
    reports_ready: int


class SecuritySummary(BaseModel):
    email_verified: bool
    mfa_enabled: bool
    active_sessions: int
    last_login_at: datetime | None


class RecentJob(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    subject_name: str
    status: JobStatus
    platforms: list[str]
    created_at: datetime
    completed_at: datetime | None
    profiles_found: int = 0


class ActivityItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    action: str
    created_at: datetime
    ip_address: str | None


class DashboardOverview(BaseModel):
    user: UserOut
    plan: PlanUsage
    stats: DashboardStats
    security: SecuritySummary
    recent_jobs: list[RecentJob]
    recent_activity: list[ActivityItem]
