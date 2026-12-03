import { Component, computed, inject, signal } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { NonNullableFormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatCheckboxModule } from '@angular/material/checkbox';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatProgressSpinnerModule } from '@angular/material/progress-spinner';
import { RouterLink } from '@angular/router';
import { LucideEye, LucideEyeOff, LucideMailCheck } from '@lucide/angular';

import { AuthService } from '../../../core/auth/auth.service';
import { parseApiError } from '../../../core/services/api-error';
import { Alert } from '../../../shared/components/alert';
import { matchFields, passwordPolicy, passwordStrength } from '../../../shared/validators/password.validators';

@Component({
  selector: 'app-register',
  imports: [
    ReactiveFormsModule,
    RouterLink,
    MatButtonModule,
    MatCheckboxModule,
    MatFormFieldModule,
    MatInputModule,
    MatProgressSpinnerModule,
    Alert,
    LucideEye,
    LucideEyeOff,
    LucideMailCheck,
  ],
  templateUrl: './register.html',
})
export class Register {
  private readonly auth = inject(AuthService);
  private readonly fb = inject(NonNullableFormBuilder);

  protected readonly loading = signal(false);
  protected readonly error = signal<string | null>(null);
  protected readonly submittedEmail = signal<string | null>(null);
  protected readonly showPassword = signal(false);
  protected readonly resent = signal(false);

  protected readonly form = this.fb.group(
    {
      full_name: ['', [Validators.required, Validators.minLength(2), Validators.maxLength(200)]],
      email: ['', [Validators.required, Validators.email]],
      password: ['', [Validators.required, passwordPolicy]],
      confirm_password: ['', [Validators.required]],
      accept_terms: [false, [Validators.requiredTrue]],
    },
    { validators: matchFields('password', 'confirm_password') },
  );

  private readonly passwordValue = toSignal(this.form.controls.password.valueChanges, { initialValue: '' });
  protected readonly strength = computed(() => passwordStrength(this.passwordValue()));
  protected readonly strengthLabel = computed(() => ['Too weak', 'Weak', 'Fair', 'Good', 'Strong'][this.strength()]);

  protected submit(): void {
    if (this.form.invalid) {
      this.form.markAllAsTouched();
      return;
    }
    const value = this.form.getRawValue();
    this.loading.set(true);
    this.error.set(null);
    this.auth.register({ ...value, email: value.email.trim(), full_name: value.full_name.trim() }).subscribe({
      next: () => {
        this.loading.set(false);
        this.submittedEmail.set(value.email.trim());
      },
      error: (err) => {
        const parsed = parseApiError(err);
        this.loading.set(false);
        for (const [field, message] of Object.entries(parsed.fieldErrors)) {
          const control = this.form.get(field);
          control?.setErrors({ server: message });
          control?.markAsTouched();
        }
        this.error.set(parsed.message);
      },
    });
  }

  protected resend(): void {
    const email = this.submittedEmail();
    if (!email) return;
    this.auth.resendVerification(email).subscribe(() => this.resent.set(true));
  }
}
