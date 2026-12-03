import { Component, inject } from '@angular/core';

import { AuthService } from '../../core/auth/auth.service';

/** Placeholder shell; the data-driven dashboard is delivered in Task 05. */
@Component({
  selector: 'app-dashboard',
  template: `
    <h1 class="text-2xl font-bold tracking-tight text-slate-900">Welcome, {{ auth.user()?.full_name }}</h1>
    <p class="mt-2 text-slate-600">Your dashboard is being prepared.</p>
  `,
})
export class Dashboard {
  protected readonly auth = inject(AuthService);
}
