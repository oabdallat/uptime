import { HttpClient } from '@angular/common/http';
import { Injectable } from '@angular/core';
import { Observable, of, switchMap } from 'rxjs';
import { SetupStatusDto } from '../dtos/setup.dto';

@Injectable({ providedIn: 'root' })
export class SetupService {
  // #region DI
  constructor(private readonly _http: HttpClient) {}
  // #endregion

  // #region Queries
  getStatus(): Observable<SetupStatusDto> {
    return this._http.get<SetupStatusDto>('/setup');
  }
  // #endregion

  // #region Commands
  complete(): Observable<SetupStatusDto> {
    return this._http.post<SetupStatusDto>('/setup/complete', {});
  }

  ensureCompleted(): Observable<SetupStatusDto> {
    return this.getStatus().pipe(
      switchMap((status) => (status.isCompleted ? of(status) : this.complete())),
    );
  }
  // #endregion
}
