import { ChangeDetectorRef, Component, OnInit, computed, signal } from '@angular/core';
import { FormBuilder, FormGroup, ReactiveFormsModule, Validators } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { Observable } from 'rxjs';
import { ConfirmationService, MessageService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { CheckboxModule } from 'primeng/checkbox';
import { DialogModule } from 'primeng/dialog';
import { InputTextModule } from 'primeng/inputtext';
import { SelectModule } from 'primeng/select';
import { TableModule } from 'primeng/table';
import { TagModule } from 'primeng/tag';
import { TextareaModule } from 'primeng/textarea';
import { TooltipModule } from 'primeng/tooltip';
import { KeyValueEditorComponent } from '../../../core/components/key-value-editor/key-value-editor.component';
import { ValidationMessageComponent } from '../../../core/components/validation-message/validation-message.component';
import { HTTP_URL_PATTERN } from '../../../core/constants/app.constants';
import { TooltipLabelDirective } from '../../../core/directives/tooltip-label.directive';
import { TryHttpRequestResultDto } from '../../../core/dtos/http-test.dto';
import {
  ProjectDetailsDto,
  ProjectEnvironmentDto,
  ProjectEnvironmentFields,
  TokenRequestFields,
} from '../../../core/dtos/project.dto';
import { HttpTestService } from '../../../core/services/http-test.service';
import { ProjectService } from '../../../core/services/project.service';
import { validateOnSubmit } from '../../../core/utils/form-validation.util';

type TestTarget = 'login' | 'refresh';

interface EnvironmentFormValue {
  name: string;
  baseUrl: string;
  isDefault: boolean;
  requiresLogin: boolean;
  tokenRequestMethod: string;
  tokenRequestPath: string;
  tokenRequestHeaders: Record<string, string>;
  tokenRequestQueryParams: Record<string, string>;
  tokenRequestBody: string;
  tokenAccessField: string;
  tokenRefreshField: string;
  canRefresh: boolean;
  refreshRequestMethod: string;
  refreshRequestPath: string;
  refreshRequestHeaders: Record<string, string>;
  refreshRequestQueryParams: Record<string, string>;
  refreshRequestBody: string;
}

const _MAX_SUGGESTED_FIELD_DEPTH = 2;

@Component({
  selector: 'app-project-detail',
  standalone: true,
  imports: [
    RouterLink,
    ReactiveFormsModule,
    TranslatePipe,
    ButtonModule,
    TableModule,
    DialogModule,
    InputTextModule,
    TextareaModule,
    SelectModule,
    CheckboxModule,
    TagModule,
    TooltipModule,
    TooltipLabelDirective,
    ValidationMessageComponent,
    KeyValueEditorComponent,
  ],
  templateUrl: './project-detail.component.html',
  styleUrl: './project-detail.component.scss',
})
export class ProjectDetailComponent implements OnInit {
  // #region DI
  constructor(
    private readonly _projectService: ProjectService,
    private readonly _httpTestService: HttpTestService,
    private readonly _cdr: ChangeDetectorRef,
    private readonly _fb: FormBuilder,
    private readonly _messageService: MessageService,
    private readonly _confirmationService: ConfirmationService,
    private readonly _translate: TranslateService,
    private readonly _route: ActivatedRoute,
    private readonly _router: Router,
  ) {
    this.projectForm = this._fb.group({
      name: ['', Validators.required],
      description: [''],
      isActive: [true],
    });
    this.environmentForm = this._fb.group({
      name: ['', Validators.required],
      baseUrl: ['', [Validators.required, Validators.pattern(HTTP_URL_PATTERN)]],
      isDefault: [false],
      requiresLogin: [false],
      tokenRequestMethod: ['POST'],
      tokenRequestPath: [''],
      tokenRequestHeaders: [{} as Record<string, string>],
      tokenRequestQueryParams: [{} as Record<string, string>],
      tokenRequestBody: [''],
      tokenAccessField: [''],
      tokenRefreshField: [''],
      canRefresh: [false],
      refreshRequestMethod: ['POST'],
      refreshRequestPath: [''],
      refreshRequestHeaders: [{} as Record<string, string>],
      refreshRequestQueryParams: [{} as Record<string, string>],
      refreshRequestBody: [''],
    });
    this._requirePathWhen('requiresLogin', 'tokenRequestPath');
    this._requirePathWhen('canRefresh', 'refreshRequestPath');
  }
  // #endregion

  // #region State
  projectId = '';
  project = signal<ProjectDetailsDto | null>(null);
  isLoading = signal(false);
  isSaving = signal(false);

  readonly monitoring = computed(() => this.project()?.monitoring ?? null);
  readonly environments = computed(() => this.monitoring()?.environments ?? []);
  // #endregion

  // #region Forms
  projectForm: FormGroup;
  environmentForm: FormGroup;
  // #endregion

  // #region Environment dialog
  showEnvironmentModal = signal(false);
  showLoginModal = signal(false);
  editEnvironment = signal<ProjectEnvironmentDto | null>(null);
  // #endregion

  // #region Send Test Request
  isTesting = signal(false);
  testTarget = signal<TestTarget | null>(null);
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
  suggestedFields = signal<string[]>([]);
  // #endregion

  // #region Lifecycle
  ngOnInit(): void {
    this.projectId = this._route.snapshot.paramMap.get('id') ?? '';
    this.load();
  }
  // #endregion

  // #region Data loading
  load(): void {
    this.isLoading.set(true);
    this._projectService.getById(this.projectId).subscribe({
      next: (details) => {
        this.project.set(details);
        this._resetProjectForm(details);
        this.isLoading.set(false);
      },
      error: () => this.isLoading.set(false),
    });
  }

  private _resetProjectForm(details: ProjectDetailsDto): void {
    this.projectForm.reset({
      name: details.name,
      description: details.description ?? '',
      isActive: details.isActive,
    });
  }

  onDialogShow(): void {
    this._cdr.detectChanges();
  }
  // #endregion

  // #region Details
  saveProject(): void {
    const current = this.project();
    if (!current) return;
    if (!validateOnSubmit(this.projectForm)) return;
    this.isSaving.set(true);
    const raw = this.projectForm.value;
    this._projectService
      .update(this.projectId, {
        name: raw.name!.trim(),
        description: raw.description?.trim() || null,
        icon: current.icon,
        color: current.color,
        isActive: raw.isActive!,
      })
      .subscribe({
        next: (updated) => {
          this.project.set(updated);
          this._resetProjectForm(updated);
          this.isSaving.set(false);
          this._messageService.add({
            severity: 'success',
            summary: this._translate.instant('common.save'),
          });
        },
        error: () => this.isSaving.set(false),
      });
  }

  confirmDeleteProject(): void {
    this._confirmationService.confirm({
      header: this._translate.instant('common.confirmDeleteTitle'),
      message: this._translate.instant('common.confirmDeleteMessage'),
      accept: () => {
        this._projectService.delete(this.projectId).subscribe(() => {
          void this._router.navigate(['/monitoring/projects']);
        });
      },
    });
  }
  // #endregion

  // #region Environments
  openAddEnvironment(): void {
    this.editEnvironment.set(null);
    this._resetEnvironmentForm({ isDefault: this.environments().length === 0 });
    this.showEnvironmentModal.set(true);
  }

  openEditEnvironment(item: ProjectEnvironmentDto): void {
    this._loadEnvironment(item, false);
    this.showEnvironmentModal.set(true);
  }

  openLogin(item: ProjectEnvironmentDto): void {
    this._loadEnvironment(item, true);
    this.showLoginModal.set(true);
  }

  removeLogin(): void {
    this._confirmationService.confirm({
      header: this._translate.instant('common.confirmDeleteTitle'),
      message: this._translate.instant('common.confirmDeleteMessage'),
      accept: () => {
        this.environmentForm.patchValue({ requiresLogin: false });
        this.saveEnvironment();
      },
    });
  }

  private _loadEnvironment(item: ProjectEnvironmentDto, withLogin: boolean): void {
    this.editEnvironment.set(item);
    this._resetEnvironmentForm({
      name: item.name,
      baseUrl: item.baseUrl,
      isDefault: item.isDefault,
      requiresLogin: item.hasTokenRequest || withLogin,
      tokenRequestMethod: item.tokenRequestMethod ?? 'POST',
      tokenRequestPath: item.tokenRequestPath ?? '',
      tokenRequestHeaders: item.tokenRequestHeaders ?? {},
      tokenRequestQueryParams: item.tokenRequestQueryParams ?? {},
      tokenRequestBody: item.tokenRequestBody ?? '',
      tokenAccessField: item.tokenAccessField ?? '',
      tokenRefreshField: item.tokenRefreshField ?? '',
      canRefresh: item.hasRefreshRequest,
      refreshRequestMethod: item.refreshRequestMethod ?? 'POST',
      refreshRequestPath: item.refreshRequestPath ?? '',
      refreshRequestHeaders: item.refreshRequestHeaders ?? {},
      refreshRequestQueryParams: item.refreshRequestQueryParams ?? {},
      refreshRequestBody: item.refreshRequestBody ?? '',
    });
  }

  saveEnvironment(): void {
    if (!validateOnSubmit(this.environmentForm)) return;
    this.isSaving.set(true);
    const raw = this.environmentForm.getRawValue() as EnvironmentFormValue;
    const editing = this.editEnvironment();
    const first = this.environments().length === 0;
    const payload: ProjectEnvironmentFields = {
      name: raw.name.trim(),
      baseUrl: raw.baseUrl.trim(),
      isDefault: first || raw.isDefault,
      sortOrder: editing?.sortOrder ?? this.environments().length,
      tokenRequest: this._buildTokenRequest(raw),
    };

    const obs: Observable<unknown> = !this.monitoring()
      ? this._projectService.enableMonitoring(this.projectId, { environments: [payload] })
      : editing
        ? this._projectService.updateEnvironment(this.projectId, editing.id, payload)
        : this._projectService.addEnvironment(this.projectId, payload);

    obs.subscribe({
      next: () => {
        this.isSaving.set(false);
        this.showEnvironmentModal.set(false);
        this.showLoginModal.set(false);
        this.load();
      },
      error: () => this.isSaving.set(false),
    });
  }

  confirmRemoveEnvironment(item: ProjectEnvironmentDto): void {
    this._confirmationService.confirm({
      header: this._translate.instant('common.confirmDeleteTitle'),
      message: this._translate.instant('common.confirmDeleteMessage'),
      accept: () => {
        this._projectService
          .removeEnvironment(this.projectId, item.id)
          .subscribe(() => this.load());
      },
    });
  }

  private _resetEnvironmentForm(values: Record<string, unknown>): void {
    this.environmentForm.reset({
      name: '',
      baseUrl: '',
      isDefault: false,
      requiresLogin: false,
      tokenRequestMethod: 'POST',
      tokenRequestPath: '',
      tokenRequestHeaders: {},
      tokenRequestQueryParams: {},
      tokenRequestBody: '',
      tokenAccessField: '',
      tokenRefreshField: '',
      canRefresh: false,
      refreshRequestMethod: 'POST',
      refreshRequestPath: '',
      refreshRequestHeaders: {},
      refreshRequestQueryParams: {},
      refreshRequestBody: '',
      ...values,
    });
    this.testTarget.set(null);
    this.testResult.set(null);
    this.suggestedFields.set([]);
  }

  private _buildTokenRequest(raw: EnvironmentFormValue): TokenRequestFields {
    const login = raw.requiresLogin;
    const refresh = login && raw.canRefresh;
    return {
      method: raw.tokenRequestMethod || 'POST',
      path: login ? raw.tokenRequestPath || undefined : undefined,
      headers: login ? raw.tokenRequestHeaders : {},
      queryParams: login ? raw.tokenRequestQueryParams : {},
      body: login ? raw.tokenRequestBody || undefined : undefined,
      accessField: login ? raw.tokenAccessField || undefined : undefined,
      refreshField: login ? raw.tokenRefreshField || undefined : undefined,
      refreshRequest: {
        method: raw.refreshRequestMethod || 'POST',
        path: refresh ? raw.refreshRequestPath || undefined : undefined,
        headers: refresh ? raw.refreshRequestHeaders : {},
        queryParams: refresh ? raw.refreshRequestQueryParams : {},
        body: refresh ? raw.refreshRequestBody || undefined : undefined,
      },
    };
  }

  private _requirePathWhen(switchName: string, pathName: string): void {
    const path = this.environmentForm.get(pathName)!;
    this.environmentForm.get(switchName)!.valueChanges.subscribe((on: boolean) => {
      path.setValidators(on ? [Validators.required] : []);
      path.updateValueAndValidity();
    });
  }
  // #endregion

  // #region Send Test Request
  sendTestRequest(target: TestTarget): void {
    const raw = this.environmentForm.getRawValue() as EnvironmentFormValue;
    const req =
      target === 'login'
        ? {
            method: raw.tokenRequestMethod,
            path: raw.tokenRequestPath,
            headers: raw.tokenRequestHeaders,
            queryParams: raw.tokenRequestQueryParams,
            body: raw.tokenRequestBody,
          }
        : {
            method: raw.refreshRequestMethod,
            path: raw.refreshRequestPath,
            headers: raw.refreshRequestHeaders,
            queryParams: raw.refreshRequestQueryParams,
            body: raw.refreshRequestBody,
          };
    if (!raw.baseUrl || !req.path) return;

    this.isTesting.set(true);
    this.testTarget.set(target);
    this.testResult.set(null);
    this.suggestedFields.set([]);

    this._httpTestService
      .tryRequest({
        method: req.method || 'POST',
        url: _joinUrl(raw.baseUrl, req.path),
        headers: req.headers || {},
        queryParams: req.queryParams || {},
        body: req.body || null,
      })
      .subscribe({
        next: (result) => {
          this.isTesting.set(false);
          this.testResult.set(result);
          this.suggestedFields.set(_flattenFields(result.body));
        },
        error: () => this.isTesting.set(false),
      });
  }

  useAsAccessField(field: string): void {
    this.environmentForm.patchValue({ tokenAccessField: field });
  }

  useAsRefreshField(field: string): void {
    this.environmentForm.patchValue({ tokenRefreshField: field });
  }
  // #endregion
}

function _joinUrl(baseUrl: string, path: string): string {
  return `${baseUrl.replace(/\/+$/, '')}/${path.replace(/^\/+/, '')}`;
}

function _flattenFields(body: string | null): string[] {
  if (!body) return [];
  try {
    return _flattenObject(JSON.parse(body), '', 0);
  } catch {
    return [];
  }
}

function _flattenObject(value: unknown, prefix: string, depth: number): string[] {
  if (
    depth > _MAX_SUGGESTED_FIELD_DEPTH ||
    value === null ||
    typeof value !== 'object' ||
    Array.isArray(value)
  ) {
    return [];
  }
  let result: string[] = [];
  for (const [key, val] of Object.entries(value as Record<string, unknown>)) {
    const path = prefix ? `${prefix}.${key}` : key;
    result.push(path);
    result = result.concat(_flattenObject(val, path, depth + 1));
  }
  return result;
}
