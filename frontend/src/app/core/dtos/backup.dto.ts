export const BACKUP_FILE_EXTENSION = '.uptimebackup';
export const MIN_BACKUP_PASSWORD_LENGTH = 8;

// #region Create

export interface CreateBackupDto {
  directory: string;
  password: string | null;
}

export interface BackupFileDto {
  readonly path: string;
  readonly filename: string;
  readonly sizeBytes: number;
  readonly createdAt: string;
}

// #endregion Create

// #region Restore

export interface InspectBackupDto {
  path: string;
  password: string | null;
}

export type RestoreBackupDto = InspectBackupDto;

export interface BackupCountsDto {
  readonly projects: number;
  readonly endpoints: number;
  readonly cronJobs: number;
  readonly checkRuns: number;
}

export interface BackupPreviewDto {
  readonly encrypted: boolean;
  readonly requiresPassword: boolean;
  readonly createdAt: string;
  readonly appVersion: string;
  readonly sizeBytes: number;
  readonly counts: BackupCountsDto | null;
  readonly vaultProtected: boolean | null;
  readonly willUpgrade: boolean;
}

export interface RestoreResultDto {
  readonly requiresUnlock: boolean;
  readonly safetyBackupPath: string | null;
}

// #endregion Restore
