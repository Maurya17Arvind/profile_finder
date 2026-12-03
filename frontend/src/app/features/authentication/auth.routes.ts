import { Routes } from '@angular/router';

import { guestGuard } from '../../core/guards/auth.guards';
import { AuthLayout } from '../../layout/auth-layout/auth-layout';

export const AUTH_ROUTES: Routes = [
  {
    path: '',
    component: AuthLayout,
    children: [
      { path: '', pathMatch: 'full', redirectTo: 'login' },
      {
        path: 'login',
        canActivate: [guestGuard],
        loadComponent: () => import('./login/login').then((m) => m.Login),
        title: 'Sign in · ProfileFinder AI',
      },
      {
        path: 'register',
        canActivate: [guestGuard],
        loadComponent: () => import('./register/register').then((m) => m.Register),
        title: 'Create account · ProfileFinder AI',
      },
      {
        path: 'verify-email',
        loadComponent: () => import('./verify-email/verify-email').then((m) => m.VerifyEmail),
        title: 'Verify e-mail · ProfileFinder AI',
      },
      {
        path: 'confirm-email-change',
        loadComponent: () =>
          import('./confirm-email-change/confirm-email-change').then((m) => m.ConfirmEmailChange),
        title: 'Confirm new e-mail · ProfileFinder AI',
      },
      {
        path: 'forgot-password',
        loadComponent: () => import('./forgot-password/forgot-password').then((m) => m.ForgotPassword),
        title: 'Forgot password · ProfileFinder AI',
      },
      {
        path: 'reset-password',
        loadComponent: () => import('./reset-password/reset-password').then((m) => m.ResetPassword),
        title: 'Reset password · ProfileFinder AI',
      },
    ],
  },
];
