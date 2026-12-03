import { Component, inject } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { MAT_DIALOG_DATA, MatDialog, MatDialogModule } from '@angular/material/dialog';
import { Observable } from 'rxjs';

export interface ConfirmOptions {
  title: string;
  message: string;
  confirmLabel?: string;
  cancelLabel?: string;
  /** Destructive actions get a red confirm button. */
  danger?: boolean;
}

@Component({
  selector: 'app-confirm-dialog',
  imports: [MatDialogModule, MatButtonModule],
  template: `
    <h2 mat-dialog-title>{{ data.title }}</h2>
    <mat-dialog-content>
      <p class="text-sm leading-6 text-slate-600">{{ data.message }}</p>
    </mat-dialog-content>
    <mat-dialog-actions align="end">
      <button mat-button type="button" [mat-dialog-close]="false">{{ data.cancelLabel ?? 'Cancel' }}</button>
      @if (data.danger) {
        <button mat-flat-button type="button" class="pf-danger" [mat-dialog-close]="true" cdkFocusInitial>
          {{ data.confirmLabel ?? 'Confirm' }}
        </button>
      } @else {
        <button mat-flat-button type="button" [mat-dialog-close]="true" cdkFocusInitial>
          {{ data.confirmLabel ?? 'Confirm' }}
        </button>
      }
    </mat-dialog-actions>
  `,
})
export class ConfirmDialog {
  protected readonly data = inject<ConfirmOptions>(MAT_DIALOG_DATA);
}

/** Open a confirm dialog; emits true only when the user confirms. */
export function confirmAction(dialog: MatDialog, options: ConfirmOptions): Observable<boolean | undefined> {
  return dialog.open<ConfirmDialog, ConfirmOptions, boolean>(ConfirmDialog, { data: options, width: '440px', autoFocus: 'dialog' }).afterClosed();
}
