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
import { CredentialsPanelComponent } from './credentials/credentials-panel.component';
import { AuthEditorComponent } from '../../../core/components/auth-editor/auth-editor.component';
import { KeyValueEditorComponent } from '../../../core/components/key-value-editor/key-value-editor.component';
import { ValidationMessageComponent } from '../../../core/components/validation-message/validation-message.component';
import { HTTP_URL_PATTERN } from '../../../core/constants/app.constants';
import { TooltipLabelDirective } from '../../../core/directives/tooltip-label.directive';
import { TryHttpRequestResultDto } from '../../../core/dtos/http-test.dto';
import { AuthType, TokenRequestFields } from '../../../core/dtos/auth.dto';
import {
  ProjectDetailsDto,
  ProjectEnvironmentDto,
  ProjectEnvironmentFields,
} from '../../../core/dtos/project.dto';
import { HttpTestService } from '../../../core/services/http-test.service';
import { ProjectService } from '../../../core/services/project.service';
import { AuthForm } from '../../../core/utils/auth-form';
import { validateOnSubmit } from '../../../core/utils/form-validation.util';

type TestTarget = 'login' | 'refresh';

interface EnvironmentFormValue {
  name: string;
  baseUrl: string;
  isDefault: boolean;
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
    AuthEditorComponent,
    CredentialsPanelComponent,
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
    this.authForm = new AuthForm(this._fb);
    this.authForm.group.get('type')!.valueChanges.subscribe(() => this._syncLoginValidators());
    this.environmentForm
      .get('canRefresh')!
      .valueChanges.subscribe(() => this._syncLoginValidators());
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
  authForm: AuthForm;

  readonly AuthType = AuthType;
  // #endregion

  // #region Environment dialog
  showEnvironmentModal = signal(false);
  showAuthModal = signal(false);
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
    this._loadEnvironment(item);
    this.showEnvironmentModal.set(true);
  }

  openAuth(item: ProjectEnvironmentDto): void {
    this._loadEnvironment(item);
    this.showAuthModal.set(true);
  }

  removeAuth(): void {
    this._confirmationService.confirm({
      header: this._translate.instant('common.confirmDeleteTitle'),
      message: this._translate.instant('common.confirmDeleteMessage'),
      accept: () => {
        this.authForm.type = AuthType.None;
        this.saveEnvironment();
      },
    });
  }

  private _loadEnvironment(item: ProjectEnvironmentDto): void {
    this.editEnvironment.set(item);
    const login = item.auth.loginRequest;
    const refresh = login?.refreshRequest ?? null;
    this._resetEnvironmentForm({
      name: item.name,
      baseUrl: item.baseUrl,
      isDefault: item.isDefault,
      tokenRequestMethod: login?.method ?? 'POST',
      tokenRequestPath: login?.path ?? '',
      tokenRequestHeaders: login?.headers ?? {},
      tokenRequestQueryParams: login?.queryParams ?? {},
      tokenRequestBody: login?.body ?? '',
      tokenAccessField: login?.accessField ?? '',
      tokenRefreshField: login?.refreshField ?? '',
      canRefresh: refresh !== null,
      refreshRequestMethod: refresh?.method ?? 'POST',
      refreshRequestPath: refresh?.path ?? '',
      refreshRequestHeaders: refresh?.headers ?? {},
      refreshRequestQueryParams: refresh?.queryParams ?? {},
      refreshRequestBody: refresh?.body ?? '',
    });
    this.authForm.patch(item.auth);
    this._syncLoginValidators();
  }

  saveEnvironment(): void {
    if (!validateOnSubmit(this.environmentForm) || !validateOnSubmit(this.authForm.group)) return;
    this.isSaving.set(true);
    const raw = this.environmentForm.getRawValue() as EnvironmentFormValue;
    const editing = this.editEnvironment();
    const first = this.environments().length === 0;
    const payload: ProjectEnvironmentFields = {
      name: raw.name.trim(),
      baseUrl: raw.baseUrl.trim(),
      isDefault: first || raw.isDefault,
      sortOrder: editing?.sortOrder ?? this.environments().length,
      auth: this.authForm.toFields(this._buildTokenRequest(raw)),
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
        this.showAuthModal.set(false);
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
    this.authForm.patch(null);
    this.testTarget.set(null);
    this.testResult.set(null);
    this.suggestedFields.set([]);
  }

  private _buildTokenRequest(raw: EnvironmentFormValue): TokenRequestFields {
    return {
      method: raw.tokenRequestMethod || 'POST',
      path: raw.tokenRequestPath || undefined,
      headers: raw.tokenRequestHeaders,
      queryParams: raw.tokenRequestQueryParams,
      body: raw.tokenRequestBody || undefined,
      accessField: raw.tokenAccessField || undefined,
      refreshField: raw.tokenRefreshField || undefined,
      refreshRequest: {
        method: raw.refreshRequestMethod || 'POST',
        path: raw.canRefresh ? raw.refreshRequestPath || undefined : undefined,
        headers: raw.canRefresh ? raw.refreshRequestHeaders : {},
        queryParams: raw.canRefresh ? raw.refreshRequestQueryParams : {},
        body: raw.canRefresh ? raw.refreshRequestBody || undefined : undefined,
      },
    };
  }

  private _syncLoginValidators(): void {
    const isLogin = this.authForm.type === AuthType.LoginRequest;
    this._setPathRequired('tokenRequestPath', isLogin);
    this._setPathRequired('refreshRequestPath', isLogin && !!this.environmentForm.value.canRefresh);
  }

  private _setPathRequired(pathName: string, required: boolean): void {
    const path = this.environmentForm.get(pathName)!;
    path.setValidators(required ? [Validators.required] : []);
    path.updateValueAndValidity({ emitEvent: false });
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
        projectId: this.projectId,
        environmentId: this.editEnvironment()?.id,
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
