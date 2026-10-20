import { DatePipe } from '@angular/common';
import { ChangeDetectorRef, Component, DestroyRef, OnInit, computed, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormBuilder, FormGroup, ReactiveFormsModule, Validators } from '@angular/forms';
import { ActivatedRoute } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { ConfirmationService, MessageService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { CheckboxModule } from 'primeng/checkbox';
import { DialogModule } from 'primeng/dialog';
import { InputNumberModule } from 'primeng/inputnumber';
import { InputTextModule } from 'primeng/inputtext';
import { SelectModule } from 'primeng/select';
import { TableLazyLoadEvent, TableModule } from 'primeng/table';
import { TagModule } from 'primeng/tag';
import { TextareaModule } from 'primeng/textarea';
import { TooltipModule } from 'primeng/tooltip';
import { forkJoin } from 'rxjs';
import { TooltipLabelDirective } from '../../../core/directives/tooltip-label.directive';
import { KeyValueEditorComponent } from '../../../core/components/key-value-editor/key-value-editor.component';
import { ValidationMessageComponent } from '../../../core/components/validation-message/validation-message.component';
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
import { validateOnSubmit } from '../../../core/utils/form-validation.util';

const HTTP_METHODS = ['GET', 'POST', 'PUT', 'PATCH', 'DELETE', 'HEAD', 'OPTIONS'];

@Component({
  selector: 'app-endpoints',
  standalone: true,
  imports: [
    ReactiveFormsModule,
    DatePipe,
    TranslatePipe,
    ButtonModule,
    CheckboxModule,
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
      expectedStatus: [200, Validators.required],
      matchMode: [ResponseMatchMode.StatusOnly, Validators.required],
      expectedResponseText: [''],
      headers: [{} as Record<string, string>],
      queryParams: [{} as Record<string, string>],
      bodyText: [''],
      encryptRequestData: [false],
      verifySsl: [true],
      requiresAuth: [false],
      timeoutSeconds: [30],
      isActive: [true],
    });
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

  environments = signal<ProjectEnvironmentDto[]>([]);
  isLoadingEnvironments = signal(false);
  private readonly _environmentNames = signal<Record<string, string>>({});
  private readonly _resolvedProjectIds = new Set<string>();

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
    this._projectService.getAll(1, 100, 'monitoring').subscribe((r) => {
      this.projects.set(r.data);
      if (this.form.value.projectId) this.form.patchValue({ projectId: this.form.value.projectId });
    });
    this.form
      .get('projectId')!
      .valueChanges.pipe(takeUntilDestroyed(this._destroyRef))
      .subscribe((projectId: string | null) => {
        this._loadEnvironments(projectId);
      });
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
          this._resolveEnvironmentNames(r.data);
        },
        error: () => this.isLoading.set(false),
      });
  }

  private _resolveEnvironmentNames(items: EndpointListItemDto[]): void {
    const missing = [...new Set(items.map((i) => i.projectId))].filter(
      (projectId) => !this._resolvedProjectIds.has(projectId),
    );
    if (!missing.length) return;
    missing.forEach((projectId) => this._resolvedProjectIds.add(projectId));
    forkJoin(missing.map((projectId) => this._projectService.getById(projectId))).subscribe(
      (details) => {
        const names = { ...this._environmentNames() };
        details.forEach((d) =>
          (d.monitoring?.environments ?? []).forEach((e) => (names[e.id] = e.name)),
        );
        this._environmentNames.set(names);
      },
    );
  }

  environmentName(environmentId: string): string {
    return this._environmentNames()[environmentId] ?? '—';
  }

  private _loadEnvironments(projectId: string | null): void {
    if (!projectId) {
      this.environments.set([]);
      return;
    }
    this.isLoadingEnvironments.set(true);
    this._projectService.getById(projectId).subscribe({
      next: (details: ProjectDetailsDto) => {
        const environments = details.monitoring?.environments ?? [];
        this.environments.set(environments);
        this.isLoadingEnvironments.set(false);
        const names = { ...this._environmentNames() };
        environments.forEach((e) => (names[e.id] = e.name));
        this._environmentNames.set(names);
        if (this.form.value.environmentId) {
          this.form.patchValue({ environmentId: this.form.value.environmentId });
        } else {
          const preferred = environments.find((e) => e.isDefault) ?? environments[0];
          if (preferred) this.form.patchValue({ environmentId: preferred.id });
        }
      },
      error: () => {
        this.environments.set([]);
        this.isLoadingEnvironments.set(false);
      },
    });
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
      expectedStatus: 200,
      matchMode: ResponseMatchMode.StatusOnly,
      expectedResponseText: '',
      headers: {},
      queryParams: {},
      bodyText: '',
      encryptRequestData: false,
      verifySsl: true,
      requiresAuth: false,
      timeoutSeconds: 30,
      isActive: true,
    });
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
        expectedStatus: details.expectedStatus,
        matchMode: details.matchMode,
        expectedResponseText: details.expectedResponse
          ? JSON.stringify(details.expectedResponse, null, 2)
          : '',
        headers: details.headers ?? {},
        queryParams: details.queryParams ?? {},
        bodyText:
          details.body !== null && details.body !== undefined
            ? JSON.stringify(details.body, null, 2)
            : '',
        encryptRequestData: details.encryptRequestData,
        verifySsl: details.verifySsl,
        requiresAuth: details.requiresAuth,
        timeoutSeconds: details.timeoutSeconds,
        isActive: details.isActive,
      });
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

    this.isSaving.set(true);
    const editing = this.editTarget();
    const obs = editing
      ? this._endpointService.update(editing.id, {
          name: raw.name!,
          method: raw.method!,
          path: raw.path!,
          headers: raw.headers ?? {},
          queryParams: raw.queryParams ?? {},
          body,
          encryptRequestData: raw.encryptRequestData ?? false,
          verifySsl: raw.verifySsl ?? true,
          requiresAuth: raw.requiresAuth!,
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
          headers: raw.headers ?? {},
          queryParams: raw.queryParams ?? {},
          body,
          encryptRequestData: raw.encryptRequestData ?? false,
          verifySsl: raw.verifySsl ?? true,
          requiresAuth: raw.requiresAuth!,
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
    const baseUrl = this.environments().find((e) => e.id === raw.environmentId)?.baseUrl;
    if (!baseUrl || !raw.path) return;

    this.isSendingTestRequest.set(true);
    this.testResult.set(null);
    this._httpTestService
      .tryRequest({
        method: raw.method || 'GET',
        url: _joinUrl(baseUrl, raw.path),
        headers: raw.headers || {},
        queryParams: raw.queryParams || {},
        body: raw.bodyText || null,
        verifySsl: raw.verifySsl ?? true,
      })
      .subscribe({
        next: (result) => {
          this.isSendingTestRequest.set(false);
          this.testResult.set(result);
        },
        error: () => this.isSendingTestRequest.set(false),
      });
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
