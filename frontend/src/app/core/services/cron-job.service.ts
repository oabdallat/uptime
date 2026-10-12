import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable } from '@angular/core';
import { Observable } from 'rxjs';
import { CheckRunDetailsDto } from '../dtos/check-run.dto';
import { CreateCronJobDto, CronJobDetailsDto, CronJobListItemDto, UpdateCronJobDto } from '../dtos/cron-job.dto';
import { PagedResponse } from '../dtos/paged-response.dto';
import { DEFAULT_PAGE_SIZE } from '../constants/app.constants';

@Injectable({ providedIn: 'root' })
export class CronJobService {
  // #region DI
  constructor(private readonly _http: HttpClient) {}
  // #endregion

  // #region Queries
  getAll(pageNo = 1, pageSize = DEFAULT_PAGE_SIZE): Observable<PagedResponse<CronJobListItemDto>> {
    const params = new HttpParams().set('pageNo', pageNo).set('pageSize', pageSize);
    return this._http.get<PagedResponse<CronJobListItemDto>>('/cron-jobs', { params });
  }

  getById(id: string): Observable<CronJobDetailsDto> {
    return this._http.get<CronJobDetailsDto>(`/cron-jobs/${id}`);
  }
  // #endregion

  // #region Commands
  create(dto: CreateCronJobDto): Observable<CronJobDetailsDto> {
    return this._http.post<CronJobDetailsDto>('/cron-jobs', dto);
  }

  update(id: string, dto: UpdateCronJobDto): Observable<CronJobDetailsDto> {
    return this._http.put<CronJobDetailsDto>(`/cron-jobs/${id}`, dto);
  }

  enable(id: string): Observable<CronJobDetailsDto> {
    return this._http.post<CronJobDetailsDto>(`/cron-jobs/${id}/enable`, {});
  }

  disable(id: string): Observable<CronJobDetailsDto> {
    return this._http.post<CronJobDetailsDto>(`/cron-jobs/${id}/disable`, {});
  }

  runNow(id: string): Observable<CheckRunDetailsDto> {
    return this._http.post<CheckRunDetailsDto>(`/cron-jobs/${id}/run-now`, {});
  }

  delete(id: string): Observable<void> {
    return this._http.delete<void>(`/cron-jobs/${id}`);
  }
  // #endregion
}
