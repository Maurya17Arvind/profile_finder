import { describe, expect, it } from 'vitest';

import { ConsentRecord } from '../../core/models/api.models';
import { daysUntil, grantStatus } from './consent-utils';

function rec(partial: Partial<ConsentRecord>): ConsentRecord {
  return {
    id: 'g1',
    consent_type: 'discovery',
    action: 'granted',
    revokes_id: null,
    policy_version: '1.0',
    subject_relationship: 'self',
    subject_name: 'Alice',
    scope: { platforms: ['youtube'] },
    statement: '…',
    created_at: '2026-12-01T00:00:00Z',
    expires_at: '2027-03-01T00:00:00Z',
    ...partial,
  };
}

describe('consent utils', () => {
  const now = new Date('2026-12-03T00:00:00Z');

  it('derives active, revoked and expired grant states from the ledger', () => {
    const grant = rec({});
    expect(grantStatus(grant, [grant], now)).toBe('active');
    const revocation = rec({ id: 'r1', action: 'revoked', revokes_id: 'g1', expires_at: null });
    expect(grantStatus(grant, [revocation, grant], now)).toBe('revoked');
    expect(grantStatus(rec({ expires_at: '2026-12-02T00:00:00Z' }), [], now)).toBe('expired');
  });

  it('counts whole days until a date', () => {
    expect(daysUntil('2026-12-17T00:00:00Z', now)).toBe(14);
    expect(daysUntil('2026-12-03T12:00:00Z', now)).toBe(1);
    expect(daysUntil('2026-12-01T00:00:00Z', now)).toBe(-2);
  });
});
