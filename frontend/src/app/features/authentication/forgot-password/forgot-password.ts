import { Component, inject, signal } from '@angular/core';
import { NonNullableFormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatProgressSpinnerModule } from '@angular/material/progress-spinner';
import { RouterLink } from '@angular/router';

import { AuthService } from '../../../core/auth/auth.service';
import { parseApiError } from '../../../core/services/api-error';
import { Alert } from '../../../shared/components/alert';

@Component({
  selector: 'app-forgot-password',
  imports: [
    ReactiveFormsModule,
    RouterLink,
    MatButtonModule,
    MatFormFieldModule,
    MatInputModule,
    MatProgressSpinnerModule,
    Alert,
  ],
  template: `
    <h1 class="text-2xl font-bold tracking-tight text-slate-900">Reset your password</h1>
    <p class="mt-2 text-sm text-slate-600">Enter your e-mail and we will send you a link to choose a new password.</p>

    <div class="mt-6 space-y-3">
      @if (sent()) {
        <app-alert tone="success">{{ sent() }}</app-alert>
      }
      @if (error()) {
        <app-alert tone="error">{{ error() }}</app-alert>
      }
    </div>

    <form [formGroup]="form" (ngSubmit)="submit()" class="mt-6 space-y-4" novalidate>
      <mat-form-field>
        <mat-label>E-mail</mat-label>
        <input matInput type="email" formControlName="email" autocomplete="email" required />
        @if (form.controls.email.invalid) {
          <mat-error>Enter a valid e-mail address</mat-error>
        }
      </mat-form-field>
      <button mat-flat-button type="submit" class="!h-11 w-full" [disabled]="loading()">
        @if (loading()) {
          <mat-spinner diameter="20" class="mr-2 inline-block" />
        }
        Send reset link
      </button>
    </form>
    <p class="mt-6 text-center text-sm">
      <a routerLink="/auth/login" class="font-semibold text-indigo-600 hover:text-indigo-500">Back to sign in</a>
    </p>
  `,
})
export class ForgotPassword {
  private readonly auth = inject(AuthService);
  protected readonly loading = signal(false);
  protected readonly sent = signal<string | null>(null);
  protected readonly error = signal<string | null>(null);
  protected readonly form = inject(NonNullableFormBuilder).group({
    email: ['', [Validators.required, Validators.email]],
  });

  protected submit(): void {
    if (this.form.invalid) {
      this.form.markAllAsTouched();
      return;
    }
    this.loading.set(true);
    this.error.set(null);
    this.auth.forgotPassword(this.form.getRawValue().email.trim()).subscribe({
      next: (r) => {
        this.loading.set(false);
        this.sent.set(r.message);
      },
      error: (err) => {
        this.loading.set(false);
        this.error.set(parseApiError(err).message);
      },
    });
  }
}
