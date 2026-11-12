import { HttpClient } from '@angular/common/http';
import { Injectable, signal } from '@angular/core';
import { Observable, tap } from 'rxjs';
import { LoginDto, SessionStatusDto } from '../dtos/session.dto';

@Injectable({ providedIn: 'root' })
export class SessionService {
  // #region DI
  constructor(private readonly _http: HttpClient) {}
  // #endregion

  // #region State
  readonly status = signal<SessionStatusDto | null>(null);
  // #endregion

  // #region Queries
  refresh(): Observable<SessionStatusDto> {
    return this._http.get<SessionStatusDto>('/session').pipe(tap((s) => this.status.set(s)));
  }
  // #endregion

  // #region Commands
  login(dto: LoginDto): Observable<SessionStatusDto> {
    return this._http.post<SessionStatusDto>('/session', dto).pipe(tap((s) => this.status.set(s)));
  }

  logout(): Observable<SessionStatusDto> {
    return this._http.delete<SessionStatusDto>('/session').pipe(tap((s) => this.status.set(s)));
  }
  // #endregion
}
