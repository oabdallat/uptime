export enum CheckResultStatus {
  Healthy = 'healthy',
  Corrupted = 'corrupted',
  Unreachable = 'unreachable',
  SkippedLocked = 'skipped_locked',
}

export interface EndpointCheckResultDto {
  readonly id: string;
  readonly checkRunId: string;
  readonly endpointId: string;
  readonly status: CheckResultStatus;
  readonly httpStatus: number | null;
  readonly durationMs: number | null;
  readonly error: string | null;
  readonly createdAt: string;
}

export interface CheckRunListItemDto {
  readonly id: string;
  readonly cronJobId: string | null;
  readonly startedAt: string;
  readonly finishedAt: string | null;
  readonly totalCount: number;
  readonly healthyCount: number;
  readonly corruptedCount: number;
  readonly unreachableCount: number;
  readonly skippedLockedCount: number;
}

export interface CheckRunDetailsDto extends CheckRunListItemDto {
  readonly results: EndpointCheckResultDto[];
}
