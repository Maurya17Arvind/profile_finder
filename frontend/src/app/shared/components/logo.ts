import { Component, input } from '@angular/core';
import { RouterLink } from '@angular/router';

@Component({
  selector: 'app-logo',
  imports: [RouterLink],
  template: `
    <a [routerLink]="link()" class="inline-flex items-center gap-2 font-semibold tracking-tight" [class.text-white]="inverse()">
      <span class="grid h-9 w-9 place-items-center rounded-xl bg-gradient-to-br from-blue-500 to-indigo-600 text-white shadow-sm">
        <svg viewBox="0 0 24 24" class="h-5 w-5" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
          <circle cx="11" cy="11" r="6" /><path d="m20 20-4.2-4.2" /><path d="M9 11l1.5 1.5L13.5 9.5" />
        </svg>
      </span>
      <span class="text-lg">ProfileFinder <span [class.text-indigo-600]="!inverse()">AI</span></span>
    </a>
  `,
})
export class Logo {
  readonly link = input<string>('/');
  readonly inverse = input(false);
}
