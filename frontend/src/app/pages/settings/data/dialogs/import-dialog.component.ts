import { DatePipe } from '@angular/common';
import { Component, ElementRef, output, signal, viewChild } from '@angular/core';
import { FormBuilder, FormGroup, ReactiveFormsModule, Validators } from '@angular/forms';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { ConfirmationService, MessageService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { CheckboxModule } from 'primeng/checkbox';
import { DialogModule } from 'primeng/dialog';
import { InputTextModule } from 'primeng/inputtext';
import { RadioButtonModule } from 'primeng/radiobutton';
import { TagModule } from 'primeng/tag';
import { ValidationMessageComponent } from '../../../../core/components/validation-message/validation-message.component';
import {
  DataCategory,
  ImportConflictStrategy,
  ImportPreviewDto,
  ImportResultDto,
  MERGEABLE_CATEGORIES,
} from '../../../../core/dtos/data-transfer.dto';
import { DataTransferService } from '../../../../core/services/data-transfer.service';
import { validateOnSubmit } from '../../../../core/utils/form-validation.util';

type ImportStage = 'closed' | 'password' | 'review' | 'result';

const MAX_IMPORT_FILE_BYTES = 64 * 1024 * 1024;

@Component({
  selector: 'app-import-dialog',
  standalone: true,
  imports: [
    ReactiveFormsModule,
    DatePipe,
    TranslatePipe,
    ButtonModule,
    CheckboxModule,
    DialogModule,
    InputTextModule,
    RadioButtonModule,
    TagModule,
    ValidationMessageComponent,
  ],
  templateUrl: './import-dialog.component.html',
})
export class ImportDialogComponent {
  // #region DI
  constructor(
    private readonly _dataTransfer: DataTransferService,
    private readonly _fb: FormBuilder,
    private readonly _messageService: MessageService,
    private readonly _confirmationService: ConfirmationService,
    private readonly _translate: TranslateService,
  ) {
    this.passwordForm = this._fb.group({ password: ['', Validators.required] });
    this.importForm = this._fb.group({ strategy: [ImportConflictStrategy.Skip] });
  }
  // #endregion

  // #region State
  readonly imported = output<void>();

  protected readonly DataCategory = DataCategory;
  protected readonly ImportConflictStrategy = ImportConflictStrategy;

  private readonly _fileInput = viewChild.required<ElementRef<HTMLInputElement>>('fileInput');

  stage = signal<ImportStage>('closed');
  preview = signal<ImportPreviewDto | null>(null);
  result = signal<ImportResultDto | null>(null);
  isInspecting = signal(false);
  isImporting = signal(false);

  passwordForm: FormGroup;
  importForm: FormGroup;

  private _content = '';
  private _password: string | null = null;
  // #endregion

  // #region File selection
  start(): void {
    this._fileInput().nativeElement.click();
  }

  async onFileSelected(event: Event): Promise<void> {
    const input = event.target as HTMLInputElement;
    const file = input.files?.[0];
    input.value = ''; // lets the same file be picked again later
    if (!file) return;

    if (file.size > MAX_IMPORT_FILE_BYTES) {
      this._error('settings.transfer.fileTooLarge');
      return;
    }
    try {
      this._content = await file.text();
    } catch {
      this._error('settings.transfer.readFailed');
      return;
    }
    this._password = null;
    this._inspect();
  }

  private _error(key: string): void {
    this._messageService.add({ severity: 'error', summary: this._translate.instant(key) });
  }
  // #endregion

  // #region Inspect
  submitPassword(): void {
    if (!validateOnSubmit(this.passwordForm)) return;
    this._password = this.passwordForm.value.password as string;
    this._inspect();
  }

  private _inspect(): void {
    this.isInspecting.set(true);
    this._dataTransfer
      .inspect({ content: this._content, password: this._password ?? undefined })
      .subscribe({
        next: (preview) => {
          this.isInspecting.set(false);
          this.preview.set(preview);
          if (preview.requiresPassword) {
            this.passwordForm.reset({ password: '' });
            this.stage.set('password');
          } else {
            this._buildImportForm(preview);
            this.stage.set('review');
          }
        },
        error: () => {
          this.isInspecting.set(false);
          if (this.stage() === 'password') {
            this._password = null;
          } else {
            this.close();
          }
        },
      });
  }

  private _buildImportForm(preview: ImportPreviewDto): void {
    const controls: Record<string, unknown[]> = { strategy: [ImportConflictStrategy.Skip] };
    for (const item of preview.items) {
      controls[item.category] = [true];
    }
    this.importForm = this._fb.group(controls);
  }
  // #endregion

  // #region Import
  hasSelection(): boolean {
    return this._selectedCategories().length > 0;
  }

  hasConflicts(): boolean {
    return (this.preview()?.items ?? []).some(
      (item) => MERGEABLE_CATEGORIES.includes(item.category) && item.existingCount > 0,
    );
  }

  run(): void {
    const categories = this._selectedCategories();
    if (categories.length === 0) return;
    const strategy = this.importForm.value.strategy as ImportConflictStrategy;

    const replacesExisting =
      strategy === ImportConflictStrategy.Overwrite &&
      (this.preview()?.items ?? []).some(
        (item) =>
          categories.includes(item.category) &&
          MERGEABLE_CATEGORIES.includes(item.category) &&
          item.existingCount > 0,
      );

    if (replacesExisting) {
      this._confirmationService.confirm({
        header: this._translate.instant('settings.transfer.overwriteConfirmTitle'),
        message: this._translate.instant('settings.transfer.overwriteConfirmMessage'),
        accept: () => this._import(categories, strategy),
      });
    } else {
      this._import(categories, strategy);
    }
  }

  close(): void {
    this._content = '';
    this._password = null;
    this.preview.set(null);
    this.result.set(null);
    this.passwordForm.reset({ password: '' });
    this.stage.set('closed');
  }

  private _selectedCategories(): DataCategory[] {
    const value = this.importForm.value;
    return (this.preview()?.items ?? [])
      .map((item) => item.category)
      .filter((category) => !!value[category]);
  }

  private _import(categories: DataCategory[], conflictStrategy: ImportConflictStrategy): void {
    this.isImporting.set(true);
    this._dataTransfer
      .import({
        content: this._content,
        password: this._password ?? undefined,
        categories,
        conflictStrategy,
      })
      .subscribe({
        next: (result) => {
          this._content = '';
          this._password = null;
          this.result.set(result);
          this.stage.set('result');
          this.isImporting.set(false);
          this.imported.emit();
        },
        error: () => this.isImporting.set(false),
      });
  }
  // #endregion
}
