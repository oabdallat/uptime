import { DatePipe, DecimalPipe } from '@angular/common';
import { Component, OnInit, computed, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { TranslatePipe } from '@ngx-translate/core';
import { ButtonModule } from 'primeng/button';
import { TableModule } from 'primeng/table';
import { CheckRunListItemDto } from '../../../core/dtos/check-run.dto';
import { ExpiringCredentialDto } from '../../../core/dtos/credential.dto';
import { DashboardSummaryDto, EndpointUptimeDto } from '../../../core/dtos/dashboard.dto';
import { CredentialService } from '../../../core/services/credential.service';
import { DashboardService } from '../../../core/services/dashboard.service';

@Component({
  selector: 'app-dashboard',
  standalone: true,
  imports: [RouterLink, DatePipe, DecimalPipe, TranslatePipe, TableModule, ButtonModule],
  templateUrl: './dashboard.component.html',
  styleUrl: './dashboard.component.scss',
})
export class DashboardComponent implements OnInit {
  // #region DI
  constructor(
    private readonly _dashboardService: DashboardService,
    private readonly _credentialService: CredentialService,
  ) {}
  // #endregion

  // #region State
  summary = signal<DashboardSummaryDto | null>(null);
  isLoading = signal(false);
  expiring = signal<ExpiringCredentialDto[]>([]);
  uptimeRows = computed(() =>
    (this.summary()?.endpointUptime ?? []).map((row) => ({
      ...row,
      bars: latencyBars(row),
    })),
  );
  availability = computed(() => average(this.uptimeRows().map((r) => r.uptimeDay)));
  avgLatency = computed(() => average(this.uptimeRows().map((r) => r.avgLatencyMs)));
  lastRun = computed(() => this.summary()?.recentCheckRuns[0] ?? null);
  overall = computed(() => {
    const s = this.summary();
    if (!s || s.totalEndpoints === 0) return null;
    const failing = s.corruptedCount + s.unreachableCount;
    if (failing > 0) return { state: 'bad' as const, failing };
    return s.healthyCount > 0 ? { state: 'ok' as const, failing } : null; // nothing verified yet
  });
  needsSetup = computed(() => {
    const s = this.summary();
    return (
      !!s && (s.totalEndpoints === 0 || (s.enabledCronJobs === 0 && s.recentCheckRuns.length === 0))
    );
  });
  steps = computed(() => {
    const s = this.summary();
    return [
      {
        icon: 'pi pi-folder',
        route: '/monitoring/projects',
        queryParams: {},
        actionKey: 'dashboard.stepOpen',
        primary: false,
        titleKey: 'dashboard.stepProject',
        hintKey: 'dashboard.stepProjectHint',
        done: (s?.totalProjects ?? 0) > 0,
      },
      {
        icon: 'pi pi-link',
        route: '/monitoring/endpoints',
        queryParams: { create: '1' },
        actionKey: 'dashboard.addEndpoint',
        primary: true,
        titleKey: 'dashboard.stepEndpoint',
        hintKey: 'dashboard.stepEndpointHint',
        done: (s?.totalEndpoints ?? 0) > 0,
      },
      {
        icon: 'pi pi-calendar-clock',
        route: '/monitoring/cron-jobs',
        queryParams: {},
        actionKey: 'dashboard.stepSetUp',
        primary: false,
        titleKey: 'dashboard.stepSchedule',
        hintKey: 'dashboard.stepScheduleHint',
        done: (s?.enabledCronJobs ?? 0) > 0,
      },
    ];
  });
  doneCount = computed(() => this.steps().filter((x) => x.done).length);
  // #endregion

  // #region Lifecycle
  ngOnInit(): void {
    this.load();
  }
  // #endregion

  // #region Data loading
  load(): void {
    this.isLoading.set(true);
    this._dashboardService.getSummary().subscribe({
      next: (summary) => {
        this.summary.set(summary);
        this.isLoading.set(false);
      },
      error: () => this.isLoading.set(false),
    });
    // A side note: the dashboard stays useful if this one call fails.
    this._credentialService.getExpiring().subscribe({ next: (items) => this.expiring.set(items), error: () => {} });
  }
  // #endregion

  // #region Helpers
  uptimeClass(percent: number | null): string {
    if (percent === null) return 'uptime-none';
    if (percent >= 99) return 'uptime-ok';
    return percent >= 95 ? 'uptime-warn' : 'uptime-bad';
  }

  rowDot(row: EndpointUptimeDto): string {
    const percent = row.uptimeDay;
    if (percent === null) return '';
    if (percent >= 99) return 'dot-ok';
    return percent >= 95 ? 'dot-warn' : 'dot-bad';
  }

  runDot(run: CheckRunListItemDto): string {
    if (run.corruptedCount > 0 || run.unreachableCount > 0) return 'dot-bad';
    return run.skippedLockedCount > 0 ? 'dot-warn' : 'dot-ok';
  }
  // #endregion
}

const MIN_BAR_PERCENT = 14; // an hour with a check never rounds down to an invisible sliver

function average(values: (number | null)[]): number | null {
  const known = values.filter((v): v is number => v !== null);
  return known.length === 0 ? null : known.reduce((a, b) => a + b, 0) / known.length;
}

function latencyBars(row: EndpointUptimeDto): (number | null)[] {
  const max = Math.max(0, ...row.latencyByHour.filter((v): v is number => v !== null));
  return row.latencyByHour.map((v) =>
    v === null ? null : Math.max(MIN_BAR_PERCENT, max === 0 ? MIN_BAR_PERCENT : (v / max) * 100),
  );
}
