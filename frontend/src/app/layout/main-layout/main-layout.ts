import { BreakpointObserver } from '@angular/cdk/layout';
import { Component, computed, inject, signal } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { MatSidenavModule } from '@angular/material/sidenav';
import { RouterOutlet } from '@angular/router';
import { map } from 'rxjs';

import { Navbar } from '../navbar/navbar';
import { Sidebar } from '../sidebar/sidebar';

@Component({
  selector: 'app-main-layout',
  imports: [MatSidenavModule, RouterOutlet, Navbar, Sidebar],
  template: `
    <mat-sidenav-container class="min-h-screen !bg-slate-50">
      <mat-sidenav
        [mode]="isDesktop() ? 'side' : 'over'"
        [opened]="isDesktop() || mobileOpen()"
        (closedStart)="mobileOpen.set(false)"
        class="!w-64 !border-r !border-slate-200"
      >
        <app-sidebar (navigate)="mobileOpen.set(false)" />
      </mat-sidenav>
      <mat-sidenav-content>
        <app-navbar (toggleSidebar)="mobileOpen.set(!mobileOpen())" />
        <main class="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
          <router-outlet />
        </main>
      </mat-sidenav-content>
    </mat-sidenav-container>
  `,
})
export class MainLayout {
  private readonly desktopQuery = toSignal(
    inject(BreakpointObserver)
      .observe('(min-width: 1024px)')
      .pipe(map((r) => r.matches)),
    { initialValue: true },
  );
  protected readonly isDesktop = computed(() => this.desktopQuery());
  protected readonly mobileOpen = signal(false);
}
