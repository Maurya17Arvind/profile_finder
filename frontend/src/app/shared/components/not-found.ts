import { Component } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { RouterLink } from '@angular/router';

import { Logo } from './logo';

@Component({
  selector: 'app-not-found',
  imports: [Logo, MatButtonModule, RouterLink],
  template: `
    <main class="grid min-h-screen place-items-center px-6">
      <div class="text-center">
        <app-logo />
        <p class="mt-10 text-sm font-semibold text-indigo-600">404</p>
        <h1 class="mt-2 text-3xl font-bold tracking-tight">Page not found</h1>
        <p class="mt-3 text-slate-600">The page you're looking for doesn't exist or has moved.</p>
        <a mat-flat-button routerLink="/" class="mt-8">Back to home</a>
      </div>
    </main>
  `,
})
export class NotFound {}
