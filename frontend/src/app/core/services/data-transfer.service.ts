import { HttpClient } from '@angular/common/http';
import { Injectable } from '@angular/core';
import { Observable } from 'rxjs';
import {
  DataSummaryDto,
  ExportDataDto,
  ExportFileDto,
  ImportDataDto,
  ImportPreviewDto,
  ImportResultDto,
  InspectImportDto,
} from '../dtos/data-transfer.dto';

@Injectable({ providedIn: 'root' })
export class DataTransferService {
  // #region DI
  constructor(private readonly _http: HttpClient) {}
  // #endregion

  // #region Queries
  getSummary(): Observable<DataSummaryDto> {
    return this._http.get<DataSummaryDto>('/data-transfer/summary');
  }

  export(dto: ExportDataDto): Observable<ExportFileDto> {
    return this._http.post<ExportFileDto>('/data-transfer/export', dto);
  }

  inspect(dto: InspectImportDto): Observable<ImportPreviewDto> {
    return this._http.post<ImportPreviewDto>('/data-transfer/import/inspect', dto);
  }
  // #endregion

  // #region Commands
  import(dto: ImportDataDto): Observable<ImportResultDto> {
    return this._http.post<ImportResultDto>('/data-transfer/import', dto);
  }
  // #endregion
}
