import { DatePipe } from '@angular/common';
import { Component, OnInit, signal } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';
import { ButtonModule } from 'primeng/button';
import { DialogModule } from 'primeng/dialog';
import { TableLazyLoadEvent, TableModule } from 'primeng/table';
import { TagModule } from 'primeng/tag';
import { RowActivateDirective } from '../../../core/directives/row-activate.directive';
import {
  CheckResultStatus,
  CheckRunDetailsDto,
  CheckRunListItemDto,
} from '../../../core/dtos/check-run.dto';
import { CronJobListItemDto } from '../../../core/dtos/cron-job.dto';
import { EndpointListItemDto } from '../../../core/dtos/endpoint.dto';
import { CheckRunService } from '../../../core/services/check-run.service';
import { CronJobService } from '../../../core/services/cron-job.service';
import { EndpointService } from '../../../core/services/endpoint.service';
import { DEFAULT_PAGE_SIZE } from '../../../core/constants/app.constants';
import { fetchAllPages } from '../../../core/utils/paging.util';

@Component({
  selector: 'app-check-runs',
  standalone: true,
  imports: [
    DatePipe,
    TranslatePipe,
    ButtonModule,
    TableModule,
    DialogModule,
    TagModule,
    RowActivateDirective,
  ],
  templateUrl: './check-runs.component.html',
  styleUrl: './check-runs.component.scss',
})
export class CheckRunsComponent implements OnInit {
  // #region DI
  constructor(
    private readonly _checkRunService: CheckRunService,
    private readonly _endpointService: EndpointService,
    private readonly _cronJobService: CronJobService,
  ) {}
  // #endregion

  // #region State
  items = signal<CheckRunListItemDto[]>([]);
  totalCount = signal(0);
  isLoading = signal(false);
  showDetail = signal(false);
  detail = signal<CheckRunDetailsDto | null>(null);
  endpoints = signal<EndpointListItemDto[]>([]);
  cronJobs = signal<CronJobListItemDto[]>([]);

  pageSize = DEFAULT_PAGE_SIZE;
  currentPage = 1;

  readonly CheckResultStatus = CheckResultStatus;
  // #endregion

  // #region Lifecycle
  ngOnInit(): void {
    fetchAllPages((page, size) => this._endpointService.getAll(page, size)).subscribe((endpoints) =>
      this.endpoints.set(endpoints),
    );
    fetchAllPages((page, size) => this._cronJobService.getAll(page, size)).subscribe((cronJobs) =>
      this.cronJobs.set(cronJobs),
    );
    this.load();
  }
  // #endregion

  // #region Data loading
  load(): void {
    this.isLoading.set(true);
    this._checkRunService.getAll(this.currentPage, this.pageSize).subscribe({
      next: (r) => {
        this.items.set(r.data);
        this.totalCount.set(r.totalCount);
        this.isLoading.set(false);
      },
      error: () => this.isLoading.set(false),
    });
  }

  onPageChange(event: TableLazyLoadEvent): void {
    this.currentPage = Math.floor((event.first ?? 0) / this.pageSize) + 1;
    this.load();
  }

  endpointName(endpointId: string): string {
    return this.endpoints().find((e) => e.id === endpointId)?.name ?? endpointId;
  }

  cronJobName(cronJobId: string): string {
    return this.cronJobs().find((c) => c.id === cronJobId)?.name ?? cronJobId;
  }
  // #endregion

  // #region Detail
  openDetail(item: CheckRunListItemDto): void {
    this._checkRunService.getById(item.id).subscribe((detail) => {
      this.detail.set(detail);
      this.showDetail.set(true);
    });
  }

  closeDetail(): void {
    this.showDetail.set(false);
  }
  // #endregion

  // #region Display helpers
  runSeverity(run: CheckRunListItemDto): 'success' | 'danger' | 'warn' {
    if (run.corruptedCount > 0 || run.unreachableCount > 0) return 'danger';
    if (run.skippedLockedCount > 0) return 'warn';
    return 'success';
  }

  runLabel(run: CheckRunListItemDto): { key: string; params?: { count: number } } {
    const failed = run.corruptedCount + run.unreachableCount;
    if (failed > 0) return { key: 'checkRuns.runFailed', params: { count: failed } };
    if (run.skippedLockedCount > 0) return { key: 'checkRuns.resultSkippedLocked' };
    return { key: 'dashboard.healthy' };
  }

  resultSeverity(status: CheckResultStatus): 'success' | 'danger' | 'warn' {
    switch (status) {
      case CheckResultStatus.Healthy:
        return 'success';
      case CheckResultStatus.SkippedLocked:
        return 'warn';
      default:
        return 'danger';
    }
  }

  resultLabelKey(status: CheckResultStatus): string {
    switch (status) {
      case CheckResultStatus.Healthy:
        return 'checkRuns.resultHealthy';
      case CheckResultStatus.Corrupted:
        return 'checkRuns.resultCorrupted';
      case CheckResultStatus.Unreachable:
        return 'checkRuns.resultUnreachable';
      case CheckResultStatus.SkippedLocked:
        return 'checkRuns.resultSkippedLocked';
    }
  }
  // #endregion
}
