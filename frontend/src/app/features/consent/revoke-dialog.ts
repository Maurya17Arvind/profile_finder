import { Component, inject } from '@angular/core';
import { NonNullableFormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatCheckboxModule } from '@angular/material/checkbox';
import { MAT_DIALOG_DATA, MatDialogModule, MatDialogRef } from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';

export interface RevokeDialogData {
  /** Subject name of the consent, or null when revoking every active consent. */
  subject: string | null;
  count: number;
}

export interface RevokeDialogResult {
  deleteData: boolean;
  reason: string;
}

@Component({
  selector: 'app-revoke-consent-dialog',
  imports: [ReactiveFormsModule, MatDialogModule, MatButtonModule, MatCheckboxModule, MatFormFieldModule, MatInputModule],
  template: `
    <h2 mat-dialog-title>{{ data.subject ? 'Revoke consent for ' + data.subject + '?' : 'Revoke all ' + data.count + ' consents?' }}</h2>
    <mat-dialog-content>
      <form [formGroup]="form" class="space-y-3">
        <p class="text-sm leading-6 text-slate-600">
          Revoking takes effect immediately. Queued and running discoveries under
          {{ data.subject ? 'this consent' : 'these consents' }} are cancelled, and nothing more will be searched.
          The grant and its revocation stay in your consent ledger as a record.
        </p>
        <mat-checkbox formControlName="deleteData">
          Also permanently delete the discovery results, evidence and reports gathered under
          {{ data.subject ? 'this consent' : 'these consents' }}
        </mat-checkbox>
        <mat-form-field class="pt-2">
          <mat-label>Reason (optional)</mat-label>
          <textarea matInput formControlName="reason" rows="2" maxlength="1000"></textarea>
        </mat-form-field>
      </form>
    </mat-dialog-content>
    <mat-dialog-actions align="end">
      <button mat-button type="button" mat-dialog-close>Keep consent</button>
      <button mat-flat-button type="button" class="pf-danger" (click)="confirm()">Revoke</button>
    </mat-dialog-actions>
  `,
})
export class RevokeConsentDialog {
  protected readonly data = inject<RevokeDialogData>(MAT_DIALOG_DATA);
  private readonly ref = inject<MatDialogRef<RevokeConsentDialog, RevokeDialogResult>>(MatDialogRef);
  protected readonly form = inject(NonNullableFormBuilder).group({
    deleteData: [false],
    reason: ['', Validators.maxLength(1000)],
  });

  protected confirm(): void {
    const { deleteData, reason } = this.form.getRawValue();
    this.ref.close({ deleteData, reason: reason.trim() });
  }
}
