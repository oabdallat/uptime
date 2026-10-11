import { Component, effect, input, model, signal } from '@angular/core';
import {
  AbstractControl,
  FormBuilder,
  FormGroup,
  ReactiveFormsModule,
  ValidationErrors,
  Validators,
} from '@angular/forms';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { MessageService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { CheckboxModule } from 'primeng/checkbox';
import { DialogModule } from 'primeng/dialog';
import { InputTextModule } from 'primeng/inputtext';
import { ValidationMessageComponent } from '../../../../core/components/validation-message/validation-message.component';
import {
  DataCategory,
  DataSummaryDto,
  ExportFileDto,
} from '../../../../core/dtos/data-transfer.dto';
import { ApiBridgeService } from '../../../../core/services/api-bridge.service';
import { DataTransferService } from '../../../../core/services/data-transfer.service';
import { validateOnSubmit } from '../../../../core/utils/form-validation.util';

const MIN_EXPORT_PASSWORD_LENGTH = 8;

const EXPORT_CATEGORIES: readonly DataCategory[] = [
  DataCategory.Projects,
  DataCategory.CronJobs,
  DataCategory.Settings,
  DataCategory.EmailCredentials,
];

@Component({
  selector: 'app-export-dialog',
  standalone: true,
  imports: [
    ReactiveFormsModule,
    TranslatePipe,
    ButtonModule,
    CheckboxModule,
    DialogModule,
    InputTextModule,
    ValidationMessageComponent,
  ],
  templateUrl: './export-dialog.component.html',
})
export class ExportDialogComponent {
  // #region DI
  constructor(
    private readonly _apiBridge: ApiBridgeService,
    private readonly _dataTransfer: DataTransferService,
    private readonly _fb: FormBuilder,
    private readonly _messageService: MessageService,
    private readonly _translate: TranslateService,
  ) {
    this.form = this._fb.group({
      [DataCategory.Projects]: [true],
      [DataCategory.CronJobs]: [true],
      [DataCategory.Settings]: [true],
      [DataCategory.EmailCredentials]: [false],
      encrypt: [false],
      password: [''],
      confirmPassword: [''],
    });
    this.form.get('encrypt')!.valueChanges.subscribe((on) => this._syncPasswordValidators(!!on));
    this.form
      .get('password')!
      .valueChanges.subscribe(() => this.form.get('confirmPassword')!.updateValueAndValidity());

    effect(() => this._applySummary(this.summary()));
  }
  // #endregion

  // #region State
  readonly visible = model(false);
  readonly summary = input<DataSummaryDto | null>(null);

  protected readonly DataCategory = DataCategory;
  protected readonly minPasswordLength = MIN_EXPORT_PASSWORD_LENGTH;
  protected readonly categories = EXPORT_CATEGORIES;

  form: FormGroup;
  isExporting = signal(false);
  // #endregion

  // #region Form
  private _applySummary(summary: DataSummaryDto | null): void {
    if (!summary) return;
    this._lockWhen(DataCategory.Projects, summary.projects === 0);
    this._lockWhen(DataCategory.CronJobs, summary.cronJobs === 0);
    this._lockWhen(DataCategory.EmailCredentials, !summary.hasEmailCredentials);
  }

  private _lockWhen(category: DataCategory, locked: boolean): void {
    const control = this.form.get(category)!;
    if (locked) {
      control.setValue(false);
      control.disable();
    } else {
      control.enable();
    }
  }

  hasSelection(): boolean {
    return this._selectedCategories().length > 0;
  }

  onEmailCredentialsToggled(): void {
    if (this.form.get(DataCategory.EmailCredentials)!.value) {
      this.form.get('encrypt')!.setValue(true);
    }
  }

  onEncryptToggled(): void {
    if (!this.form.get('encrypt')!.value) {
      this.form.get(DataCategory.EmailCredentials)!.setValue(false);
    }
  }

  private _selectedCategories(): DataCategory[] {
    const value = this.form.value;
    return EXPORT_CATEGORIES.filter((category) => !!value[category]);
  }
  // #endregion

  // #region Export
  export(): void {
    if (!validateOnSubmit(this.form)) return;
    const categories = this._selectedCategories();
    if (categories.length === 0) return;

    const raw = this.form.getRawValue();
    this.isExporting.set(true);
    this._dataTransfer
      .export({ categories, password: raw.encrypt ? raw.password : undefined })
      .subscribe({
        next: (file) => {
          this._clearPasswords();
          void this._saveExport(file).finally(() => this.isExporting.set(false));
        },
        error: () => this.isExporting.set(false),
      });
  }

  private async _saveExport(file: ExportFileDto): Promise<void> {
    const result =
      (await this._apiBridge.saveFile(file.filename, file.content)) ??
      this._downloadInBrowser(file);
    if (result === 'saved') {
      this._messageService.add({
        severity: 'success',
        summary: this._translate.instant('settings.transfer.exportSaved'),
      });
      this.visible.set(false);
    } else if (result === 'error') {
      this._messageService.add({
        severity: 'error',
        summary: this._translate.instant('settings.transfer.exportFailed'),
      });
    }
  }

  private _downloadInBrowser(file: ExportFileDto): 'saved' {
    const url = URL.createObjectURL(new Blob([file.content], { type: 'application/json' }));
    const link = document.createElement('a');
    link.href = url;
    link.download = file.filename;
    link.click();
    URL.revokeObjectURL(url);
    return 'saved';
  }

  onHide(): void {
    this.form.patchValue({ encrypt: false, [DataCategory.EmailCredentials]: false });
    this._clearPasswords();
  }
  // #endregion

  // #region Password validation
  private _syncPasswordValidators(encrypt: boolean): void {
    const password = this.form.get('password')!;
    const confirm = this.form.get('confirmPassword')!;
    if (encrypt) {
      password.setValidators([
        Validators.required,
        Validators.minLength(MIN_EXPORT_PASSWORD_LENGTH),
      ]);
      confirm.setValidators([Validators.required, (c) => this._matchesPassword(c)]);
    } else {
      password.clearValidators();
      confirm.clearValidators();
      this._clearPasswords();
    }
    password.updateValueAndValidity();
    confirm.updateValueAndValidity();
  }

  private _clearPasswords(): void {
    this.form.get('password')!.reset('');
    this.form.get('confirmPassword')!.reset('');
  }

  private _matchesPassword(control: AbstractControl): ValidationErrors | null {
    return control.value === control.parent?.get('password')?.value ? null : { mismatch: true };
  }
  // #endregion
}
