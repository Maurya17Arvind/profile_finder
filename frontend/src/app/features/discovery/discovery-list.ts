import { DatePipe } from '@angular/common';
import { Component, DestroyRef, computed, inject, input, signal } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { MatProgressSpinnerModule } from '@angular/material/progress-spinner';
import { RouterLink } from '@angular/router';
import { LucideChevronRight, LucidePlus, LucideScanSearch } from '@lucide/angular';

import { DiscoveryJobSummary } from '../../core/models/api.models';
import { PLATFORM_BY_ID } from '../../core/models/platforms';
import { parseApiError } from '../../core/services/api-error';
import { DiscoveryService } from '../../core/services/discovery.service';
import { Alert } from '../../shared/components/alert';
import { timeAgo } from '../../shared/utils/format';
import { JOB_STATUS, displayHost, isActive } from '../../shared/utils/jobs';

const POLL_MS = 3000;

@Component({
  selector: 'app-discovery-list',
  imports: [DatePipe, RouterLink, MatButtonModule, MatProgressSpinnerModule, Alert, LucideChevronRight, LucidePlus, LucideScanSearch],
  template: `
    <div class="mx-auto max-w-5xl">
      <header class="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 class="text-2xl font-bold tracking-tight text-slate-900">Discovery</h1>
          <p class="mt-1 max-w-2xl text-sm text-slate-600">
            Find the public profiles that belong to you, using only sources you provide and official platform access.
            Every result shows its evidence.
          </p>
        </div>
        <a mat-flat-button routerLink="/app/discovery/new" class="shrink-0">
          <svg lucidePlus class="mr-1 inline h-4 w-4"></svg> New discovery
        </a>
      </header>

      <div class="mt-6 space-y-3">
        @if (deleted()) { <app-alert tone="success">The discovery and its results were deleted.</app-alert> }
        @if (error(); as e) {
          <app-alert tone="error">
            {{ e }} <button type="button" class="ml-1 font-semibold underline" (click)="load()">Try again</button>
          </app-alert>
        }
      </div>

      @if (jobs() === null && !error()) {
        <div class="pf-card mt-6 h-48 animate-pulse" aria-busy="true"></div>
      } @else if (jobs()?.length === 0) {
        <div class="pf-card mt-6 flex flex-col items-center px-6 py-12 text-center">
          <span class="grid h-12 w-12 place-items-center rounded-full bg-brand-50 text-brand-700">
            <svg lucideScanSearch class="h-6 w-6"></svg>
          </span>
          <p class="mt-3 text-sm font-medium text-slate-900">No discoveries yet</p>
          <p class="mt-1 max-w-md text-sm text-slate-500">
            Start with your website: we read that one page and list the profiles it links to, under your consent.
          </p>
          <a mat-flat-button routerLink="/app/discovery/new" class="mt-5">Start a discovery</a>
        </div>
      } @else if (jobs(); as list) {
        <ul class="pf-card mt-6 divide-y divide-slate-100">
          @for (job of list; track job.id) {
            <li>
              <a [routerLink]="['/app/discovery', job.id]" class="flex flex-wrap items-center gap-3 px-5 py-4 hover:bg-slate-50 focus-visible:bg-slate-50">
                <div class="min-w-0 flex-1">
                  <p class="truncate text-sm font-semibold text-slate-900">{{ job.subject_name }}</p>
                  <p class="text-xs text-slate-500" [title]="job.created_at | date: 'medium'">
                    {{ timeAgo(job.created_at) }}
                    @if (job.website_url) { · {{ host(job.website_url) }} }
                    · {{ job.profiles_found }} {{ job.profiles_found === 1 ? 'profile' : 'profiles' }}
                  </p>
                </div>
                <div class="flex -space-x-1" aria-hidden="true">
                  @for (p of job.platforms.slice(0, 6); track p) {
                    <span class="grid h-6 w-6 place-items-center rounded-full text-[10px] font-bold ring-2 ring-white" [class]="platform[p]?.badge">{{ platform[p]?.monogram }}</span>
                  }
                </div>
                <span class="inline-flex items-center gap-1.5 rounded-full px-2 py-0.5 text-xs font-medium" [class]="jobStatus[job.status].cls">
                  @if (active(job)) { <mat-spinner diameter="10" /> }
                  {{ jobStatus[job.status].label }}
                </span>
                <svg lucideChevronRight class="h-4 w-4 text-slate-400"></svg>
              </a>
            </li>
          }
        </ul>
      }
    </div>
  `,
})
export class DiscoveryList {
  private readonly discovery = inject(DiscoveryService);

  /** `?deleted=1` after deleting a discovery. */
  readonly deleted = input<string>();

  protected readonly jobs = signal<DiscoveryJobSummary[] | null>(null);
  protected readonly error = signal<string | null>(null);
  protected readonly jobStatus = JOB_STATUS;
  protected readonly platform = PLATFORM_BY_ID;
  protected readonly timeAgo = timeAgo;
  protected readonly host = displayHost;
  protected readonly anyActive = computed(() => (this.jobs() ?? []).some((j) => isActive(j.status)));

  private timer: ReturnType<typeof setTimeout> | null = null;

  constructor() {
    inject(DestroyRef).onDestroy(() => this.timer && clearTimeout(this.timer));
    this.load();
  }

  protected active(job: DiscoveryJobSummary): boolean {
    return isActive(job.status);
  }

  protected load(): void {
    if (this.timer) clearTimeout(this.timer);
    this.discovery.list().subscribe({
      next: (jobs) => {
        this.error.set(null);
        this.jobs.set(jobs);
        if (this.anyActive()) this.timer = setTimeout(() => this.load(), POLL_MS);
      },
      error: (err) => this.error.set(parseApiError(err).message),
    });
  }
}
