import { JobStatus, OwnershipStatus, StepStatus } from '../../core/models/api.models';

export interface StatusMeta {
  label: string;
  /** Tailwind classes for a status pill. */
  cls: string;
}

export const JOB_STATUS: Record<JobStatus, StatusMeta> = {
  queued: { label: 'Queued', cls: 'bg-slate-100 text-slate-700' },
  running: { label: 'Running', cls: 'bg-brand-100 text-brand-800' },
  completed: { label: 'Completed', cls: 'bg-emerald-50 text-emerald-800' },
  partially_completed: { label: 'Partial', cls: 'bg-amber-50 text-amber-800' },
  failed: { label: 'Failed', cls: 'bg-red-50 text-red-800' },
  cancelled: { label: 'Cancelled', cls: 'bg-slate-100 text-slate-600' },
};

export const STEP_STATUS: Record<StepStatus, StatusMeta> = {
  pending: { label: 'Waiting', cls: 'text-slate-500' },
  completed: { label: 'Checked', cls: 'text-emerald-700' },
  unavailable: { label: 'Not available', cls: 'text-slate-500' },
  failed: { label: 'Failed', cls: 'text-red-700' },
  retrying: { label: 'Retrying', cls: 'text-amber-700' },
};

export interface OwnershipMeta extends StatusMeta {
  /** Plain-language reason, shown next to every result. */
  explanation: string;
}

/** The evidence categories from the product spec. No scores, no names, nothing visual. */
export const OWNERSHIP: Record<OwnershipStatus, OwnershipMeta> = {
  VERIFIED: {
    label: 'Verified',
    cls: 'bg-emerald-50 text-emerald-800 ring-emerald-200',
    explanation: 'You signed in to this account through the platform (OAuth).',
  },
  STRONG_CROSS_LINK: {
    label: 'Strong cross-link',
    cls: 'bg-brand-50 text-brand-800 ring-brand-200',
    explanation: 'Your own website or a verified account links directly to it, or it and your website link to each other.',
  },
  USER_CONFIRMED: {
    label: 'Confirmed by you',
    cls: 'bg-emerald-50 text-emerald-800 ring-emerald-200',
    explanation: 'You reviewed it and confirmed it is yours.',
  },
  UNCONFIRMED: {
    label: 'Unconfirmed',
    cls: 'bg-amber-50 text-amber-800 ring-amber-200',
    explanation: 'The evidence is not enough to say it is yours.',
  },
  UNAVAILABLE: {
    label: 'Unavailable',
    cls: 'bg-slate-100 text-slate-600 ring-slate-200',
    explanation: 'The platform does not provide the approved access needed to check it.',
  },
};

export function isActive(status: JobStatus): boolean {
  return status === 'queued' || status === 'running';
}

/** Splits free text ("@jane, jane_doe  janedoe") into unique usernames, keeping the first spelling. */
export function parseUsernames(text: string, max = 10): string[] {
  const seen = new Map<string, string>();
  for (const raw of text.split(/[\s,;]+/)) {
    const name = raw.trim();
    if (!name) continue;
    const key = name.replace(/^@/, '').toLowerCase();
    if (!seen.has(key)) seen.set(key, name);
  }
  return [...seen.values()].slice(0, max);
}

export const USERNAME_PATTERN = /^@?[A-Za-z0-9._-]{1,100}$/;

/** Hostname for display ("https://www.jane.dev/about" -> "jane.dev"). */
export function displayHost(url: string | null | undefined): string {
  if (!url) return '';
  try {
    return new URL(url).hostname.replace(/^www\./, '');
  } catch {
    return url;
  }
}

/** Evidence that decides ownership on its own (mirrors the API's verification rules). */
const STRONG_EVIDENCE = new Set(['oauth_connection', 'website_link', 'verified_account_link', 'reciprocal_link']);

/** Supporting evidence (a matching username, a one-way link back…) is shown, but not as proof. */
export function isStrongEvidence(type: string): boolean {
  return STRONG_EVIDENCE.has(type);
}
