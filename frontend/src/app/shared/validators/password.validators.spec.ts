import { FormControl, FormGroup } from '@angular/forms';

import { matchFields, passwordPolicy, passwordStrength } from './password.validators';

describe('password validators', () => {
  it('enforces the backend password policy', () => {
    expect(passwordPolicy(new FormControl(''))).toBeNull();
    expect(passwordPolicy(new FormControl('short1'))).toHaveProperty('minlength');
    expect(passwordPolicy(new FormControl('onlyletters-here'))).toHaveProperty('letterAndDigit');
    expect(passwordPolicy(new FormControl('1234567890123'))).toHaveProperty('letterAndDigit');
    expect(passwordPolicy(new FormControl('Correct-horse-42'))).toBeNull();
  });

  it('flags mismatched confirmation on the second control', () => {
    const group = new FormGroup(
      { password: new FormControl('Correct-horse-42'), confirm: new FormControl('other') },
      { validators: matchFields('password', 'confirm') },
    );
    expect(group.get('confirm')!.hasError('mismatch')).toBe(true);
    group.get('confirm')!.setValue('Correct-horse-42');
    expect(group.get('confirm')!.errors).toBeNull();
  });

  it('scores password strength from 0 to 4', () => {
    expect(passwordStrength('abc')).toBe(0);
    expect(passwordStrength('abcdefghij')).toBe(1);
    expect(passwordStrength('Abcdefghijklm1!x')).toBe(4);
  });
});
