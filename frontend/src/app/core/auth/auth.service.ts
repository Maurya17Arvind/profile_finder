import { HttpClient } from '@angular/common/http';
import { Injectable, computed, inject, signal } from '@angular/core';
import { Router } from '@angular/router';
import { Observable, catchError, finalize, map, of, shareReplay, tap, throwError } from 'rxjs';

import { environment } from '../../../environments/environment';
import { AuthResponse, MessageResponse, RegisterPayload, User } from '../models/api.models';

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
