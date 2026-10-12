export enum TriggerType {
  Once = 'once',
  Interval = 'interval',
  Daily = 'daily',
  Weekly = 'weekly',
  Cron = 'cron',
}

export enum CronJobScope {
  All = 'all',
  Project = 'project',
  Endpoints = 'endpoints',
}

export interface TriggerConfig {
  run_at?: string; // ONCE — ISO datetime
  interval_seconds?: number; // INTERVAL
  hour?: number; // DAILY / WEEKLY
  minute?: number; // DAILY / WEEKLY
  days_of_week?: number[]; // WEEKLY — 0=Mon..6=Sun
  expression?: string; // CRON — raw crontab expression
}

export interface CronJobListItemDto {
  readonly id: string;
  readonly name: string;
  readonly triggerType: TriggerType;
  readonly timezone: string;
  readonly scopeType: CronJobScope;
  readonly projectId: string | null;
  readonly endpointCount: number;
  readonly isEnabled: boolean;
  readonly lastRunAt: string | null;
  readonly nextRunAt: string | null;
  readonly createdAt: string;
}

export interface CronJobDetailsDto {
  readonly id: string;
  readonly name: string;
  readonly triggerType: TriggerType;
  readonly triggerConfig: TriggerConfig;
  readonly timezone: string;
  readonly scopeType: CronJobScope;
  readonly projectId: string | null;
  readonly endpointIds: string[];
  readonly isEnabled: boolean;
  readonly lastRunAt: string | null;
  readonly nextRunAt: string | null;
  readonly createdAt: string;
  readonly updatedAt: string;
}

export interface CreateCronJobDto {
  name: string;
  triggerType: TriggerType;
  triggerConfig: TriggerConfig;
  timezone: string;
  scopeType: CronJobScope;
  projectId?: string | null;
  endpointIds?: string[];
}

export type UpdateCronJobDto = CreateCronJobDto;
