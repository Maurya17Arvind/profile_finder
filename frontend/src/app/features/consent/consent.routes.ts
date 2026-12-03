import { Routes } from '@angular/router';

export const CONSENT_ROUTES: Routes = [
  {
    path: '',
    loadComponent: () => import('./consent-list').then((m) => m.ConsentList),
    title: 'Consent · ProfileFinder AI',
  },
  {
    path: 'new',
    loadComponent: () => import('./grant-consent').then((m) => m.GrantConsent),
    title: 'Grant consent · ProfileFinder AI',
  },
];
