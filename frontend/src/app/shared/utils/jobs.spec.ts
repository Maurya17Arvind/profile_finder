import { USERNAME_PATTERN, displayHost, isActive, isStrongEvidence, parseUsernames } from './jobs';

describe('job utils', () => {
  it('parses usernames, dedupes case- and @-insensitively, keeps first spelling', () => {
    expect(parseUsernames(' @Jane, jane  jane_doe;JANE_DOE\nx.y ')).toEqual(['@Jane', 'jane_doe', 'x.y']);
    expect(parseUsernames('')).toEqual([]);
    expect(parseUsernames('a b c d', 2)).toEqual(['a', 'b']);
  });

  it('validates usernames like the API', () => {
    expect(USERNAME_PATTERN.test('@jane.doe-1_')).toBe(true);
    expect(USERNAME_PATTERN.test('jane doe')).toBe(false);
    expect(USERNAME_PATTERN.test('jane!')).toBe(false);
  });

  it('knows which jobs are still active', () => {
    expect(isActive('queued')).toBe(true);
    expect(isActive('running')).toBe(true);
    expect(isActive('partially_completed')).toBe(false);
  });

  it('shows a readable host', () => {
    expect(displayHost('https://www.jane.dev/about')).toBe('jane.dev');
    expect(displayHost(null)).toBe('');
    expect(displayHost('not a url')).toBe('not a url');
  });

  it('treats only proof as strong evidence', () => {
    expect(isStrongEvidence('reciprocal_link')).toBe(true);
    expect(isStrongEvidence('website_link')).toBe(true);
    expect(isStrongEvidence('backlink_to_website')).toBe(false);
    expect(isStrongEvidence('official_api_match')).toBe(false);
    expect(isStrongEvidence('user_supplied_username')).toBe(false);
  });
});
