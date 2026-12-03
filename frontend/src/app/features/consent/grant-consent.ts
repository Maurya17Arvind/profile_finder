import { DatePipe } from '@angular/common';
import { Component, computed, inject, signal } from '@angular/core';
import { takeUntilDestroyed, toSignal } from '@angular/core/rxjs-interop';
import { AbstractControl, NonNullableFormBuilder, ReactiveFormsModule, ValidationErrors, Validators } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatCheckboxModule } from '@angular/material/checkbox';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatProgressSpinnerModule } from '@angular/material/progress-spinner';
import { MatSelectModule } from '@angular/material/select';
import { MatSlideToggleModule } from '@angular/material/slide-toggle';
import { Router, RouterLink } from '@angular/router';
import { LucideArrowLeft, LucideCheck, LucideFileText, LucideUser, LucideUserCheck } from '@lucide/angular';
import { catchError, debounceTime, map, of, startWith, switchMap } from 'rxjs';

import { AuthService } from '../../core/auth/auth.service';
import { ConsentDraft, ConsentPreview, Platform, SubjectRelationship } from '../../core/models/api.models';
import { PLATFORMS } from '../../core/models/platforms';
import { parseApiError } from '../../core/services/api-error';
import { PrivacyService } from '../../core/services/privacy.service';
import { Alert } from '../../shared/components/alert';

const atLeastOne = (c: AbstractControl): ValidationErrors | null =>
  Array.isArray(c.value) && c.value.length > 0 ? null : { required: true };

@Component({
  selector: 'app-grant-consent',
  imports: [
    DatePipe,
    ReactiveFormsModule,
    RouterLink,
    MatButtonModule,
    MatCheckboxModule,
    MatFormFieldModule,
    MatInputModule,
    MatProgressSpinnerModule,
    MatSelectModule,
    MatSlideToggleModule,
    Alert,
    LucideArrowLeft,
    LucideCheck,
    LucideFileText,
    LucideUser,
    LucideUserCheck,
  ],
  templateUrl: './grant-consent.html',
})
export class GrantConsent {
  private readonly fb = inject(NonNullableFormBuilder);
  private readonly privacy = inject(PrivacyService);
  private readonly auth = inject(AuthService);
  private readonly router = inject(Router);

  protected readonly platforms = PLATFORMS;
  protected readonly durations = [
    { days: 30, label: '30 days' },
    { days: 90, label: '90 days (recommended)' },
    { days: 180, label: '6 months' },
    { days: 365, label: '1 year (maximum)' },
  ];

  protected readonly form = this.fb.group({
    subject_relationship: ['self' as SubjectRelationship],
    subject_name: [this.auth.user()?.full_name ?? '', [Validators.required, Validators.minLength(2), Validators.maxLength(200)]],
    authorization_reference: ['', Validators.maxLength(500)],
    platforms: [[] as Platform[], atLeastOne],
    allow_photo_analysis: [false],
    expires_in_days: [90],
    confirms_identity_or_authorization: [false, Validators.requiredTrue],
    confirms_lawful_use: [false, Validators.requiredTrue],
  });

  protected readonly submitting = signal(false);
  protected readonly error = signal<string | null>(null);

  private readonly value = toSignal(this.form.valueChanges.pipe(map(() => this.form.getRawValue())), {
    initialValue: this.form.getRawValue(),
  });
  protected readonly relationship = computed(() => this.value().subject_relationship);
  protected readonly selected = computed(() => new Set(this.value().platforms));

  /** Live statement from the API (single source of truth for the wording). */
  protected readonly preview = signal<ConsentPreview | null>(null);
  protected readonly previewLoading = signal(false);

  constructor() {
    const ref = this.form.controls.authorization_reference;
    this.form.controls.subject_relationship.valueChanges.pipe(takeUntilDestroyed()).subscribe((rel) => {
      // Authorised searches must say how the subject authorised them.
      ref.setValidators(rel === 'authorized_subject' ? [Validators.required, Validators.maxLength(500)] : [Validators.maxLength(500)]);
      ref.updateValueAndValidity();
      const name = this.form.controls.subject_name;
      const own = this.auth.user()?.full_name ?? '';
      if (rel === 'authorized_subject' && name.value === own) name.setValue('');
      if (rel === 'self' && !name.value) name.setValue(own);
    });

    // A stale "complete the fields" error is misleading once the user starts fixing them.
    this.form.valueChanges.pipe(takeUntilDestroyed()).subscribe(() => {
      if (!this.submitting()) this.error.set(null);
    });

    this.form.valueChanges
      .pipe(
        startWith(null),
        debounceTime(350),
        map(() => this.draft()),
        switchMap((draft) => {
          if (!draft) return of(null);
          this.previewLoading.set(true);
          return this.privacy.previewConsent(draft).pipe(catchError(() => of(null)));
        }),
        takeUntilDestroyed(),
      )
      .subscribe((p) => {
        this.previewLoading.set(false);
        this.preview.set(p);
      });
  }

  protected toggle(p: Platform): void {
    const ctrl = this.form.controls.platforms;
    const next = ctrl.value.includes(p) ? ctrl.value.filter((x) => x !== p) : [...ctrl.value, p];
    ctrl.setValue(next);
    ctrl.markAsTouched();
  }

  protected selectAll(all: boolean): void {
    this.form.controls.platforms.setValue(all ? this.platforms.map((p) => p.id) : []);
    this.form.controls.platforms.markAsTouched();
  }

  /** The draft, or null while the scope part of the form is incomplete. */
  private draft(): ConsentDraft | null {
    const c = this.form.controls;
    if (c.subject_name.invalid || c.authorization_reference.invalid || c.platforms.invalid) return null;
    const v = this.form.getRawValue();
    return {
      subject_relationship: v.subject_relationship,
      subject_name: v.subject_name.trim(),
      scope: { platforms: v.platforms, allow_photo_analysis: v.allow_photo_analysis },
      expires_in_days: v.expires_in_days,
      authorization_reference: v.subject_relationship === 'authorized_subject' ? v.authorization_reference.trim() : null,
    };
  }

  protected submit(): void {
    this.error.set(null);
    const draft = this.draft();
    if (this.form.invalid || !draft) {
      this.form.markAllAsTouched();
      this.error.set('Please complete the highlighted fields.');
      return;
    }
    const v = this.form.getRawValue();
    this.submitting.set(true);
    this.privacy
      .grantConsent({
        ...draft,
        confirms_identity_or_authorization: v.confirms_identity_or_authorization,
        confirms_lawful_use: v.confirms_lawful_use,
      })
      .subscribe({
        next: () => void this.router.navigate(['/app/consent'], { queryParams: { granted: 1 } }),
        error: (err) => {
          this.submitting.set(false);
          const parsed = parseApiError(err);
          this.error.set(
            parsed.code === 'email_not_verified'
              ? 'Verify your e-mail address before granting consent.'
              : Object.values(parsed.fieldErrors)[0] ?? parsed.message,
          );
        },
      });
  }
}
