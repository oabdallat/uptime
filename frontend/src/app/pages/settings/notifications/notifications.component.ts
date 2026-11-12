import { Component, OnInit, signal } from '@angular/core';
import { FormBuilder, FormGroup, ReactiveFormsModule, Validators } from '@angular/forms';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { MessageService } from 'primeng/api';
import { AutoCompleteModule } from 'primeng/autocomplete';
import { ButtonModule } from 'primeng/button';
import { DialogModule } from 'primeng/dialog';
import { InputNumberModule } from 'primeng/inputnumber';
import { InputTextModule } from 'primeng/inputtext';
import { MessageModule } from 'primeng/message';
import { ToggleSwitchModule } from 'primeng/toggleswitch';
import { SelectModule } from 'primeng/select';
import { TagModule } from 'primeng/tag';
import { switchMap } from 'rxjs';
import { ValidationMessageComponent } from '../../../core/components/validation-message/validation-message.component';
import { AppSettingsDto, SmtpSecurity } from '../../../core/dtos/settings.dto';
import { RuntimeService } from '../../../core/services/runtime.service';
import { SettingsService } from '../../../core/services/settings.service';
import { HasUnsavedChanges } from '../../../core/guards/unsaved-changes.guard';
import { NotificationChannelsComponent } from './channels/notification-channels.component';
import { validateOnSubmit, showValidation } from '../../../core/utils/form-validation.util';

interface TestOutcome {
  ok: boolean;
  message: string;
  detail: string | null;
}

@Component({
  selector: 'app-settings-notifications',
  standalone: true,
  imports: [
    ReactiveFormsModule,
    TranslatePipe,
    AutoCompleteModule,
    ButtonModule,
    DialogModule,
    InputNumberModule,
    InputTextModule,
    MessageModule,
    ToggleSwitchModule,
    SelectModule,
    TagModule,
    ValidationMessageComponent,
    NotificationChannelsComponent,
  ],
  templateUrl: './notifications.component.html',
})
export class NotificationsComponent implements OnInit, HasUnsavedChanges {
  // #region DI
  constructor(
    private readonly _settingsService: SettingsService,
    protected readonly runtime: RuntimeService,
    private readonly _fb: FormBuilder,
    private readonly _messageService: MessageService,
    private readonly _translate: TranslateService,
  ) {
    this.form = this._fb.group({
      osEnabled: [true],
      renotifyAfterHours: [24, [Validators.required, Validators.min(1), Validators.max(720)]],
    });
    this.emailForm = this._fb.group({
      smtpHost: [''],
      smtpPort: [587, [Validators.required, Validators.min(1), Validators.max(65535)]],
      smtpSecurity: ['starttls' as SmtpSecurity],
      smtpUsername: [''],
      smtpPassword: [''],
      senderEmail: ['', Validators.email],
      emailEnabled: [false],
      emailRecipients: [[] as string[]],
      testRecipient: ['', Validators.email], // only used by the test button, never saved
    });
  }
  // #endregion

  // #region State
  settings = signal<AppSettingsDto | null>(null);
  isLoading = signal(false);
  isSaving = signal(false);
  isDirty = signal(false);
  isTesting = signal(false);
  isSavingEmail = signal(false);
  emailDialogOpen = signal(false);
  testResult = signal<TestOutcome | null>(null);
  // #endregion

  // #region Form
  form: FormGroup;
  emailForm: FormGroup;

  private static readonly _defaultPorts: Record<SmtpSecurity, number> = {
    starttls: 587,
    ssl: 465,
    none: 25,
  };

  securityOptions: { label: string; value: SmtpSecurity }[] = [];
  // #endregion

  // #region Unsaved changes
  hasUnsavedChanges(): boolean {
    return this.isDirty();
  }
  // #endregion

  // #region Lifecycle
  ngOnInit(): void {
    this.form.valueChanges.subscribe(() => this.isDirty.set(true));
    this.securityOptions = [
      { label: this._translate.instant('settings.securityStartTls'), value: 'starttls' },
      { label: this._translate.instant('settings.securitySsl'), value: 'ssl' },
      { label: this._translate.instant('settings.securityNone'), value: 'none' },
    ];
    this.emailForm.controls['smtpSecurity'].valueChanges.subscribe((security: SmtpSecurity) => {
      const port = this.emailForm.controls['smtpPort'];
      const isDefaultPort = Object.values(NotificationsComponent._defaultPorts).includes(
        port.value,
      );
      if (isDefaultPort) port.setValue(NotificationsComponent._defaultPorts[security]);
    });
    this.emailForm.valueChanges.subscribe(() => this.testResult.set(null));
    this.load();
  }
  // #endregion

