import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';

export interface Health {
  status: string;
  services: Record<string, string>;
  features: Record<string, string>;
  poll_interval_seconds: number;
}

@Injectable({ providedIn: 'root' })
export class HealthApiService {
  private readonly http = inject(HttpClient);
  read() { return this.http.get<Health>('/api/v1/health'); }
}
