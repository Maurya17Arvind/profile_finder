import {
  LucideCircleCheck,
  LucideCircleStop,
  type LucideIcon,
  LucideKeyRound,
  LucideLogIn,
  LucideLogOut,
  LucideMail,
  LucideMonitorSmartphone,
  LucidePencil,
  LucidePlug,
  LucideUnplug,
  LucideScanSearch,
  LucideMailCheck,
  LucideShieldCheck,
  LucideShieldOff,
  LucideShieldX,
  LucideTrash,
  LucideTriangleExclamationPoint,
  LucideUndo2,
  LucideUserCheck,
  LucideUserPlus,
  LucideUserX,
} from '@lucide/angular';

export interface ActivityMeta {
  label: string;
  icon: LucideIcon;
  /** Security-relevant events are highlighted so the owner notices them. */
  tone: 'neutral' | 'good' | 'warn';
}

const ACTIVITY: Record<string, ActivityMeta> = {
  'auth.register': { label: 'Account created', icon: LucideUserPlus, tone: 'neutral' },
  'auth.email_verified': { label: 'E-mail address verified', icon: LucideMailCheck, tone: 'good' },
  'auth.login': { label: 'Signed in', icon: LucideLogIn, tone: 'neutral' },
  'auth.login_failed': { label: 'Failed sign-in attempt', icon: LucideTriangleExclamationPoint, tone: 'warn' },
  'auth.account_locked': { label: 'Account temporarily locked', icon: LucideShieldX, tone: 'warn' },
  'auth.logout_all': { label: 'Signed out of all devices', icon: LucideLogOut, tone: 'neutral' },
  'auth.password_changed': { label: 'Password changed', icon: LucideKeyRound, tone: 'neutral' },
  'auth.password_reset': { label: 'Password reset', icon: LucideKeyRound, tone: 'neutral' },
  'auth.mfa_enabled': { label: 'Two-factor authentication turned on', icon: LucideShieldCheck, tone: 'good' },
  'auth.mfa_disabled': { label: 'Two-factor authentication turned off', icon: LucideShieldOff, tone: 'warn' },
  'auth.refresh_token_reuse': { label: 'Suspicious session reuse — all devices signed out', icon: LucideShieldX, tone: 'warn' },
  'auth.session_revoked': { label: 'A device was signed out', icon: LucideMonitorSmartphone, tone: 'neutral' },
  'account.profile_updated': { label: 'Profile updated', icon: LucidePencil, tone: 'neutral' },
  'account.email_change_requested': { label: 'E-mail change requested', icon: LucideMail, tone: 'warn' },
  'account.email_changed': { label: 'E-mail address changed', icon: LucideMailCheck, tone: 'warn' },
  'consent.granted': { label: 'Discovery consent granted', icon: LucideCircleCheck, tone: 'good' },
  'discovery.job_created': { label: 'Discovery started', icon: LucideScanSearch, tone: 'neutral' },
  'discovery.job_cancelled': { label: 'Discovery stopped', icon: LucideCircleStop, tone: 'neutral' },
  'discovery.job_deleted': { label: 'Discovery deleted', icon: LucideTrash, tone: 'neutral' },
  'consent.revoked': { label: 'Discovery consent revoked', icon: LucideShieldOff, tone: 'neutral' },
  'profile.confirmed': { label: 'Profile confirmed as yours', icon: LucideUserCheck, tone: 'good' },
  'profile.rejected': { label: 'Profile marked as not yours', icon: LucideUserX, tone: 'neutral' },
  'profile.decision_undone': { label: 'Profile review undone', icon: LucideUndo2, tone: 'neutral' },
  'oauth.account_connected': { label: 'Account connected', icon: LucidePlug, tone: 'good' },
  'oauth.account_disconnected': { label: 'Account disconnected', icon: LucideUnplug, tone: 'neutral' },
  'privacy.deletion_requested': { label: 'Data deletion requested', icon: LucideTrash, tone: 'neutral' },
  'privacy.deletion_processed': { label: 'Data deletion completed', icon: LucideTrash, tone: 'neutral' },
};

export function activityMeta(action: string): ActivityMeta {
  return ACTIVITY[action] ?? { label: action, icon: LucideCircleCheck, tone: 'neutral' };
}
