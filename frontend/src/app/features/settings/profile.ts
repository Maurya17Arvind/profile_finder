import { DatePipe } from '@angular/common';
import { Component, effect, inject, signal } from '@angular/core';
import { NonNullableFormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatProgressSpinnerModule } from '@angular/material/progress-spinner';
import { LucideBadgeCheck } from '@lucide/angular';

import { AuthService } from '../../core/auth/auth.service';
import { parseApiError } from '../../core/services/api-error';
import { Alert } from '../../shared/components/alert';

@Component({
  selector: 'app-profile-settings',
  imports: [
    DatePipe,
    ReactiveFormsModule,
    MatButtonModule,
    MatFormFieldModule,
    MatInputModule,
    MatProgressSpinnerModule,
    Alert,
    LucideBadgeCheck,
  ],
  template: `
    @if (auth.user(); as user) {
      <section class="pf-card p-6" aria-labelledby="profile-heading">
        <div class="flex items-center gap-4">
          <span class="grid h-14 w-14 shrink-0 place-items-center rounded-full bg-gradient-to-br from-brand-400 to-brand-600 text-lg font-semibold text-white">
            {{ auth.initials() }}
          </span>
          <div class="min-w-0">
            <h2 id="profile-heading" class="truncate text-lg font-semibold text-slate-900">{{ user.full_name }}</h2>
            <p class="text-sm text-slate-500">Member since {{ user.created_at | date: 'd MMMM y' }}</p>
          </div>
        </div>

        <form class="mt-6 space-y-2" [formGroup]="form" (ngSubmit)="save()" novalidate>
          @if (saved()) {
            <app-alert tone="success">Your profile has been updated.</app-alert>
          }
          @if (error(); as message) {
            <app-alert tone="error">{{ message }}</app-alert>
          }
          <div class="pt-2">
            <mat-form-field>
              <mat-label>Full name</mat-label>
              <input matInput formControlName="full_name" autocomplete="name" maxlength="200" required />
              @if (form.controls.full_name.hasError('server')) {
                <mat-error>{{ form.controls.full_name.getError('server') }}</mat-error>
              } @else if (form.controls.full_name.invalid) {
                <mat-error>Enter your full name (at least 2 characters)</mat-error>
              }
            </mat-form-field>
          </div>

          <div>
            <p class="text-sm font-medium text-slate-700">E-mail address</p>
            <p class="mt-1 flex items-center gap-2 text-sm text-slate-900">
              {{ user.email }}
              @if (user.is_email_verified) {
                <span class="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2 py-0.5 text-xs font-medium text-emerald-800">
                  <svg lucideBadgeCheck class="h-3.5 w-3.5"></svg> Verified
                </span>
              }
            </p>
            <p class="mt-1 text-xs text-slate-500">Your e-mail is your sign-in identity. Contact support to change it.</p>
          </div>

          <div class="flex justify-end gap-2 border-t border-slate-100 pt-4">
            <button mat-button type="button" (click)="reset()" [disabled]="form.pristine || saving()">Cancel</button>
            <button mat-flat-button type="submit" [disabled]="form.pristine || saving()">
              @if (saving()) {
                <mat-spinner diameter="18" class="mr-2 inline-block" />
              }
              Save changes
            </button>
          </div>
        </form>
      </section>
    }
  `,
})
export class ProfileSettings {
  protected readonly auth = inject(AuthService);
  private readonly fb = inject(NonNullableFormBuilder);

  protected readonly saving = signal(false);
  protected readonly saved = signal(false);
  protected readonly error = signal<string | null>(null);

  protected readonly form = this.fb.group({
    full_name: ['', [Validators.required, Validators.minLength(2), Validators.maxLength(200)]],
  });

  constructor() {
    // Keep the form in sync with the signed-in user until the user starts editing.
    effect(() => {
      const user = this.auth.user();
      if (user && this.form.pristine) this.form.reset({ full_name: user.full_name });
    });
  }

  protected reset(): void {
    this.form.reset({ full_name: this.auth.user()?.full_name ?? '' });
    this.error.set(null);
  }

  protected save(): void {
    this.saved.set(false);
    this.error.set(null);
    if (this.form.invalid) {
      this.form.markAllAsTouched();
      return;
    }
    this.saving.set(true);
    this.auth.updateProfile(this.form.getRawValue().full_name).subscribe({
      next: (user) => {
        this.saving.set(false);
        this.saved.set(true);
        this.form.reset({ full_name: user.full_name });
      },
      error: (err) => {
        const parsed = parseApiError(err);
        this.saving.set(false);
        if (parsed.fieldErrors['full_name']) {
          this.form.controls.full_name.setErrors({ server: parsed.fieldErrors['full_name'] });
        } else {
          this.error.set(parsed.message);
        }
      },
    });
  }
}
