import { inject } from '@angular/core';
import { CanActivateFn, Router } from '@angular/router';

import { AuthService } from '../auth/auth.service';
import { UserRole } from '../models/api.models';

/** Signed-in users only; otherwise redirect to login and come back afterwards. */
export const authGuard: CanActivateFn = (_route, state) => {
  const auth = inject(AuthService);
  if (auth.isAuthenticated()) return true;
  return inject(Router).createUrlTree(['/auth/login'], { queryParams: { returnUrl: state.url } });
};

/** Signed-out users only (login/register pages). */
export const guestGuard: CanActivateFn = () => {
  const auth = inject(AuthService);
  return auth.isAuthenticated() ? inject(Router).createUrlTree(['/app/dashboard']) : true;
};

/** Role-based access. Server-side RBAC remains the real enforcement. */
export function roleGuard(...roles: UserRole[]): CanActivateFn {
  return () => {
    const user = inject(AuthService).user();
    return user && roles.includes(user.role) ? true : inject(Router).createUrlTree(['/app/dashboard']);
  };
}
