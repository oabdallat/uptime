import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable } from '@angular/core';
import { Observable } from 'rxjs';
import { CheckRunDetailsDto, CheckRunListItemDto } from '../dtos/check-run.dto';
import { PagedResponse } from '../dtos/paged-response.dto';
import { DEFAULT_PAGE_SIZE } from '../constants/app.constants';

@Injectable({ providedIn: 'root' })
export class CheckRunService {
  // #region DI
  constructor(private readonly _http: HttpClient) {}
  // #endregion

  // #region Queries
  getAll(pageNo = 1, pageSize = DEFAULT_PAGE_SIZE, cronJobId?: string): Observable<PagedResponse<CheckRunListItemDto>> {
    let params = new HttpParams().set('pageNo', pageNo).set('pageSize', pageSize);
    if (cronJobId) params = params.set('cronJobId', cronJobId);
    return this._http.get<PagedResponse<CheckRunListItemDto>>('/check-runs', { params });
  }

  getById(id: string): Observable<CheckRunDetailsDto> {
    return this._http.get<CheckRunDetailsDto>(`/check-runs/${id}`);
  }
  // #endregion
}
