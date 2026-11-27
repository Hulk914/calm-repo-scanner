import { Component, inject, signal } from '@angular/core';
import { DatePipe, JsonPipe, KeyValuePipe } from '@angular/common';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormControl, ReactiveFormsModule, Validators } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatCardModule } from '@angular/material/card';
import { MatTabsModule } from '@angular/material/tabs';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { ScanStore } from '../../core/state/scan-store.service';
import { Evidence } from '../../shared/models/scan';

@Component({selector: 'app-scan-details', standalone: true,
 imports: [DatePipe, JsonPipe, KeyValuePipe, RouterLink, ReactiveFormsModule, MatButtonModule, MatCardModule, MatTabsModule, MatFormFieldModule, MatInputModule],
 templateUrl: './scan-details.component.html'})
export class ScanDetailsComponent {
 readonly store = inject(ScanStore);
 readonly tab = signal(0);
 readonly evidenceLimit = signal(50);
 readonly selectedEvidenceIds = signal<string[]>([]);
 readonly evidenceSearch = new FormControl('', {nonNullable: true});
 readonly question = new FormControl('', {nonNullable: true, validators: [Validators.required, Validators.minLength(3), Validators.maxLength(2000)]});
 readonly suggestions = ['Which services use a database?', 'What technologies are used?', 'Why did architecture verification fail?', 'Are there circular dependencies?'];
 constructor() { inject(ActivatedRoute).paramMap.pipe(takeUntilDestroyed()).subscribe(params => { const id = params.get('scanId'); if(id) this.store.open(id); }); }
 has(name: string): boolean { return !!this.store.results()?.artifacts.some(item => item.filename === name); }
 url(name: string): string { return this.store.api.url(this.store.selectedId() ?? '',name); }
 nodeName(id: string): string { return this.store.results()?.graph?.nodes.find(node => node.id === id)?.name ?? id; }
 visibleEvidence(): Evidence[] {
   const search = this.evidenceSearch.value.toLowerCase();
   const selected = this.selectedEvidenceIds();
   return (this.store.results()?.graph?.evidence ?? []).filter(item => search ? `${item.id} ${item.file_path} ${item.category}`.toLowerCase().includes(search) : !selected.length || selected.includes(item.id)).slice(0,this.evidenceLimit());
 }
 focusEvidence(ids: string[]): void { this.selectedEvidenceIds.set(ids); this.evidenceSearch.setValue(''); this.tab.set(5); }
 clearEvidence(): void { this.selectedEvidenceIds.set([]); this.evidenceSearch.setValue(''); }
 ask(value: string): void { this.question.setValue(value); if(this.question.valid) this.store.ask(value); }
 copyCalm(): void { navigator.clipboard.writeText(JSON.stringify(this.store.results()?.calm,null,2)).catch(() => this.store.error.set('Clipboard access is unavailable. Download the JSON artifact instead.')); }
}
