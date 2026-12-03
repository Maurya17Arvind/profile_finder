from enum import StrEnum


class UserRole(StrEnum):
    USER = "user"
    SUPPORT = "support"
    ADMIN = "admin"


class UserStatus(StrEnum):
    ACTIVE = "active"
    SUSPENDED = "suspended"
    PENDING_DELETION = "pending_deletion"
    DELETED = "deleted"


class ConsentType(StrEnum):
    TERMS = "terms"
    PRIVACY_POLICY = "privacy_policy"
    DISCOVERY = "discovery"


class ConsentAction(StrEnum):
    GRANTED = "granted"
    REVOKED = "revoked"


class SubjectRelationship(StrEnum):
    SELF = "self"
    AUTHORIZED_SUBJECT = "authorized_subject"


class Platform(StrEnum):
    INSTAGRAM = "instagram"
    FACEBOOK = "facebook"
    LINKEDIN = "linkedin"
    TIKTOK = "tiktok"
    YOUTUBE = "youtube"
    X = "x"
    REDDIT = "reddit"
    PINTEREST = "pinterest"
    THREADS = "threads"
    WEBSITE = "website"


class JobStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    PARTIALLY_COMPLETED = "partially_completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class OwnershipStatus(StrEnum):
    VERIFIED = "VERIFIED"
    STRONG_CROSS_LINK = "STRONG_CROSS_LINK"
    USER_CONFIRMED = "USER_CONFIRMED"
    UNCONFIRMED = "UNCONFIRMED"
    UNAVAILABLE = "UNAVAILABLE"


class ConfirmationStatus(StrEnum):
    PENDING = "pending"
    CONFIRMED = "confirmed"
    REJECTED = "rejected"


class ConnectedAccountStatus(StrEnum):
    ACTIVE = "active"
    EXPIRED = "expired"
    REVOKED = "revoked"
    DISCONNECTED = "disconnected"


class IntegrationStatus(StrEnum):
    AVAILABLE = "available"
    REQUIRES_APPROVAL = "requires_approval"
    NOT_CONFIGURED = "not_configured"
    DEGRADED = "degraded"
    DISABLED = "disabled"


class ReportStatus(StrEnum):
    PENDING = "pending"
    GENERATING = "generating"
    READY = "ready"
    FAILED = "failed"
    DELETED = "deleted"


class SubscriptionPlan(StrEnum):
    FREE = "free"
    PRO = "pro"
    BUSINESS = "business"


class SubscriptionStatus(StrEnum):
    ACTIVE = "active"
    TRIALING = "trialing"
    PAST_DUE = "past_due"
    CANCELLED = "cancelled"
    INCOMPLETE = "incomplete"


class DeletionScope(StrEnum):
    ACCOUNT = "account"
    DISCOVERY_DATA = "discovery_data"
    ALL_PERSONAL_DATA = "all_personal_data"


class DeletionStatus(StrEnum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class UploadStatus(StrEnum):
    PENDING_SCAN = "pending_scan"
    CLEAN = "clean"
    REJECTED = "rejected"
    DELETED = "deleted"


class EventLevel(StrEnum):
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
