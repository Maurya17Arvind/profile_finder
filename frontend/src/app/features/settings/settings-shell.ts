import { Component } from '@angular/core';
import { RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';
import { LucideDatabase, LucideDynamicIcon, type LucideIcon, LucideLock, LucideUser } from '@lucide/angular';

interface Tab {
  label: string;
  path: string;
  icon: LucideIcon;
}

@Component({
  selector: 'app-settings-shell',
  imports: [RouterLink, RouterLinkActive, RouterOutlet, LucideDynamicIcon],
  template: `
    <div class="mx-auto max-w-4xl">
      <header>
        <h1 class="text-2xl font-bold tracking-tight text-slate-900">Settings</h1>
        <p class="mt-1 text-sm text-slate-600">Manage your profile, sign-in security and personal data.</p>
      </header>

      <nav class="mt-6 flex gap-1 overflow-x-auto border-b border-slate-200" aria-label="Settings sections">
        @for (tab of tabs; track tab.path) {
          <a
            [routerLink]="tab.path"
            routerLinkActive="!border-brand-600 !text-brand-800"
            #rla="routerLinkActive"
            [attr.aria-current]="rla.isActive ? 'page' : null"
            class="-mb-px flex shrink-0 items-center gap-2 border-b-2 border-transparent px-4 py-2.5 text-sm font-medium text-slate-600 transition hover:text-slate-900"
          >
            <svg [lucideIcon]="tab.icon" class="h-4 w-4"></svg>
            {{ tab.label }}
          </a>
        }
      </nav>

      <div class="mt-6">
        <router-outlet />
      </div>
    </div>
  `,
})
export class SettingsShell {
  protected readonly tabs: Tab[] = [
    { label: 'Profile', path: 'profile', icon: LucideUser },
    { label: 'Security', path: 'security', icon: LucideLock },
    { label: 'Privacy & data', path: 'privacy', icon: LucideDatabase },
  ];
}
