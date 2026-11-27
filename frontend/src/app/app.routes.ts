import { Routes } from '@angular/router';
import { DashboardComponent } from './features/scan-dashboard/dashboard.component';

export const routes: Routes = [{ path: '', component: DashboardComponent },
  { path: 'scans/:scanId', loadComponent: () => import('./features/scan-details/scan-details.component').then(module => module.ScanDetailsComponent) },
  { path: '**', redirectTo: '' }];
