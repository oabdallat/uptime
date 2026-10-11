import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable } from '@angular/core';
import { Observable } from 'rxjs';
import { CheckRunDetailsDto, EndpointCheckResultDto } from '../dtos/check-run.dto';
import { CreateEndpointDto, EndpointDetailsDto, EndpointListItemDto, UpdateEndpointDto } from '../dtos/endpoint.dto';
import { PagedResponse } from '../dtos/paged-response.dto';
import { DEFAULT_PAGE_SIZE } from '../constants/app.constants';

@Injectable({ providedIn: 'root' })
export class EndpointService {
  // #region DI
  constructor(private readonly _http: HttpClient) {}
  // #endregion

  // #region Queries
  getAll(pageNo = 1, pageSize = DEFAULT_PAGE_SIZE, projectId?: string): Observable<PagedResponse<EndpointListItemDto>> {
    let params = new HttpParams().set('pageNo', pageNo).set('pageSize', pageSize);
    if (projectId) params = params.set('projectId', projectId);
    return this._http.get<PagedResponse<EndpointListItemDto>>('/endpoints', { params });
  }

  getById(id: string): Observable<EndpointDetailsDto> {
    return this._http.get<EndpointDetailsDto>(`/endpoints/${id}`);
  }

  getHistory(id: string, limit = 20): Observable<EndpointCheckResultDto[]> {
    const params = new HttpParams().set('limit', limit);
    return this._http.get<EndpointCheckResultDto[]>(`/endpoints/${id}/history`, { params });
  }
  // #endregion

  // #region Commands
  create(dto: CreateEndpointDto): Observable<EndpointDetailsDto> {
    return this._http.post<EndpointDetailsDto>('/endpoints', dto);
  }

  update(id: string, dto: UpdateEndpointDto): Observable<EndpointDetailsDto> {
    return this._http.put<EndpointDetailsDto>(`/endpoints/${id}`, dto);
  }

  testNow(id: string): Observable<CheckRunDetailsDto> {
    return this._http.post<CheckRunDetailsDto>(`/endpoints/${id}/test-now`, {});
  }

  delete(id: string): Observable<void> {
    return this._http.delete<void>(`/endpoints/${id}`);
  }
  // #endregion
}
