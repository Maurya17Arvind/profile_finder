import { TestBed } from '@angular/core/testing';
import { describe, expect, it } from 'vitest';

import { Meter } from './meter';

function render(used: number, limit: number): HTMLElement {
  const fixture = TestBed.createComponent(Meter);
  fixture.componentRef.setInput('label', 'Jobs');
  fixture.componentRef.setInput('used', used);
  fixture.componentRef.setInput('limit', limit);
  fixture.detectChanges();
  return fixture.nativeElement as HTMLElement;
}

describe('Meter', () => {
  it('exposes the ratio accessibly and as text', () => {
    const el = render(1, 3);
    const bar = el.querySelector('[role="meter"]')!;
    expect(bar.getAttribute('aria-valuetext')).toBe('1 of 3');
    expect(el.textContent).toContain('1 / 3');
    expect(bar.firstElementChild!.className).toContain('bg-brand-500');
  });

  it('escalates to warning and limit-reached states', () => {
    expect(render(4, 5).querySelector('[role="meter"] > div')!.className).toContain('bg-amber-500');
    const full = render(3, 3);
    expect(full.querySelector('[role="meter"] > div')!.className).toContain('bg-red-600');
    expect(full.textContent).toContain('Limit reached');
  });
});
