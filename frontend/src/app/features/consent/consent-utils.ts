import { ConsentRecord, SubjectRelationship } from '../../core/models/api.models';

export type GrantStatus = 'active' | 'revoked' | 'expired';

export const RELATIONSHIP_LABEL: Record<SubjectRelationship, string> = {
  self: 'My own profiles',
  authorized_subject: 'Authorised by the subject',
};

export const CONSENT_TYPE_LABEL: Record<ConsentRecord['consent_type'], string> = {
  terms: 'Terms of Service',
  privacy_policy: 'Privacy Policy',
  discovery: 'Discovery consent',
};

/** Whole days from now until `iso` (negative once passed). */
export function daysUntil(iso: string, now: Date = new Date()): number {
  return Math.ceil((new Date(iso).getTime() - now.getTime()) / 86_400_000);
}

/**
 * Status of a discovery grant, derived from the append-only ledger: a later `revoked`
 * record pointing at it wins, otherwise it is expired once `expires_at` has passed.
 */
export function grantStatus(grant: ConsentRecord, history: ConsentRecord[], now: Date = new Date()): GrantStatus {
  if (history.some((r) => r.action === 'revoked' && r.revokes_id === grant.id)) return 'revoked';
  if (grant.expires_at && new Date(grant.expires_at).getTime() <= now.getTime()) return 'expired';
  return 'active';
}
