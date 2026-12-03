import { Component, computed, input } from '@angular/core';
import { LucideCircleExclamationPoint, LucideCircleCheck, LucideInfo, LucideTriangleExclamationPoint } from '@lucide/angular';

export type AlertTone = 'info' | 'success' | 'warning' | 'error';

@Component({
  selector: 'app-alert',
  imports: [LucideCircleExclamationPoint, LucideCircleCheck, LucideInfo, LucideTriangleExclamationPoint],
  template: `
    <div [class]="classes()" [attr.role]="tone() === 'error' ? 'alert' : 'status'">
      @switch (tone()) {
        @case ('success') { <svg lucideCircleCheck class="mt-0.5 h-5 w-5 shrink-0"></svg> }
        @case ('warning') { <svg lucideTriangleExclamationPoint class="mt-0.5 h-5 w-5 shrink-0"></svg> }
        @case ('error') { <svg lucideCircleExclamationPoint class="mt-0.5 h-5 w-5 shrink-0"></svg> }
        @default { <svg lucideInfo class="mt-0.5 h-5 w-5 shrink-0"></svg> }
      }
      <div class="text-sm leading-6"><ng-content /></div>
    </div>
  `,
})
export class Alert {
  readonly tone = input<AlertTone>('info');
  protected readonly classes = computed(() => {
    const tones: Record<AlertTone, string> = {
      info: 'border-brand-200 bg-brand-50 text-brand-900',
      success: 'border-emerald-200 bg-emerald-50 text-emerald-900',
      warning: 'border-amber-200 bg-amber-50 text-amber-900',
      error: 'border-red-200 bg-red-50 text-red-900',
    };
    return `pf-fade-in flex gap-3 rounded-xl border px-4 py-3 ${tones[this.tone()]}`;
  });
}
