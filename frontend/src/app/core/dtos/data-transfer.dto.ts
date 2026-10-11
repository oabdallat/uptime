export enum DataCategory {
  Projects = 'projects',
  CronJobs = 'cron_jobs',
  Settings = 'settings',
  EmailCredentials = 'email_credentials',
}

export enum ImportConflictStrategy {
  Skip = 'skip',
  Overwrite = 'overwrite',
}

export const MERGEABLE_CATEGORIES: readonly DataCategory[] = [
  DataCategory.Projects,
  DataCategory.CronJobs,
];

// #region Summary

export interface DataSummaryDto {
  readonly projects: number;
  readonly environments: number;
  readonly endpoints: number;
  readonly cronJobs: number;
  readonly hasEmailCredentials: boolean;
}

// #endregion Summary

// #region Export

export interface ExportDataDto {
  categories: DataCategory[];
  password?: string;
}

export interface ExportFileDto {
  readonly filename: string;
  readonly content: string;
  readonly encrypted: boolean;
}

// #endregion Export

// #region Import

export interface InspectImportDto {
  content: string;
  password?: string;
}

export interface ImportItemSummaryDto {
  readonly category: DataCategory;
  readonly count: number;
  readonly detailCount: number;
  readonly existingCount: number;
}

export interface ImportPreviewDto {
  readonly encrypted: boolean;
  readonly requiresPassword: boolean;
  readonly exportedAt: string | null;
  readonly appVersion: string | null;
  readonly items: ImportItemSummaryDto[];
}

export interface ImportDataDto extends InspectImportDto {
  categories: DataCategory[];
  conflictStrategy: ImportConflictStrategy;
}

export interface ImportCountsDto {
  readonly kind: string;
  readonly created: number;
  readonly updated: number;
  readonly skipped: number;
}

export interface ImportWarningDto {
  readonly code: string;
  readonly item: string;
}

export interface ImportResultDto {
  readonly counts: ImportCountsDto[];
  readonly warnings: ImportWarningDto[];
}

// #endregion Import
