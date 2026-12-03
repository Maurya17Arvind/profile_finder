import { HttpErrorResponse } from '@angular/common/http';
import { ApiErrorBody } from '../models/api.models';

export interface ParsedApiError {
  status: number;
  code: string;
  message: string;
  fieldErrors: Record<string, string>;
}

/** Normalise any HTTP failure into a user-presentable error. */
export function parseApiError(err: unknown): ParsedApiError {
  if (err instanceof HttpErrorResponse) {
    if (err.status === 0) {
      return {
        status: 0,
        code: 'network_error',
        message: 'Cannot reach the server. Check your connection and try again.',
        fieldErrors: {},
      };
    }
    const body = err.error as Partial<ApiErrorBody> | null;
    if (body?.error) {
      const fieldErrors: Record<string, string> = {};
      if (Array.isArray(body.error.details)) {
        for (const d of body.error.details as { field?: string; message?: string }[]) {
          if (d.field && d.message) fieldErrors[d.field] = d.message.replace(/^Value error, /, '');
        }
      }
      return { status: err.status, code: body.error.code, message: body.error.message, fieldErrors };
    }
    return {
      status: err.status,
      code: 'http_error',
      // Never surface Angular's raw "Http failure response for <url>" text to users.
      message:
        err.status >= 500
          ? 'Something went wrong on our side. Please try again.'
          : err.status === 404
            ? 'That item could not be found. It may have been removed.'
            : `The request could not be completed (error ${err.status}).`,
      fieldErrors: {},
    };
  }
  return { status: -1, code: 'unknown', message: 'An unexpected error occurred.', fieldErrors: {} };
}
