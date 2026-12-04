import { DatePipe } from '@angular/common';
import { Component, DestroyRef, OnInit, computed, inject, input, signal } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { MatDialog } from '@angular/material/dialog';
import { MatProgressSpinnerModule } from '@angular/material/progress-spinner';
import { Router, RouterLink } from '@angular/router';
import {
  LucideChevronDown,
  LucideCircleCheck,
  LucideCircleDashed,
  LucideCircleMinus,
  LucideCircleStop,
  LucideCircleX,
  LucideExternalLink,
  LucideGlobe,
  LucideRotateCw,
  LucideScanSearch,
  LucideTrash2,
  LucideUndo2,
  LucideUserCheck,
  LucideUserX,
} from '@lucide/angular';

import { DiscoveredProfile, DiscoveryJobDetail, OwnershipStatus } from '../../core/models/api.models';
import { PLATFORM_BY_ID } from '../../core/models/platforms';
import { parseApiError } from '../../core/services/api-error';
import { DiscoveryService, ProfileAction } from '../../core/services/discovery.service';
import { Alert } from '../../shared/components/alert';
import { confirmAction } from '../../shared/components/confirm-dialog';
import { JOB_STATUS, OWNERSHIP, STEP_STATUS, displayHost, isActive, isStrongEvidence } from '../../shared/utils/jobs';

const POLL_MS = 2000;
const OWNERSHIP_ORDER: OwnershipStatus[] = ['VERIFIED', 'USER_CONFIRMED', 'STRONG_CROSS_LINK', 'UNCONFIRMED', 'UNAVAILABLE'];

@Component({
  selector: 'app-job-detail',
  imports: [
    DatePipe,
    RouterLink,
    MatButtonModule,
    MatProgressSpinnerModule,
    Alert,
    LucideChevronDown,
    LucideCircleCheck,
    LucideCircleDashed,
    LucideCircleMinus,
    LucideCircleStop,
    LucideCircleX,
    LucideExternalLink,
    LucideGlobe,
    LucideRotateCw,
    LucideScanSearch,
    LucideTrash2,
    LucideUndo2,
    LucideUserCheck,
    LucideUserX,
  ],
  templateUrl: './job-detail.html',
})
export class JobDetail implements OnInit {
  private readonly discovery = inject(DiscoveryService);
  private readonly dialog = inject(MatDialog);
  private readonly router = inject(Router);

  /** Route parameter. */
  readonly id = input.required<string>();

  protected readonly job = signal<DiscoveryJobDetail | null>(null);
  protected readonly profiles = signal<DiscoveredProfile[] | null>(null);
  protected readonly error = signal<string | null>(null);
  protected readonly actionError = signal<string | null>(null);
  protected readonly busy = signal(false);
  /** Id of the profile whose confirm / reject / undo request is in flight. */
  protected readonly deciding = signal<string | null>(null);
  /** A failed review decision, shown on the profile it was about. */
  protected readonly reviewError = signal<{ id: string; message: string } | null>(null);
  /** Screen-reader announcement after a review decision. */
  protected readonly announcement = signal('');

  protected readonly jobStatus = JOB_STATUS;
  protected readonly stepStatus = STEP_STATUS;
  protected readonly ownership = OWNERSHIP;
  protected readonly isStrong = isStrongEvidence;
  protected readonly platform = PLATFORM_BY_ID;
  protected readonly host = displayHost;

  protected readonly active = computed(() => {
    const j = this.job();
    return j ? isActive(j.status) : false;
  });
  protected readonly sortedProfiles = computed(() =>
    (this.profiles() ?? []).filter((p) => p.confirmation_status !== 'rejected').sort(
      (a, b) =>
        OWNERSHIP_ORDER.indexOf(a.ownership_status) - OWNERSHIP_ORDER.indexOf(b.ownership_status) ||
        a.platform.localeCompare(b.platform),
    ),
  );
  /** Results the user marked as not theirs: kept (and undoable) but out of the main list. */
  protected readonly rejectedProfiles = computed(() =>
    (this.profiles() ?? []).filter((p) => p.confirmation_status === 'rejected'),
  );
  protected readonly unavailableSteps = computed(() => (this.job()?.steps ?? []).filter((s) => s.status === 'unavailable'));

