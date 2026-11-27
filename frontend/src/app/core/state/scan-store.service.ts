import { DestroyRef, Injectable, computed, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { catchError, interval, of } from 'rxjs';
import { ScanApiService } from '../api/scan-api.service';
import { Health, HealthApiService } from '../api/health-api.service';
import { ScanSocketService } from '../realtime/scan-socket.service';
import { Answer, Results, Scan, isActive } from '../../shared/models/scan';

@Injectable({ providedIn: 'root' })
export class ScanStore {
  readonly api = inject(ScanApiService);
  readonly socket = inject(ScanSocketService);
  private readonly healthApi = inject(HealthApiService);
  private readonly destroyRef = inject(DestroyRef);
  readonly scans = signal<Scan[]>([]);
  readonly selectedId = signal<string | null>(null);
  readonly selected = computed(() => this.scans().find(item => item.id === this.selectedId()) ?? null);
  readonly active = computed(() => this.scans().filter(isActive).length);
  readonly completed = computed(() => this.scans().filter(item => item.status.startsWith('COMPLETED')).length);
  readonly health = signal<Health | null>(null);
  readonly samples = signal<{id: string; name: string}[]>([]);
  readonly loading = signal(true);
  readonly submitting = signal(false);
  readonly error = signal('');
  readonly results = signal<Results | null>(null);
  readonly resultsLoading = signal(false);
  readonly answer = signal<Answer | null>(null);
  readonly asking = signal(false);
  private resultsRevision = -1;
  constructor() {
    this.reload();
    this.api.samples().pipe(takeUntilDestroyed(this.destroyRef), catchError(() => of([]))).subscribe(items => this.samples.set(items));
    this.healthApi.read().pipe(takeUntilDestroyed(this.destroyRef)).subscribe({next: value => this.health.set(value), error: error => this.health.set(error.error?.services ? error.error as Health : null)});
    this.socket.updates.pipe(takeUntilDestroyed(this.destroyRef)).subscribe(scan => this.apply(scan));
    this.socket.connected.pipe(takeUntilDestroyed(this.destroyRef)).subscribe(() => this.reload());
    this.socket.connect();
    interval(10000).pipe(takeUntilDestroyed(this.destroyRef)).subscribe(() => { if (this.socket.status() !== 'CONNECTED' && this.active() > 0) this.reload(); });
    // Pub/Sub delivery can lose messages even while connected; repair remaining gaps periodically.
    interval(60000).pipe(takeUntilDestroyed(this.destroyRef)).subscribe(() => { if (this.active()) this.reload(); });
  }
  private apply(scan: Scan): void {
    const old = this.scans().find(item => item.id === scan.id);
    if (old && old.revision >= scan.revision) return;
    this.scans.update(items => [scan, ...items.filter(item => item.id !== scan.id)].sort((a,b) => b.created_at.localeCompare(a.created_at)));
    if (this.selectedId() === scan.id && !isActive(scan) && scan.revision > this.resultsRevision) this.loadResults(scan.id,scan.revision);
  }
  reload(): void {
    this.api.list().pipe(takeUntilDestroyed(this.destroyRef)).subscribe({next: items => { items.forEach(item => this.apply(item)); this.loading.set(false); }, error: error => { this.error.set(this.api.message(error)); this.loading.set(false); }});
  }
  create(request: {repository: string; ref: string | null; architecture_profile: string; enable_ai: boolean}): void {
    this.submitting.set(true); this.error.set('');
    this.api.create(request).pipe(takeUntilDestroyed(this.destroyRef)).subscribe({next: result => { this.refreshScan(result.scan_id); this.submitting.set(false); }, error: error => { this.error.set(this.api.message(error)); this.submitting.set(false); this.reload(); }});
  }
  sample(id: string): void {
    this.submitting.set(true); this.error.set('');
    this.api.sample(id).pipe(takeUntilDestroyed(this.destroyRef)).subscribe({next: result => { this.refreshScan(result.scan_id); this.submitting.set(false); }, error: error => { this.error.set(this.api.message(error)); this.submitting.set(false); }});
  }
  private refreshScan(id: string): void {
    this.api.get(id).pipe(takeUntilDestroyed(this.destroyRef)).subscribe({next: scan => { this.apply(scan); if(this.selectedId() === id && scan.revision > this.resultsRevision) this.loadResults(id,scan.revision); }, error: error => this.error.set(this.api.message(error))});
  }
  open(id: string): void { this.selectedId.set(id); this.results.set(null); this.answer.set(null); this.resultsRevision = -1; this.refreshScan(id); }
  private loadResults(id: string,revision = -1): void {
    this.resultsLoading.set(true); this.resultsRevision = revision;
    this.api.results(id).pipe(takeUntilDestroyed(this.destroyRef)).subscribe({next: results => { if(this.selectedId() === id) this.results.set(results); this.resultsLoading.set(false); }, error: error => { this.error.set(this.api.message(error)); this.resultsLoading.set(false); }});
  }
  ask(question: string): void {
    const id = this.selectedId(); if(!id || this.asking()) return;
    this.asking.set(true); this.error.set('');
    this.api.ask(id,question).pipe(takeUntilDestroyed(this.destroyRef)).subscribe({next: answer => { this.answer.set(answer); this.asking.set(false); }, error: error => { this.error.set(this.api.message(error)); this.asking.set(false); }});
  }
}
