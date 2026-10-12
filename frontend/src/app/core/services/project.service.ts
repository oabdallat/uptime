import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable } from '@angular/core';
import { Observable } from 'rxjs';
import { PagedResponse } from '../dtos/paged-response.dto';
import {
  AddProjectEnvironmentDto,
  CreateProjectDto,
  EnableMonitoringDto,
  ProjectCapability,
  ProjectDetailsDto,
  ProjectEnvironmentDto,
  ProjectListItemDto,
  ProjectMonitoringProfileDto,
  UpdateProjectDto,
  UpdateProjectEnvironmentDto,
} from '../dtos/project.dto';
import { DEFAULT_PAGE_SIZE } from '../constants/app.constants';

@Injectable({ providedIn: 'root' })
export class ProjectService {
  // #region DI
  constructor(private readonly _http: HttpClient) {}
  // #endregion

  // #region Queries
  getAll(
    pageNo = 1,
    pageSize = DEFAULT_PAGE_SIZE,
    capability?: ProjectCapability,
  ): Observable<PagedResponse<ProjectListItemDto>> {
    let params = new HttpParams().set('pageNo', pageNo).set('pageSize', pageSize);
    if (capability) params = params.set('capability', capability);
    return this._http.get<PagedResponse<ProjectListItemDto>>('/projects', { params });
  }

  getById(id: string): Observable<ProjectDetailsDto> {
    return this._http.get<ProjectDetailsDto>(`/projects/${id}`);
  }
  // #endregion

  // #region Identity commands
  create(dto: CreateProjectDto): Observable<ProjectDetailsDto> {
    return this._http.post<ProjectDetailsDto>('/projects', dto);
  }

  update(id: string, dto: UpdateProjectDto): Observable<ProjectDetailsDto> {
    return this._http.put<ProjectDetailsDto>(`/projects/${id}`, dto);
  }

  delete(id: string): Observable<void> {
    return this._http.delete<void>(`/projects/${id}`);
  }
  // #endregion

  // #region Monitoring capability
  enableMonitoring(id: string, dto: EnableMonitoringDto): Observable<ProjectMonitoringProfileDto> {
    return this._http.post<ProjectMonitoringProfileDto>(`/projects/${id}/monitoring`, dto);
  }

  disableMonitoring(id: string): Observable<void> {
    return this._http.delete<void>(`/projects/${id}/monitoring`);
  }
  // #endregion

  // #region Environments
  addEnvironment(id: string, dto: AddProjectEnvironmentDto): Observable<ProjectEnvironmentDto> {
    return this._http.post<ProjectEnvironmentDto>(`/projects/${id}/monitoring/environments`, dto);
  }

  updateEnvironment(
    id: string,
    environmentId: string,
    dto: UpdateProjectEnvironmentDto,
  ): Observable<ProjectEnvironmentDto> {
    return this._http.put<ProjectEnvironmentDto>(
      `/projects/${id}/monitoring/environments/${environmentId}`,
      dto,
    );
  }

  removeEnvironment(id: string, environmentId: string): Observable<void> {
    return this._http.delete<void>(`/projects/${id}/monitoring/environments/${environmentId}`);
  }
  // #endregion
}
