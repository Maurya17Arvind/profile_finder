import { Clipboard } from '@angular/cdk/clipboard';
import { Component, inject, signal } from '@angular/core';
import { NonNullableFormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatDialog } from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatProgressSpinnerModule } from '@angular/material/progress-spinner';
import {
  LucideCheck,
  LucideCopy,
  LucideEye,
  LucideEyeOff,
  LucideMonitor,
  LucideShieldCheck,
  LucideShieldOff,
  LucideSmartphone,
} from '@lucide/angular';

import { AuthService } from '../../../core/auth/auth.service';
import { MfaSetup, SessionInfo } from '../../../core/models/api.models';
import { parseApiError } from '../../../core/services/api-error';
import { Alert } from '../../../shared/components/alert';
import { confirmAction } from '../../../shared/components/confirm-dialog';
import { describeUserAgent, timeAgo } from '../../../shared/utils/format';
import { matchFields, passwordPolicy } from '../../../shared/validators/password.validators';

const CODE = [Validators.required, Validators.pattern(/^\d{6}$/)];

@Component({
  selector: 'app-security-settings',
  imports: [
    ReactiveFormsModule,
    MatButtonModule,
    MatFormFieldModule,
    MatInputModule,
    MatProgressSpinnerModule,
    Alert,
    LucideCheck,
    LucideCopy,
    LucideEye,
    LucideEyeOff,
    LucideMonitor,
    LucideShieldCheck,
    LucideShieldOff,
    LucideSmartphone,
  ],
  templateUrl: './security.html',
})
export class SecuritySettings {
  protected readonly auth = inject(AuthService);
  private readonly fb = inject(NonNullableFormBuilder);
  private readonly dialog = inject(MatDialog);
  private readonly clipboard = inject(Clipboard);

  protected readonly timeAgo = timeAgo;
  protected readonly describeUserAgent = describeUserAgent;

  // ------------------------------------------------------------------ password
  protected readonly showPassword = signal(false);
  protected readonly passwordBusy = signal(false);
  protected readonly passwordError = signal<string | null>(null);
  protected readonly passwordForm = this.fb.group(
    {
      current_password: ['', Validators.required],
      new_password: ['', [Validators.required, passwordPolicy]],
      confirm_password: ['', Validators.required],
    },
    { validators: matchFields('new_password', 'confirm_password') },
  );

  protected changePassword(): void {
    this.passwordError.set(null);
    if (this.passwordForm.invalid) {
      this.passwordForm.markAllAsTouched();
      return;
    }
    const { current_password, new_password } = this.passwordForm.getRawValue();
    this.passwordBusy.set(true);
    this.auth.changePassword(current_password, new_password).subscribe({
      next: () => this.auth.endSession('password-changed'),
      error: (err) => {
        const parsed = parseApiError(err);
        this.passwordBusy.set(false);
        if (parsed.code === 'invalid_password') {
          this.passwordForm.controls.current_password.setErrors({ server: parsed.message });
        } else if (parsed.fieldErrors['new_password']) {
          this.passwordForm.controls.new_password.setErrors({ server: parsed.fieldErrors['new_password'] });
        } else {
          this.passwordError.set(parsed.message);
        }
      },
    });
  }

  // ------------------------------------------------------------------ MFA
  protected readonly mfaSetup = signal<MfaSetup | null>(null);
  protected readonly mfaBusy = signal(false);
  protected readonly mfaError = signal<string | null>(null);
  protected readonly mfaNotice = signal<string | null>(null);
  protected readonly copied = signal(false);
  protected readonly disabling = signal(false);
  protected readonly enableForm = this.fb.group({ code: ['', CODE] });
  protected readonly disableForm = this.fb.group({ password: ['', Validators.required], code: ['', CODE] });

  protected startMfa(): void {
    this.resetMfaMessages();
    this.mfaBusy.set(true);
    this.auth.mfaSetup().subscribe({
      next: (setup) => {
        this.mfaBusy.set(false);
        this.mfaSetup.set(setup);
        this.enableForm.reset();
      },
      error: (err) => this.mfaFailed(err),
    });
  }

