import { Component } from '@angular/core';
import { RouterOutlet } from '@angular/router';
import { LucideBadgeCheck, LucideBan, LucideShieldCheck } from '@lucide/angular';

import { Logo } from '../../shared/components/logo';

@Component({
  selector: 'app-auth-layout',
  imports: [RouterOutlet, Logo, LucideBadgeCheck, LucideBan, LucideShieldCheck],
  template: `
    <div class="grid min-h-screen lg:grid-cols-2">
      <main class="flex flex-col px-6 py-8 sm:px-10">
        <app-logo />
        <div class="flex flex-1 items-center justify-center py-10">
          <div class="pf-fade-in w-full max-w-md"><router-outlet /></div>
        </div>
      </main>
      <aside class="relative hidden overflow-hidden bg-gradient-to-br from-blue-600 via-indigo-600 to-indigo-800 lg:block" aria-hidden="true">
        <div class="absolute -right-24 -top-24 h-96 w-96 rounded-full bg-white/10 blur-2xl"></div>
        <div class="absolute -bottom-32 -left-16 h-96 w-96 rounded-full bg-indigo-400/20 blur-3xl"></div>
        <div class="relative flex h-full flex-col justify-center px-16 text-white">
          <h2 class="text-3xl font-bold leading-tight">Your profiles.<br />Your consent.<br />Your evidence.</h2>
          <ul class="mt-10 space-y-5 text-indigo-100">
            <li class="flex gap-3"><svg lucideShieldCheck class="h-6 w-6 shrink-0 text-white"></svg>Discovery only runs under consent you can revoke at any time.</li>
            <li class="flex gap-3"><svg lucideBadgeCheck class="h-6 w-6 shrink-0 text-white"></svg>Every result is backed by a verifiable source.</li>
            <li class="flex gap-3"><svg lucideBan class="h-6 w-6 shrink-0 text-white"></svg>No facial recognition. Ever.</li>
          </ul>
        </div>
      </aside>
    </div>
  `,
})
export class AuthLayout {}
