import { DatePipe } from '@angular/common';
import { Component, computed, inject, input, signal } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { MatDialog } from '@angular/material/dialog';
import {
  LucideBadgeCheck,
  LucideExternalLink,
  LucideInfo,
  LucideLink,
  LucidePlug,
  LucideUnplug,
} from '@lucide/angular';
import { forkJoin } from 'rxjs';

import { ConnectedAccount, Integration, IntegrationStatus, Platform } from '../../core/models/api.models';
import { PLATFORM_BY_ID } from '../../core/models/platforms';
import { parseApiError } from '../../core/services/api-error';
import { DiscoveryService } from '../../core/services/discovery.service';
import { OAuthService, oauthErrorMessage } from '../../core/services/oauth.service';
import { Alert } from '../../shared/components/alert';
import { confirmAction } from '../../shared/components/confirm-dialog';
import { displayHost } from '../../shared/utils/jobs';

export const INTEGRATION_STATUS: Record<IntegrationStatus, { label: string; tone: string }> = {
  available: { label: 'Available', tone: 'bg-emerald-50 text-emerald-800' },
  requires_approval: { label: 'Awaiting platform approval', tone: 'bg-amber-50 text-amber-800' },
  not_configured: { label: 'Not configured', tone: 'bg-slate-100 text-slate-700' },
  degraded: { label: 'Degraded', tone: 'bg-amber-50 text-amber-800' },
  disabled: { label: 'Disabled', tone: 'bg-slate-100 text-slate-700' },
};

const WEBSITE_META = { label: 'Your website', monogram: 'www', badge: 'bg-brand-50 text-brand-700' };

@Component({
  selector: 'app-integrations',
  imports: [DatePipe, MatButtonModule, Alert, LucideBadgeCheck, LucideExternalLink, LucideInfo, LucideLink, LucidePlug, LucideUnplug],
  templateUrl: './integrations.html',
})
export class Integrations {
  private readonly discovery = inject(DiscoveryService);
  private readonly oauth = inject(OAuthService);
  private readonly dialog = inject(MatDialog);

  /** Set by the OAuth callback redirect. */
  readonly connected = input<string>();
  readonly oauth_error = input<string>();
  readonly platform = input<string>();

  protected readonly integrations = signal<Integration[] | null>(null);
  protected readonly accounts = signal<ConnectedAccount[]>([]);
  protected readonly error = signal<string | null>(null);
  protected readonly notice = signal<string | null>(null);
  /** The platform whose connect/disconnect is in flight. */
  protected readonly busy = signal<string | null>(null);
  /** Hides the callback notice once the user acts again. */
  private readonly dismissed = signal(false);

  protected readonly statusMeta = INTEGRATION_STATUS;
  protected readonly displayHost = displayHost;

  protected readonly connectedPlatforms = computed(() => new Set(this.accounts().map((a) => a.platform)));

  protected readonly callbackNotice = computed(() => {
    if (this.dismissed()) return null;
    const ok = this.connected();
    if (ok) return { tone: 'success' as const, text: `${this.label(ok)} connected. It will be used as verified evidence in your discoveries.` };
    const code = this.oauth_error();
    if (code) {
      const p = this.platform();
      return { tone: 'error' as const, text: `${p ? this.label(p) + ': ' : ''}${oauthErrorMessage(code)}` };
    }
    return null;
  });

  constructor() {
    this.load();
  }

  protected load(): void {
    this.error.set(null);
    forkJoin({ integrations: this.discovery.integrations(), accounts: this.oauth.accounts() }).subscribe({
      next: ({ integrations, accounts }) => {
        this.integrations.set(integrations);
        this.accounts.set(accounts);
      },
      error: (err) => this.error.set(parseApiError(err).message),
    });
  }

  protected meta(platform: string) {
    return PLATFORM_BY_ID[platform as Platform] ?? WEBSITE_META;
  }

  protected label(platform: string): string {
    return this.meta(platform).label;
  }

  protected connect(platform: Platform): void {
    this.reset(platform);
    this.oauth.connect(platform).subscribe({
      // Full navigation: the platform's own sign-in page, then back to our callback.
      next: ({ authorization_url }) => window.location.assign(authorization_url),
      error: (err) => {
        this.busy.set(null);
        this.error.set(parseApiError(err).message);
      },
    });
  }

  protected disconnect(account: ConnectedAccount): void {
    const label = this.label(account.platform);
    confirmAction(this.dialog, {
      title: `Disconnect ${label}?`,
      message:
        `Access is revoked at ${label} and the stored account and its tokens are deleted. ` +
        'Profiles already found stay in your discoveries until you delete them.',
      confirmLabel: 'Disconnect',
      danger: true,
    }).subscribe((ok) => {
      if (!ok) return;
      this.reset(account.platform);
      this.oauth.disconnect(account.platform).subscribe({
        next: (r) => {
          this.busy.set(null);
          this.notice.set(r.message);
          this.load();
        },
        error: (err) => {
          this.busy.set(null);
          this.error.set(parseApiError(err).message);
        },
      });
    });
  }

  private reset(platform: string): void {
    this.dismissed.set(true);
    this.notice.set(null);
    this.error.set(null);
    this.busy.set(platform);
  }
}
