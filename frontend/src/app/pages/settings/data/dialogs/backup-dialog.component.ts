import { Component, inject, model, signal } from '@angular/core';
import {
  AbstractControl,
  FormBuilder,
  FormGroup,
  ReactiveFormsModule,
  ValidationErrors,
  Validators,
} from '@angular/forms';
import { TranslatePipe } from '@ngx-translate/core';
import { ButtonModule } from 'primeng/button';
import { CheckboxModule } from 'primeng/checkbox';
import { DialogModule } from 'primeng/dialog';
import { InputTextModule } from 'primeng/inputtext';
import { PathInputComponent } from '../../../../core/components/path-input/path-input.component';
import { ValidationMessageComponent } from '../../../../core/components/validation-message/validation-message.component';
import { BackupFileDto, MIN_BACKUP_PASSWORD_LENGTH } from '../../../../core/dtos/backup.dto';
import { BackupService } from '../../../../core/services/backup.service';
import { RuntimeService } from '../../../../core/services/runtime.service';
import { saveBlob } from '../../../../core/utils/file.util';
import { validateOnSubmit } from '../../../../core/utils/form-validation.util';

@Component({
  selector: 'app-backup-dialog',
  standalone: true,
  imports: [
    ReactiveFormsModule,
    TranslatePipe,
    ButtonModule,
    CheckboxModule,
    DialogModule,
    InputTextModule,
    PathInputComponent,
    ValidationMessageComponent,
  ],
  templateUrl: './backup-dialog.component.html',
})
export class BackupDialogComponent {
  // #region DI
  protected readonly runtime = inject(RuntimeService);

  constructor(
    private readonly _backupService: BackupService,
    private readonly _fb: FormBuilder,
  ) {
    this.form = this._fb.group({
      directory: ['', this.runtime.hasNativeFileAccess() ? Validators.required : []],
      encrypt: [true],
      password: ['', [Validators.required, Validators.minLength(MIN_BACKUP_PASSWORD_LENGTH)]],
      confirmPassword: ['', [Validators.required, (c: AbstractControl) => this._matches(c)]],
    });
    this.form
      .get('password')!
      .valueChanges.subscribe(() => this.form.get('confirmPassword')!.updateValueAndValidity());
    this.form.get('encrypt')!.valueChanges.subscribe((on) => this._syncPasswordValidators(!!on));
  }
  // #endregion

  // #region State
  readonly visible = model(false);
  protected readonly minPasswordLength = MIN_BACKUP_PASSWORD_LENGTH;

  form: FormGroup;
  isCreating = signal(false);
  created = signal<BackupFileDto | null>(null);
  // #endregion

  // #region Actions
  create(): void {
    if (!validateOnSubmit(this.form)) return;
    const raw = this.form.getRawValue();
    this.isCreating.set(true);
    const directory = this.runtime.hasNativeFileAccess() ? raw.directory.trim() : undefined;
    this._backupService
      .create({ directory, password: raw.encrypt ? raw.password : null })
      .subscribe({
        next: (file) => {
          if (file.blob) saveBlob(file.blob, file.filename);
          this.isCreating.set(false);
          this.created.set(file);
          this.form.patchValue({ password: '', confirmPassword: '' });
          this.form.markAsUntouched();
        },
        error: () => this.isCreating.set(false),
      });
  }

  onHide(): void {
    this.created.set(null);
    this.form.patchValue({ encrypt: true, password: '', confirmPassword: '' });
    this.form.markAsUntouched();
  }
  // #endregion

  // #region Password validation
  private _syncPasswordValidators(encrypt: boolean): void {
    const password = this.form.get('password')!;
    const confirm = this.form.get('confirmPassword')!;
    if (encrypt) {
      password.setValidators([
        Validators.required,
        Validators.minLength(MIN_BACKUP_PASSWORD_LENGTH),
      ]);
      confirm.setValidators([Validators.required, (c: AbstractControl) => this._matches(c)]);
    } else {
      password.clearValidators();
      confirm.clearValidators();
      password.reset('');
      confirm.reset('');
    }
    password.updateValueAndValidity();
    confirm.updateValueAndValidity();
  }
  // #endregion

  // #region Validators
  private _matches(control: AbstractControl): ValidationErrors | null {
    return control.value === control.parent?.get('password')?.value ? null : { mismatch: true };
  }
  // #endregion
}
