import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

import { environment } from '../../../environments/environment';
import { ConnectStart, ConnectedAccount, MessageResponse, Platform } from '../models/api.models';

/** Accounts connected through each platform's official sign-in. */
@Injectable({ providedIn: 'root' })
export class OAuthService {
  private readonly http = inject(HttpClient);
  private readonly api = `${environment.apiUrl}/oauth`;

  accounts(): Observable<ConnectedAccount[]> {
    return this.http.get<ConnectedAccount[]>(`${this.api}/accounts`);
  }

  /** Returns the platform's sign-in URL; the browser must then navigate to it. */
  connect(platform: Platform): Observable<ConnectStart> {
    return this.http.post<ConnectStart>(`${this.api}/${platform}/connect`, {});
  }

  disconnect(platform: Platform): Observable<MessageResponse> {
    return this.http.delete<MessageResponse>(`${this.api}/${platform}/disconnect`);
  }
}

/** Messages for `?oauth_error=` codes. Unknown codes fall back to a generic message. */
export const OAUTH_ERROR_MESSAGE: Record<string, string> = {
  denied: 'You cancelled the sign-in, so nothing was connected.',
  invalid_state: 'The sign-in link expired or was already used. Please start again.',
  exchange_failed: 'The platform did not accept the sign-in. Please try again.',
  identity_failed: 'Signed in, but the platform did not return your account details.',
  provider_unreachable: 'The platform could not be reached. Please try again later.',
  no_channel: 'That Google account has no YouTube channel, so there was nothing to connect.',
  not_configured: 'Connecting this platform is not available yet.',
  limit_reached: 'Your plan’s connected-account limit has been reached.',
};

export function oauthErrorMessage(code: string): string {
  return OAUTH_ERROR_MESSAGE[code] ?? 'The account could not be connected. Please try again.';
}
