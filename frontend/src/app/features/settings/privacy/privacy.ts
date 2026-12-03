import { DatePipe } from '@angular/common';
import { Component, computed, inject, signal } from '@angular/core';
import { NonNullableFormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatCheckboxModule } from '@angular/material/checkbox';
import { MatDialog } from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatProgressSpinnerModule } from '@angular/material/progress-spinner';
import { RouterLink } from '@angular/router';
import { LucideArrowRight, LucideShieldCheck, LucideTrash } from '@lucide/angular';
import { forkJoin } from 'rxjs';

import { AuthService } from '../../../core/auth/auth.service';
import { DeletionRequest, DeletionScope } from '../../../core/models/api.models';
import { parseApiError } from '../../../core/services/api-error';
import { PrivacyService } from '../../../core/services/privacy.service';
import { Alert } from '../../../shared/components/alert';
import { confirmAction } from '../../../shared/components/confirm-dialog';

interface DataAction {
  scope: Exclude<DeletionScope, 'account'>;
  title: string;
  description: string;
  confirm: string;
}

export const SCOPE_LABEL: Record<DeletionScope, string> = {
  discovery_data: 'Discovery data',
  all_personal_data: 'All personal data',
  account: 'Account',
};

@Component({
  selector: 'app-privacy-settings',
  imports: [
    DatePipe,
    ReactiveFormsModule,
    RouterLink,
    MatButtonModule,
    MatCheckboxModule,
    MatFormFieldModule,
    MatInputModule,
    MatProgressSpinnerModule,
    Alert,
    LucideArrowRight,
    LucideShieldCheck,
    LucideTrash,
  ],
  templateUrl: './privacy.html',
})
export class PrivacySettings {
  private readonly privacy = inject(PrivacyService);
  private readonly auth = inject(AuthService);
  private readonly dialog = inject(MatDialog);
  private readonly fb = inject(NonNullableFormBuilder);

  protected readonly scopeLabel = SCOPE_LABEL;
  protected readonly activeConsents = signal<number | null>(null);
  protected readonly requests = signal<DeletionRequest[] | null>(null);
  protected readonly loadError = signal<string | null>(null);
  protected readonly busy = signal<DeletionScope | null>(null);
  protected readonly notice = signal<string | null>(null);
  protected readonly actionError = signal<string | null>(null);

  protected readonly actions: DataAction[] = [
    {
      scope: 'discovery_data',
      title: 'Delete discovery data',
      description: 'Removes every discovery job with its found profiles, evidence, reports and uploaded files. Active consents are revoked first.',
      confirm:
        'All discovery jobs, discovered profiles, evidence, reports and uploaded files will be permanently deleted, and your active consents revoked. This cannot be undone.',
    },
    {
      scope: 'all_personal_data',
      title: 'Delete all personal data',
      description: 'Everything above plus connected platform accounts and their access tokens. Your account stays open and you stay signed in.',
      confirm:
        'All discovery data, uploads and connected platform accounts will be permanently deleted, and your active consents revoked. Your account will remain open. This cannot be undone.',
    },
  ];

  // ------------------------------------------------------------------ account deletion
  protected readonly deleteOpen = signal(false);
  protected readonly deleteError = signal<string | null>(null);
  protected readonly deleteForm = this.fb.group({
    password: ['', Validators.required],
    reason: ['', Validators.maxLength(1000)],
    understand: [false, Validators.requiredTrue],
  });
  protected readonly accountEmail = computed(() => this.auth.user()?.email ?? '');

  constructor() {
    this.load();
  }

  protected load(): void {
    this.loadError.set(null);
    forkJoin({ consent: this.privacy.consent(), requests: this.privacy.deletionRequests() }).subscribe({
      next: ({ consent, requests }) => {
        this.activeConsents.set(consent.active.length);
        this.requests.set(requests);
      },
      error: (err) => this.loadError.set(parseApiError(err).message),
    });
  }

  protected runAction(action: DataAction): void {
    this.notice.set(null);
    this.actionError.set(null);
    confirmAction(this.dialog, {
      title: `${action.title}?`,
      message: action.confirm,
      confirmLabel: 'Delete permanently',
      danger: true,
    }).subscribe((ok) => {
      if (!ok) return;
      this.busy.set(action.scope);
      this.privacy.requestDeletion(action.scope).subscribe({
        next: (req) => {
          this.busy.set(null);
          this.notice.set(
            req.status === 'completed'
              ? `${action.title.replace('Delete', 'Deleted')} — ${this.summary(req)}.`
              : 'Your deletion request was recorded but some files could not be removed yet. We will retry automatically.',
          );
          this.load();
        },
        error: (err) => {
          this.busy.set(null);
          this.actionError.set(parseApiError(err).message);
        },
      });
    });
  }

  protected deleteAccount(): void {
    this.deleteError.set(null);
    if (this.deleteForm.invalid) {
      this.deleteForm.markAllAsTouched();
      return;
    }
    const { password, reason } = this.deleteForm.getRawValue();
    this.busy.set('account');
    this.privacy.requestDeletion('account', password, reason).subscribe({
      next: () => this.auth.endSession('account-deleted'),
      error: (err) => {
        const parsed = parseApiError(err);
        this.busy.set(null);
        if (parsed.code === 'invalid_password') {
          this.deleteForm.controls.password.setErrors({ server: parsed.message });
        } else {
          this.deleteError.set(parsed.message);
        }
      },
    });
  }

  protected summary(req: DeletionRequest): string {
    const d = req.details as Record<string, number | undefined>;
    const parts = [
      `${d['jobs_deleted'] ?? 0} jobs`,
      ...(d['connected_accounts_deleted'] !== undefined ? [`${d['connected_accounts_deleted']} connected accounts`] : []),
      `${d['files_deleted'] ?? 0} files`,
    ];
    return parts.join(', ');
  }

  protected statusClass(status: DeletionRequest['status']): string {
    return {
      pending: 'bg-slate-100 text-slate-700',
      processing: 'bg-brand-100 text-brand-800',
      completed: 'bg-emerald-50 text-emerald-800',
      failed: 'bg-red-50 text-red-800',
    }[status];
  }
}
