import { Component, OnInit, signal, viewChild } from '@angular/core';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { MessageService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { DataSummaryDto } from '../../../core/dtos/data-transfer.dto';
import { ApiBridgeService } from '../../../core/services/api-bridge.service';
import { DataTransferService } from '../../../core/services/data-transfer.service';
import { RuntimeService } from '../../../core/services/runtime.service';
import { BackupDialogComponent } from './dialogs/backup-dialog.component';
import { ExportDialogComponent } from './dialogs/export-dialog.component';
import { ImportDialogComponent } from './dialogs/import-dialog.component';
import { RestoreDialogComponent } from './dialogs/restore-dialog.component';

/** Only actions live here; each one opens its own dialog and asks for what it needs there. */
@Component({
  selector: 'app-settings-data',
  standalone: true,
  imports: [
    TranslatePipe,
    ButtonModule,
    ExportDialogComponent,
    ImportDialogComponent,
    BackupDialogComponent,
    RestoreDialogComponent,
  ],
  templateUrl: './data.component.html',
})
export class DataComponent implements OnInit {
  // #region DI
  constructor(
    private readonly _apiBridge: ApiBridgeService,
    protected readonly runtime: RuntimeService,
    private readonly _dataTransfer: DataTransferService,
    private readonly _messageService: MessageService,
    private readonly _translate: TranslateService,
  ) {}
  // #endregion

  // #region State
  summary = signal<DataSummaryDto | null>(null);
  exportOpen = signal(false);
  backupOpen = signal(false);
  restoreOpen = signal(false);

  private readonly _importDialog = viewChild.required(ImportDialogComponent);
  // #endregion

  // #region Lifecycle
  ngOnInit(): void {
    this.loadSummary();
  }

  loadSummary(): void {
    this._dataTransfer.getSummary().subscribe((summary) => this.summary.set(summary));
  }
  // #endregion

  // #region Commands
  startImport(): void {
    this._importDialog().start();
  }

  openDataFolder(): void {
    this._apiBridge.openDataFolder().then((opened) => {
      if (!opened) {
        this._messageService.add({
          severity: 'error',
          summary: this._translate.instant('settings.openDataFolderUnavailable'),
        });
      }
    });
  }
  // #endregion
}
