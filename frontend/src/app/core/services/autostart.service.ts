import { HttpClient } from '@angular/common/http';
import { Injectable } from '@angular/core';
import { Observable } from 'rxjs';
import { AutostartDto, SetAutostartDto } from '../dtos/autostart.dto';

@Injectable({ providedIn: 'root' })
export class AutostartService {
  // #region DI
  constructor(private readonly _http: HttpClient) {}
  // #endregion

  // #region Queries
  get(): Observable<AutostartDto> {
    return this._http.get<AutostartDto>('/autostart');
  }
  // #endregion

  // #region Commands
  set(dto: SetAutostartDto): Observable<AutostartDto> {
    return this._http.put<AutostartDto>('/autostart', dto);
  }
  // #endregion
}
