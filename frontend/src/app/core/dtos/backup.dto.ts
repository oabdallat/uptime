export const BACKUP_FILE_EXTENSION = '.uptimebackup';
export const MIN_BACKUP_PASSWORD_LENGTH = 8;

// #region Create

export interface CreateBackupDto {
  /** The folder to write the backup to (desktop app). Left out on a server, which hands the file to the browser. */
  directory?: string;
  password: string | null;
}

export interface BackupFileDto {
  readonly filename: string;
  /** Where the file was written on this computer (desktop app). */
  readonly path?: string;
  /** The file as the server sent it, ready for the browser to save (hosted server). */
  readonly blob?: Blob;
}

// #endregion Create

// #region Restore

export interface InspectBackupDto {
  /** The file's path on this computer (desktop app). */
  path?: string;
  /** The file picked in the browser, uploaded to the server (hosted server). */
  file?: File;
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
