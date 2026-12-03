import { Component, computed, inject, input, signal } from '@angular/core';
import { NonNullableFormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatProgressSpinnerModule } from '@angular/material/progress-spinner';
import { Router, RouterLink } from '@angular/router';
import { LucideEye, LucideEyeOff, LucideKeyRound } from '@lucide/angular';

import { AuthService } from '../../../core/auth/auth.service';
import { parseApiError } from '../../../core/services/api-error';
import { Alert } from '../../../shared/components/alert';

@Component({
  selector: 'app-login',
  imports: [
    ReactiveFormsModule,
    RouterLink,
    MatButtonModule,
    MatFormFieldModule,
    MatInputModule,
    MatProgressSpinnerModule,
    Alert,
    LucideEye,
    LucideEyeOff,
    LucideKeyRound,
  ],
  templateUrl: './login.html',
})
export class Login {
  private readonly auth = inject(AuthService);
  private readonly router = inject(Router);
  private readonly fb = inject(NonNullableFormBuilder);

  /** Bound from query params via withComponentInputBinding(). */
  readonly returnUrl = input<string>();
  readonly expired = input<string>();
  readonly verified = input<string>();
  /** Why the user was signed out (set by account-settings flows). */
  readonly reason = input<string>();

  protected readonly reasonMessage = computed(() => {
    const messages: Record<string, string> = {
      'password-changed': 'Your password was changed and every device was signed out. Sign in with your new password.',
      'signed-out-all': 'You were signed out of all devices.',
      'device-signed-out': 'This device was signed out.',
      'account-deleted': 'Your account has been deleted. We are sorry to see you go.',
    };
    return messages[this.reason() ?? ''] ?? null;
  });

  protected readonly loading = signal(false);
  protected readonly error = signal<string | null>(null);
  protected readonly errorCode = signal<string | null>(null);
  protected readonly info = signal<string | null>(null);
  protected readonly showPassword = signal(false);
  protected readonly mfaToken = signal<string | null>(null);

  protected readonly form = this.fb.group({
    email: ['', [Validators.required, Validators.email]],
    password: ['', [Validators.required]],
  });

  protected readonly mfaForm = this.fb.group({
    code: ['', [Validators.required, Validators.pattern(/^\d{6}$/)]],
  });

  protected submit(): void {
    if (this.form.invalid) {
      this.form.markAllAsTouched();
      return;
    }
    const { email, password } = this.form.getRawValue();
    this.start();
    this.auth.login(email.trim(), password).subscribe({
      next: (outcome) => {
        this.loading.set(false);
        if (outcome.kind === 'mfa') {
          this.mfaToken.set(outcome.mfaToken);
        } else {
          this.done();
        }
      },
      error: (err) => this.fail(err),
    });
  }

  protected submitMfa(): void {
    const token = this.mfaToken();
    if (this.mfaForm.invalid || !token) {
      this.mfaForm.markAllAsTouched();
      return;
    }
    this.start();
    this.auth.loginWithMfa(token, this.mfaForm.getRawValue().code).subscribe({
      next: () => this.done(),
      error: (err) => {
        const parsed = parseApiError(err);
        if (parsed.code === 'invalid_token') this.mfaToken.set(null);
        this.fail(err);
      },
    });
  }

  protected resendVerification(): void {
    const email = this.form.getRawValue().email.trim();
    this.auth.resendVerification(email).subscribe({
      next: (r) => {
        this.error.set(null);
        this.info.set(r.message);
      },
      error: (err) => this.fail(err),
    });
  }

  protected cancelMfa(): void {
    this.mfaToken.set(null);
    this.mfaForm.reset();
    this.error.set(null);
  }

  private start(): void {
    this.loading.set(true);
    this.error.set(null);
    this.errorCode.set(null);
    this.info.set(null);
  }

  private fail(err: unknown): void {
    const parsed = parseApiError(err);
    this.loading.set(false);
    this.error.set(parsed.message);
    this.errorCode.set(parsed.code);
  }

  private done(): void {
    this.loading.set(false);
    const target = this.returnUrl();
    // Only allow internal redirects (open-redirect protection).
    const safe = target && target.startsWith('/') && !target.startsWith('//') ? target : '/app/dashboard';
    void this.router.navigateByUrl(safe);
  }
}
