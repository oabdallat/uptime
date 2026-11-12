import { HttpClient, HttpResponse } from '@angular/common/http';
import { Injectable } from '@angular/core';
import { Observable, map } from 'rxjs';
import {
  BACKUP_FILE_EXTENSION,
  BackupFileDto,
  BackupPreviewDto,
  CreateBackupDto,
  InspectBackupDto,
  RestoreBackupDto,
  RestoreResultDto,
} from '../dtos/backup.dto';

const FILENAME_PATTERN = /filename\*?=(?:UTF-8'')?"?([^";]+)"?/i;

/** A backup of the desktop app is a file on this computer; one of a hosted server is a download and an upload. */
@Injectable({ providedIn: 'root' })
export class BackupService {
  // #region DI
  constructor(private readonly _http: HttpClient) {}
  // #endregion

  // #region Queries
  inspect(dto: InspectBackupDto): Observable<BackupPreviewDto> {
    return this._http.post<BackupPreviewDto>('/backups/inspect', this._source(dto));
  }
  // #endregion

  // #region Commands
  create(dto: CreateBackupDto): Observable<BackupFileDto> {
    if (dto.directory !== undefined) {
      return this._http
        .post<{ path: string; filename: string }>('/backups', dto)
        .pipe(map(({ path, filename }) => ({ path, filename })));
    }
    return this._http
      .post('/backups', { password: dto.password }, { observe: 'response', responseType: 'blob' })
      .pipe(map((response) => this._toFile(response)));
  }

  restore(dto: RestoreBackupDto): Observable<RestoreResultDto> {
    return this._http.post<RestoreResultDto>('/backups/restore', this._source(dto));
  }
  // #endregion

  // #region Private
  /** A picked file is uploaded as a form; a path is sent as JSON. */
  private _source(
    dto: InspectBackupDto,
  ): FormData | { path: string | undefined; password: string | null } {
    if (!dto.file) {
      return { path: dto.path, password: dto.password };
    }
    const body = new FormData();
    body.append('file', dto.file, dto.file.name);
    if (dto.password) body.append('password', dto.password);
    return body;
  }

  private _toFile(response: HttpResponse<Blob>): BackupFileDto {
    const header = response.headers.get('Content-Disposition') ?? '';
    const filename = FILENAME_PATTERN.exec(header)?.[1];
    return {
      blob: response.body as Blob,
      filename: filename ? decodeURIComponent(filename) : `uptime${BACKUP_FILE_EXTENSION}`,
    };
  }
  // #endregion
}
