import { Routes } from '@angular/router';
import { loginAvailableGuard, sessionGuard, setupAvailableGuard } from './core/guards/session.guard';
import { unlockedGuard } from './core/guards/unlocked.guard';
import { unsavedChangesGuard } from './core/guards/unsaved-changes.guard';
import { ShellComponent } from './layout/shell/shell.component';

export const routes: Routes = [
  {
    path: 'setup',
    canActivate: [setupAvailableGuard],
    loadComponent: () => import('./pages/setup/setup.component').then((m) => m.SetupComponent),
  },
  {
    path: 'login',
    canActivate: [loginAvailableGuard],
    loadComponent: () => import('./pages/login/login.component').then((m) => m.LoginComponent),
  },
  {
    path: 'unlock',
    canActivate: [sessionGuard],
    loadComponent: () => import('./pages/unlock/unlock.component').then((m) => m.UnlockComponent),
  },
  { path: '', pathMatch: 'full', redirectTo: 'monitoring' },
  {
    path: 'monitoring',
    component: ShellComponent,
    canActivate: [unlockedGuard],
    data: { section: 'monitoring' },
    children: [
      { path: '', pathMatch: 'full', redirectTo: 'dashboard' },
      {
        path: 'dashboard',
        loadComponent: () =>
          import('./pages/monitoring/dashboard/dashboard.component').then(
            (m) => m.DashboardComponent,
          ),
      },
      {
        path: 'projects',
        loadComponent: () =>
          import('./pages/monitoring/projects/projects.component').then((m) => m.ProjectsComponent),
      },
      {
        path: 'projects/:id',
        loadComponent: () =>
          import('./pages/monitoring/project-detail/project-detail.component').then(
            (m) => m.ProjectDetailComponent,
          ),
      },
      {
        path: 'endpoints',
        loadComponent: () =>
          import('./pages/monitoring/endpoints/endpoints.component').then(
            (m) => m.EndpointsComponent,
          ),
      },
      {
        path: 'cron-jobs',
        loadComponent: () =>
          import('./pages/monitoring/cron-jobs/cron-jobs.component').then(
            (m) => m.CronJobsComponent,
          ),
      },
      {
        path: 'check-runs',
        loadComponent: () =>
          import('./pages/monitoring/check-runs/check-runs.component').then(
            (m) => m.CheckRunsComponent,
          ),
      },
    ],
  },
  {
    path: 'settings',
    component: ShellComponent,
    canActivate: [unlockedGuard],
    data: { section: 'settings' },
    children: [
      { path: '', pathMatch: 'full', redirectTo: 'general' },
      {
        path: 'data',
        loadComponent: () =>
          import('./pages/settings/data/data.component').then((m) => m.DataComponent),
      },
      {
        path: 'monitoring',
        canDeactivate: [unsavedChangesGuard],
        loadComponent: () =>
          import('./pages/settings/monitoring/monitoring.component').then(
            (m) => m.MonitoringComponent,
          ),
      },
      {
        path: 'notifications',
        canDeactivate: [unsavedChangesGuard],
        loadComponent: () =>
          import('./pages/settings/notifications/notifications.component').then(
            (m) => m.NotificationsComponent,
          ),
      },
      {
        path: 'security',
        canDeactivate: [unsavedChangesGuard],
        loadComponent: () =>
          import('./pages/settings/security/security.component').then((m) => m.SecurityComponent),
      },
      {
        path: 'general',
        loadComponent: () =>
          import('./pages/settings/general/general.component').then((m) => m.GeneralComponent),
      },
      {
        path: 'about',
        loadComponent: () =>
          import('./pages/settings/about/about.component').then((m) => m.AboutComponent),
      },
    ],
  },
  { path: '**', redirectTo: '' },
];
