import { Component, OnInit, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { MessageService } from 'primeng/api';
import { CheckboxModule } from 'primeng/checkbox';
import { MessageModule } from 'primeng/message';
import { AutostartDto } from '../../../core/dtos/autostart.dto';
import { AutostartService } from '../../../core/services/autostart.service';

@Component({
  selector: 'app-settings-general',
  standalone: true,
  imports: [FormsModule, TranslatePipe, CheckboxModule, MessageModule],
  templateUrl: './general.component.html',
})
export class GeneralComponent implements OnInit {
  // #region DI
  constructor(
    private readonly _autostartService: AutostartService,
    private readonly _messageService: MessageService,
    private readonly _translate: TranslateService,
  ) {}
  // #endregion

  // #region State
  autostart = signal<AutostartDto | null>(null);
  isSaving = signal(false);
  // #endregion

  // #region Lifecycle
  ngOnInit(): void {
    this._autostartService.get().subscribe((autostart) => this.autostart.set(autostart));
  }
  // #endregion

  // #region Actions
  setAutostart(enabled: boolean): void {
    this.isSaving.set(true);
    this._autostartService.set({ enabled }).subscribe({
      next: (autostart) => {
        this.autostart.set(autostart);
        this._messageService.add({
          severity: 'success',
          summary: this._translate.instant('common.save'),
        });
        this.isSaving.set(false);
      },
      error: () => {
        this.autostart.update((current) => (current ? { ...current } : current));
        this.isSaving.set(false);
      },
    });
  }
  // #endregion
}