  protected cancelMfa(): void {
    this.mfaSetup.set(null);
    this.resetMfaMessages();
  }

  protected copySecret(): void {
    const setup = this.mfaSetup();
    if (setup && this.clipboard.copy(setup.secret)) {
      this.copied.set(true);
      setTimeout(() => this.copied.set(false), 2000);
    }
  }

  /** Base32 secret in groups of four for easier manual entry. */
  protected grouped(secret: string): string {
    return secret.replace(/(.{4})/g, '$1 ').trim();
  }

  protected enableMfa(): void {
    this.resetMfaMessages();
    if (this.enableForm.invalid) {
      this.enableForm.markAllAsTouched();
      return;
    }
    this.mfaBusy.set(true);
    this.auth.mfaEnable(this.enableForm.getRawValue().code).subscribe({
      next: () => {
        this.mfaBusy.set(false);
        this.mfaSetup.set(null);
        this.mfaNotice.set('Two-factor authentication is on. You will be asked for a code each time you sign in.');
      },
      error: (err) => this.mfaFailed(err),
    });
  }

  protected disableMfa(): void {
    this.resetMfaMessages();
    if (this.disableForm.invalid) {
      this.disableForm.markAllAsTouched();
      return;
    }
    const { password, code } = this.disableForm.getRawValue();
    this.mfaBusy.set(true);
    this.auth.mfaDisable(password, code).subscribe({
      next: () => {
        this.mfaBusy.set(false);
        this.disabling.set(false);
        this.disableForm.reset();
        this.mfaNotice.set('Two-factor authentication is off.');
      },
      error: (err) => this.mfaFailed(err),
    });
  }

  private resetMfaMessages(): void {
    this.mfaError.set(null);
    this.mfaNotice.set(null);
  }

  private mfaFailed(err: unknown): void {
    this.mfaBusy.set(false);
    this.mfaError.set(parseApiError(err).message);
  }

  // ------------------------------------------------------------------ sessions
  protected readonly sessions = signal<SessionInfo[] | null>(null);
  protected readonly sessionsError = signal<string | null>(null);
  protected readonly revoking = signal<string | null>(null);

  constructor() {
    this.loadSessions();
  }

  protected loadSessions(): void {
    this.sessionsError.set(null);
    this.auth.sessions().subscribe({
      next: (s) => this.sessions.set(s),
      error: (err) => this.sessionsError.set(parseApiError(err).message),
    });
  }

  protected isMobile(s: SessionInfo): boolean {
    return /Mobile|Android|iPhone|iPad/.test(s.user_agent ?? '');
  }

  protected revoke(s: SessionInfo): void {
    confirmAction(this.dialog, {
      title: s.current ? 'Sign out of this device?' : 'Sign out this device?',
      message: s.current
        ? 'You will be signed out here and returned to the sign-in page.'
        : `${describeUserAgent(s.user_agent)} will be signed out within 15 minutes, as soon as its current access expires.`,
      confirmLabel: 'Sign out',
      danger: true,
    }).subscribe((ok) => {
      if (!ok) return;
      this.revoking.set(s.id);
      this.auth.revokeSession(s.id).subscribe({
        next: () => {
          this.revoking.set(null);
          if (s.current) {
            this.auth.endSession('device-signed-out');
          } else {
            this.sessions.update((list) => list?.filter((x) => x.id !== s.id) ?? null);
          }
        },
        error: (err) => {
          this.revoking.set(null);
          this.sessionsError.set(parseApiError(err).message);
        },
      });
    });
  }

  protected signOutEverywhere(): void {
    confirmAction(this.dialog, {
      title: 'Sign out of all devices?',
      message: 'Every session, including this one, will be ended immediately. You will need to sign in again.',
      confirmLabel: 'Sign out everywhere',
      danger: true,
    }).subscribe((ok) => {
      if (!ok) return;
      this.auth.logoutEverywhere().subscribe({
        next: () => this.auth.endSession('signed-out-all'),
        error: (err) => this.sessionsError.set(parseApiError(err).message),
      });
    });
  }
}
