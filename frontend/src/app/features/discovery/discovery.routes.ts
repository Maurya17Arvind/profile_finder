import { Routes } from '@angular/router';

export const DISCOVERY_ROUTES: Routes = [
  {
    path: '',
    loadComponent: () => import('./discovery-list').then((m) => m.DiscoveryList),
    title: 'Discovery · ProfileFinder AI',
  },
  {
    path: 'new',
    loadComponent: () => import('./new-discovery').then((m) => m.NewDiscovery),
    title: 'New discovery · ProfileFinder AI',
  },
  {
    path: ':id',
    loadComponent: () => import('./job-detail').then((m) => m.JobDetail),
    title: 'Discovery results · ProfileFinder AI',
  },
];
