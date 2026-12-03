import { DatePipe } from '@angular/common';
import { Component, computed, inject, input, signal } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { MatDialog } from '@angular/material/dialog';
import { RouterLink } from '@angular/router';
import {
  LucideCamera,
  LucideCameraOff,
  LucideChevronDown,
  LucideCircleCheck,
  LucideClock,
  LucideFileText,
  LucidePlus,
  LucideShieldCheck,
  LucideShieldOff,
} from '@lucide/angular';

import { ConsentOverview, ConsentRecord } from '../../core/models/api.models';
import { PLATFORM_BY_ID } from '../../core/models/platforms';
import { parseApiError } from '../../core/services/api-error';
import { PrivacyService } from '../../core/services/privacy.service';
import { Alert } from '../../shared/components/alert';
import { CONSENT_TYPE_LABEL, GrantStatus, RELATIONSHIP_LABEL, daysUntil, grantStatus } from './consent-utils';
import { RevokeConsentDialog, RevokeDialogData, RevokeDialogResult } from './revoke-dialog';

/** Consents expiring within this many days are highlighted. */
const EXPIRY_WARNING_DAYS = 14;

@Component({
  selector: 'app-consent-list',
  imports: [
    DatePipe,
    RouterLink,
    MatButtonModule,
    Alert,
    LucideCamera,
    LucideCameraOff,
    LucideChevronDown,
    LucideCircleCheck,
    LucideClock,
    LucideFileText,
    LucidePlus,
    LucideShieldCheck,
    LucideShieldOff,
  ],
  templateUrl: './consent-list.html',
})
export class ConsentList {
  private readonly privacy = inject(PrivacyService);
  private readonly dialog = inject(MatDialog);

  /** `?granted=1` after the grant form succeeds. */
  readonly granted = input<string>();

  protected readonly data = signal<ConsentOverview | null>(null);
  protected readonly error = signal<string | null>(null);
  protected readonly notice = signal<string | null>(null);
  protected readonly busy = signal(false);

  protected readonly platform = PLATFORM_BY_ID;
  protected readonly relationshipLabel = RELATIONSHIP_LABEL;
  protected readonly typeLabel = CONSENT_TYPE_LABEL;
  protected readonly warnDays = EXPIRY_WARNING_DAYS;
  protected readonly daysUntil = daysUntil;

  protected readonly active = computed(() => this.data()?.active ?? []);
  protected readonly history = computed(() => this.data()?.history ?? []);

  constructor() {
    this.load();
  }

  protected load(): void {
    this.error.set(null);
    this.privacy.consent().subscribe({
      next: (d) => this.data.set(d),
      error: (err) => this.error.set(parseApiError(err).message),
    });
  }

  protected status(record: ConsentRecord): GrantStatus {
    return grantStatus(record, this.history());
  }

  protected revoke(consent: ConsentRecord | null): void {
    this.notice.set(null);
    const data: RevokeDialogData = { subject: consent?.subject_name ?? null, count: this.active().length };
    this.dialog
      .open<RevokeConsentDialog, RevokeDialogData, RevokeDialogResult>(RevokeConsentDialog, { data, width: '520px' })
      .afterClosed()
      .subscribe((result) => {
        if (!result) return;
        this.busy.set(true);
        this.privacy.revokeConsent(consent?.id ?? null, result.deleteData, result.reason).subscribe({
          next: (r) => {
            this.busy.set(false);
            const n = r.revoked_consent_ids.length;
            const parts = [`${n} ${n === 1 ? 'consent' : 'consents'} revoked`];
            if (r.cancelled_job_ids.length) parts.push(`${r.cancelled_job_ids.length} discoveries cancelled`);
            if (r.deletion_request_id) parts.push('gathered data deleted');
            this.notice.set(parts.join(' · ') + '.');
            this.load();
          },
          error: (err) => {
            this.busy.set(false);
            this.error.set(parseApiError(err).message);
          },
        });
      });
  }
}
