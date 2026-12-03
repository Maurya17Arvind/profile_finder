import { Component, input } from '@angular/core';
import { RouterLink } from '@angular/router';

/** Brand lockup: the mark (public/brand/logo-mark.svg) plus the wordmark. */
@Component({
  selector: 'app-logo',
  imports: [RouterLink],
  template: `
    <a
      [routerLink]="link()"
      class="inline-flex items-center gap-2.5 font-semibold tracking-tight"
      [class.text-white]="inverse()"
      [class.text-brand-900]="!inverse()"
      aria-label="ProfileFinder AI — home"
    >
      <img src="brand/logo-mark.svg" alt="" width="36" height="36" class="h-9 w-9 shrink-0 rounded-[10px] shadow-sm" />
      @if (!markOnly()) {
        <span class="text-lg">ProfileFinder <span [class.text-brand-500]="!inverse()" [class.text-brand-200]="inverse()">AI</span></span>
      }
    </a>
  `,
})
export class Logo {
  readonly link = input<string>('/');
  readonly inverse = input(false);
  readonly markOnly = input(false);
}
