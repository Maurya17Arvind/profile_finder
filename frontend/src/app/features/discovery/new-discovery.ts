import { DatePipe } from '@angular/common';
import { Component, computed, inject, signal } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { AbstractControl, NonNullableFormBuilder, ReactiveFormsModule, ValidationErrors, Validators } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatProgressSpinnerModule } from '@angular/material/progress-spinner';
import { Router, RouterLink } from '@angular/router';
import { LucideCheck, LucideGlobe, LucideShieldCheck } from '@lucide/angular';
import { forkJoin } from 'rxjs';

import { ConsentRecord, DashboardOverview, Integration, Platform } from '../../core/models/api.models';
import { PLATFORM_BY_ID } from '../../core/models/platforms';
import { AccountService } from '../../core/services/account.service';
import { parseApiError } from '../../core/services/api-error';
import { DiscoveryService } from '../../core/services/discovery.service';
import { PrivacyService } from '../../core/services/privacy.service';
import { Alert } from '../../shared/components/alert';
import { USERNAME_PATTERN, parseUsernames } from '../../shared/utils/jobs';

function usernamesValidator(control: AbstractControl<string>): ValidationErrors | null {
  const names = parseUsernames(control.value ?? '', 100);
  const bad = names.find((n) => !USERNAME_PATTERN.test(n));
  if (bad) return { username: `“${bad.slice(0, 40)}” is not a valid username` };
  if (names.length > 10) return { username: 'Enter at most 10 usernames' };
  return null;
}

@Component({
  selector: 'app-new-discovery',
  imports: [
    DatePipe,
    ReactiveFormsModule,
    RouterLink,
    MatButtonModule,
    MatFormFieldModule,
    MatInputModule,
    MatProgressSpinnerModule,
    Alert,
    LucideCheck,
    LucideGlobe,
    LucideShieldCheck,
  ],
  templateUrl: './new-discovery.html',
})
export class NewDiscovery {
  private readonly discovery = inject(DiscoveryService);
  private readonly privacy = inject(PrivacyService);
  private readonly account = inject(AccountService);
  private readonly router = inject(Router);
  private readonly fb = inject(NonNullableFormBuilder);

  /** One key per form: a double submit or a retry after a network error returns the same job. */
  private readonly idempotencyKey = crypto.randomUUID();

  protected readonly platformMeta = PLATFORM_BY_ID;
  protected readonly consents = signal<ConsentRecord[] | null>(null);
  protected readonly integrations = signal<Record<string, Integration>>({});
  protected readonly overview = signal<DashboardOverview | null>(null);
  protected readonly loadError = signal<string | null>(null);
  protected readonly error = signal<string | null>(null);
  protected readonly submitting = signal(false);

  protected readonly form = this.fb.group({
    consent_id: ['', Validators.required],
    platforms: [[] as Platform[]],
    website_url: ['', Validators.maxLength(2048)],
    usernames: ['', usernamesValidator],
  });

  protected readonly value = toSignal(this.form.valueChanges, { initialValue: this.form.getRawValue() });

  protected readonly consent = computed(() => this.consents()?.find((c) => c.id === this.value().consent_id) ?? null);
  protected readonly scope = computed<Platform[]>(() => this.consent()?.scope.platforms ?? []);
  protected readonly selected = computed(() => new Set(this.value().platforms ?? []));
  protected readonly limit = computed(() => this.overview()?.plan.platforms_per_job ?? 9);
  protected readonly quotaLeft = computed(() => {
    const plan = this.overview()?.plan;
    return plan ? Math.max(plan.jobs_limit - plan.jobs_used, 0) : null;
  });
  protected readonly overLimit = computed(() => this.selected().size > this.limit());

  /** True when nothing selected can be looked up through an approved API. */
  protected readonly lookupsUnavailable = computed(() =>
    [...this.selected()].every((p) => !this.integrations()[p]?.lookup_available),
  );

  constructor() {
    forkJoin({
      consent: this.privacy.consent(),
      integrations: this.discovery.integrations(),
      overview: this.account.overview(),
    }).subscribe({
      next: ({ consent, integrations, overview }) => {
        this.integrations.set(Object.fromEntries(integrations.map((i) => [i.platform, i])));
        this.overview.set(overview);
        this.consents.set(consent.active);
        if (consent.active.length >= 1) this.chooseConsent(consent.active[0]);
      },
      error: (err) => this.loadError.set(parseApiError(err).message),
    });
    this.form.valueChanges.subscribe(() => this.error.set(null));
  }

  protected chooseConsent(c: ConsentRecord): void {
    const scope = c.scope.platforms ?? [];
    this.form.patchValue({
      consent_id: c.id,
      platforms: scope.length <= this.limit() ? [...scope] : [],
    });
  }

  protected toggle(p: Platform): void {
    const current = new Set(this.form.controls.platforms.value);
    if (current.has(p)) current.delete(p);
    else current.add(p);
    this.form.controls.platforms.setValue(this.scope().filter((x) => current.has(x)));
    this.form.controls.platforms.markAsTouched();
  }

  protected submit(): void {
    this.error.set(null);
    if (this.form.invalid || this.selected().size === 0 || this.overLimit()) {
      this.form.markAllAsTouched();
      return;
    }
    const v = this.form.getRawValue();
    this.submitting.set(true);
    this.discovery
      .create({
        consent_id: v.consent_id,
        platforms: v.platforms,
        usernames: parseUsernames(v.usernames),
        website_url: v.website_url.trim() || null,
        idempotency_key: this.idempotencyKey,
      })
      .subscribe({
        next: (job) => this.router.navigate(['/app/discovery', job.id]),
        error: (err) => {
          const parsed = parseApiError(err);
          this.submitting.set(false);
          if (parsed.fieldErrors['website_url']) {
            this.form.controls.website_url.setErrors({ server: parsed.fieldErrors['website_url'] });
            this.form.controls.website_url.markAsTouched();
          } else if (parsed.fieldErrors['usernames']) {
            this.form.controls.usernames.setErrors({ username: parsed.fieldErrors['usernames'] });
          } else {
            this.error.set(parsed.message);
          }
        },
      });
  }
}
