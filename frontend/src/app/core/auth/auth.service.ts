import { HttpClient } from '@angular/common/http';
import { Injectable, computed, inject, signal } from '@angular/core';
import { Router } from '@angular/router';
import { Observable, catchError, finalize, map, of, shareReplay, switchMap, tap, throwError } from 'rxjs';

import { environment } from '../../../environments/environment';
import { AuthResponse, MessageResponse, MfaSetup, RegisterPayload, SessionInfo, User } from '../models/api.models';

export type LoginOutcome = { kind: 'authenticated'; user: User } | { kind: 'mfa'; mfaToken: string };

/**
 * Holds the session in memory only. The access token is never written to localStorage
 * (XSS-resistant); the long-lived refresh token lives in an HttpOnly cookie the browser
 * sends to /api/v1/auth only.
 */
@Injectable({ providedIn: 'root' })
export class AuthService {
  private readonly http = inject(HttpClient);
  private readonly router = inject(Router);
  private readonly base = `${environment.apiUrl}/auth`;

  private readonly _user = signal<User | null>(null);
  private accessToken: string | null = null;
  private refreshInFlight$: Observable<string> | null = null;

  readonly user = this._user.asReadonly();
  readonly isAuthenticated = computed(() => this._user() !== null);
  readonly isAdmin = computed(() => this._user()?.role === 'admin');
  readonly initials = computed(() => {
    const name = this._user()?.full_name ?? '';
    return name
      .split(' ')
      .filter(Boolean)
      .slice(0, 2)
      .map((p) => p[0]!.toUpperCase())
      .join('');
  });

  token(): string | null {
    return this.accessToken;
  }

  /** Called once at start-up: restore the session from the refresh cookie if present. */
  restoreSession(): Observable<boolean> {
    return this.refresh().pipe(
      map(() => true),
      catchError(() => of(false)),
    );
  }

  login(email: string, password: string): Observable<LoginOutcome> {
    return this.http.post<AuthResponse>(`${this.base}/login`, { email, password }).pipe(map((r) => this.handleAuth(r)));
  }

  loginWithMfa(mfaToken: string, code: string): Observable<LoginOutcome> {
    return this.http
      .post<AuthResponse>(`${this.base}/login/mfa`, { mfa_token: mfaToken, code })
      .pipe(map((r) => this.handleAuth(r)));
  }

  register(payload: RegisterPayload): Observable<MessageResponse> {
    return this.http.post<MessageResponse>(`${this.base}/register`, payload);
  }

  verifyEmail(token: string): Observable<MessageResponse> {
    return this.http.post<MessageResponse>(`${this.base}/verify-email`, { token });
  }

  resendVerification(email: string): Observable<MessageResponse> {
    return this.http.post<MessageResponse>(`${this.base}/resend-verification`, { email });
  }

  forgotPassword(email: string): Observable<MessageResponse> {
    return this.http.post<MessageResponse>(`${this.base}/forgot-password`, { email });
  }

  resetPassword(token: string, password: string, confirmPassword: string): Observable<MessageResponse> {
    return this.http.post<MessageResponse>(`${this.base}/reset-password`, {
      token,
      password,
      confirm_password: confirmPassword,
    });
  }

  /** Rotate the refresh cookie and obtain a new access token. Concurrent callers share one request. */
  refresh(): Observable<string> {
    if (!this.refreshInFlight$) {
      this.refreshInFlight$ = this.http.post<AuthResponse>(`${this.base}/refresh`, {}).pipe(
        map((r) => {
          this.handleAuth(r);
          return r.access_token!;
        }),
        catchError((err) => {
          this.clear();
          return throwError(() => err);
        }),
        finalize(() => (this.refreshInFlight$ = null)),
        shareReplay(1),
      );
    }
    return this.refreshInFlight$;
  }

  reloadUser(): Observable<User> {
    return this.http.get<User>(`${this.base}/me`).pipe(tap((u) => this._user.set(u)));
  }

  // ------------------------------------------------------------------- account settings
  updateProfile(fullName: string): Observable<User> {
    return this.http.patch<User>(`${this.base}/me`, { full_name: fullName }).pipe(tap((u) => this._user.set(u)));
  }

  /** Sends a confirmation link to the new address; nothing changes until it is opened. */
  requestEmailChange(newEmail: string, password: string): Observable<MessageResponse> {
    return this.http.post<MessageResponse>(`${this.base}/email-change`, { new_email: newEmail, password });
  }

  /** Called from the link in the e-mail. Ends every session on success. */
  confirmEmailChange(token: string): Observable<MessageResponse> {
    return this.http.post<MessageResponse>(`${this.base}/email-change/confirm`, { token });
  }

  /** The server revokes every session on success; callers must send the user to sign in again. */
  changePassword(currentPassword: string, newPassword: string): Observable<MessageResponse> {
    return this.http.post<MessageResponse>(`${this.base}/change-password`, {
      current_password: currentPassword,
      new_password: newPassword,
    });
  }

  sessions(): Observable<SessionInfo[]> {
    return this.http.get<SessionInfo[]>(`${this.base}/sessions`);
  }

  revokeSession(id: string): Observable<MessageResponse> {
    return this.http.delete<MessageResponse>(`${this.base}/sessions/${encodeURIComponent(id)}`);
  }

  logoutEverywhere(): Observable<MessageResponse> {
    return this.http.post<MessageResponse>(`${this.base}/logout-all`, {});
  }

  mfaSetup(): Observable<MfaSetup> {
    return this.http.post<MfaSetup>(`${this.base}/mfa/setup`, {});
  }

  mfaEnable(code: string): Observable<User> {
    return this.http.post<MessageResponse>(`${this.base}/mfa/enable`, { code }).pipe(switchMap(() => this.reloadUser()));
  }

  mfaDisable(password: string, code: string): Observable<User> {
    return this.http
      .post<MessageResponse>(`${this.base}/mfa/disable`, { password, code })
      .pipe(switchMap(() => this.reloadUser()));
  }

  /** Drop the local session after the server invalidated it, and explain why on the sign-in page. */
  endSession(reason: 'password-changed' | 'signed-out-all' | 'account-deleted' | 'device-signed-out'): void {
    this.clear();
    void this.router.navigate(['/auth/login'], { queryParams: { reason } });
  }

  logout(): void {
    this.http
      .post<MessageResponse>(`${this.base}/logout`, {})
      .pipe(catchError(() => of(null)))
      .subscribe(() => {
        this.clear();
        void this.router.navigate(['/auth/login']);
      });
  }

  /** Local sign-out after the server has already invalidated the session. */
  clear(): void {
    this.accessToken = null;
    this._user.set(null);
  }

  private handleAuth(r: AuthResponse): LoginOutcome {
    if (r.mfa_required && r.mfa_token) {
      return { kind: 'mfa', mfaToken: r.mfa_token };
    }
    this.accessToken = r.access_token;
    this._user.set(r.user);
    return { kind: 'authenticated', user: r.user! };
  }
}
