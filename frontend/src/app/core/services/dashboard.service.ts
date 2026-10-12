import { HttpClient } from '@angular/common/http';
import { Injectable } from '@angular/core';
import { Observable } from 'rxjs';
import { DashboardSummaryDto } from '../dtos/dashboard.dto';

@Injectable({ providedIn: 'root' })
export class DashboardService {
  // #region DI
  constructor(private readonly _http: HttpClient) {}
  // #endregion

  // #region Queries
  getSummary(): Observable<DashboardSummaryDto> {
    return this._http.get<DashboardSummaryDto>('/dashboard');
  }
  // #endregion
}
