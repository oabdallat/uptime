import { DatePipe, NgTemplateOutlet } from '@angular/common';
import { ChangeDetectorRef, Component, OnInit, computed, signal } from '@angular/core';
import {
  AbstractControl,
  FormBuilder,
  FormGroup,
  ReactiveFormsModule,
  ValidationErrors,
  Validators,
} from '@angular/forms';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { forkJoin } from 'rxjs';
import { ConfirmationService, MessageService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { DatePickerModule } from 'primeng/datepicker';
import { DialogModule } from 'primeng/dialog';
import { InputNumberModule } from 'primeng/inputnumber';
import { InputTextModule } from 'primeng/inputtext';
import { MultiSelectModule } from 'primeng/multiselect';
import { SelectModule } from 'primeng/select';
import { TableLazyLoadEvent, TableModule } from 'primeng/table';
import { TagModule } from 'primeng/tag';
import { TooltipModule } from 'primeng/tooltip';
import { TooltipLabelDirective } from '../../../core/directives/tooltip-label.directive';
import { ValidationMessageComponent } from '../../../core/components/validation-message/validation-message.component';
import {
  TIMEZONE_OFFSET_OPTIONS,
  TimezoneOffsetOption,
  deviceTimezoneOffset,
} from '../../../core/constants/timezone.constants';
import {
  CronJobDetailsDto,
  CronJobListItemDto,
  CronJobScope,
  TriggerType,
} from '../../../core/dtos/cron-job.dto';
import { EndpointListItemDto } from '../../../core/dtos/endpoint.dto';
import { ProjectEnvironmentDto, ProjectListItemDto } from '../../../core/dtos/project.dto';
import { CronJobService } from '../../../core/services/cron-job.service';
import { EndpointService } from '../../../core/services/endpoint.service';
import { ProjectService } from '../../../core/services/project.service';
import { DEFAULT_PAGE_SIZE } from '../../../core/constants/app.constants';
import { fetchAllPages } from '../../../core/utils/paging.util';
import { validateOnSubmit } from '../../../core/utils/form-validation.util';

@Component({
  selector: 'app-cron-jobs',
  standalone: true,
  imports: [
    ReactiveFormsModule,
    DatePipe,
    NgTemplateOutlet,
    TranslatePipe,
    ButtonModule,
    TableModule,
    DialogModule,
    InputTextModule,
    InputNumberModule,
    SelectModule,
    MultiSelectModule,
    DatePickerModule,
    TagModule,
    TooltipModule,
    TooltipLabelDirective,
    ValidationMessageComponent,
  ],
  templateUrl: './cron-jobs.component.html',
  styleUrl: './cron-jobs.component.scss',
})
export class CronJobsComponent implements OnInit {
  // #region DI
  constructor(
    private readonly _cronJobService: CronJobService,
    private readonly _projectService: ProjectService,
    private readonly _endpointService: EndpointService,
    private readonly _cdr: ChangeDetectorRef,
    private readonly _fb: FormBuilder,
    private readonly _messageService: MessageService,
    private readonly _confirmationService: ConfirmationService,
    private readonly _translate: TranslateService,
  ) {
    const interval = splitInterval(DEFAULT_INTERVAL_SECONDS);
    this.form = this._fb.group(
      {
        name: ['', Validators.required],
        triggerType: [TriggerType.Daily, Validators.required],
        timezone: [deviceTimezoneOffset(), Validators.required],
        runAt: [null as Date | null],
        intervalHours: [interval.intervalHours],
        intervalMinutes: [interval.intervalMinutes],
        timeOfDay: [_timeOfDay(8, 0)],
        daysOfWeek: [[] as number[]],
        expression: [''],
        scopeType: [CronJobScope.All, Validators.required],
        projectId: [null as string | null],
        endpointIds: [[] as string[]],
      },
      { validators: intervalValidator },
    );
  }
  // #endregion

  // #region State
  items = signal<CronJobListItemDto[]>([]);
  totalCount = signal(0);
  isLoading = signal(false);
  isSaving = signal(false);
  isRunning = signal<string | null>(null);
  showModal = signal(false);
  editTarget = signal<CronJobDetailsDto | null>(null);
  projects = signal<ProjectListItemDto[]>([]);
  endpoints = signal<EndpointListItemDto[]>([]);

  private readonly _environments = signal<Record<string, ProjectEnvironmentDto>>({});

  endpointGroups = computed<EndpointGroup[]>(() => {
    const environments = this._environments();
    const byEnvironment = new Map<string, EndpointListItemDto[]>();
    for (const endpoint of this.endpoints()) {
      const group = byEnvironment.get(endpoint.environmentId);
      if (group) group.push(endpoint);
      else byEnvironment.set(endpoint.environmentId, [endpoint]);
    }
    return [...byEnvironment.entries()]
      .map(([environmentId, items]) => {
        const project = this.projectName(items[0].projectId);
        const environment = environments[environmentId];
        return {
          label: `${project} › ${environment?.name ?? '—'}`,
          project,
          sortOrder: environment?.sortOrder ?? 0,
          items,
        };
      })
      .sort((a, b) => a.project.localeCompare(b.project) || a.sortOrder - b.sortOrder)
      .map(({ label, items }) => ({ label, items }));
  });

  pageSize = DEFAULT_PAGE_SIZE;
  currentPage = 1;

  readonly TriggerType = TriggerType;
  readonly CronJobScope = CronJobScope;
  triggerTypeOptions: { label: string; value: TriggerType }[] = [];
  scopeTypeOptions: { label: string; value: CronJobScope }[] = [];
  dayOptions: { label: string; value: number }[] = [];
  timezoneOptions = signal<TimezoneOffsetOption[]>(TIMEZONE_OFFSET_OPTIONS);
  // #endregion

  // #region Form
  form: FormGroup;
  // #endregion

  // #region Lifecycle
  ngOnInit(): void {
    this.triggerTypeOptions = [
      { label: this._translate.instant('cronJobs.triggerOnce'), value: TriggerType.Once },
      { label: this._translate.instant('cronJobs.triggerInterval'), value: TriggerType.Interval },
      { label: this._translate.instant('cronJobs.triggerDaily'), value: TriggerType.Daily },
      { label: this._translate.instant('cronJobs.triggerWeekly'), value: TriggerType.Weekly },
      { label: this._translate.instant('cronJobs.triggerCron'), value: TriggerType.Cron },
    ];
    this.scopeTypeOptions = [
      { label: this._translate.instant('cronJobs.scopeAll'), value: CronJobScope.All },
      { label: this._translate.instant('cronJobs.scopeProject'), value: CronJobScope.Project },
      { label: this._translate.instant('cronJobs.scopeEndpoints'), value: CronJobScope.Endpoints },
    ];
    this.dayOptions = [0, 1, 2, 3, 4, 5, 6].map((d) => ({
      label: this._translate.instant(`cronJobs.days.${d}`),
      value: d,
    }));

    fetchAllPages((page, size) => this._projectService.getAll(page, size, 'monitoring')).subscribe(
      (projects) => {
        this.projects.set(projects);
        if (this.form.value.projectId)
          this.form.patchValue({ projectId: this.form.value.projectId });
        this._loadEnvironments(projects);
      },
    );
    fetchAllPages((page, size) => this._endpointService.getAll(page, size)).subscribe(
      (endpoints) => {
        this.endpoints.set(endpoints);
        if (this.form.value.endpointIds?.length)
          this.form.patchValue({ endpointIds: this.form.value.endpointIds });
      },
    );
    this.load();
  }
  // #endregion

  // #region Data loading
  load(): void {
    this.isLoading.set(true);
    this._cronJobService.getAll(this.currentPage, this.pageSize).subscribe({
      next: (r) => {
        this.items.set(r.data);
        this.totalCount.set(r.totalCount);
        this.isLoading.set(false);
      },
      error: () => this.isLoading.set(false),
    });
  }

  onPageChange(event: TableLazyLoadEvent): void {
    this.currentPage = Math.floor((event.first ?? 0) / this.pageSize) + 1;
    this.load();
  }

  projectName(projectId: string | null): string {
    if (!projectId) return '—';
    return this.projects().find((p) => p.id === projectId)?.name ?? projectId;
  }

  private _loadEnvironments(projects: ProjectListItemDto[]): void {
    if (!projects.length) return;
    forkJoin(projects.map((p) => this._projectService.getById(p.id))).subscribe((details) => {
      const environments: Record<string, ProjectEnvironmentDto> = {};
      details.forEach((d) =>
        (d.monitoring?.environments ?? []).forEach((e) => (environments[e.id] = e)),
      );
      this._environments.set(environments);
    });
  }
  // #endregion

  // #region Modal
  openCreate(): void {
    this.editTarget.set(null);
    this.timezoneOptions.set(TIMEZONE_OFFSET_OPTIONS);
    this.form.reset({
      name: '',
      triggerType: TriggerType.Daily,
      timezone: deviceTimezoneOffset(),
      runAt: null,
      ...splitInterval(DEFAULT_INTERVAL_SECONDS),
      timeOfDay: _timeOfDay(8, 0),
      daysOfWeek: [],
      expression: '',
      scopeType: CronJobScope.All,
      projectId: null,
      endpointIds: [],
    });
    this.showModal.set(true);
  }

  openEdit(item: CronJobListItemDto): void {
    this._cronJobService.getById(item.id).subscribe((details) => {
      this.editTarget.set(details);
      const cfg = details.triggerConfig;
      const timezone = details.timezone === 'UTC' ? '+00:00' : details.timezone;
      this.timezoneOptions.set(
        TIMEZONE_OFFSET_OPTIONS.some((o) => o.value === timezone)
          ? TIMEZONE_OFFSET_OPTIONS
          : [{ label: timezone, value: timezone }, ...TIMEZONE_OFFSET_OPTIONS],
      );
      this.form.reset({
        name: details.name,
        triggerType: details.triggerType,
        timezone,
        runAt: cfg.run_at ? new Date(cfg.run_at) : null,
        ...splitInterval(cfg.interval_seconds ?? DEFAULT_INTERVAL_SECONDS),
        timeOfDay: _timeOfDay(cfg.hour ?? 8, cfg.minute ?? 0),
        daysOfWeek: cfg.days_of_week ?? [],
        expression: cfg.expression ?? '',
        scopeType: details.scopeType,
        projectId: details.projectId,
        endpointIds: details.endpointIds,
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

    let triggerConfig: Record<string, unknown> = {};
    switch (raw.triggerType) {
      case TriggerType.Once:
        triggerConfig = { run_at: raw.runAt ? new Date(raw.runAt).toISOString() : null };
        break;
      case TriggerType.Interval:
        triggerConfig = { interval_seconds: intervalTotal(raw) };
        break;
      case TriggerType.Daily: {
        const time: Date = raw.timeOfDay;
        triggerConfig = { hour: time.getHours(), minute: time.getMinutes() };
        break;
      }
      case TriggerType.Weekly: {
        const time: Date = raw.timeOfDay;
        triggerConfig = {
          days_of_week: raw.daysOfWeek,
          hour: time.getHours(),
          minute: time.getMinutes(),
        };
        break;
      }
      case TriggerType.Cron:
        triggerConfig = { expression: raw.expression };
        break;
    }

    this.isSaving.set(true);
    const dto = {
      name: raw.name!,
      triggerType: raw.triggerType!,
      triggerConfig,
      timezone: raw.timezone!,
      scopeType: raw.scopeType!,
      projectId: raw.scopeType === CronJobScope.Project ? raw.projectId : null,
      endpointIds: raw.scopeType === CronJobScope.Endpoints ? raw.endpointIds! : [],
    };

    const editing = this.editTarget();
    const obs = editing
      ? this._cronJobService.update(editing.id, dto)
      : this._cronJobService.create(dto);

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

  // #region Enable/disable/run
  toggleEnabled(item: CronJobListItemDto): void {
    const obs = item.isEnabled
      ? this._cronJobService.disable(item.id)
      : this._cronJobService.enable(item.id);
    obs.subscribe(() => this.load());
  }

  runNow(item: CronJobListItemDto): void {
    this.isRunning.set(item.id);
    this._cronJobService.runNow(item.id).subscribe({
      next: (run) => {
        this.isRunning.set(null);
        const severity = run.corruptedCount > 0 || run.unreachableCount > 0 ? 'warn' : 'success';
        this._messageService.add({
          severity,
          summary: item.name,
          detail: `${run.healthyCount}/${run.totalCount} healthy`,
        });
        this.load();
      },
      error: () => this.isRunning.set(null),
    });
  }
  // #endregion
  readonly intervalPresets = [900, 1800, 3600, 21600, 86400];

  usesTimezone(): boolean {
    const type = this.form.value.triggerType;
    return type === TriggerType.Daily || type === TriggerType.Weekly || type === TriggerType.Cron;
  }

  intervalTotalSeconds(): number {
    return intervalTotal(this.form.value);
  }

  formatInterval(totalSeconds: number): string {
    const h = Math.floor(totalSeconds / 3600);
    const m = Math.floor((totalSeconds % 3600) / 60);
    const s = totalSeconds % 60;
    const parts = [
      h && `${h}${this._translate.instant('cronJobs.unitHoursShort')}`,
      m && `${m}${this._translate.instant('cronJobs.unitMinutesShort')}`,
      (s || !(h || m)) && `${s}${this._translate.instant('cronJobs.unitSecondsShort')}`,
    ];
    return parts.filter(Boolean).join(' ');
  }

  applyIntervalPreset(totalSeconds: number): void {
    this.form.patchValue(splitInterval(totalSeconds));
    this.form.markAsDirty();
  }

  intervalError(): boolean {
    return (
      this.form.hasError('intervalTooShort') &&
      ['intervalHours', 'intervalMinutes'].some((name) => this.form.get(name)?.touched)
    );
  }
  // #endregion

  // #region Display helpers
  triggerLabelKey(triggerType: TriggerType): string {
    switch (triggerType) {
      case TriggerType.Once:
        return 'cronJobs.triggerOnce';
      case TriggerType.Interval:
        return 'cronJobs.triggerInterval';
      case TriggerType.Daily:
        return 'cronJobs.triggerDaily';
      case TriggerType.Weekly:
        return 'cronJobs.triggerWeekly';
      case TriggerType.Cron:
        return 'cronJobs.triggerCron';
    }
  }
  // #endregion

  // #region Delete
  confirmDelete(item: CronJobListItemDto): void {
    this._confirmationService.confirm({
      header: this._translate.instant('common.confirmDeleteTitle'),
      message: this._translate.instant('common.confirmDeleteMessage'),
      accept: () => {
        this._cronJobService.delete(item.id).subscribe(() => {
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
}

interface EndpointGroup {
  label: string;
  items: EndpointListItemDto[];
}

const MIN_INTERVAL_SECONDS = 900;
const DEFAULT_INTERVAL_SECONDS = MIN_INTERVAL_SECONDS;

interface IntervalFields {
  intervalHours?: number | null;
  intervalMinutes?: number | null;
}

function intervalTotal(value: IntervalFields): number {
  return (value.intervalHours ?? 0) * 3600 + (value.intervalMinutes ?? 0) * 60;
}

function splitInterval(totalSeconds: number): Required<IntervalFields> {
  return {
    intervalHours: Math.floor(totalSeconds / 3600),
    intervalMinutes: Math.floor((totalSeconds % 3600) / 60),
  };
}

function intervalValidator(group: AbstractControl): ValidationErrors | null {
  if (group.get('triggerType')?.value !== TriggerType.Interval) return null;
  return intervalTotal(group.value) >= MIN_INTERVAL_SECONDS ? null : { intervalTooShort: true };
}

function _timeOfDay(hour: number, minute: number): Date {
  const date = new Date();
  date.setHours(hour, minute, 0, 0);
  return date;
}