  private timer: ReturnType<typeof setTimeout> | null = null;
  private profilesFor = -1;

  constructor() {
    inject(DestroyRef).onDestroy(() => this.stopPolling());
  }

  ngOnInit(): void {
    this.load();
  }

  protected load(): void {
    this.stopPolling();
    this.discovery.get(this.id()).subscribe({
      next: (job) => {
        this.error.set(null);
        this.job.set(job);
        // Refresh results when new ones appear, and once more when the job ends (classification).
        const key = job.profiles_found * 10 + (isActive(job.status) ? 0 : 1);
        if (key !== this.profilesFor) {
          this.profilesFor = key;
          this.loadProfiles();
        }
        if (isActive(job.status)) this.timer = setTimeout(() => this.load(), POLL_MS);
      },
      error: (err) => {
        const parsed = parseApiError(err);
        this.error.set(parsed.message);
        // Keep polling through brief network errors while the job is running.
        if (parsed.status !== 404 && this.active()) this.timer = setTimeout(() => this.load(), POLL_MS * 3);
      },
    });
  }

  private loadProfiles(): void {
    this.discovery.profiles(this.id()).subscribe({
      next: (p) => this.profiles.set(p),
      error: (err) => this.error.set(parseApiError(err).message),
    });
  }

  private stopPolling(): void {
    if (this.timer) clearTimeout(this.timer);
    this.timer = null;
  }

  protected name(p: DiscoveredProfile): string {
    return p.display_name || p.username || p.profile_url;
  }

  protected decide(profile: DiscoveredProfile, action: ProfileAction): void {
    if (this.deciding()) return;
    this.deciding.set(profile.id);
    this.reviewError.set(null);
    this.discovery.decide(profile.id, action).subscribe({
      next: (updated) => {
        this.deciding.set(null);
        this.profiles.update((list) => (list ?? []).map((p) => (p.id === updated.id ? updated : p)));
        const name = this.name(profile);
        this.announcement.set(
          action === 'confirm'
            ? `${name} confirmed as your account.`
            : action === 'reject'
              ? `${name} marked as not yours and moved to the end of the list.`
              : `Review of ${name} undone.`,
        );
      },
      error: (err) => {
        this.deciding.set(null);
        this.reviewError.set({ id: profile.id, message: parseApiError(err).message });
      },
    });
  }

  protected cancel(): void {
    confirmAction(this.dialog, {
      title: 'Stop this discovery?',
      message: 'Sources not checked yet will be skipped. Profiles found so far are kept.',
      confirmLabel: 'Stop discovery',
      danger: true,
    }).subscribe((ok) => {
      if (!ok) return;
      this.busy.set(true);
      this.actionError.set(null);
      this.discovery.cancel(this.id()).subscribe({
        next: (job) => {
          this.busy.set(false);
          this.job.set(job);
          this.stopPolling();
        },
        error: (err) => {
          this.busy.set(false);
          this.actionError.set(parseApiError(err).message);
          this.load();
        },
      });
    });
  }

  protected remove(): void {
    confirmAction(this.dialog, {
      title: 'Delete this discovery?',
      message: 'The discovery, every profile it found and all evidence are permanently deleted.',
      confirmLabel: 'Delete permanently',
      danger: true,
    }).subscribe((ok) => {
      if (!ok) return;
      this.busy.set(true);
      this.actionError.set(null);
      this.stopPolling();
      this.discovery.delete(this.id()).subscribe({
        next: () => this.router.navigate(['/app/discovery'], { queryParams: { deleted: 1 } }),
        error: (err) => {
          this.busy.set(false);
          this.actionError.set(parseApiError(err).message);
        },
      });
    });
  }
}
