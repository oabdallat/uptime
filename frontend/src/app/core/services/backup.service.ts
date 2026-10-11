import { HttpClient } from '@angular/common/http';
import { Injectable } from '@angular/core';
import { Observable } from 'rxjs';
import {
  BackupFileDto,
  BackupPreviewDto,
  CreateBackupDto,
  InspectBackupDto,
  RestoreBackupDto,
  RestoreResultDto,
} from '../dtos/backup.dto';

@Injectable({ providedIn: 'root' })
export class BackupService {
  // #region DI
  constructor(private readonly _http: HttpClient) {}
  // #endregion

  // #region Queries
  inspect(dto: InspectBackupDto): Observable<BackupPreviewDto> {
    return this._http.post<BackupPreviewDto>('/backups/inspect', dto);
  }
  // #endregion

  // #region Commands
  create(dto: CreateBackupDto): Observable<BackupFileDto> {
    return this._http.post<BackupFileDto>('/backups', dto);
  }

  restore(dto: RestoreBackupDto): Observable<RestoreResultDto> {
    return this._http.post<RestoreResultDto>('/backups/restore', dto);
  }
  // #endregion
}
