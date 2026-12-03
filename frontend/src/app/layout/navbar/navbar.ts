import { Component, inject, output } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { MatMenuModule } from '@angular/material/menu';
import { RouterLink } from '@angular/router';
import { LucideLogOut, LucideMenu, LucideSettings, LucideShieldCheck } from '@lucide/angular';

import { AuthService } from '../../core/auth/auth.service';

@Component({
  selector: 'app-navbar',
  imports: [MatButtonModule, MatMenuModule, RouterLink, LucideLogOut, LucideMenu, LucideSettings, LucideShieldCheck],
  template: `
    <header class="sticky top-0 z-30 flex h-16 items-center gap-3 border-b border-slate-200 bg-white/90 px-4 backdrop-blur sm:px-6">
      <button
        type="button"
        class="rounded-lg p-2 text-slate-600 hover:bg-slate-100 lg:hidden"
        (click)="toggleSidebar.emit()"
        aria-label="Open navigation"
      >
        <svg lucideMenu class="h-5 w-5"></svg>
      </button>
      <div class="flex-1"></div>
      @if (auth.user(); as user) {
        <button
          type="button"
          [matMenuTriggerFor]="menu"
          class="flex items-center gap-3 rounded-full py-1 pl-1 pr-3 transition hover:bg-slate-100"
          aria-label="Account menu"
        >
          <span class="grid h-8 w-8 place-items-center rounded-full bg-gradient-to-br from-blue-500 to-indigo-600 text-xs font-semibold text-white">
            {{ auth.initials() }}
          </span>
          <span class="hidden text-left sm:block">
            <span class="block text-sm font-medium leading-4 text-slate-900">{{ user.full_name }}</span>
            <span class="block text-xs text-slate-500">{{ user.email }}</span>
          </span>
        </button>
        <mat-menu #menu="matMenu" xPosition="before">
          <a mat-menu-item routerLink="/app/settings"><svg lucideSettings class="mr-3 inline h-4 w-4"></svg>Settings</a>
          <a mat-menu-item routerLink="/app/consent"><svg lucideShieldCheck class="mr-3 inline h-4 w-4"></svg>Consent</a>
          <button mat-menu-item type="button" (click)="auth.logout()">
            <svg lucideLogOut class="mr-3 inline h-4 w-4"></svg>Sign out
          </button>
        </mat-menu>
      }
    </header>
  `,
})
export class Navbar {
  protected readonly auth = inject(AuthService);
  readonly toggleSidebar = output<void>();
}
