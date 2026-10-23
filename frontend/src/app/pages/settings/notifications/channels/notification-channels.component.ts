import { Component, EventEmitter, Input, Output, signal } from '@angular/core';
import { FormBuilder, FormControl, FormGroup, ReactiveFormsModule } from '@angular/forms';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { MessageService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { DialogModule } from 'primeng/dialog';
import { InputTextModule } from 'primeng/inputtext';
import { MessageModule } from 'primeng/message';
import { TagModule } from 'primeng/tag';
import { ToggleSwitchModule } from 'primeng/toggleswitch';
import {
  ChannelDef,
  ChannelFieldDef,
  NOTIFICATION_CHANNELS,
} from '../../../../core/constants/notification-channels.constants';
import {
  AppSettingsDto,
  ChannelKind,
  ChannelSettingsDto,
} from '../../../../core/dtos/settings.dto';
import { SettingsService } from '../../../../core/services/settings.service';

interface TestOutcome {
  ok: boolean;
  message: string;
  detail: string | null;
}

@Component({
  selector: 'app-notification-channels',
  standalone: true,
  imports: [
    ReactiveFormsModule,
    TranslatePipe,
    ButtonModule,
    DialogModule,
    InputTextModule,
    MessageModule,
    TagModule,
    ToggleSwitchModule,
  ],
  templateUrl: './notification-channels.component.html',
})
export class NotificationChannelsComponent {
  // #region DI
  constructor(
    private readonly _settingsService: SettingsService,
    private readonly _fb: FormBuilder,
    private readonly _messageService: MessageService,
    private readonly _translate: TranslateService,
  ) {
    this.form = this._fb.group({ enabled: [false] });
  }
  // #endregion

  // #region Inputs
  @Input() channels: ChannelSettingsDto[] = [];
  @Output() settingsChange = new EventEmitter<AppSettingsDto>();
  // #endregion

  // #region State
  readonly definitions = NOTIFICATION_CHANNELS;
  editing = signal<ChannelDef | null>(null);
  isSaving = signal(false);
  isTesting = signal(false);
  testResult = signal<TestOutcome | null>(null);
  // #endregion

  // #region Form
  form: FormGroup;
  // #endregion

  // #region Dialog
  saved(kind: ChannelKind): ChannelSettingsDto | undefined {
    return this.channels.find((c) => c.kind === kind);
  }

  isSecretSaved(field: ChannelFieldDef): boolean {
    const kind = this.editing()?.kind;
    return !!kind && !!this.saved(kind)?.secretsSet.includes(field.name);
  }

  open(def: ChannelDef): void {
    const saved = this.saved(def.kind);
    this.form = this._fb.group({ enabled: [saved?.enabled ?? false] });
    for (const field of def.fields) {
      this.form.addControl(
        field.name,
        new FormControl(field.secret ? '' : (saved?.fields[field.name] ?? '')),
      );
    }
    this.form.valueChanges.subscribe(() => this.testResult.set(null));
    this.testResult.set(null);
    this.editing.set(def);
  }

  close(): void {
    this.editing.set(null);
  }

  save(): void {
    this._submit(this.form.value.enabled, this._fields(this.editing()!));
  }

  remove(): void {
    const def = this.editing()!;
    this._submit(false, Object.fromEntries(def.fields.map((f) => [f.name, ''])));
  }
  // #endregion

  // #region Test
  sendTest(): void {
    const def = this.editing()!;
    this.isTesting.set(true);
    this.testResult.set(null);
    this._settingsService.sendTestChannel({ kind: def.kind, fields: this._fields(def) }).subscribe({
      next: (result) => {
        this.isTesting.set(false);
        this.testResult.set(
          result.success
            ? {
                ok: true,
                message: this._translate.instant('settings.channelTestSuccess'),
                detail: result.detail,
              }
            : {
                ok: false,
                message: this._translate.instant(
                  `settings.channelTestError.${result.errorCode ?? 'unknown'}`,
                ),
                detail: result.detail,
              },
        );
      },
      error: () => this.isTesting.set(false),
    });
  }
  // #endregion

  // #region Private
  private _fields(def: ChannelDef): Record<string, string | null> {
    return Object.fromEntries(
      def.fields.map((field) => {
        const value = (this.form.value[field.name] ?? '').trim();
        return [field.name, field.secret && !value ? null : value];
      }),
    );
  }

  private _submit(enabled: boolean, fields: Record<string, string | null>): void {
    const def = this.editing()!;
    this.isSaving.set(true);
    this._settingsService.setChannel({ kind: def.kind, enabled, fields }).subscribe({
      next: (settings) => {
        this.settingsChange.emit(settings);
        this._messageService.add({
          severity: 'success',
          summary: this._translate.instant('common.save'),
        });
        this.isSaving.set(false);
        this.editing.set(null);
      },
      error: () => this.isSaving.set(false),
    });
  }
  // #endregion
}
