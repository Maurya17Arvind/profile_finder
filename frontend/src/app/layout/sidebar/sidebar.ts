import { Component, inject, output } from '@angular/core';
import { RouterLink, RouterLinkActive } from '@angular/router';
import {
  LucideCreditCard,
  LucideDynamicIcon,
  LucideFileText,
  LucideGauge,
  type LucideIcon,
  LucideLayoutDashboard,
  LucidePlug,
  LucideScanSearch,
  LucideSettings,
  LucideShieldCheck,
  LucideUsers,
} from '@lucide/angular';

import { AuthService } from '../../core/auth/auth.service';
import { Logo } from '../../shared/components/logo';

interface NavItem {
  label: string;
  path: string;
  icon: LucideIcon;
  /** Features from later phases are listed but marked so nothing looks deceptively ready. */
  soon?: boolean;
}

@Component({
  selector: 'app-sidebar',
  imports: [RouterLink, RouterLinkActive, Logo, LucideDynamicIcon],
  template: `
    <div class="flex h-full flex-col bg-white">
      <div class="flex h-16 items-center border-b border-slate-100 px-5">
        <app-logo link="/app/dashboard" />
      </div>
      <nav class="flex-1 space-y-1 overflow-y-auto px-3 py-4" aria-label="Application">
        @for (item of items; track item.path) {
          @if (item.soon) {
            <div
              aria-disabled="true"
              title="Coming in a later release"
              class="flex cursor-not-allowed items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium text-slate-400"
            >
              <svg [lucideIcon]="item.icon" class="h-5 w-5 shrink-0"></svg>
              <span class="flex-1">{{ item.label }}</span>
              <span class="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-semibold uppercase text-slate-500">Soon</span>
            </div>
          } @else {
            <a
              [routerLink]="item.path"
              routerLinkActive="!bg-indigo-50 !text-indigo-700"
              #rla="routerLinkActive"
              [attr.aria-current]="rla.isActive ? 'page' : null"
              (click)="navigate.emit()"
              class="flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium text-slate-600 transition hover:bg-slate-50 hover:text-slate-900"
            >
              <svg [lucideIcon]="item.icon" class="h-5 w-5 shrink-0"></svg>
              <span class="flex-1">{{ item.label }}</span>
            </a>
          }
        }
        @if (auth.isAdmin()) {
          <p class="px-3 pb-2 pt-6 text-xs font-semibold uppercase tracking-wide text-slate-400">Administration</p>
          <div aria-disabled="true" class="flex cursor-not-allowed items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium text-slate-400">
            <svg [lucideIcon]="adminIcon" class="h-5 w-5"></svg>
            <span class="flex-1">Admin</span>
            <span class="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-semibold uppercase text-slate-500">Soon</span>
          </div>
        }
      </nav>
      <div class="m-3 rounded-xl bg-gradient-to-br from-indigo-50 to-blue-50 p-4 text-xs text-slate-600">
        <p class="font-semibold text-slate-800">Privacy first</p>
        <p class="mt-1">No facial recognition. Consent can be revoked at any time.</p>
      </div>
    </div>
  `,
})
export class Sidebar {
  protected readonly auth = inject(AuthService);
  readonly navigate = output<void>();
  protected readonly adminIcon: LucideIcon = LucideGauge;

  protected readonly items: NavItem[] = [
    { label: 'Dashboard', path: '/app/dashboard', icon: LucideLayoutDashboard },
    { label: 'Consent', path: '/app/consent', icon: LucideShieldCheck },
    { label: 'Discovery', path: '/app/discovery', icon: LucideScanSearch, soon: true },
    { label: 'Reports', path: '/app/reports', icon: LucideFileText, soon: true },
    { label: 'Integrations', path: '/app/integrations', icon: LucidePlug, soon: true },
    { label: 'Subscription', path: '/app/subscription', icon: LucideCreditCard, soon: true },
    { label: 'Team', path: '/app/team', icon: LucideUsers, soon: true },
    { label: 'Settings', path: '/app/settings', icon: LucideSettings },
  ];
}
