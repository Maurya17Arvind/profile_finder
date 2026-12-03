import { describe, expect, it } from 'vitest';

import { activityMeta } from './activity';
import { compactNumber, describeUserAgent, timeAgo } from './format';

describe('format helpers', () => {
  const now = new Date('2026-12-03T12:00:00Z');

  it('timeAgo is relative for recent times', () => {
    expect(timeAgo(null, now)).toBe('—');
    expect(timeAgo('2026-12-03T11:59:50Z', now)).toBe('just now');
    expect(timeAgo('2026-12-03T11:55:00Z', now)).toBe('5 min ago');
    expect(timeAgo('2026-12-03T09:00:00Z', now)).toBe('3 h ago');
    expect(timeAgo('2026-12-02T12:00:00Z', now)).toBe('yesterday');
    expect(timeAgo('2026-11-29T12:00:00Z', now)).toBe('4 days ago');
  });

  it('compactNumber abbreviates large values only', () => {
    expect(compactNumber(1284)).toMatch(/1.?284/);
    expect(compactNumber(12_900)).toMatch(/12\.9K/i);
  });

  it('describeUserAgent never echoes the raw string', () => {
    expect(describeUserAgent(null)).toBe('Unknown device');
    expect(
      describeUserAgent('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0 Safari/537.36 Edg/131.0'),
    ).toBe('Edge on Windows');
    expect(describeUserAgent('Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) Safari/604.1')).toBe('Safari on iOS');
    expect(describeUserAgent('python-httpx/0.27')).toBe('API client');
  });

  it('activityMeta labels known actions and falls back for unknown ones', () => {
    expect(activityMeta('auth.mfa_enabled').tone).toBe('good');
    expect(activityMeta('auth.login_failed').tone).toBe('warn');
    expect(activityMeta('something.new').label).toBe('something.new');
  });
});
