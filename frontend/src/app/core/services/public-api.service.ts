import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

import { environment } from '../../../environments/environment';

export interface PlanLimits {
  discovery_jobs_per_month: number;
  connected_accounts: number;
  platforms_per_job: number;
  seats: number;
}

export interface Plan {
  id: 'free' | 'pro' | 'business';
  name: string;
  tagline: string;
  /** Minor units (paise / cents) per currency. */
  prices: Record<string, number>;
  interval: string;
  limits: PlanLimits;
  features: string[];
  highlight: boolean;
}

@Injectable({ providedIn: 'root' })
export class PublicApiService {
  private readonly http = inject(HttpClient);

  plans(): Observable<Plan[]> {
    return this.http.get<Plan[]>(`${environment.apiUrl}/public/plans`);
  }
}
