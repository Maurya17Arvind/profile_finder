import { HttpErrorResponse, HttpInterceptorFn, HttpRequest } from '@angular/common/http';
import { inject } from '@angular/core';
import { Router } from '@angular/router';
import { catchError, switchMap, throwError } from 'rxjs';

import { environment } from '../../../environments/environment';
import { AuthService } from '../auth/auth.service';

const NO_REFRESH = [
  '/auth/login',
  '/auth/refresh',
  '/auth/logout',
  '/auth/register',
  '/auth/login/mfa',
  '/auth/email-change/confirm',
];

function withAuth(req: HttpRequest<unknown>, token: string | null): HttpRequest<unknown> {
  return req.clone({
    withCredentials: true,
    setHeaders: {
      // Required by the API for cookie-authenticated endpoints (CSRF defence).
      'X-Requested-With': 'XMLHttpRequest',
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
  });
}

/**
 * Attaches the access token to API calls and transparently refreshes it once on 401.
 * Non-API requests pass through untouched so the token never leaks to third parties.
 */
export const authInterceptor: HttpInterceptorFn = (req, next) => {
  if (!req.url.startsWith(environment.apiUrl)) {
    return next(req);
  }
  const auth = inject(AuthService);
  const router = inject(Router);

  return next(withAuth(req, auth.token())).pipe(
    catchError((err: unknown) => {
      const canRefresh =
        err instanceof HttpErrorResponse && err.status === 401 && !NO_REFRESH.some((p) => req.url.includes(p));
      if (!canRefresh) {
        return throwError(() => err);
      }
      return auth.refresh().pipe(
        switchMap((token) => next(withAuth(req, token))),
        catchError((refreshErr) => {
          auth.clear();
          void router.navigate(['/auth/login'], { queryParams: { returnUrl: router.url, expired: 1 } });
          return throwError(() => refreshErr);
        }),
      );
    }),
  );
};
