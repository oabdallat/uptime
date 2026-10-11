import { HttpClient } from '@angular/common/http';
import { Injectable } from '@angular/core';
import { Observable } from 'rxjs';
import { TryHttpRequestDto, TryHttpRequestResultDto } from '../dtos/http-test.dto';

@Injectable({ providedIn: 'root' })
export class HttpTestService {
  // #region DI
  constructor(private readonly _http: HttpClient) {}
  // #endregion

  tryRequest(dto: TryHttpRequestDto): Observable<TryHttpRequestResultDto> {
    return this._http.post<TryHttpRequestResultDto>('/http-test', dto);
  }
}
