import { DatePipe } from '@angular/common';
import { Component, ElementRef, inject, model, signal, viewChild } from '@angular/core';
import { FormBuilder, FormGroup, ReactiveFormsModule, Validators } from '@angular/forms';
import { TranslatePipe } from '@ngx-translate/core';
import { ButtonModule } from 'primeng/button';
import { DialogModule } from 'primeng/dialog';
import { InputTextModule } from 'primeng/inputtext';
import { PathInputComponent } from '../../../../core/components/path-input/path-input.component';
import { ValidationMessageComponent } from '../../../../core/components/validation-message/validation-message.component';
import {
  BACKUP_FILE_EXTENSION,
  BackupPreviewDto,
  RestoreResultDto,
} from '../../../../core/dtos/backup.dto';
import { BackupService } from '../../../../core/services/backup.service';
import { RuntimeService } from '../../../../core/services/runtime.service';
import { validateOnSubmit } from '../../../../core/utils/form-validation.util';

type RestoreStage = 'select' | 'review' | 'done';

const BACKUP_FILE_PATTERN = /\.uptimebackup\s*$/i;

@Component({
  selector: 'app-restore-dialog',
  standalone: true,
  imports: [
    ReactiveFormsModule,
    DatePipe,
    TranslatePipe,
    ButtonModule,
    DialogModule,
    InputTextModule,
    PathInputComponent,
    ValidationMessageComponent,
  ],
  templateUrl: './restore-dialog.component.html',
})
export class RestoreDialogComponent {
  // #region DI
  protected readonly runtime = inject(RuntimeService);

  constructor(
    private readonly _backupService: BackupService,
    private readonly _fb: FormBuilder,
  ) {
    this.form = this._fb.group({
      path: [
        '',
        this.runtime.hasNativeFileAccess()
          ? [Validators.required, Validators.pattern(BACKUP_FILE_PATTERN)]
          : [],
      ],
      password: [''],
    });
    this.form.get('path')!.valueChanges.subscribe(() => {
      this.needsPassword.set(false);
      this.form.patchValue({ password: '' }, { emitEvent: false });
    });
  }
  // #endregion

  // #region State
  readonly visible = model(false);
  protected readonly fileTypes = [`Uptime backup (*${BACKUP_FILE_EXTENSION})`];
  protected readonly accept = BACKUP_FILE_EXTENSION;
  private readonly _fileInput = viewChild<ElementRef<HTMLInputElement>>('fileInput');

  form: FormGroup;
  file = signal<File | null>(null);
  fileError = signal(false);
  stage = signal<RestoreStage>('select');
  isInspecting = signal(false);
  needsPassword = signal(false);
  isRestoring = signal(false);
  preview = signal<BackupPreviewDto | null>(null);
  result = signal<RestoreResultDto | null>(null);
  // #endregion

  // #region Actions
  browse(): void {
    this._fileInput()?.nativeElement.click();
  }

  onFileSelected(event: Event): void {
    const input = event.target as HTMLInputElement;
    const picked = input.files?.[0] ?? null;
    input.value = ''; // lets the same file be picked again later
    if (!picked) return;
    this.fileError.set(!BACKUP_FILE_PATTERN.test(picked.name));
    this.file.set(this.fileError() ? null : picked);
    this.needsPassword.set(false);
    this.form.patchValue({ password: '' });
  }

  review(): void {
    const source = this._source();
    if (!source) return;
    const raw = this.form.getRawValue();
    if (this.needsPassword() && !raw.password) {
      this.form.get('password')!.markAsTouched();
      return;
    }
    this.isInspecting.set(true);
    this._backupService
      .inspect({ ...source, password: this.needsPassword() ? raw.password : null })
      .subscribe({
        next: (preview) => {
          this.isInspecting.set(false);
          if (preview.requiresPassword) {
            this.needsPassword.set(true);
            return;
          }
          this.preview.set(preview);
          this.stage.set('review');
        },
        error: () => this.isInspecting.set(false),
      });
  }


  confirm(): void {
    const source = this._source();
    if (!source) return;
    const raw = this.form.getRawValue();
    this.isRestoring.set(true);
    const password = this.preview()?.encrypted ? raw.password : null;
    this._backupService.restore({ ...source, password }).subscribe({
      next: (result) => {
        this.isRestoring.set(false);
        this.result.set(result);
        this.file.set(null);
        this.form.reset({ path: '', password: '' });
        this.needsPassword.set(false);
        this.stage.set('done');
      },
      error: () => {
        this.isRestoring.set(false);
        this.stage.set('select');
      },
    });
  }

  back(): void {
    this.preview.set(null);
    this.stage.set('select');
  }

  onVisibleChange(visible: boolean): void {
    if (!visible && this.stage() === 'done') return;
    this.visible.set(visible);
  }

  onHide(): void {
    this.preview.set(null);
    this.file.set(null);
    this.fileError.set(false);
    this.needsPassword.set(false);
    this.form.patchValue({ password: '' });
    this.form.markAsUntouched();
    this.stage.set('select');
  }

  reloadApp(): void {
    window.location.reload();
  }
  // #endregion

  // #region Private
  /** Where the backup comes from: a path on this computer (desktop app) or a file picked in the browser. */
  private _source(): { path: string } | { file: File } | null {
    if (this.runtime.hasNativeFileAccess()) {
      if (!validateOnSubmit(this.form)) return null;
      return { path: this.form.getRawValue().path.trim() };
    }
    const file = this.file();
    if (!file) {
      this.fileError.set(true);
      return null;
    }
    return { file };
  }
  // #endregion
}
