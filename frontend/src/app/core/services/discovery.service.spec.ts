import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { firstValueFrom } from 'rxjs';

import { environment } from '../../../environments/environment';
import { DiscoveredProfile } from '../models/api.models';
import { DiscoveryService } from './discovery.service';

const PROFILE: DiscoveredProfile = {
  id: 'p1',
  platform: 'instagram',
  username: 'jane.doe',
  profile_url: 'https://instagram.com/jane.doe',
  display_name: null,
  ownership_status: 'USER_CONFIRMED',
  confirmation_status: 'confirmed',
  confirmed_at: '2026-12-04T10:00:00Z',
  evidence: [],
  created_at: '2026-12-04T09:00:00Z',
};

describe('DiscoveryService.decide', () => {
  let service: DiscoveryService;
  let ctrl: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({ providers: [provideHttpClient(), provideHttpClientTesting()] });
    service = TestBed.inject(DiscoveryService);
    ctrl = TestBed.inject(HttpTestingController);
  });

  afterEach(() => ctrl.verify());

  for (const action of ['confirm', 'reject', 'undo'] as const) {
    it(`posts to /profiles/{id}/${action}`, async () => {
      const result = firstValueFrom(service.decide('p1', action));
      const req = ctrl.expectOne(`${environment.apiUrl}/profiles/p1/${action}`);
      expect(req.request.method).toBe('POST');
      req.flush(PROFILE);
      expect(await result).toEqual(PROFILE);
    });
  }
});
