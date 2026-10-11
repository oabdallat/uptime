import { HttpClient } from '@angular/common/http';
import { Injectable } from '@angular/core';
import { Observable } from 'rxjs';
import {
  AppSettingsDto,
  EmailTestResultDto,
  OsTestResultDto,
  SendTestEmailDto,
  SetEmailSettingsDto,
  UpdateMonitoringSettingsDto,
  UpdateNotificationSettingsDto,
} from '../dtos/settings.dto';

@Injectable({ providedIn: 'root' })
export class SettingsService {
  // #region DI
  constructor(private readonly _http: HttpClient) {}
  // #endregion

  // #region Queries
  get(): Observable<AppSettingsDto> {
    return this._http.get<AppSettingsDto>('/settings');
  }
  // #endregion

  // #region Commands
  updateMonitoring(dto: UpdateMonitoringSettingsDto): Observable<AppSettingsDto> {
    return this._http.put<AppSettingsDto>('/settings/monitoring', dto);
  }

  updateNotifications(dto: UpdateNotificationSettingsDto): Observable<AppSettingsDto> {
    return this._http.put<AppSettingsDto>('/settings/notifications', dto);
  }

  sendTestOsNotification(): Observable<OsTestResultDto> {
    return this._http.post<OsTestResultDto>('/settings/notifications/os/test', {});
  }

  setEmailSettings(dto: SetEmailSettingsDto): Observable<AppSettingsDto> {
    return this._http.put<AppSettingsDto>('/settings/email', dto);
  }

  sendTestEmail(dto: SendTestEmailDto): Observable<EmailTestResultDto> {
    return this._http.post<EmailTestResultDto>('/settings/email/test', dto);
  }
  // #endregion
}
