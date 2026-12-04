/** TypeScript mirrors of the FastAPI response/request schemas. */

export type UserRole = 'user' | 'support' | 'admin';

export interface User {
  id: string;
  email: string;
  full_name: string;
  role: UserRole;
  is_email_verified: boolean;
  mfa_enabled: boolean;
  created_at: string;
  last_login_at: string | null;
}

export interface AuthResponse {
  access_token: string | null;
  token_type: string;
  expires_in: number | null;
  user: User | null;
  mfa_required: boolean;
  mfa_token: string | null;
}

export interface MessageResponse {
  message: string;
}

export interface ApiErrorBody {
  error: {
    code: string;
    message: string;
    details: unknown;
  };
}

export interface RegisterPayload {
  full_name: string;
  email: string;
  password: string;
  confirm_password: string;
  accept_terms: boolean;
}

export interface SessionInfo {
  id: string;
  user_agent: string | null;
  ip_address: string | null;
  created_at: string;
  last_used_at: string;
  current: boolean;
}

export interface MfaSetup {
  secret: string;
  otpauth_uri: string;
  /** QR code of otpauth_uri as an SVG data URI (rendered by the API). */
  qr_svg: string;
}

// --------------------------------------------------------------------- consent
export type Platform =
  | 'instagram'
  | 'facebook'
  | 'linkedin'
  | 'tiktok'
  | 'youtube'
  | 'x'
  | 'reddit'
  | 'pinterest'
  | 'threads';

export type SubjectRelationship = 'self' | 'authorized_subject';

export interface ConsentRecord {
  id: string;
  consent_type: 'terms' | 'privacy_policy' | 'discovery';
  action: 'granted' | 'revoked';
  revokes_id: string | null;
  policy_version: string;
  subject_relationship: SubjectRelationship | null;
  subject_name: string | null;
  scope: { platforms?: Platform[]; allow_photo_analysis?: boolean; authorization_reference?: string | null };
  statement: string;
  created_at: string;
  expires_at: string | null;
}

export interface ConsentOverview {
  active: ConsentRecord[];
  history: ConsentRecord[];
  policy_version: string;
}

export interface ConsentDraft {
  subject_relationship: SubjectRelationship;
  subject_name: string;
  scope: { platforms: Platform[]; allow_photo_analysis: boolean };
  expires_in_days: number;
  authorization_reference: string | null;
}

export interface ConsentGrantPayload extends ConsentDraft {
  confirms_identity_or_authorization: boolean;
  confirms_lawful_use: boolean;
}

export interface ConsentPreview {
  statement: string;
  policy_version: string;
  expires_at: string;
}

export interface RevokeResult {
  revoked_consent_ids: string[];
  cancelled_job_ids: string[];
  deletion_request_id: string | null;
}

export type DeletionScope = 'discovery_data' | 'all_personal_data' | 'account';

export interface DeletionRequest {
  id: string;
  scope: DeletionScope;
  status: 'pending' | 'processing' | 'completed' | 'failed';
  reason: string | null;
  created_at: string;
  processed_at: string | null;
  details: Record<string, unknown>;
}

// --------------------------------------------------------------------- account / dashboard
export type JobStatus = 'queued' | 'running' | 'completed' | 'partially_completed' | 'failed' | 'cancelled';

export interface PlanUsage {
  plan_id: 'free' | 'pro' | 'business';
  plan_name: string;
  status: 'active' | 'trialing' | 'past_due' | 'cancelled' | 'incomplete';
  jobs_used: number;
  jobs_limit: number;
  connected_accounts_used: number;
  connected_accounts_limit: number;
  platforms_per_job: number;
  period_start: string;
  resets_at: string;
}

export interface DashboardStats {
  discovery_jobs: number;
  profiles_found: number;
  profiles_confirmed: number;
  profiles_pending_review: number;
  active_consents: number;
  connected_accounts: number;
  reports_ready: number;
}

export interface SecuritySummary {
  email_verified: boolean;
  mfa_enabled: boolean;
  active_sessions: number;
  last_login_at: string | null;
}

export interface RecentJob {
  id: string;
  subject_name: string;
  status: JobStatus;
  platforms: Platform[];
  created_at: string;
  completed_at: string | null;
  profiles_found: number;
}

export interface ActivityItem {
  id: string;
  action: string;
  created_at: string;
  ip_address: string | null;
}

export interface DashboardOverview {
  user: User;
  plan: PlanUsage;
  stats: DashboardStats;
  security: SecuritySummary;
  recent_jobs: RecentJob[];
  recent_activity: ActivityItem[];
}

// --------------------------------------------------------------------- discovery
export type StepStatus = 'pending' | 'completed' | 'unavailable' | 'failed' | 'retrying';
export type OwnershipStatus = 'VERIFIED' | 'STRONG_CROSS_LINK' | 'USER_CONFIRMED' | 'UNCONFIRMED' | 'UNAVAILABLE';
export type IntegrationStatus = 'available' | 'requires_approval' | 'not_configured' | 'degraded' | 'disabled';

export interface DiscoveryJobSummary {
  id: string;
  status: JobStatus;
  subject_name: string;
  platforms: Platform[];
  website_url: string | null;
  profiles_found: number;
  created_at: string;
  started_at: string | null;
  completed_at: string | null;
  cancelled_at: string | null;
}

export interface JobStep {
  /** `website` or a platform id. */
  key: string;
  label: string;
  status: StepStatus;
  found: number;
  message: string | null;
  notes: string[];
}

export interface JobEvent {
  id: string;
  event_type: string;
  level: 'info' | 'warning' | 'error';
  message: string;
  created_at: string;
}

export interface DiscoveryJobDetail extends DiscoveryJobSummary {
  consent_id: string;
  usernames: string[];
  error: string | null;
  steps: JobStep[];
  events: JobEvent[];
}

export interface DiscoveryCreatePayload {
  consent_id: string;
  platforms: Platform[];
  usernames: string[];
  website_url: string | null;
  idempotency_key: string;
}

export interface ProfileEvidence {
  evidence_type: string;
  source_url: string | null;
  description: string;
  created_at: string;
}

export type ProfileDecision = 'pending' | 'confirmed' | 'rejected';

export interface DiscoveredProfile {
  id: string;
  platform: Platform;
  username: string | null;
  profile_url: string;
  display_name: string | null;
  ownership_status: OwnershipStatus;
  confirmation_status: ProfileDecision;
  /** When the user confirmed or rejected it. */
  confirmed_at: string | null;
  evidence: ProfileEvidence[];
  created_at: string;
}

export interface Integration {
  platform: Platform | 'website';
  display_name: string;
  status: IntegrationStatus;
  reason: string;
  lookup_available: boolean;
  supports_oauth: boolean;
  supports_public_lookup: boolean;
  link_detection: boolean;
  docs_url: string | null;
  /** Official sign-in is configured for this platform. */
  connect_available: boolean;
  /** Exactly what connecting reads, shown before the user connects. */
  connect_reads: string | null;
  connect_note: string | null;
}

export type ConnectedAccountStatus = 'active' | 'expired' | 'revoked' | 'disconnected';

/** An account connected through official sign-in. Tokens never leave the server. */
export interface ConnectedAccount {
  id: string;
  platform: Platform;
  username: string | null;
  display_name: string | null;
  profile_url: string | null;
  links: string[];
  scopes: string[];
  status: ConnectedAccountStatus;
  created_at: string;
  updated_at: string;
}

export interface ConnectStart {
  authorization_url: string;
}
