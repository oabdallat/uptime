import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';
import { CompleteServerSetupDto, DatabaseChoiceDto, DatabaseTestResultDto } from '../dtos/server-setup.dto';
import { SessionStatusDto } from '../dtos/session.dto';

@Injectable({ providedIn: 'root' })
export class ServerSetupService {
  private readonly _http = inject(HttpClient);

  testDatabase(setupCode: string, database: DatabaseChoiceDto): Observable<DatabaseTestResultDto> {
    return this._http.post<DatabaseTestResultDto>('/server-setup/test-database', { setupCode, database });
  }

  /** Creates the database and the admin account, and signs the admin in. */
  complete(dto: CompleteServerSetupDto): Observable<SessionStatusDto> {
    return this._http.post<SessionStatusDto>('/server-setup', dto);
  }
}
