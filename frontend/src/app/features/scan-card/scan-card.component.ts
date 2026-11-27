import { Component, input } from '@angular/core';
import { DatePipe } from '@angular/common';
import { RouterLink } from '@angular/router';
import { MatButtonModule } from '@angular/material/button';
import { MatCardModule } from '@angular/material/card';
import { MatProgressBarModule } from '@angular/material/progress-bar';
import { Scan } from '../../shared/models/scan';

@Component({selector: 'app-scan-card', standalone: true, imports: [DatePipe, RouterLink, MatButtonModule, MatCardModule, MatProgressBarModule], template: `
 <mat-card appearance="outlined" class="scan-card"><mat-card-content><div class="card-top"><span class="status" [attr.data-status]="scan().status">{{ scan().status.replaceAll('_',' ') }}</span><span class="subtle">{{ scan().architecture_profile.replaceAll('_',' ') }}</span></div>
 <h3>{{ scan().repository }}</h3><p class="stage">{{ scan().stage.replaceAll('_',' ') }}</p><p class="card-message">{{ scan().message }}</p>
 @if(scan().status === 'RUNNING'){<mat-progress-bar mode="indeterminate" />}
 <div class="card-stats"><span>{{ scan().completed_stages.length }} stages completed</span>@if(scan().summary.node_count !== undefined){<span>{{ scan().summary.node_count }} components</span>}</div>
 <div class="card-bottom"><span class="subtle">{{ scan().created_at | date:'MMM d, HH:mm' }}</span><a mat-button [routerLink]="['/scans',scan().id]">View details</a></div></mat-card-content></mat-card>`})
export class ScanCardComponent { readonly scan = input.required<Scan>(); }
