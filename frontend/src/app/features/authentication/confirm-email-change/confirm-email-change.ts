import { Component, OnInit, inject, input, signal } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { MatProgressSpinnerModule } from '@angular/material/progress-spinner';
import { RouterLink } from '@angular/router';
import { LucideCircleX, LucideMailCheck } from '@lucide/angular';

import { AuthService } from '../../../core/auth/auth.service';
import { parseApiError } from '../../../core/services/api-error';

type State = 'confirming' | 'success' | 'error';

/** Landing page for the link sent to a new e-mail address. Works signed in or not. */
@Component({
  selector: 'app-confirm-email-change',
  imports: [RouterLink, MatButtonModule, MatProgressSpinnerModule, LucideCircleX, LucideMailCheck],
  template: `
    @switch (state()) {
      @case ('confirming') {
        <div class="flex flex-col items-center py-10 text-center" role="status">
          <mat-spinner diameter="40" />
          <p class="mt-6 text-slate-600">Confirming your new e-mail address…</p>
        </div>
      }
      @case ('success') {
        <div class="text-center">
          <div class="mx-auto grid h-14 w-14 place-items-center rounded-2xl bg-emerald-50 text-emerald-600">
            <svg lucideMailCheck class="h-7 w-7"></svg>
          </div>
          <h1 class="mt-6 text-2xl font-bold tracking-tight text-slate-900">E-mail address changed</h1>
          <p class="mt-3 text-slate-600">{{ message() }}</p>
          <p class="mt-2 text-sm text-slate-500">For your security, every device has been signed out.</p>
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
          <p class="mt-2 text-sm text-slate-500">
            Links expire after 1 hour and stop working if your password or e-mail changed in the meantime.
            Your address has not been changed.
          </p>
          <a mat-stroked-button routerLink="/app/settings/profile" class="mt-8 !h-11 w-full">Request a new link</a>
        </div>
      }
    }
  `,
})
export class ConfirmEmailChange implements OnInit {
  private readonly auth = inject(AuthService);
  readonly token = input<string>();

  protected readonly state = signal<State>('confirming');
  protected readonly message = signal('');

  ngOnInit(): void {
    const token = this.token();
    if (!token) {
      this.state.set('error');
      this.message.set('This confirmation link is incomplete.');
      return;
    }
    this.auth.confirmEmailChange(token).subscribe({
      next: (r) => {
        // The server ended every session, including any in this browser.
        this.auth.clear();
        this.state.set('success');
        this.message.set(r.message);
      },
      error: (err) => {
        this.state.set('error');
        this.message.set(parseApiError(err).message);
      },
    });
  }
}
