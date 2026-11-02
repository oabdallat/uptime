import { DatePipe } from '@angular/common';
import { ChangeDetectorRef, Component, DestroyRef, OnInit, computed, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormBuilder, FormGroup, ReactiveFormsModule, Validators } from '@angular/forms';
import { ActivatedRoute } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { ConfirmationService, MessageService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { DialogModule } from 'primeng/dialog';
import { InputNumberModule } from 'primeng/inputnumber';
import { InputTextModule } from 'primeng/inputtext';
import { SelectModule } from 'primeng/select';
import { TableLazyLoadEvent, TableModule } from 'primeng/table';
import { TagModule } from 'primeng/tag';
import { TextareaModule } from 'primeng/textarea';
import { ToggleSwitchModule } from 'primeng/toggleswitch';
import { TooltipModule } from 'primeng/tooltip';
import { catchError, of, startWith, switchMap, tap } from 'rxjs';
import { AuthEditorComponent } from '../../../core/components/auth-editor/auth-editor.component';
import { TooltipLabelDirective } from '../../../core/directives/tooltip-label.directive';
import {
  KeyValueEditorComponent,
  KeyValueRow,
  recordsFromRows,
  rowsFromRecords,
} from '../../../core/components/key-value-editor/key-value-editor.component';
import { ValidationMessageComponent } from '../../../core/components/validation-message/validation-message.component';
import { AuthType, EndpointAuthMode } from '../../../core/dtos/auth.dto';
import { EndpointCheckResultDto } from '../../../core/dtos/check-run.dto';
import {
  EndpointDetailsDto,
  EndpointListItemDto,
  EndpointStatus,
  ResponseMatchMode,
} from '../../../core/dtos/endpoint.dto';
import { TryHttpRequestResultDto } from '../../../core/dtos/http-test.dto';
import {
  ProjectDetailsDto,
  ProjectEnvironmentDto,
  ProjectListItemDto,
} from '../../../core/dtos/project.dto';
import { EndpointService } from '../../../core/services/endpoint.service';
import { HttpTestService } from '../../../core/services/http-test.service';
import { ProjectService } from '../../../core/services/project.service';
import { DEFAULT_PAGE_SIZE } from '../../../core/constants/app.constants';
import { AuthForm } from '../../../core/utils/auth-form';
import { fetchAllPages } from '../../../core/utils/paging.util';
import { validateOnSubmit } from '../../../core/utils/form-validation.util';

const CUSTOM_AUTH_TYPES = [AuthType.Basic, AuthType.Bearer, AuthType.ApiKey, AuthType.OAuth2];

const HTTP_METHODS = ['GET', 'POST', 'PUT', 'PATCH', 'DELETE', 'HEAD', 'OPTIONS'];

@Component({
  selector: 'app-endpoints',
  standalone: true,
  imports: [
    ReactiveFormsModule,
    DatePipe,
    TranslatePipe,
    ButtonModule,
    ToggleSwitchModule,
    TableModule,
    DialogModule,
    InputTextModule,
    InputNumberModule,
    TextareaModule,
    SelectModule,
    TagModule,
    TooltipModule,
    TooltipLabelDirective,
    ValidationMessageComponent,
    KeyValueEditorComponent,
    AuthEditorComponent,
  ],
  templateUrl: './endpoints.component.html',
  styleUrl: './endpoints.component.scss',
})
export class EndpointsComponent implements OnInit {
  // #region DI
  constructor(
    private readonly _endpointService: EndpointService,
    private readonly _projectService: ProjectService,
    private readonly _httpTestService: HttpTestService,
    private readonly _cdr: ChangeDetectorRef,
    private readonly _fb: FormBuilder,
    private readonly _messageService: MessageService,
    private readonly _confirmationService: ConfirmationService,
    private readonly _translate: TranslateService,
    private readonly _route: ActivatedRoute,
    private readonly _destroyRef: DestroyRef,
  ) {
    this.form = this._fb.group({
      projectId: ['', Validators.required],
      environmentId: ['', Validators.required],
      name: ['', Validators.required],
      method: ['GET', Validators.required],
      path: ['', Validators.required],
      baseUrlOverride: [''],
      expectedStatus: [200, Validators.required],
      matchMode: [ResponseMatchMode.StatusOnly, Validators.required],
      expectedResponseText: [''],
      headers: [[] as KeyValueRow[]],
      queryParams: [[] as KeyValueRow[]],
      bodyText: [''],
      encryptRequestData: [false],
      verifySsl: [true],
      authMode: [EndpointAuthMode.Inherit],
      timeoutSeconds: [30],
      isActive: [true],
    });
    this.authForm = new AuthForm(this._fb);
    this.form.get('authMode')!.valueChanges.subscribe((mode: EndpointAuthMode) => {
      if (mode === EndpointAuthMode.Custom && !CUSTOM_AUTH_TYPES.includes(this.authForm.type)) {
        this.authForm.type = AuthType.Bearer;
      }
    });
    this._translate.onLangChange
      .pipe(startWith(null), takeUntilDestroyed(this._destroyRef))
      .subscribe(() => this.authModeOptions.set(this._buildAuthModeOptions()));
  }
  // #endregion

  // #region State
  items = signal<EndpointListItemDto[]>([]);
  totalCount = signal(0);
  isLoading = signal(false);
  isSaving = signal(false);
  isTesting = signal<string | null>(null);
  showModal = signal(false);
  editTarget = signal<EndpointDetailsDto | null>(null);
  projects = signal<ProjectListItemDto[]>([]);
  jsonError = signal<string | null>(null);

  isSendingTestRequest = signal(false);
  testResult = signal<TryHttpRequestResultDto | null>(null);
  readonly testResponsePretty = computed(() => {
    const body = this.testResult()?.body;
    if (!body) return body ?? '';
    try {
      return JSON.stringify(JSON.parse(body), null, 2);
    } catch {
      return body;
    }
  });

  readonly EndpointAuthMode = EndpointAuthMode;
  readonly customAuthTypes = CUSTOM_AUTH_TYPES;
  authForm: AuthForm;
  authModeOptions = signal<{ value: EndpointAuthMode; label: string }[]>([]);

  environments = signal<ProjectEnvironmentDto[]>([]);
  isLoadingEnvironments = signal(false);

  showHistoryModal = signal(false);
  historyTarget = signal<EndpointListItemDto | null>(null);
  historyItems = signal<EndpointCheckResultDto[]>([]);
  isLoadingHistory = signal(false);

  pageSize = DEFAULT_PAGE_SIZE;
  currentPage = 1;
  projectFilter: string | null = null;

  readonly EndpointStatus = EndpointStatus;
  readonly ResponseMatchMode = ResponseMatchMode;
  methodOptions = HTTP_METHODS.map((m) => ({ label: m, value: m }));
  matchModeOptions: { label: string; value: ResponseMatchMode }[] = [];
  // #endregion

  // #region Form
  form: FormGroup;
  // #endregion

  // #region Lifecycle
  ngOnInit(): void {
    this.matchModeOptions = [
      {
        label: this._translate.instant('endpoints.matchStatusOnly'),
        value: ResponseMatchMode.StatusOnly,
      },
      {
        label: this._translate.instant('endpoints.matchJsonShape'),
        value: ResponseMatchMode.JsonShape,
      },
      {
        label: this._translate.instant('endpoints.matchJsonSchema'),
        value: ResponseMatchMode.JsonSchema,
      },
    ];
    this.projectFilter = this._route.snapshot.queryParamMap.get('projectId');
    if (this._route.snapshot.queryParamMap.has('create')) this.openCreate();
    fetchAllPages((page, size) => this._projectService.getAll(page, size, 'monitoring')).subscribe(
      (projects) => {
        this.projects.set(projects);
        if (this.form.value.projectId)
          this.form.patchValue({ projectId: this.form.value.projectId });
      },
    );
    this.form
      .get('projectId')!
      .valueChanges.pipe(
        tap(() => this.isLoadingEnvironments.set(true)),
        switchMap((projectId: string | null) =>
          projectId
            ? this._projectService.getById(projectId).pipe(catchError(() => of(null)))
            : of(null),
        ),
        takeUntilDestroyed(this._destroyRef),
      )
      .subscribe((details) => this._applyEnvironments(details));
    this.load();
  }
  // #endregion

  // #region Data loading
  load(): void {
    this.isLoading.set(true);
    this._endpointService
      .getAll(this.currentPage, this.pageSize, this.projectFilter ?? undefined)
      .subscribe({
        next: (r) => {
          this.items.set(r.data);
          this.totalCount.set(r.totalCount);
          this.isLoading.set(false);
        },
        error: () => this.isLoading.set(false),
      });
  }

  environmentName(environmentId: string): string {
    return this.environments().find((e) => e.id === environmentId)?.name ?? '—';
  }

  private _applyEnvironments(details: ProjectDetailsDto | null): void {
    const environments = details?.monitoring?.environments ?? [];
    this.environments.set(environments);
    this.isLoadingEnvironments.set(false);
    if (!environments.length) return;
    if (this.form.value.environmentId) {
      this.form.patchValue({ environmentId: this.form.value.environmentId });
    } else {
      const preferred = environments.find((e) => e.isDefault) ?? environments[0];
      if (preferred) this.form.patchValue({ environmentId: preferred.id });
    }
  }

  onPageChange(event: TableLazyLoadEvent): void {
    this.currentPage = Math.floor((event.first ?? 0) / this.pageSize) + 1;
    this.load();
  }

  clearProjectFilter(): void {
    this.projectFilter = null;
    this.currentPage = 1;
    this.load();
  }

  projectName(projectId: string): string {
    return this.projects().find((p) => p.id === projectId)?.name ?? projectId;
  }
  // #endregion

  // #region Modal
  openCreate(): void {
    this.editTarget.set(null);
    this.jsonError.set(null);
    this.testResult.set(null);
    this.environments.set([]);
    this.form.reset({
      projectId: this.projectFilter ?? '',
      environmentId: '',
      name: '',
      method: 'GET',
      path: '',
      baseUrlOverride: '',
      expectedStatus: 200,
      matchMode: ResponseMatchMode.StatusOnly,
      expectedResponseText: '',
      headers: [],
      queryParams: [],
      bodyText: '',
      encryptRequestData: false,
      verifySsl: true,
      authMode: EndpointAuthMode.Inherit,
      timeoutSeconds: 30,
      isActive: true,
    });
    this.authForm.patch(null);
    this.showModal.set(true);
  }

  openEdit(item: EndpointListItemDto): void {
    this._endpointService.getById(item.id).subscribe((details) => {
      this.editTarget.set(details);
      this.jsonError.set(null);
      this.testResult.set(null);
      this.form.reset({
        projectId: details.projectId,
        environmentId: details.environmentId,
        name: details.name,
        method: details.method,
        path: details.path,
        baseUrlOverride: details.baseUrlOverride ?? '',
        expectedStatus: details.expectedStatus,
        matchMode: details.matchMode,
        expectedResponseText: details.expectedResponse
          ? JSON.stringify(details.expectedResponse, null, 2)
          : '',
        headers: rowsFromRecords(details.headers, details.disabledHeaders),
        queryParams: rowsFromRecords(details.queryParams, details.disabledQueryParams),
        bodyText:
          details.body !== null && details.body !== undefined
            ? JSON.stringify(details.body, null, 2)
            : '',
        encryptRequestData: details.encryptRequestData,
        verifySsl: details.verifySsl,
        authMode: details.authMode,
        timeoutSeconds: details.timeoutSeconds,
        isActive: details.isActive,
      });
      this.authForm.patch(details.auth);
      this.showModal.set(true);
    });
  }

  closeModal(): void {
    this.showModal.set(false);
  }

  onDialogShow(): void {
    this._cdr.detectChanges();
  }

  save(): void {
    if (!validateOnSubmit(this.form)) return;
    if (this._overrideNeedsAuthChoice()) return;
    if (
      this.form.value.authMode === EndpointAuthMode.Custom &&
      !validateOnSubmit(this.authForm.group)
    ) {
      return;
    }
    const raw = this.form.value;

    let expectedResponse: unknown = null;
    let body: unknown = null;
    this.jsonError.set(null);
    try {
      if (raw.expectedResponseText?.trim()) expectedResponse = JSON.parse(raw.expectedResponseText);
      if (raw.bodyText?.trim()) body = JSON.parse(raw.bodyText);
    } catch {
      this.jsonError.set('JSON parse error — check the expected response / body fields.');
      return;
    }

    if (raw.matchMode !== ResponseMatchMode.StatusOnly && expectedResponse === null) {
      this.jsonError.set(
        'An expected response is required unless the match mode is "status only".',
      );
      return;
    }

    const headers = recordsFromRows(raw.headers);
    const queryParams = recordsFromRows(raw.queryParams);

    this.isSaving.set(true);
    const editing = this.editTarget();
    const obs = editing
      ? this._endpointService.update(editing.id, {
          name: raw.name!,
          method: raw.method!,
          path: raw.path!,
          baseUrlOverride: raw.baseUrlOverride?.trim() || null,
          headers: headers.enabled,
          queryParams: queryParams.enabled,
          disabledHeaders: headers.disabled,
          disabledQueryParams: queryParams.disabled,
          body,
          encryptRequestData: raw.encryptRequestData ?? false,
          verifySsl: raw.verifySsl ?? true,
          authMode: raw.authMode!,
          auth: this._customAuth(),
          expectedStatus: raw.expectedStatus!,
          matchMode: raw.matchMode!,
          expectedResponse,
          timeoutSeconds: raw.timeoutSeconds!,
          isActive: raw.isActive!,
        })
      : this._endpointService.create({
          projectId: raw.projectId!,
          environmentId: raw.environmentId!,
          name: raw.name!,
          method: raw.method!,
          path: raw.path!,
          baseUrlOverride: raw.baseUrlOverride?.trim() || null,
          headers: headers.enabled,
          queryParams: queryParams.enabled,
          disabledHeaders: headers.disabled,
          disabledQueryParams: queryParams.disabled,
          body,
          encryptRequestData: raw.encryptRequestData ?? false,
          verifySsl: raw.verifySsl ?? true,
          authMode: raw.authMode!,
          auth: this._customAuth(),
          expectedStatus: raw.expectedStatus!,
          matchMode: raw.matchMode!,
          expectedResponse,
          timeoutSeconds: raw.timeoutSeconds!,
        });

    obs.subscribe({
      next: () => {
        this._messageService.add({
          severity: 'success',
          summary: this._translate.instant('common.save'),
        });
        this.isSaving.set(false);
        this.closeModal();
        this.load();
      },
      error: () => this.isSaving.set(false),
    });
  }
  // #endregion

  // #region Send Test Request (create/edit form)
  sendTestRequest(): void {
    const raw = this.form.value;
    const baseUrl =
      raw.baseUrlOverride?.trim() ||
      this.environments().find((e) => e.id === raw.environmentId)?.baseUrl;
    if (!baseUrl || !raw.path || this._overrideNeedsAuthChoice()) return;

    this.isSendingTestRequest.set(true);
    this.testResult.set(null);
    this._httpTestService
      .tryRequest({
        method: raw.method || 'GET',
        url: _joinUrl(baseUrl, raw.path),
        headers: recordsFromRows(raw.headers).enabled,
        queryParams: recordsFromRows(raw.queryParams).enabled,
        body: raw.bodyText || null,
        verifySsl: raw.verifySsl ?? true,
        authMode: raw.authMode ?? EndpointAuthMode.Inherit,
        auth: this._customAuth(),
        projectId: raw.projectId || undefined,
        environmentId: raw.environmentId || undefined,
      })
      .subscribe({
        next: (result) => {
          this.isSendingTestRequest.set(false);
          this.testResult.set(result);
        },
        error: () => this.isSendingTestRequest.set(false),
      });
  }

  inheritedAuthType(): AuthType {
    return (
      this.environments().find((e) => e.id === this.form.value.environmentId)?.auth.type ??
      AuthType.None
    );
  }

  // Inherited credentials belong to the environment's host, so an override needs its own auth choice.
  private _overrideNeedsAuthChoice(): boolean {
    const raw = this.form.value;
    return !!raw.baseUrlOverride?.trim() && raw.authMode === EndpointAuthMode.Inherit;
  }

  private _customAuth() {
    return this.form.value.authMode === EndpointAuthMode.Custom
      ? this.authForm.toFields()
      : undefined;
  }

  private _buildAuthModeOptions(): { value: EndpointAuthMode; label: string }[] {
    return Object.values(EndpointAuthMode).map((value) => ({
      value,
      label: this._translate.instant(`endpoints.authModes.${value}`),
    }));
  }

  retryWithoutVerification(): void {
    this.form.patchValue({ verifySsl: false });
    this.sendTestRequest();
  }

  useResponseAsShape(): void {
    const parsed = this._parseTestResponseBody();
    if (parsed === undefined) return;
    this.form.patchValue({
      matchMode: ResponseMatchMode.JsonShape,
      expectedResponseText: JSON.stringify(parsed, null, 2),
    });
  }

  useResponseAsSchema(): void {
    const parsed = this._parseTestResponseBody();
    if (parsed === undefined) return;
    this.form.patchValue({
      matchMode: ResponseMatchMode.JsonSchema,
      expectedResponseText: JSON.stringify(_inferJsonSchema(parsed), null, 2),
    });
  }

  private _parseTestResponseBody(): unknown {
    const body = this.testResult()?.body;
    if (!body) return undefined;
    try {
      return JSON.parse(body);
    } catch {
      this.jsonError.set(
        'The test response is not valid JSON — cannot generate a shape/schema from it.',
      );
      return undefined;
    }
  }
  // #endregion

  // #region Test now
  testNow(item: EndpointListItemDto): void {
    this.isTesting.set(item.id);
    this._endpointService.testNow(item.id).subscribe({
      next: (run) => {
        this.isTesting.set(null);
        const result = run.results[0];
        const severity = result?.status === 'healthy' ? 'success' : 'error';
        this._messageService.add({
          severity,
          summary: item.name,
          detail: result ? `${result.status} (${result.httpStatus ?? '—'})` : 'No result',
        });
        this.load();
      },
      error: () => this.isTesting.set(null),
    });
  }
  // #endregion

  // #region History
  openHistory(item: EndpointListItemDto): void {
    this.historyTarget.set(item);
    this.showHistoryModal.set(true);
    this.isLoadingHistory.set(true);
    this._endpointService.getHistory(item.id).subscribe({
      next: (results) => {
        this.historyItems.set(results);
        this.isLoadingHistory.set(false);
      },
      error: () => this.isLoadingHistory.set(false),
    });
  }

  closeHistoryModal(): void {
    this.showHistoryModal.set(false);
    this.historyItems.set([]);
  }
  // #endregion

  // #region Delete
  confirmDelete(item: EndpointListItemDto): void {
    this._confirmationService.confirm({
      header: this._translate.instant('common.confirmDeleteTitle'),
      message: this._translate.instant('common.confirmDeleteMessage'),
      accept: () => {
        this._endpointService.delete(item.id).subscribe(() => {
          this._messageService.add({
            severity: 'success',
            summary: this._translate.instant('common.delete'),
          });
          this.load();
        });
      },
    });
  }
  // #endregion

  // #region Display helpers
  statusSeverity(status: EndpointStatus): 'success' | 'danger' | 'warn' | 'secondary' {
    switch (status) {
      case EndpointStatus.Healthy:
        return 'success';
      case EndpointStatus.Corrupted:
      case EndpointStatus.Unreachable:
        return 'danger';
      default:
        return 'secondary';
    }
  }

  statusLabelKey(status: EndpointStatus): string {
    switch (status) {
      case EndpointStatus.Healthy:
        return 'endpoints.statusHealthy';
      case EndpointStatus.Corrupted:
        return 'endpoints.statusCorrupted';
      case EndpointStatus.Unreachable:
        return 'endpoints.statusUnreachable';
      default:
        return 'endpoints.statusUnknown';
    }
  }

  historyResultSeverity(status: string): 'success' | 'danger' | 'warn' | 'secondary' {
    switch (status) {
      case 'healthy':
        return 'success';
      case 'corrupted':
      case 'unreachable':
        return 'danger';
      case 'skipped_locked':
        return 'warn';
      default:
        return 'secondary';
    }
  }
  // #endregion
}

function _joinUrl(baseUrl: string, path: string): string {
  return `${baseUrl.replace(/\/+$/, '')}/${path.replace(/^\/+/, '')}`;
}

function _inferJsonSchema(value: unknown): Record<string, unknown> {
  if (value === null) return {};
  if (Array.isArray(value)) {
    return { type: 'array', items: value.length ? _inferJsonSchema(value[0]) : {} };
  }
  if (typeof value === 'object') {
    const entries = Object.entries(value as Record<string, unknown>);
    return {
      type: 'object',
      required: entries.map(([key]) => key),
      properties: Object.fromEntries(entries.map(([key, val]) => [key, _inferJsonSchema(val)])),
    };
  }
  if (typeof value === 'boolean') return { type: 'boolean' };
  if (typeof value === 'number') return { type: Number.isInteger(value) ? 'integer' : 'number' };
  if (typeof value === 'string') return { type: 'string' };
  return {};
}
