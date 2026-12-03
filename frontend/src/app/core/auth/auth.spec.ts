import { provideHttpClient, withInterceptors, HttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { Router, UrlTree, provideRouter } from '@angular/router';
import { firstValueFrom } from 'rxjs';

import { authGuard, guestGuard } from '../guards/auth.guards';
import { authInterceptor } from '../interceptors/auth.interceptor';
import { AuthResponse, User } from '../models/api.models';
import { AuthService } from './auth.service';

const USER: User = {
  id: 'u1',
  email: 'alice@example.com',
  full_name: 'Alice Example',
  role: 'user',
  is_email_verified: true,
  mfa_enabled: false,
  created_at: '2026-12-01T00:00:00Z',
  last_login_at: null,
};

function authResponse(token: string): AuthResponse {
  return { access_token: token, token_type: 'bearer', expires_in: 900, user: USER, mfa_required: false, mfa_token: null };
}

describe('AuthService + authInterceptor', () => {
  let auth: AuthService;
  let http: HttpClient;
  let ctrl: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideRouter([]),
        provideHttpClient(withInterceptors([authInterceptor])),
        provideHttpClientTesting(),
      ],
    });
    auth = TestBed.inject(AuthService);
    http = TestBed.inject(HttpClient);
    ctrl = TestBed.inject(HttpTestingController);
  });

  afterEach(() => ctrl.verify());

  it('stores the session in memory after login and exposes the user signal', async () => {
    const result = firstValueFrom(auth.login('alice@example.com', 'pw'));
    const req = ctrl.expectOne('/api/v1/auth/login');
    expect(req.request.withCredentials).toBe(true);
    expect(req.request.headers.get('X-Requested-With')).toBe('XMLHttpRequest');
    req.flush(authResponse('tok-1'));
    expect((await result).kind).toBe('authenticated');
    expect(auth.isAuthenticated()).toBe(true);
    expect(auth.token()).toBe('tok-1');
    expect(auth.initials()).toBe('AE');
    expect(localStorage.length).toBe(0);
  });

  it('returns an MFA challenge without authenticating', async () => {
    const result = firstValueFrom(auth.login('alice@example.com', 'pw'));
    ctrl.expectOne('/api/v1/auth/login').flush({ ...authResponse(''), access_token: null, user: null, mfa_required: true, mfa_token: 'mfa-1' });
    expect(await result).toEqual({ kind: 'mfa', mfaToken: 'mfa-1' });
    expect(auth.isAuthenticated()).toBe(false);
  });

  it('attaches the bearer token to API calls but never to third-party URLs', () => {
    auth.login('a@b.co', 'pw').subscribe();
    ctrl.expectOne('/api/v1/auth/login').flush(authResponse('tok-1'));

    http.get('/api/v1/consent').subscribe();
    expect(ctrl.expectOne('/api/v1/consent').request.headers.get('Authorization')).toBe('Bearer tok-1');

    http.get('https://example.org/data').subscribe();
    const external = ctrl.expectOne('https://example.org/data');
    expect(external.request.headers.has('Authorization')).toBe(false);
    expect(external.request.withCredentials).toBe(false);
    external.flush({});
  });

  it('refreshes once on 401 and retries the original request', async () => {
    auth.login('a@b.co', 'pw').subscribe();
    ctrl.expectOne('/api/v1/auth/login').flush(authResponse('old'));

    const result = firstValueFrom(http.get<{ ok: boolean }>('/api/v1/consent'));
    ctrl.expectOne('/api/v1/consent').flush({}, { status: 401, statusText: 'Unauthorized' });
    ctrl.expectOne('/api/v1/auth/refresh').flush(authResponse('new'));
    const retry = ctrl.expectOne('/api/v1/consent');
    expect(retry.request.headers.get('Authorization')).toBe('Bearer new');
    retry.flush({ ok: true });
    expect(await result).toEqual({ ok: true });
  });

  it('shares a single refresh request between concurrent callers', () => {
    auth.refresh().subscribe();
    auth.refresh().subscribe();
    ctrl.expectOne('/api/v1/auth/refresh').flush(authResponse('t'));
  });

  it('clears the session and redirects to login when refresh fails', async () => {
    const router = TestBed.inject(Router);
    const navigate = vi.spyOn(router, 'navigate').mockResolvedValue(true);
    auth.login('a@b.co', 'pw').subscribe();
    ctrl.expectOne('/api/v1/auth/login').flush(authResponse('old'));

    const result = firstValueFrom(http.get('/api/v1/consent')).catch((e) => e);
    ctrl.expectOne('/api/v1/consent').flush({}, { status: 401, statusText: 'Unauthorized' });
    ctrl.expectOne('/api/v1/auth/refresh').flush({}, { status: 401, statusText: 'Unauthorized' });
    await result;
    expect(auth.isAuthenticated()).toBe(false);
    expect(navigate).toHaveBeenCalledWith(['/auth/login'], expect.anything());
  });

  it('does not try to refresh when the login call itself returns 401', async () => {
    const result = firstValueFrom(auth.login('a@b.co', 'bad')).catch((e) => e.status);
    ctrl.expectOne('/api/v1/auth/login').flush({}, { status: 401, statusText: 'Unauthorized' });
    expect(await result).toBe(401);
    ctrl.expectNone('/api/v1/auth/refresh');
  });

  it('guards: authGuard redirects anonymous users; guestGuard redirects signed-in users', () => {
    const run = (guard: typeof authGuard) =>
      TestBed.runInInjectionContext(() => guard({} as never, { url: '/app/dashboard' } as never));

    const anon = run(authGuard) as UrlTree;
    expect(anon.toString()).toBe('/auth/login?returnUrl=%2Fapp%2Fdashboard');
    expect(run(guestGuard)).toBe(true);

    auth.login('a@b.co', 'pw').subscribe();
    ctrl.expectOne('/api/v1/auth/login').flush(authResponse('t'));
    expect(run(authGuard)).toBe(true);
    expect((run(guestGuard) as UrlTree).toString()).toBe('/app/dashboard');
  });
});
