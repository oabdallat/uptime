import { CheckRunListItemDto } from './check-run.dto';

export interface EndpointUptimeDto {
  readonly endpointId: string;
  readonly name: string;
  readonly uptimeDay: number | null;
  readonly uptimeWeek: number | null;
  readonly uptimeMonth: number | null;
  readonly avgLatencyMs: number | null;
  readonly latencyByHour: (number | null)[];
}

export interface DashboardSummaryDto {
  readonly totalProjects: number;
  readonly activeProjects: number;
  readonly totalEndpoints: number;
  readonly healthyCount: number;
  readonly corruptedCount: number;
  readonly unreachableCount: number;
  readonly unknownCount: number;
  readonly enabledCronJobs: number;
  readonly recentCheckRuns: CheckRunListItemDto[];
  readonly endpointUptime: EndpointUptimeDto[];
}
