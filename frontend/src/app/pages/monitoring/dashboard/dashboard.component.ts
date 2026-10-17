import { DatePipe } from '@angular/common';
import { Component, OnInit, computed, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { TranslatePipe } from '@ngx-translate/core';
import { TableModule } from 'primeng/table';
import { CheckRunListItemDto } from '../../../core/dtos/check-run.dto';
import { DashboardSummaryDto, EndpointUptimeDto } from '../../../core/dtos/dashboard.dto';
import { DashboardService } from '../../../core/services/dashboard.service';

@Component({
  selector: 'app-dashboard',
  standalone: true,
  imports: [RouterLink, DatePipe, TranslatePipe, TableModule],
  templateUrl: './dashboard.component.html',
  styleUrl: './dashboard.component.scss',
})
export class DashboardComponent implements OnInit {
  // #region DI
  constructor(private readonly _dashboardService: DashboardService) {}
  // #endregion

  // #region State
  summary = signal<DashboardSummaryDto | null>(null);
  isLoading = signal(false);
  uptimeRows = computed(() =>
    (this.summary()?.endpointUptime ?? []).map((row) => ({
      ...row,
      sparkline: sparklinePoints(row),
    })),
  );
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
        route: '/monitoring/projects',
        titleKey: 'dashboard.stepProject',
        hintKey: 'dashboard.stepProjectHint',
        done: (s?.totalProjects ?? 0) > 0,
      },
      {
        route: '/monitoring/endpoints',
        titleKey: 'dashboard.stepEndpoint',
        hintKey: 'dashboard.stepEndpointHint',
        done: (s?.totalEndpoints ?? 0) > 0,
      },
      {
        route: '/monitoring/cron-jobs',
        titleKey: 'dashboard.stepSchedule',
        hintKey: 'dashboard.stepScheduleHint',
        done: (s?.enabledCronJobs ?? 0) > 0,
      },
    ];
  });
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
  }
  // #endregion

  // #region Helpers
  uptimeClass(percent: number | null): string {
    if (percent === null || percent >= 99) return '';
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

const SPARK_WIDTH = 120;
const SPARK_HEIGHT = 28;

function sparklinePoints(row: EndpointUptimeDto): string {
  const series = row.latencyByHour;
  const known = series.filter((v): v is number => v !== null);
  if (known.length < 2) return '';
  const max = Math.max(...known);
  const step = SPARK_WIDTH / Math.max(series.length - 1, 1);
  return series
    .map((v, i) =>
      v === null
        ? null
        : `${(i * step).toFixed(1)},${(SPARK_HEIGHT - (max === 0 ? 0 : (v / max) * (SPARK_HEIGHT - 2)) - 1).toFixed(1)}`,
    )
    .filter((p): p is string => p !== null)
    .join(' ');
}
