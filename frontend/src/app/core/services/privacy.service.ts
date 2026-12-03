import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

import { environment } from '../../../environments/environment';
import {
  ConsentDraft,
  ConsentGrantPayload,
  ConsentOverview,
  ConsentPreview,
  ConsentRecord,
  DeletionRequest,
  DeletionScope,
  RevokeResult,
} from '../models/api.models';

/** Consent ledger and data-deletion endpoints. */
@Injectable({ providedIn: 'root' })
export class PrivacyService {
  private readonly http = inject(HttpClient);
  private readonly api = environment.apiUrl;

  consent(): Observable<ConsentOverview> {
    return this.http.get<ConsentOverview>(`${this.api}/consent`);
  }

  /** The exact statement the server would record for this draft; nothing is stored. */
  previewConsent(draft: ConsentDraft): Observable<ConsentPreview> {
    return this.http.post<ConsentPreview>(`${this.api}/consent/preview`, draft);
  }

  grantConsent(payload: ConsentGrantPayload): Observable<ConsentRecord> {
    return this.http.post<ConsentRecord>(`${this.api}/consent`, payload);
  }

  /** Omit consentId to revoke every active discovery consent. */
  revokeConsent(consentId: string | null, deleteData: boolean, reason?: string): Observable<RevokeResult> {
    return this.http.post<RevokeResult>(`${this.api}/privacy/revoke`, {
      consent_id: consentId,
      delete_data: deleteData,
      reason: reason || null,
    });
  }

  deletionRequests(): Observable<DeletionRequest[]> {
    return this.http.get<DeletionRequest[]>(`${this.api}/privacy/deletion-requests`);
  }

  requestDeletion(scope: DeletionScope, password?: string, reason?: string): Observable<DeletionRequest> {
    return this.http.post<DeletionRequest>(`${this.api}/privacy/deletion-requests`, {
      scope,
      password: password ?? null,
      reason: reason || null,
    });
  }
}
