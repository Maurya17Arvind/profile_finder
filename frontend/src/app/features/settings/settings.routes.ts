import { Routes } from '@angular/router';

export const SETTINGS_ROUTES: Routes = [
  {
    path: '',
    loadComponent: () => import('./settings-shell').then((m) => m.SettingsShell),
    children: [
      { path: '', pathMatch: 'full', redirectTo: 'profile' },
      {
        path: 'profile',
        loadComponent: () => import('./profile').then((m) => m.ProfileSettings),
        title: 'Profile · Settings · ProfileFinder AI',
      },
      {
        path: 'security',
        loadComponent: () => import('./security/security').then((m) => m.SecuritySettings),
        title: 'Security · Settings · ProfileFinder AI',
      },
      {
        path: 'privacy',
        loadComponent: () => import('./privacy/privacy').then((m) => m.PrivacySettings),
        title: 'Privacy & data · Settings · ProfileFinder AI',
      },
    ],
  },
];
