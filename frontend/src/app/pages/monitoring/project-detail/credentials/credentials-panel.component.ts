import { DatePipe } from '@angular/common';
import { HttpErrorResponse } from '@angular/common/http';
import { Component, OnDestroy, computed, effect, input, signal, untracked } from '@angular/core';
import {
  FormBuilder,
  FormControl,
  FormGroup,
  FormsModule,
  ReactiveFormsModule,
  Validators,
} from '@angular/forms';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { ConfirmationService, MessageService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { DatePickerModule } from 'primeng/datepicker';
import { DialogModule } from 'primeng/dialog';
import { InputTextModule } from 'primeng/inputtext';
import { PasswordModule } from 'primeng/password';
import { SelectButtonModule } from 'primeng/selectbutton';
import { TableModule } from 'primeng/table';
import { TagModule } from 'primeng/tag';
import { TextareaModule } from 'primeng/textarea';
import { TooltipModule } from 'primeng/tooltip';
import { ValidationMessageComponent } from '../../../../core/components/validation-message/validation-message.component';
import { TooltipLabelDirective } from '../../../../core/directives/tooltip-label.directive';
import {
  CredentialDto,
  CredentialKind,
  CredentialStatus,
  DEFAULT_REMIND_DAYS,
  REMIND_DAY_OPTIONS,
  nearestRemindOption,
} from '../../../../core/dtos/credential.dto';
import { ProjectEnvironmentDto } from '../../../../core/dtos/project.dto';
import { ApiBridgeService } from '../../../../core/services/api-bridge.service';
import {
  ACCESS_REQUIRED_CODE,
  CredentialAccessService,
} from '../../../../core/services/credential-access.service';
import { CredentialService } from '../../../../core/services/credential.service';
import { saveBlob } from '../../../../core/utils/file.util';
import { validateOnSubmit } from '../../../../core/utils/form-validation.util';

type TagSeverity = 'success' | 'warn' | 'danger' | 'secondary';

const ENV_VAR_NAME = /^[A-Za-z_][A-Za-z0-9_]*$/;
const REVEAL_VISIBLE_MS = 30_000;
const STATUS_SEVERITY: Record<CredentialStatus, TagSeverity> = {
  ok: 'success',
  expiring: 'warn',
  expired: 'danger',
  no_expiry: 'secondary',
};

interface CredentialFormValue {
  name: string;
  value: string;
  expiresAt: Date | null;
  remindDays: number; // 0 = no early reminder; the expiry-day notice is always sent
  notes: string;
}

/**
 * Secrets and certificates of one project's environments. Nothing here is shown until the owner has
 * re-authenticated, and leaving the page ends that, so every visit asks again.
 */
@Component({
  selector: 'app-credentials-panel',
  standalone: true,
  imports: [
    DatePipe,
    FormsModule,
    ReactiveFormsModule,
    TranslatePipe,
    ButtonModule,
    DatePickerModule,
    DialogModule,
    InputTextModule,
    PasswordModule,
    SelectButtonModule,
    TableModule,
    TagModule,
    TextareaModule,
    TooltipModule,
    TooltipLabelDirective,
    ValidationMessageComponent,
  ],
  templateUrl: './credentials-panel.component.html',
  styleUrl: './credentials-panel.component.scss',
})
export class CredentialsPanelComponent implements OnDestroy {
  // #region DI
  constructor(
    protected readonly access: CredentialAccessService,
    private readonly _credentials: CredentialService,
    private readonly _apiBridge: ApiBridgeService,
    private readonly _fb: FormBuilder,
    private readonly _messageService: MessageService,
    private readonly _confirmationService: ConfirmationService,
    private readonly _translate: TranslateService,
  ) {
    this.form = this._fb.group({
      name: ['', [Validators.required, Validators.maxLength(128)]],
      value: [''],
      expiresAt: [null as Date | null],
      remindDays: [DEFAULT_REMIND_DAYS],
      notes: ['', Validators.maxLength(1024)],
    });

    this.quickForm = this._fb.group({
      name: ['', [Validators.required, Validators.maxLength(128), Validators.pattern(ENV_VAR_NAME)]],
      value: ['', [Validators.required, Validators.pattern(/\S/), Validators.maxLength(65536)]],
    });

    this.access.refresh().subscribe({ error: () => {} });

    // Load the list whenever access is (re)gained or another environment is picked.
    effect(() => {
      const granted = this.access.isGranted();
      const environmentId = this.activeEnvironmentId();
      if (granted && environmentId) untracked(() => this.load());
      else untracked(() => this.items.set([]));
    });
  }
  // #endregion

  // #region State
  readonly projectId = input.required<string>();
  readonly environments = input.required<ProjectEnvironmentDto[]>();

  readonly selectedEnvironmentId = signal<string | null>(null);
  readonly activeEnvironmentId = computed(() => {
    const environments = this.environments();
    const picked = this.selectedEnvironmentId();
    if (picked && environments.some((e) => e.id === picked)) return picked;
    return (environments.find((e) => e.isDefault) ?? environments[0])?.id ?? null;
  });

  items = signal<CredentialDto[]>([]);
  isLoading = signal(false);
  isSaving = signal(false);
  isAdding = signal(false);
  isVerifying = signal(false);
  isExporting = signal(false);
  verifyError = signal<string | null>(null);

  readonly passwordControl = new FormControl('', { nonNullable: true });
  readonly visible = signal(false);
  readonly view = signal<CredentialKind>('secret');
  readonly dialogHeader = computed(() => {
    const name = this.environments().find((e) => e.id === this.activeEnvironmentId())?.name ?? '';
    const title = this._translate.instant(this.view() === 'secret' ? 'credentials.secretsTitle' : 'credentials.certificatesTitle');
    return `${title} · ${name}`;
  });
  readonly remindOptions = REMIND_DAY_OPTIONS.map((days) => ({ days }));
  readonly dialogTitle = computed(
    () => `credentials.${this.editTarget() ? 'edit' : 'add'}${this.editorKind() === 'secret' ? 'Secret' : 'Certificate'}`,
  );
  readonly expiryLocked = computed(() => !!this.editTarget()?.fingerprintSha256);
  readonly secrets = computed(() => this.items().filter((i) => i.kind === 'secret'));
  readonly certificates = computed(() => this.items().filter((i) => i.kind === 'certificate'));
  // #endregion

  // #region Form
  form: FormGroup;
  /** The inline row for adding a secret: just a name and a value. */
  quickForm: FormGroup;
  // #endregion

  // #region Modal
  showEditor = signal(false);
  editorKind = signal<CredentialKind>('secret');
  editTarget = signal<CredentialDto | null>(null);

  revealed = signal<{ name: string; value: string } | null>(null);
  private _revealTimer: ReturnType<typeof setTimeout> | null = null;
  // #endregion

  // #region Lifecycle
  ngOnDestroy(): void {
    this._clearRevealTimer();
    this.access.revoke();
  }
  // #endregion

  // #region Access
  /** Opened from an environment's row; closing the dialog ends the re-authentication. */
  open(environmentId: string, kind: CredentialKind): void {
    this.selectedEnvironmentId.set(environmentId);
    this.view.set(kind);
    this.visible.set(true);
  }

  close(): void {
    this.visible.set(false);
    this.lockNow();
  }

  verify(): void {
    this.isVerifying.set(true);
    this.verifyError.set(null);
    const password = this.access.method() === 'password' ? this.passwordControl.value : null;
    this.access.verify(password).subscribe({
      next: () => {
        this.passwordControl.reset('');
        this.isVerifying.set(false);
      },
      error: (error: HttpErrorResponse) => {
        this.verifyError.set(this._messageOf(error));
        this.passwordControl.reset('');
        this.isVerifying.set(false);
      },
    });
  }

  lockNow(): void {
    this.closeReveal();
    this.access.revoke();
  }
  // #endregion

  // #region Data loading
  load(): void {
    const environmentId = this.activeEnvironmentId();
    if (!environmentId) return;
    this.isLoading.set(true);
    this._credentials.getAll(this.projectId(), environmentId).subscribe({
      next: (items) => {
        this.items.set(items);
        this.isLoading.set(false);
      },
      error: (error: HttpErrorResponse) => {
        this.isLoading.set(false);
        this._handleAccessError(error);
      },
    });
  }
  // #endregion

  // #region Editor
  openCreate(kind: CredentialKind): void {
    this.editTarget.set(null);
    this.editorKind.set(kind);
    this.form.reset({
      name: '',
      value: '',
      expiresAt: null,
      remindDays: DEFAULT_REMIND_DAYS,
      notes: '',
    });
    this.form.controls['expiresAt'].enable();
    this._applyKindRules();
    this.showEditor.set(true);
  }

  openEdit(item: CredentialDto): void {
    this.editTarget.set(item);
    this.editorKind.set(item.kind);
    this.form.reset({
      name: item.name,
      value: '',
      expiresAt: item.expiresAt ? new Date(item.expiresAt) : null,
      remindDays: nearestRemindOption(Math.max(0, ...item.notifyDaysBefore)),
      notes: item.notes ?? '',
    });
    // A date read from the certificate itself cannot be edited; paste the renewed certificate instead.
    this.form.controls['expiresAt'][item.fingerprintSha256 ? 'disable' : 'enable']();
    this._applyKindRules();
    this.showEditor.set(true);
  }

  addSecret(): void {
    const environmentId = this.activeEnvironmentId();
    if (!environmentId || this.isAdding() || !validateOnSubmit(this.quickForm)) return;
    const raw = this.quickForm.getRawValue() as { name: string; value: string };
    this.isAdding.set(true);
    this._credentials
      .create(this.projectId(), environmentId, {
        kind: 'secret',
        name: raw.name.trim(),
        value: raw.value,
        notes: null,
        expiresAt: null,
        notifyDaysBefore: [],
      })
      .subscribe({
        next: () => {
          this._messageService.add({ severity: 'success', summary: this._translate.instant('credentials.saved') });
          this.isAdding.set(false);
          this.quickForm.reset({ name: '', value: '' });
          this.load();
        },
        error: (error: HttpErrorResponse) => {
          this.isAdding.set(false);
          this._handleAccessError(error);
        },
      });
  }

  save(): void {
    if (!validateOnSubmit(this.form)) return;
    const raw = this.form.getRawValue() as CredentialFormValue;
    const editing = this.editTarget();
    const environmentId = this.activeEnvironmentId();
    if (!environmentId) return;

    const kind = this.editorKind();
    if (kind === 'certificate' && !editing && !raw.value.trim() && !raw.expiresAt) {
      this._messageService.add({
        severity: 'warn',
        summary: this._translate.instant('credentials.certificateNeedsValueOrDate'),
      });
      return;
    }

    // Only certificates expire; a secret is just a name, a value and a note.
    const fields = {
      name: raw.name.trim(),
      notes: raw.notes.trim() || null,
      expiresAt:
        kind === 'certificate' && raw.expiresAt && !this.expiryLocked() ? this._endOfDay(raw.expiresAt).toISOString() : null,
      notifyDaysBefore: kind === 'certificate' && raw.remindDays > 0 ? [raw.remindDays] : [],
    };
    const value = raw.value.trim() ? raw.value : null;

    this.isSaving.set(true);
    const request = editing
      ? this._credentials.update(this.projectId(), environmentId, editing.id, { ...fields, value })
      : this._credentials.create(this.projectId(), environmentId, { ...fields, kind, value });
    request.subscribe({
      next: () => {
        this._messageService.add({
          severity: 'success',
          summary: this._translate.instant('credentials.saved'),
        });
        this.isSaving.set(false);
        this.showEditor.set(false);
        this.load();
      },
      error: (error: HttpErrorResponse) => {
        this.isSaving.set(false);
        this._handleAccessError(error);
      },
    });
  }
  // #endregion

  // #region Reveal and copy
  reveal(item: CredentialDto): void {
    this._fetchValue(item, (value) => {
      this._clearRevealTimer();
      this.revealed.set({ name: item.name, value });
      this._revealTimer = setTimeout(() => this.closeReveal(), REVEAL_VISIBLE_MS);
    });
  }

  copy(item: CredentialDto): void {
    this._fetchValue(item, (value) => {
      navigator.clipboard.writeText(value).then(
        () =>
          this._messageService.add({
            severity: 'success',
            summary: this._translate.instant('credentials.copied'),
          }),
        () =>
          this._messageService.add({
            severity: 'error',
            summary: this._translate.instant('credentials.copyFailed'),
          }),
      );
    });
  }

  copyRevealed(): void {
    const current = this.revealed();
    if (!current) return;
    void navigator.clipboard.writeText(current.value).then(() =>
      this._messageService.add({
        severity: 'success',
        summary: this._translate.instant('credentials.copied'),
      }),
    );
  }

  closeReveal(): void {
    this._clearRevealTimer();
    this.revealed.set(null);
  }
  // #endregion

  // #region Export
  exportEnv(): void {
    const environmentId = this.activeEnvironmentId();
    if (!environmentId) return;
    this.isExporting.set(true);
    this._credentials.exportEnv(this.projectId(), environmentId).subscribe({
      next: (file) => {
        void this._saveEnv(file.filename, file.blob).finally(() => this.isExporting.set(false));
      },
      error: (error: HttpErrorResponse) => {
        this.isExporting.set(false);
        this._handleAccessError(error);
      },
    });
  }
  // #endregion

  // #region Delete
  confirmDelete(item: CredentialDto): void {
    this._confirmationService.confirm({
      header: this._translate.instant('credentials.deleteTitle'),
      message: this._translate.instant('credentials.deleteMessage', { name: item.name }),
      accept: () => {
        const environmentId = this.activeEnvironmentId();
        if (!environmentId) return;
        this._credentials.delete(this.projectId(), environmentId, item.id).subscribe({
          next: () => this.load(),
          error: (error: HttpErrorResponse) => this._handleAccessError(error),
        });
      },
    });
  }
  // #endregion

  // #region Helpers
  severityOf(status: CredentialStatus): TagSeverity {
    return STATUS_SEVERITY[status];
  }

  get isCertificateForm(): boolean {
    return this.editorKind() === 'certificate';
  }

  get hasSecrets(): boolean {
    return this.secrets().some((i) => i.hasValue);
  }

  private _fetchValue(item: CredentialDto, use: (value: string) => void): void {
    const environmentId = this.activeEnvironmentId();
    if (!environmentId) return;
    this._credentials.reveal(this.projectId(), environmentId, item.id).subscribe({
      next: (result) => use(result.value),
      error: (error: HttpErrorResponse) => this._handleAccessError(error),
    });
  }

  private async _saveEnv(filename: string, blob: Blob): Promise<void> {
    const saved = await this._apiBridge.saveFile(filename, await blob.text());
    if (saved === null) {
      saveBlob(blob, filename);
    } else if (saved === 'error') {
      this._messageService.add({
        severity: 'error',
        summary: this._translate.instant('credentials.exportFailed'),
      });
      return;
    } else if (saved === 'cancelled') {
      return;
    }
    this._messageService.add({
      severity: 'success',
      summary: this._translate.instant('credentials.exportSaved'),
    });
  }

  /** A secret is an environment variable, so its name must be one; a certificate can be named freely. */
  private _applyKindRules(): void {
    const name = this.form.get('name')!;
    const base = [Validators.required, Validators.maxLength(128)];
    name.setValidators(this.isCertificateForm ? base : [...base, Validators.pattern(ENV_VAR_NAME)]);
    const value = this.form.get('value')!;
    const needsValue = !this.isCertificateForm && this.editTarget() === null;
    value.setValidators(needsValue ? [Validators.required, Validators.maxLength(65536)] : [Validators.maxLength(65536)]);
    name.updateValueAndValidity({ emitEvent: false });
    value.updateValueAndValidity({ emitEvent: false });
  }

  /** The date picked is the last day it is valid, so it counts until the end of that day. */
  private _endOfDay(date: Date): Date {
    const end = new Date(date);
    end.setHours(23, 59, 59, 0);
    return end;
  }

  private _handleAccessError(error: HttpErrorResponse): void {
    if (error.error?.message_code === ACCESS_REQUIRED_CODE) {
      this.access.markExpired();
      this.showEditor.set(false);
      this.closeReveal();
    }
  }

  private _messageOf(error: HttpErrorResponse): string {
    return error.error?.message ?? this._translate.instant('credentials.verificationFailed');
  }

  private _clearRevealTimer(): void {
    if (this._revealTimer !== null) clearTimeout(this._revealTimer);
    this._revealTimer = null;
  }
  // #endregion
}
