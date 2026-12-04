import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

import { environment } from '../../../environments/environment';
import {
  DiscoveredProfile,
  DiscoveryCreatePayload,
  DiscoveryJobDetail,
  DiscoveryJobSummary,
  Integration,
  MessageResponse,
} from '../models/api.models';

/** Discovery jobs, their results, and the real status of each platform integration. */
export type ProfileAction = 'confirm' | 'reject' | 'undo';

@Injectable({ providedIn: 'root' })
export class DiscoveryService {
  private readonly http = inject(HttpClient);
  private readonly api = environment.apiUrl;

  list(): Observable<DiscoveryJobSummary[]> {
    return this.http.get<DiscoveryJobSummary[]>(`${this.api}/discovery`);
  }

  get(id: string): Observable<DiscoveryJobDetail> {
    return this.http.get<DiscoveryJobDetail>(`${this.api}/discovery/${id}`);
  }

  /** The idempotency key makes a retried submit return the same job instead of a second one. */
  create(payload: DiscoveryCreatePayload): Observable<DiscoveryJobDetail> {
    return this.http.post<DiscoveryJobDetail>(`${this.api}/discovery`, payload);
  }

  cancel(id: string): Observable<DiscoveryJobDetail> {
    return this.http.post<DiscoveryJobDetail>(`${this.api}/discovery/${id}/cancel`, {});
  }

  delete(id: string): Observable<MessageResponse> {
    return this.http.delete<MessageResponse>(`${this.api}/discovery/${id}`);
  }

  profiles(jobId: string): Observable<DiscoveredProfile[]> {
    return this.http.get<DiscoveredProfile[]>(`${this.api}/profiles/${jobId}`);
  }

  /** Confirm a result is yours, mark it as not yours, or undo either. */
  decide(profileId: string, action: ProfileAction): Observable<DiscoveredProfile> {
    return this.http.post<DiscoveredProfile>(`${this.api}/profiles/${profileId}/${action}`, {});
  }

  integrations(): Observable<Integration[]> {
    return this.http.get<Integration[]>(`${this.api}/integrations`);
  }
}
