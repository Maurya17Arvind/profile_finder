import { Routes } from '@angular/router';

import { authGuard } from './core/guards/auth.guards';

export const routes: Routes = [
  {
    path: '',
    pathMatch: 'full',
    loadComponent: () => import('./features/landing/landing').then((m) => m.Landing),
    title: 'ProfileFinder AI — Find your own public profiles, with consent',
  },
  {
    path: 'legal',
    loadChildren: () => import('./features/landing/legal.routes').then((m) => m.LEGAL_ROUTES),
  },
  {
    path: 'auth',
    loadChildren: () => import('./features/authentication/auth.routes').then((m) => m.AUTH_ROUTES),
  },
  {
    path: 'app',
    canActivate: [authGuard],
    loadComponent: () => import('./layout/main-layout/main-layout').then((m) => m.MainLayout),
    children: [
      { path: '', pathMatch: 'full', redirectTo: 'dashboard' },
      {
        path: 'dashboard',
        loadComponent: () => import('./features/dashboard/dashboard').then((m) => m.Dashboard),
        title: 'Dashboard · ProfileFinder AI',
      },
      {
        path: 'discovery',
        loadChildren: () => import('./features/discovery/discovery.routes').then((m) => m.DISCOVERY_ROUTES),
      },
      {
        path: 'integrations',
        loadComponent: () => import('./features/integrations/integrations').then((m) => m.Integrations),
        title: 'Integrations · ProfileFinder AI',
      },
      {
        path: 'consent',
        loadChildren: () => import('./features/consent/consent.routes').then((m) => m.CONSENT_ROUTES),
      },
      {
        path: 'settings',
        loadChildren: () => import('./features/settings/settings.routes').then((m) => m.SETTINGS_ROUTES),
      },
    ],
  },
  {
    path: '**',
    loadComponent: () => import('./shared/components/not-found').then((m) => m.NotFound),
    title: 'Page not found · ProfileFinder AI',
  },
];

