import { Component, computed, input } from '@angular/core';

/**
 * One ratio against a limit. The fill carries severity (brand → amber at 80 % → red at
 * the limit) on a lighter track of the same ramp; the figure is always printed as text,
 * so the state never depends on colour alone.
 */
@Component({
  selector: 'app-meter',
  host: { class: 'block' },
  template: `
    <div class="flex items-baseline justify-between gap-3 text-sm">
      <span class="font-medium text-slate-700">{{ label() }}</span>
      <span class="tabular-nums text-slate-600">
        <span class="font-semibold text-slate-900">{{ used() }}</span> / {{ limit() }}
        @if (state() === 'full') { <span class="ml-1 text-xs font-semibold text-red-700">Limit reached</span> }
      </span>
    </div>
    <div
      class="mt-2 h-2 overflow-hidden rounded-full"
      [class]="trackClass()"
      role="meter"
      [attr.aria-label]="label()"
      [attr.aria-valuenow]="used()"
      aria-valuemin="0"
      [attr.aria-valuemax]="limit()"
      [attr.aria-valuetext]="used() + ' of ' + limit()"
    >
      <div class="h-full rounded-full transition-[width] duration-500" [class]="fillClass()" [style.width.%]="percent()"></div>
    </div>
  `,
})
export class Meter {
  readonly label = input.required<string>();
  readonly used = input.required<number>();
  readonly limit = input.required<number>();

  protected readonly percent = computed(() => {
    const limit = this.limit();
    return limit > 0 ? Math.min(100, (this.used() / limit) * 100) : 0;
  });
  protected readonly state = computed(() => {
    const p = this.percent();
    return p >= 100 ? 'full' : p >= 80 ? 'warn' : 'ok';
  });
  protected readonly fillClass = computed(
    () => ({ ok: 'bg-brand-500', warn: 'bg-amber-500', full: 'bg-red-600' })[this.state()],
  );
  protected readonly trackClass = computed(
    () => ({ ok: 'bg-brand-100', warn: 'bg-amber-100', full: 'bg-red-100' })[this.state()],
  );
}
