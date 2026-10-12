import { HttpClient } from '@angular/common/http';
import { Injectable } from '@angular/core';
import { Observable } from 'rxjs';
import {
  ChangeVaultPasswordDto,
  RemoveVaultPasswordDto,
  SetVaultPasswordDto,
  UnlockVaultDto,
  VaultAutoLockDto,
  VaultStatusDto,
  WindowsLockDto,
} from '../dtos/vault.dto';

@Injectable({ providedIn: 'root' })
export class VaultService {
  // #region DI
  constructor(private readonly _http: HttpClient) {}
  // #endregion

  // #region Queries
  getStatus(): Observable<VaultStatusDto> {
    return this._http.get<VaultStatusDto>('/vault/status');
  }
  getWindowsLock(): Observable<WindowsLockDto> {
    return this._http.get<WindowsLockDto>('/vault/windows-lock');
  }
  getAutoLock(): Observable<VaultAutoLockDto> {
    return this._http.get<VaultAutoLockDto>('/vault/auto-lock');
  }
  // #endregion

  // #region Commands
  setup(dto: SetVaultPasswordDto): Observable<VaultStatusDto> {
    return this._http.post<VaultStatusDto>('/vault/password', dto);
  }
  changePassword(dto: ChangeVaultPasswordDto): Observable<VaultStatusDto> {
    return this._http.put<VaultStatusDto>('/vault/password', dto);
  }
  removePassword(dto: RemoveVaultPasswordDto): Observable<VaultStatusDto> {
    return this._http.request<VaultStatusDto>('DELETE', '/vault/password', { body: dto });
  }
  unlock(dto: UnlockVaultDto): Observable<VaultStatusDto> {
    return this._http.post<VaultStatusDto>('/vault/unlock', dto);
  }
  unlockWithWindows(): Observable<VaultStatusDto> {
    return this._http.post<VaultStatusDto>('/vault/unlock/windows', {});
  }
  enableWindowsLock(): Observable<VaultStatusDto> {
    return this._http.post<VaultStatusDto>('/vault/windows-lock', {});
  }
  disableWindowsLock(): Observable<VaultStatusDto> {
    return this._http.delete<VaultStatusDto>('/vault/windows-lock');
  }
  lock(): Observable<VaultStatusDto> {
    return this._http.post<VaultStatusDto>('/vault/lock', {});
  }
  setAutoLock(dto: VaultAutoLockDto): Observable<VaultAutoLockDto> {
    return this._http.put<VaultAutoLockDto>('/vault/auto-lock', dto);
  }
  // #endregion
}
