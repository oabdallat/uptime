import { Component, OnInit, signal } from '@angular/core';
import {
  AbstractControl,
  FormBuilder,
  FormGroup,
  ReactiveFormsModule,
  Validators,
} from '@angular/forms';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { MessageService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { DialogModule } from 'primeng/dialog';
import { InputNumberModule } from 'primeng/inputnumber';
import { InputTextModule } from 'primeng/inputtext';
import { SelectModule } from 'primeng/select';
import { TagModule } from 'primeng/tag';
import { ValidationMessageComponent } from '../../../core/components/validation-message/validation-message.component';
import { AutoLockMode, VaultStatusDto, WindowsLockDto } from '../../../core/dtos/vault.dto';
import { RuntimeService } from '../../../core/services/runtime.service';
import { VaultStateService } from '../../../core/services/vault-state.service';
import { VaultService } from '../../../core/services/vault.service';
import { HasUnsavedChanges } from '../../../core/guards/unsaved-changes.guard';
import { validateOnSubmit } from '../../../core/utils/form-validation.util';

type PasswordMode = 'set' | 'change' | 'remove';

const MIN_PASSWORD_LENGTH = 8;

@Component({
  selector: 'app-settings-security',
  standalone: true,
  imports: [
    ReactiveFormsModule,
    TranslatePipe,
    ButtonModule,
    DialogModule,
    InputNumberModule,
    InputTextModule,
    SelectModule,
    TagModule,
    ValidationMessageComponent,
  ],
  templateUrl: './security.component.html',
})
export class SecurityComponent implements OnInit, HasUnsavedChanges {
  // #region DI
  constructor(
    private readonly _vaultService: VaultService,
    private readonly _vaultState: VaultStateService,
    protected readonly runtime: RuntimeService,
    private readonly _fb: FormBuilder,
    private readonly _messageService: MessageService,
    private readonly _translate: TranslateService,
  ) {
    this.form = this._fb.group({
      currentPassword: [''],
      newPassword: [''],
      confirmPassword: [''],
    });
    this.form
      .get('newPassword')!
      .valueChanges.subscribe(() => this.form.get('confirmPassword')!.updateValueAndValidity());
    this.autoLockForm = this._fb.group({
      mode: ['never' as AutoLockMode],
      minutes: [15, [Validators.required, Validators.min(1), Validators.max(1440)]],
    });
  }
  // #endregion

  // #region State
  vaultStatus = signal<VaultStatusDto | null>(null);
  windowsLock = signal<WindowsLockDto | null>(null);
  isSaving = signal(false);
  passwordDialogOpen = signal(false);
  passwordMode = signal<PasswordMode>('set');
  protected readonly minPasswordLength = MIN_PASSWORD_LENGTH;
  isSavingWindowsLock = signal(false);
  isSavingAutoLock = signal(false);
  autoLockOptions: { label: string; value: AutoLockMode }[] = [];
  // #endregion

  // #region Form
  form: FormGroup;
  autoLockForm: FormGroup;
  // #endregion

  // #region Unsaved changes
  hasUnsavedChanges(): boolean {
    return this.autoLockForm.dirty;
  }
  // #endregion

  // #region Lifecycle
  ngOnInit(): void {
    this.autoLockOptions = [
      { label: this._translate.instant('settings.autoLockNever'), value: 'never' },
      { label: this._translate.instant('settings.autoLockAfterIdle'), value: 'after_idle' },
    ];
    if (this.runtime.isDesktop()) {
      // A server has no window to close.
      this.autoLockOptions.push({
        label: this._translate.instant('settings.autoLockOnWindowClose'),
        value: 'on_window_close',
      });
    }
    this._vaultService.getStatus().subscribe((status) => this.vaultStatus.set(status));
    if (this.runtime.hasWindowsLock()) {
      this._vaultService.getWindowsLock().subscribe((lock) => this.windowsLock.set(lock));
    }
    this._vaultService.getAutoLock().subscribe((autoLock) => this.autoLockForm.reset(autoLock));
  }
  // #endregion

  // #region Derived
  hasPassword(): boolean {
    return this.vaultStatus()?.unlockMethod === 'password';
  }

  hasWindowsLock(): boolean {
    return this.vaultStatus()?.unlockMethod === 'windows';
  }
  // #endregion

  // #region Save
  openPasswordDialog(mode: PasswordMode): void {
    this.passwordMode.set(mode);
    this._applyPasswordValidators(mode);
    this.form.reset({ currentPassword: '', newPassword: '', confirmPassword: '' });
    this.passwordDialogOpen.set(true);
  }

  passwordDialogTitleKey(): string {
    return {
      set: 'settings.setPassword',
      change: 'settings.changePassword',
      remove: 'settings.removePassword',
    }[this.passwordMode()];
  }

  submitPassword(): void {
    if (!validateOnSubmit(this.form)) return;
    const raw = this.form.value;
    this.isSaving.set(true);
    const mode = this.passwordMode();
    const request =
      mode === 'remove'
        ? this._vaultService.removePassword({ currentPassword: raw.currentPassword! })
        : mode === 'change'
          ? this._vaultService.changePassword({
              currentPassword: raw.currentPassword!,
              newPassword: raw.newPassword!,
            })
          : this._vaultService.setup({ newPassword: raw.newPassword! });
    request.subscribe({
      next: (status) => this._onSecurityChanged(status),
      error: () => this.isSaving.set(false),
    });
  }

  saveAutoLock(): void {
    if (!validateOnSubmit(this.autoLockForm)) return;
    this.isSavingAutoLock.set(true);
    this._vaultService.setAutoLock(this.autoLockForm.getRawValue()).subscribe({
      next: (autoLock) => {
        this.autoLockForm.reset(autoLock);
        this._messageService.add({
          severity: 'success',
          summary: this._translate.instant('common.save'),
        });
        this.isSavingAutoLock.set(false);
      },
      error: () => this.isSavingAutoLock.set(false),
    });
  }

  toggleWindowsLock(): void {
    this.isSavingWindowsLock.set(true);
    const request = this.hasWindowsLock()
      ? this._vaultService.disableWindowsLock()
      : this._vaultService.enableWindowsLock();
    request.subscribe({
      next: (status) => {
        this.vaultStatus.set(status);
        this._vaultState.status.set(status);
        this._messageService.add({
          severity: 'success',
          summary: this._translate.instant('common.save'),
        });
        this.isSavingWindowsLock.set(false);
      },
      error: () => this.isSavingWindowsLock.set(false),
    });
  }
  // #endregion

  // #region Private
  private _onSecurityChanged(status: VaultStatusDto): void {
    this.vaultStatus.set(status);
    this._vaultState.status.set(status);
    this.form.reset({ currentPassword: '', newPassword: '', confirmPassword: '' });
    this.passwordDialogOpen.set(false);
    this._messageService.add({
      severity: 'success',
      summary: this._translate.instant('common.save'),
    });
    this.isSaving.set(false);
  }

  private _applyPasswordValidators(mode: PasswordMode): void {
    const { currentPassword, newPassword, confirmPassword } = this.form.controls;
    currentPassword.setValidators(mode === 'set' ? [] : [Validators.required]);
    newPassword.setValidators(
      mode === 'remove' ? [] : [Validators.required, Validators.minLength(MIN_PASSWORD_LENGTH)],
    );
    confirmPassword.setValidators(
      mode === 'remove' ? [] : [Validators.required, (c: AbstractControl) => this._matches(c)],
    );
  }

  private _matches(control: AbstractControl) {
    return control.value === control.parent?.get('newPassword')?.value ? null : { mismatch: true };
  }
  // #endregion
}
