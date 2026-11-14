import { HttpClient } from '@angular/common/http';
import { Injectable } from '@angular/core';
import { Observable, map } from 'rxjs';
import {
  CreateCredentialDto,
  CredentialDto,
  CredentialValueDto,
  EnvFileDto,
  ExpiringCredentialDto,
  UpdateCredentialDto,
} from '../dtos/credential.dto';
import { CredentialAccessService } from './credential-access.service';

const FILENAME_PATTERN = /filename="?([^";]+)"?/i;

@Injectable({ providedIn: 'root' })
export class CredentialService {
  // #region DI
  constructor(
    private readonly _http: HttpClient,
    private readonly _access: CredentialAccessService,
  ) {}
  // #endregion

  // #region Queries
  getAll(projectId: string, environmentId: string): Observable<CredentialDto[]> {
    return this._http.get<CredentialDto[]>(this._url(projectId, environmentId));
  }

  getExpiring(): Observable<ExpiringCredentialDto[]> {
    return this._http.get<ExpiringCredentialDto[]>('/credentials/expiring');
  }
  // #endregion

  // #region Commands (each needs a fresh access grant)
  create(projectId: string, environmentId: string, dto: CreateCredentialDto): Observable<CredentialDto> {
    return this._http.post<CredentialDto>(this._url(projectId, environmentId), dto, this._grant());
  }

  update(
    projectId: string,
    environmentId: string,
    id: string,
    dto: UpdateCredentialDto,
  ): Observable<CredentialDto> {
    return this._http.put<CredentialDto>(`${this._url(projectId, environmentId)}/${id}`, dto, this._grant());
  }

  delete(projectId: string, environmentId: string, id: string): Observable<void> {
    return this._http.delete<void>(`${this._url(projectId, environmentId)}/${id}`, this._grant());
  }

  reveal(projectId: string, environmentId: string, id: string): Observable<CredentialValueDto> {
    return this._http.post<CredentialValueDto>(
      `${this._url(projectId, environmentId)}/${id}/reveal`,
      null,
      this._grant(),
    );
  }

  /** The environment's secrets as a .env file. Asked for as a blob so an error body can still be read. */
  exportEnv(projectId: string, environmentId: string): Observable<EnvFileDto> {
    return this._http
      .post(`${this._url(projectId, environmentId)}/export-env`, null, {
        ...this._grant(),
        observe: 'response',
        responseType: 'blob',
      })
      .pipe(
        map((response) => ({
          filename: FILENAME_PATTERN.exec(response.headers.get('Content-Disposition') ?? '')?.[1] ?? '.env',
          blob: response.body as Blob,
        })),
      );
  }
  // #endregion

  // #region Private
  private _url(projectId: string, environmentId: string): string {
    return `/projects/${projectId}/monitoring/environments/${environmentId}/credentials`;
  }

  private _grant(): { headers: ReturnType<CredentialAccessService['grantHeaders']> } {
    return { headers: this._access.grantHeaders() };
  }
  // #endregion
}
