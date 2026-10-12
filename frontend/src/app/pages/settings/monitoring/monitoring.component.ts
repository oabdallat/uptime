import { Component, OnInit, signal } from '@angular/core';
import { FormBuilder, FormGroup, ReactiveFormsModule, Validators } from '@angular/forms';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { MessageService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { InputNumberModule } from 'primeng/inputnumber';
import { ValidationMessageComponent } from '../../../core/components/validation-message/validation-message.component';
import { SettingsService } from '../../../core/services/settings.service';
import { HasUnsavedChanges } from '../../../core/guards/unsaved-changes.guard';
import { validateOnSubmit } from '../../../core/utils/form-validation.util';

@Component({
  selector: 'app-settings-monitoring',
  standalone: true,
  imports: [
    ReactiveFormsModule,
    TranslatePipe,
    ButtonModule,
    InputNumberModule,
    ValidationMessageComponent,
  ],
  templateUrl: './monitoring.component.html',
})
export class MonitoringComponent implements OnInit, HasUnsavedChanges {
  // #region DI
  constructor(
    private readonly _settingsService: SettingsService,
    private readonly _fb: FormBuilder,
    private readonly _messageService: MessageService,
    private readonly _translate: TranslateService,
  ) {
    this.form = this._fb.group({
      checkRunRetentionDays: [30, Validators.min(1)],
      defaultEndpointTimeoutSeconds: [30, Validators.min(1)],
    });
  }
  // #endregion

  // #region State
  isLoading = signal(false);
  isSaving = signal(false);
  isDirty = signal(false);
  // #endregion

  // #region Form
  form: FormGroup;
  // #endregion

  // #region Unsaved changes
  hasUnsavedChanges(): boolean {
    return this.isDirty();
  }
  // #endregion

  // #region Lifecycle
  ngOnInit(): void {
    this.form.valueChanges.subscribe(() => this.isDirty.set(true));
    this.load();
  }
  // #endregion

  // #region Data loading
  load(): void {
    this.isLoading.set(true);
    this._settingsService.get().subscribe({
      next: (s) => {
        this.form.reset({
          checkRunRetentionDays: s.checkRunRetentionDays,
          defaultEndpointTimeoutSeconds: s.defaultEndpointTimeoutSeconds,
        });
        this.isDirty.set(false);
        this.isLoading.set(false);
      },
      error: () => this.isLoading.set(false),
    });
  }
  // #endregion

  // #region Save
  save(): void {
    if (!validateOnSubmit(this.form)) return;
    this.isSaving.set(true);
    const raw = this.form.value;
    this._settingsService
      .updateMonitoring({
        checkRunRetentionDays: raw.checkRunRetentionDays!,
        defaultEndpointTimeoutSeconds: raw.defaultEndpointTimeoutSeconds!,
      })
      .subscribe({
        next: () => {
          this._messageService.add({
            severity: 'success',
            summary: this._translate.instant('common.save'),
          });
          this.isDirty.set(false);
          this.isSaving.set(false);
        },
        error: () => this.isSaving.set(false),
      });
  }
  // #endregion
}
