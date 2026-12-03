import { DatePipe } from '@angular/common';
import { Component, computed, inject, signal } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { RouterLink } from '@angular/router';
import {
  LucideArrowRight,
  LucideBadgeCheck,
  LucideCircle,
  LucideCircleCheck,
  LucideDynamicIcon,
  LucideFileText,
  type LucideIcon,
  LucideMonitorSmartphone,
  LucideRefreshCw,
  LucideScanSearch,
  LucideShieldCheck,
  LucideShieldOff,
  LucideUserCheck,
} from '@lucide/angular';

import { AuthService } from '../../core/auth/auth.service';
import { DashboardOverview, JobStatus } from '../../core/models/api.models';
import { PLATFORM_BY_ID } from '../../core/models/platforms';
import { AccountService } from '../../core/services/account.service';
import { parseApiError } from '../../core/services/api-error';
import { Alert } from '../../shared/components/alert';
import { Meter } from '../../shared/components/meter';
import { activityMeta } from '../../shared/utils/activity';
import { compactNumber, timeAgo } from '../../shared/utils/format';

interface StatTile {
  label: string;
  value: number;
  hint: string;
  icon: LucideIcon;
}

interface ChecklistStep {
  label: string;
  detail: string;
  done: boolean;
  link?: string;
  /** Steps that depend on later releases are shown but not actionable. */
  soon?: boolean;
}

const JOB_STATUS: Record<JobStatus, { label: string; cls: string }> = {
  queued: { label: 'Queued', cls: 'bg-slate-100 text-slate-700' },
  running: { label: 'Running', cls: 'bg-brand-100 text-brand-800' },
  completed: { label: 'Completed', cls: 'bg-emerald-50 text-emerald-800' },
  partially_completed: { label: 'Partial', cls: 'bg-amber-50 text-amber-800' },
  failed: { label: 'Failed', cls: 'bg-red-50 text-red-800' },
  cancelled: { label: 'Cancelled', cls: 'bg-slate-100 text-slate-600' },
};

@Component({
  selector: 'app-dashboard',
  imports: [
    DatePipe,
    RouterLink,
    MatButtonModule,
    Alert,
    Meter,
    LucideArrowRight,
    LucideBadgeCheck,
    LucideCircle,
    LucideCircleCheck,
    LucideDynamicIcon,
    LucideMonitorSmartphone,
    LucideRefreshCw,
    LucideShieldCheck,
    LucideShieldOff,
  ],
  templateUrl: './dashboard.html',
})
export class Dashboard {
  private readonly account = inject(AccountService);
  protected readonly auth = inject(AuthService);

  protected readonly data = signal<DashboardOverview | null>(null);
  protected readonly loading = signal(true);
  protected readonly error = signal<string | null>(null);

  protected readonly timeAgo = timeAgo;
  protected readonly activityMeta = activityMeta;
  protected readonly jobStatus = JOB_STATUS;
  protected readonly platform = PLATFORM_BY_ID;
  protected readonly emptyIcon: LucideIcon = LucideScanSearch;

  protected readonly greeting = computed(() => {
    const h = new Date().getHours();
    const first = (this.data()?.user.full_name ?? this.auth.user()?.full_name ?? '').split(' ')[0];
    const part = h < 12 ? 'Good morning' : h < 18 ? 'Good afternoon' : 'Good evening';
    return first ? `${part}, ${first}` : part;
  });

  protected readonly tiles = computed<StatTile[]>(() => {
    const s = this.data()?.stats;
    if (!s) return [];
    return [
      { label: 'Discovery jobs', value: s.discovery_jobs, hint: 'All time', icon: LucideScanSearch },
      { label: 'Profiles found', value: s.profiles_found, hint: `${s.profiles_pending_review} awaiting your review`, icon: LucideFileText },
      { label: 'Confirmed as yours', value: s.profiles_confirmed, hint: 'Verified or confirmed by you', icon: LucideUserCheck },
      { label: 'Active consents', value: s.active_consents, hint: 'Revocable at any time', icon: LucideShieldCheck },
    ];
  });

  protected readonly checklist = computed<ChecklistStep[]>(() => {
    const d = this.data();
    if (!d) return [];
    return [
      { label: 'Verify your e-mail address', detail: 'Confirms you own this account.', done: d.security.email_verified },
      {
        label: 'Turn on two-factor authentication',
        detail: 'Protects your account with an authenticator app.',
        done: d.security.mfa_enabled,
        link: '/app/settings/security',
      },
      {
        label: 'Grant discovery consent',
        detail: 'Choose which platforms may be searched — for yourself or someone who authorised you.',
        done: d.stats.active_consents > 0 || d.stats.discovery_jobs > 0,
        link: '/app/consent',
      },
      {
        label: 'Run your first discovery',
        detail: 'Searches official APIs and public cross-links only.',
        done: d.stats.discovery_jobs > 0,
        soon: true,
      },
    ];
  });

  protected readonly checklistDone = computed(() => this.checklist().filter((s) => s.done).length);

  constructor() {
    this.load();
  }

  protected load(): void {
    this.loading.set(true);
    this.error.set(null);
    this.account.overview().subscribe({
      next: (d) => {
        this.data.set(d);
        this.loading.set(false);
      },
      error: (err) => {
        this.error.set(parseApiError(err).message);
        this.loading.set(false);
      },
    });
  }

  protected compact(n: number): string {
    return compactNumber(n);
  }
}
