import { Component, inject, input, signal } from '@angular/core';
import { NonNullableFormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatProgressSpinnerModule } from '@angular/material/progress-spinner';
import { RouterLink } from '@angular/router';

import { AuthService } from '../../../core/auth/auth.service';
import { parseApiError } from '../../../core/services/api-error';
import { Alert } from '../../../shared/components/alert';
import { matchFields, passwordPolicy } from '../../../shared/validators/password.validators';

@Component({
  selector: 'app-reset-password',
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
    <h1 class="text-2xl font-bold tracking-tight text-slate-900">Choose a new password</h1>
    @if (!token()) {
      <div class="mt-6">
        <app-alert tone="error">This reset link is incomplete. Request a new one.</app-alert>
        <a mat-flat-button routerLink="/auth/forgot-password" class="mt-6 !h-11 w-full">Request a new link</a>
      </div>
    } @else if (done()) {
      <div class="mt-6">
        <app-alert tone="success">{{ done() }}</app-alert>
        <a mat-flat-button routerLink="/auth/login" class="mt-6 !h-11 w-full">Sign in</a>
      </div>
    } @else {
      <p class="mt-2 text-sm text-slate-600">You will be signed out of all other devices.</p>
      @if (error()) {
        <div class="mt-6">
          <app-alert tone="error">
            {{ error() }}
            <a routerLink="/auth/forgot-password" class="ml-1 font-semibold underline">Request a new link</a>
          </app-alert>
        </div>
      }
      <form [formGroup]="form" (ngSubmit)="submit()" class="mt-6 space-y-4" novalidate>
        <mat-form-field>
          <mat-label>New password</mat-label>
          <input matInput type="password" formControlName="password" autocomplete="new-password" required />
          <mat-hint>At least 10 characters, including a letter and a number.</mat-hint>
          @if (form.controls.password.hasError('required')) {
            <mat-error>Password is required</mat-error>
          } @else if (form.controls.password.hasError('minlength')) {
            <mat-error>Use at least 10 characters</mat-error>
          } @else if (form.controls.password.hasError('letterAndDigit')) {
            <mat-error>Include at least one letter and one number</mat-error>
          }
        </mat-form-field>
        <mat-form-field>
          <mat-label>Confirm new password</mat-label>
          <input matInput type="password" formControlName="confirm_password" autocomplete="new-password" required />
          @if (form.controls.confirm_password.hasError('mismatch')) {
            <mat-error>Passwords do not match</mat-error>
          }
        </mat-form-field>
        <button mat-flat-button type="submit" class="!h-11 w-full" [disabled]="loading()">
          @if (loading()) {
            <mat-spinner diameter="20" class="mr-2 inline-block" />
          }
          Reset password
        </button>
      </form>
    }
  `,
})
export class ResetPassword {
  private readonly auth = inject(AuthService);
  readonly token = input<string>();

  protected readonly loading = signal(false);
  protected readonly error = signal<string | null>(null);
  protected readonly done = signal<string | null>(null);
  protected readonly form = inject(NonNullableFormBuilder).group(
    {
      password: ['', [Validators.required, passwordPolicy]],
      confirm_password: ['', [Validators.required]],
    },
    { validators: matchFields('password', 'confirm_password') },
  );

  protected submit(): void {
    const token = this.token();
    if (this.form.invalid || !token) {
      this.form.markAllAsTouched();
      return;
    }
    const { password, confirm_password } = this.form.getRawValue();
    this.loading.set(true);
    this.error.set(null);
    this.auth.resetPassword(token, password, confirm_password).subscribe({
      next: (r) => {
        this.loading.set(false);
        this.done.set(r.message);
      },
      error: (err) => {
        this.loading.set(false);
        this.error.set(parseApiError(err).message);
      },
    });
  }
}
