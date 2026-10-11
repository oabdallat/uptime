import { DatePipe } from '@angular/common';
import { Component, OnInit, computed, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { TranslatePipe } from '@ngx-translate/core';
import { CardModule } from 'primeng/card';
import { TableModule } from 'primeng/table';
import { TagModule } from 'primeng/tag';
import { CheckRunListItemDto } from '../../../core/dtos/check-run.dto';
import { DashboardSummaryDto, EndpointUptimeDto } from '../../../core/dtos/dashboard.dto';
import { DashboardService } from '../../../core/services/dashboard.service';

@Component({
  selector: 'app-dashboard',
  standalone: true,
  imports: [RouterLink, DatePipe, TranslatePipe, CardModule, TagModule, TableModule],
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
    if (percent === null) return '';
    if (percent >= 99) return 'uptime-good';
    return percent >= 95 ? 'uptime-warn' : 'uptime-bad';
  }

  resultSeverity(run: CheckRunListItemDto): 'success' | 'danger' | 'warn' {
    if (run.corruptedCount > 0 || run.unreachableCount > 0) return 'danger';
    if (run.skippedLockedCount > 0) return 'warn';
    return 'success';
  }
  // #endregion
}

const SPARK_WIDTH = 120;
const SPARK_HEIGHT = 28;

function sparklinePoints(row: EndpointUptimeDto): string {
  const series = row.latencyByHour;
  const known = series.filter((v): v is number => v !== null);
  if (known.length === 0) return '';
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