  // #region Data loading
  load(): void {
    this.isLoading.set(true);
    this._settingsService.get().subscribe({
      next: (s) => {
        this.settings.set(s);
        this.form.reset(
          {
            osEnabled: s.osEnabled,
            renotifyAfterHours: s.renotifyAfterHours,
          },
          { emitEvent: false },
        );
        this._resetEmailForm(s);
        this.isDirty.set(false);
        this.isLoading.set(false);
      },
      error: () => this.isLoading.set(false),
    });
  }
  // #endregion

  // #region Email dialog
  openEmailDialog(): void {
    const s = this.settings();
    if (s) this._resetEmailForm(s); // discard anything left from a cancelled edit
    this.testResult.set(null);
    this.emailDialogOpen.set(true);
  }

  saveEmail(): void {
    if (!validateOnSubmit(this.emailForm)) return;
    this.isSavingEmail.set(true);
    const raw = this.emailForm.value;
    this._settingsService
      .setEmailSettings({
        smtpHost: raw.smtpHost?.trim() || null,
        smtpPort: raw.smtpPort,
        smtpSecurity: raw.smtpSecurity,
        smtpUsername: raw.smtpUsername?.trim() || null,
        smtpPassword: raw.smtpPassword || null,
        senderEmail: raw.senderEmail?.trim() || null,
      })
      .pipe(
        switchMap((s) =>
          this._settingsService.updateNotifications({
            osEnabled: s.osEnabled,
            emailEnabled: raw.emailEnabled && s.isEmailConfigured,
            emailRecipients: raw.emailRecipients,
            renotifyAfterHours: s.renotifyAfterHours,
          }),
        ),
      )
      .subscribe({
        next: (s) => {
          this.settings.set(s);
          this.emailForm.patchValue({ smtpPassword: '' });
          this._messageService.add({
            severity: 'success',
            summary: this._translate.instant('common.save'),
          });
          this.isSavingEmail.set(false);
          this.emailDialogOpen.set(false);
        },
        error: () => this.isSavingEmail.set(false),
      });
  }
  // #endregion

  // #region Save
  save(): void {
    if (!validateOnSubmit(this.form)) return;
    this.isSaving.set(true);
    const raw = this.form.getRawValue();
    const saved = this.settings();
    this._settingsService
      .updateNotifications({
        osEnabled: raw.osEnabled,
        emailEnabled: saved?.emailEnabled ?? false,
        emailRecipients: saved?.emailRecipients ?? [],
        renotifyAfterHours: raw.renotifyAfterHours,
      })
      .subscribe({
        next: (s) => {
          this.settings.set(s);
          this.isDirty.set(false);
          this._messageService.add({
            severity: 'success',
            summary: this._translate.instant('common.save'),
          });
          this.isSaving.set(false);
        },
        error: () => this.isSaving.set(false),
      });
  }
  // #endregion

  // #region Test
  sendTest(): void {
    const raw = this.emailForm.value;
    const smtpHost = raw.smtpHost?.trim();
    const senderEmail = raw.senderEmail?.trim();
    const recipient = raw.testRecipient?.trim();
    if (!smtpHost || !senderEmail || !recipient || this.emailForm.invalid) {
      showValidation(this.emailForm);
      this.testResult.set({
        ok: false,
        message: this._translate.instant('settings.testEmailFillRequired'),
        detail: null,
      });
      return;
    }

    this.isTesting.set(true);
    this.testResult.set(null);
    this._settingsService
      .sendTestEmail({
        smtpHost,
        smtpPort: raw.smtpPort,
        smtpSecurity: raw.smtpSecurity,
        smtpUsername: raw.smtpUsername?.trim() || null,
        smtpPassword: raw.smtpPassword || null,
        senderEmail,
        recipient,
      })
      .subscribe({
        next: (result) => {
          this.isTesting.set(false);
          this.testResult.set(
            result.success
              ? {
                  ok: true,
                  message: this._translate.instant('settings.testEmailSuccess', { recipient }),
                  detail: result.detail,
                }
              : {
                  ok: false,
                  message: this._translate.instant(
                    `settings.testError.${result.errorCode ?? 'unknown'}`,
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
  private _resetEmailForm(s: AppSettingsDto): void {
    this.emailForm.reset(
      {
        smtpHost: s.smtpHost ?? '',
        smtpPort: s.smtpPort,
        smtpSecurity: s.smtpSecurity,
        smtpUsername: s.smtpUsername ?? '',
        smtpPassword: '',
        senderEmail: s.senderEmail ?? '',
        emailEnabled: s.emailEnabled,
        emailRecipients: [...s.emailRecipients],
        testRecipient: s.emailRecipients[0] ?? s.senderEmail ?? '',
      },
      { emitEvent: false },
    );
  }
  // #endregion
}
