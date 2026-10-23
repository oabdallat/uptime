import { HttpClient } from '@angular/common/http';
import { Injectable } from '@angular/core';
import { Observable } from 'rxjs';
import {
  AppSettingsDto,
  ChannelTestResultDto,
  EmailTestResultDto,
  SendTestChannelDto,
  SendTestEmailDto,
  SetChannelDto,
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

  setEmailSettings(dto: SetEmailSettingsDto): Observable<AppSettingsDto> {
    return this._http.put<AppSettingsDto>('/settings/email', dto);
  }

  setChannel(dto: SetChannelDto): Observable<AppSettingsDto> {
    return this._http.put<AppSettingsDto>('/settings/channels', dto);
  }

  sendTestChannel(dto: SendTestChannelDto): Observable<ChannelTestResultDto> {
    return this._http.post<ChannelTestResultDto>('/settings/channels/test', dto);
  }

  sendTestEmail(dto: SendTestEmailDto): Observable<EmailTestResultDto> {
    return this._http.post<EmailTestResultDto>('/settings/email/test', dto);
  }
  // #endregion
}
