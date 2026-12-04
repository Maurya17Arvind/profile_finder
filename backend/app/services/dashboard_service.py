"""Read-only aggregates for the signed-in user's dashboard.

Every query filters on ``user_id`` explicitly *and* runs under the tenant's RLS context,
so a mistake in one layer cannot expose another user's data.
"""

from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.plans import get_plan
from app.models import (
    AuditLog,
    ConnectedAccount,
    DiscoveredProfile,
    DiscoveryJob,
    Report,
    Subscription,
    User,
    UserSession,
)
from app.models.enums import (
    ConfirmationStatus,
    ConnectedAccountStatus,
    ReportStatus,
    SubscriptionPlan,
    SubscriptionStatus,
)
from app.schemas.account import (
    ActivityItem,
    DashboardOverview,
    DashboardStats,
    PlanUsage,
    RecentJob,
    SecuritySummary,
)
from app.schemas.auth import UserOut
from app.services import consent_service

RECENT_JOBS = 5
RECENT_ACTIVITY = 8

# Audit actions worth showing to the account owner. Internal/security-signal events
# (e.g. refresh-token reuse) are still recorded but are summarised, not listed raw.
USER_FACING_ACTIONS = (
    "auth.register",
    "auth.email_verified",
    "auth.login",
    "auth.login_failed",
    "auth.account_locked",
    "auth.logout_all",
    "auth.password_changed",
    "auth.password_reset",
    "auth.mfa_enabled",
    "auth.mfa_disabled",
    "auth.refresh_token_reuse",
    "auth.session_revoked",
    "account.profile_updated",
    "account.email_change_requested",
    "account.email_changed",
    "consent.granted",
    "discovery.job_created",
    "discovery.job_cancelled",
    "discovery.job_deleted",
    "profile.confirmed",
    "profile.rejected",
    "profile.decision_undone",
    "consent.revoked",
    "privacy.deletion_requested",
    "privacy.deletion_processed",
    "oauth.account_connected",
    "oauth.account_disconnected",
)


def _now() -> datetime:
    return datetime.now(UTC)


def _aware(dt: datetime | None) -> datetime | None:
    if dt is not None and dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt


def _month_window(now: datetime) -> tuple[datetime, datetime]:
    start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    end = start.replace(year=start.year + 1, month=1) if start.month == 12 else start.replace(month=start.month + 1)
    return start, end


def _count(db: Session, stmt) -> int:
    return int(db.scalar(stmt) or 0)


def current_subscription(db: Session, user: User) -> Subscription | None:
    return db.scalars(
        select(Subscription).where(Subscription.user_id == user.id).order_by(Subscription.created_at.desc()).limit(1)
    ).first()


def plan_usage(db: Session, user: User) -> PlanUsage:
    now = _now()
    sub = current_subscription(db, user)
    plan_id = sub.plan.value if sub and sub.status != SubscriptionStatus.CANCELLED else SubscriptionPlan.FREE.value
    plan = get_plan(plan_id)

    start, end = _month_window(now)
    if sub and sub.current_period_start and sub.current_period_end:
        period_start, period_end = _aware(sub.current_period_start), _aware(sub.current_period_end)
        if period_start <= now < period_end:
            start, end = period_start, period_end

    jobs_used = _count(
        db,
        select(func.count(DiscoveryJob.id)).where(DiscoveryJob.user_id == user.id, DiscoveryJob.created_at >= start),
    )
    connected = _count(
        db,
        select(func.count(ConnectedAccount.id)).where(
            ConnectedAccount.user_id == user.id, ConnectedAccount.status == ConnectedAccountStatus.ACTIVE
        ),
    )
    return PlanUsage(
        plan_id=plan.id,
        plan_name=plan.name,
        status=sub.status if sub else SubscriptionStatus.ACTIVE,
        jobs_used=jobs_used,
        jobs_limit=plan.limits.discovery_jobs_per_month,
        connected_accounts_used=connected,
        connected_accounts_limit=plan.limits.connected_accounts,
        platforms_per_job=plan.limits.platforms_per_job,
        period_start=start,
        resets_at=end,
    )


def overview(db: Session, user: User) -> DashboardOverview:
    uid = user.id
    usage = plan_usage(db, user)

    profiles_by_status = dict(
        db.execute(
            select(DiscoveredProfile.confirmation_status, func.count(DiscoveredProfile.id))
            .where(DiscoveredProfile.user_id == uid)
            .group_by(DiscoveredProfile.confirmation_status)
        ).all()
    )
    stats = DashboardStats(
        discovery_jobs=_count(db, select(func.count(DiscoveryJob.id)).where(DiscoveryJob.user_id == uid)),
        profiles_found=sum(profiles_by_status.values()),
        profiles_confirmed=profiles_by_status.get(ConfirmationStatus.CONFIRMED, 0),
        profiles_pending_review=profiles_by_status.get(ConfirmationStatus.PENDING, 0),
        active_consents=len(consent_service.active_discovery_consents(db, user)),
        connected_accounts=usage.connected_accounts_used,
        reports_ready=_count(
            db, select(func.count(Report.id)).where(Report.user_id == uid, Report.status == ReportStatus.READY)
        ),
    )

    security = SecuritySummary(
        email_verified=user.is_email_verified,
        mfa_enabled=user.mfa_enabled,
        active_sessions=_count(
            db,
            select(func.count(UserSession.id)).where(
                UserSession.user_id == uid, UserSession.revoked_at.is_(None), UserSession.expires_at > _now()
            ),
        ),
        last_login_at=user.last_login_at,
    )

    jobs = list(
        db.scalars(
            select(DiscoveryJob)
            .where(DiscoveryJob.user_id == uid)
            .order_by(DiscoveryJob.created_at.desc())
            .limit(RECENT_JOBS)
        )
    )
    found_per_job: dict = {}
    if jobs:
        found_per_job = dict(
            db.execute(
                select(DiscoveredProfile.job_id, func.count(DiscoveredProfile.id))
                .where(DiscoveredProfile.user_id == uid, DiscoveredProfile.job_id.in_([j.id for j in jobs]))
                .group_by(DiscoveredProfile.job_id)
            ).all()
        )
    recent_jobs = [
        RecentJob.model_validate(j).model_copy(update={"profiles_found": found_per_job.get(j.id, 0)}) for j in jobs
    ]

    activity = [
        ActivityItem.model_validate(a)
        for a in db.scalars(
            select(AuditLog)
            .where(AuditLog.subject_user_id == uid, AuditLog.action.in_(USER_FACING_ACTIONS))
            .order_by(AuditLog.created_at.desc())
            .limit(RECENT_ACTIVITY)
        )
    ]

    return DashboardOverview(
        user=UserOut.model_validate(user),
        plan=usage,
        stats=stats,
        security=security,
        recent_jobs=recent_jobs,
        recent_activity=activity,
    )
