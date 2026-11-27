import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable, catchError, forkJoin, map, of, switchMap } from 'rxjs';
import { Answer, Artifact, Graph, Report, Results, Review, Scan, ScanEvent } from '../../shared/models/scan';

@Injectable({ providedIn: 'root' })
export class ScanApiService {
  private readonly http = inject(HttpClient);
  list() { return this.http.get<{items: Scan[]}>('/api/v1/scans').pipe(map(value => value.items)); }
  get(id: string) { return this.http.get<Scan>(`/api/v1/scans/${id}`); }
  samples() { return this.http.get<{items: {id: string; name: string}[]}>('/api/v1/samples').pipe(map(value => value.items)); }
  create(request: {repository: string; ref: string | null; architecture_profile: string; enable_ai: boolean}) { return this.http.post<{scan_id: string}>('/api/v1/scans', request); }
  sample(id: string) { return this.http.post<{scan_id: string}>(`/api/v1/scans/samples/${encodeURIComponent(id)}`, {architecture_profile: 'THREE_TIER', enable_ai: false}); }
  ask(id: string, question: string) { return this.http.post<Answer>(`/api/v1/scans/${id}/ask`, {question}); }
  url(id: string, name: string): string { return `/api/v1/scans/${id}/artifacts/${encodeURIComponent(name)}`; }
  results(id: string): Observable<Results> {
    return this.http.get<{items: Artifact[]}>(`/api/v1/scans/${id}/artifacts`).pipe(switchMap(value => {
      const exists = (name: string) => value.items.some(item => item.filename === name);
      const json = <T>(name: string): Observable<T | null> => exists(name) ? this.http.get<T>(this.url(id, name)).pipe(catchError(() => of(null))) : of(null);
      return forkJoin({artifacts: of(value.items), graph: json<Graph>('dependency-graph.json'), calm: json<unknown>('architecture.json'),
        report: json<Report>('verification-report.json'), validation: json<unknown>('calm-validation.json'), review: json<Review>('ai-review.json'),
        workflow: exists('langgraph-workflow.mmd') ? this.http.get(this.url(id, 'langgraph-workflow.mmd'), {responseType: 'text'}).pipe(catchError(() => of(''))) : of(''),
        events: this.http.get<{items: ScanEvent[]}>(`/api/v1/scans/${id}/events`).pipe(map(events => events.items))});
    }));
  }
  message(error: unknown): string {
    if (error instanceof HttpErrorResponse) return error.error?.detail?.message ?? error.error?.error?.message ?? 'The local service could not complete this request.';
    return 'The request could not be completed.';
  }
}
