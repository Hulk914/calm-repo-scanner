import { Component, computed, inject, signal } from '@angular/core';
import { FormControl, FormGroup, ReactiveFormsModule, Validators } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatCardModule } from '@angular/material/card';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatSelectModule } from '@angular/material/select';
import { MatSlideToggleModule } from '@angular/material/slide-toggle';
import { ScanStore } from '../../core/state/scan-store.service';
import { ScanCardComponent } from '../scan-card/scan-card.component';

@Component({selector: 'app-dashboard', standalone: true,
  imports: [ReactiveFormsModule, MatButtonModule, MatCardModule, MatFormFieldModule, MatInputModule, MatSelectModule, MatSlideToggleModule, ScanCardComponent],
  templateUrl: './dashboard.component.html'})
export class DashboardComponent {
  readonly store = inject(ScanStore);
  readonly filter = signal('ALL');
  readonly filtered = computed(() => this.store.scans().filter(scan => this.filter() === 'ALL' || (this.filter() === 'ACTIVE' ? ['RUNNING','QUEUED'].includes(scan.status) : scan.status.startsWith(this.filter()))));
  readonly form = new FormGroup({
    repository: new FormControl('', {nonNullable: true, validators: [Validators.required, Validators.maxLength(300), Validators.pattern(/^(https:\/\/github\.com\/)?[a-zA-Z0-9_-]+\/[a-zA-Z0-9_.-]+\/?$/)]}),
    ref: new FormControl('', {nonNullable: true, validators: [Validators.maxLength(200)]}),
    architecture_profile: new FormControl('GENERAL', {nonNullable: true}),
    enable_ai: new FormControl(false, {nonNullable: true}),
  });
  submit(): void { if(this.form.valid){ const value = this.form.getRawValue(); this.store.create({...value,ref: value.ref || null}); } }
}
