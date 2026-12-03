import { Component, OnInit, inject, input, signal } from '@angular/core';
import { NonNullableFormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatProgressSpinnerModule } from '@angular/material/progress-spinner';
import { RouterLink } from '@angular/router';
import { LucideCircleCheck, LucideCircleX } from '@lucide/angular';

import { AuthService } from '../../../core/auth/auth.service';
import { parseApiError } from '../../../core/services/api-error';
import { Alert } from '../../../shared/components/alert';

type State = 'verifying' | 'success' | 'error';

@Component({
  selector: 'app-verify-email',
  imports: [
    ReactiveFormsModule,
    RouterLink,
    MatButtonModule,
    MatFormFieldModule,
    MatInputModule,
    MatProgressSpinnerModule,
    Alert,
    LucideCircleCheck,
    LucideCircleX,
  ],
  template: `
    @switch (state()) {
      @case ('verifying') {
        <div class="flex flex-col items-center py-10 text-center" role="status">
          <mat-spinner diameter="40" />
          <p class="mt-6 text-slate-600">Verifying your e-mail address…</p>
        </div>
      }
      @case ('success') {
        <div class="text-center">
          <div class="mx-auto grid h-14 w-14 place-items-center rounded-2xl bg-emerald-50 text-emerald-600">
            <svg lucideCircleCheck class="h-7 w-7"></svg>
          </div>
          <h1 class="mt-6 text-2xl font-bold tracking-tight text-slate-900">E-mail verified</h1>
          <p class="mt-3 text-slate-600">{{ message() }}</p>
          <a mat-flat-button routerLink="/auth/login" class="mt-8 !h-11 w-full">Sign in</a>
        </div>
      }
      @case ('error') {
        <div class="text-center">
          <div class="mx-auto grid h-14 w-14 place-items-center rounded-2xl bg-red-50 text-red-600">
            <svg lucideCircleX class="h-7 w-7"></svg>
          </div>
          <h1 class="mt-6 text-2xl font-bold tracking-tight text-slate-900">Link not valid</h1>
          <p class="mt-3 text-slate-600">{{ message() }}</p>
        </div>
        <form [formGroup]="form" (ngSubmit)="resend()" class="mt-8 space-y-4" novalidate>
          @if (resent()) {
            <app-alert tone="success">If the account exists and is unverified, a new link has been sent.</app-alert>
          }
          <mat-form-field>
            <mat-label>Your e-mail</mat-label>
            <input matInput type="email" formControlName="email" autocomplete="email" />
            @if (form.controls.email.invalid) {
              <mat-error>Enter a valid e-mail address</mat-error>
            }
          </mat-form-field>
          <button mat-flat-button type="submit" class="!h-11 w-full">Send a new link</button>
        </form>
      }
    }
  `,
})
export class VerifyEmail implements OnInit {
  private readonly auth = inject(AuthService);
  readonly token = input<string>();

  protected readonly state = signal<State>('verifying');
  protected readonly message = signal('');
  protected readonly resent = signal(false);
  protected readonly form = inject(NonNullableFormBuilder).group({
    email: ['', [Validators.required, Validators.email]],
  });

  ngOnInit(): void {
    const token = this.token();
    if (!token) {
      this.state.set('error');
      this.message.set('This verification link is incomplete.');
      return;
    }
    this.auth.verifyEmail(token).subscribe({
      next: (r) => {
        this.state.set('success');
        this.message.set(r.message);
      },
      error: (err) => {
        this.state.set('error');
        this.message.set(parseApiError(err).message);
      },
    });
  }

  protected resend(): void {
    if (this.form.invalid) {
      this.form.markAllAsTouched();
      return;
    }
    this.auth.resendVerification(this.form.getRawValue().email.trim()).subscribe(() => this.resent.set(true));
  }
}
