import { HttpErrorResponse } from '@angular/common/http';
import { Component, OnInit, signal } from '@angular/core';
import { FormBuilder, FormGroup, ReactiveFormsModule, Validators } from '@angular/forms';
import { Router } from '@angular/router';
import { forkJoin } from 'rxjs';
import { TranslatePipe } from '@ngx-translate/core';
import { ButtonModule } from 'primeng/button';
import { MessageModule } from 'primeng/message';
import { PasswordModule } from 'primeng/password';
import { LogoComponent } from '../../core/components/logo/logo.component';
import { ValidationMessageComponent } from '../../core/components/validation-message/validation-message.component';
import { VaultStatusDto, WindowsLockDto } from '../../core/dtos/vault.dto';
import { RuntimeService } from '../../core/services/runtime.service';
import { SetupService } from '../../core/services/setup.service';
import { VaultService } from '../../core/services/vault.service';
import { VaultStateService } from '../../core/services/vault-state.service';
import { validateOnSubmit } from '../../core/utils/form-validation.util';

@Component({
  selector: 'app-unlock',
  standalone: true,
  imports: [
    ReactiveFormsModule,
    TranslatePipe,
    ButtonModule,
    PasswordModule,
    MessageModule,
    ValidationMessageComponent,
    LogoComponent,
  ],
  templateUrl: './unlock.component.html',
  styleUrl: './unlock.component.scss',
})
export class UnlockComponent implements OnInit {
  // #region DI
  constructor(
    private readonly _vaultService: VaultService,
    private readonly _vaultState: VaultStateService,
    private readonly _setup: SetupService,
    protected readonly runtime: RuntimeService,
    private readonly _fb: FormBuilder,
    private readonly _router: Router,
  ) {
    this.unlockForm = this._fb.group({ password: ['', Validators.required] });
    this.setupForm = this._fb.group({
      newPassword: ['', [Validators.required, Validators.minLength(8)]],
    });
  }
  // #endregion

  // #region State
  status = signal<VaultStatusDto | null>(null);
  isBusy = signal(false);
  errorMessage = signal<string | null>(null);
  connectionError = signal(false);
  windowsLock = signal<WindowsLockDto | null>(null);
  // #endregion

  // #region Form
  unlockForm: FormGroup;
  setupForm: FormGroup;
  // #endregion

  // #region Lifecycle
  ngOnInit(): void {
    this.loadStatus();
  }

  loadStatus(): void {
    this.connectionError.set(false);
    forkJoin({ vault: this._vaultService.getStatus(), setup: this._setup.getStatus() }).subscribe({
      next: ({ vault: status, setup }) => {
        this.status.set(status);
        this._vaultState.status.set(status);
        if (!setup.isCompleted && !status.isProtected) {
          if (this.runtime.hasWindowsLock()) {
            this._vaultService.getWindowsLock().subscribe({
              next: (lock) => this.windowsLock.set(lock),
              error: () => this.windowsLock.set(null),
            });
          }
          return;
        }
        if (status.isUnlocked) this._finishSetup();
      },
      error: () => this.connectionError.set(true),
    });
  }
  // #endregion

  // #region Actions
  unlock(): void {
    if (!validateOnSubmit(this.unlockForm)) return;
    this.errorMessage.set(null);
    this.isBusy.set(true);
    this._vaultService.unlock({ password: this.unlockForm.value.password! }).subscribe({
      next: (status) => {
        this._vaultState.status.set(status);
        this.isBusy.set(false);
        void this._router.navigate(['/']);
      },
      error: (error: HttpErrorResponse) => {
        this.isBusy.set(false);
        if (error.status === 401) this.errorMessage.set('unlock.incorrectPassword');
      },
    });
  }

  unlockWithWindows(): void {
    this.errorMessage.set(null);
    this.isBusy.set(true);
    this._vaultService.unlockWithWindows().subscribe({
      next: (status) => {
        this._vaultState.status.set(status);
        this.isBusy.set(false);
        void this._router.navigate(['/']);
      },
      error: () => this.isBusy.set(false), // the error interceptor already told the person why
    });
  }

  setupPassword(): void {
    if (!validateOnSubmit(this.setupForm)) return;
    this.isBusy.set(true);
    this._vaultService.setup({ newPassword: this.setupForm.value.newPassword! }).subscribe({
      next: (status) => {
        this._vaultState.status.set(status);
        this._finishSetup();
      },
      error: () => this.isBusy.set(false),
    });
  }

  setupWindowsLock(): void {
    this.isBusy.set(true);
    this._vaultService.enableWindowsLock().subscribe({
      next: (status) => {
        this._vaultState.status.set(status);
        this._finishSetup();
      },
      error: () => this.isBusy.set(false), // the error interceptor already told the person why
    });
  }

  skipSetup(): void {
    this.isBusy.set(true);
    this._finishSetup();
  }
  // #endregion

  // #region Private
  private _finishSetup(): void {
    this._setup.ensureCompleted().subscribe({
      next: () => {
        this.isBusy.set(false);
        void this._router.navigate(['/']);
      },
      error: () => this.isBusy.set(false),
    });
  }
  // #endregion
}
