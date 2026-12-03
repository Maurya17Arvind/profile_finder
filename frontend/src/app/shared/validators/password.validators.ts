import { AbstractControl, ValidationErrors, ValidatorFn } from '@angular/forms';

/** Mirrors the backend policy: 10–128 characters with at least one letter and one digit. */
export const passwordPolicy: ValidatorFn = (control: AbstractControl): ValidationErrors | null => {
  const value: string = control.value ?? '';
  if (!value) return null;
  const errors: ValidationErrors = {};
  if (value.length < 10) errors['minlength'] = { requiredLength: 10, actualLength: value.length };
  if (value.length > 128) errors['maxlength'] = { requiredLength: 128 };
  if (!/[A-Za-z]/.test(value) || !/\d/.test(value)) errors['letterAndDigit'] = true;
  return Object.keys(errors).length ? errors : null;
};

/** Group validator: the two named controls must match. Sets `mismatch` on the second. */
export function matchFields(first: string, second: string): ValidatorFn {
  return (group: AbstractControl): ValidationErrors | null => {
    const a = group.get(first);
    const b = group.get(second);
    if (!a || !b) return null;
    const mismatch = !!b.value && a.value !== b.value;
    const others = { ...(b.errors ?? {}) };
    delete others['mismatch'];
    b.setErrors(mismatch ? { ...others, mismatch: true } : Object.keys(others).length ? others : null);
    return null;
  };
}

/** 0–4 heuristic strength score for UI feedback only. */
export function passwordStrength(value: string): number {
  let score = 0;
  if (value.length >= 10) score++;
  if (value.length >= 14) score++;
  if (/[a-z]/.test(value) && /[A-Z]/.test(value)) score++;
  if (/\d/.test(value) && /[^A-Za-z0-9]/.test(value)) score++;
  return score;
}
