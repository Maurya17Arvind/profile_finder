import { OAUTH_ERROR_MESSAGE, oauthErrorMessage } from './oauth.service';

describe('oauthErrorMessage', () => {
  it('explains every error code the callback can return', () => {
    for (const code of ['denied', 'invalid_state', 'exchange_failed', 'identity_failed', 'provider_unreachable', 'no_channel', 'not_configured', 'limit_reached']) {
      expect(OAUTH_ERROR_MESSAGE[code]).toBeTruthy();
    }
  });

  it('falls back to a generic message without echoing the unknown code', () => {
    const msg = oauthErrorMessage('<script>');
    expect(msg).not.toContain('<script>');
    expect(msg).toContain('could not be connected');
  });
});
