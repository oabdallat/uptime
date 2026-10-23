import { ChangeDetectorRef, Component, OnInit, signal } from '@angular/core';
import { FormBuilder, FormGroup, ReactiveFormsModule, Validators } from '@angular/forms';
import { Router } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { ConfirmationService, MessageService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { DialogModule } from 'primeng/dialog';
import { InputTextModule } from 'primeng/inputtext';
import { TableLazyLoadEvent, TableModule } from 'primeng/table';
import { TagModule } from 'primeng/tag';
import { TextareaModule } from 'primeng/textarea';
import { TooltipModule } from 'primeng/tooltip';
import { RowActivateDirective } from '../../../core/directives/row-activate.directive';
import { TooltipLabelDirective } from '../../../core/directives/tooltip-label.directive';
import { ValidationMessageComponent } from '../../../core/components/validation-message/validation-message.component';
import { HTTP_URL_PATTERN, DEFAULT_PAGE_SIZE } from '../../../core/constants/app.constants';
import { AuthType } from '../../../core/dtos/auth.dto';
import { ProjectListItemDto } from '../../../core/dtos/project.dto';
import { ProjectService } from '../../../core/services/project.service';
import { validateOnSubmit } from '../../../core/utils/form-validation.util';

@Component({
  selector: 'app-projects',
  standalone: true,
  imports: [
    RowActivateDirective,
    ReactiveFormsModule,
    TranslatePipe,
    ButtonModule,
    TableModule,
    DialogModule,
    InputTextModule,
    TextareaModule,
    TagModule,
    TooltipModule,
    TooltipLabelDirective,
    ValidationMessageComponent,
  ],
  templateUrl: './projects.component.html',
  styleUrl: './projects.component.scss',
})
export class ProjectsComponent implements OnInit {
  // #region DI
  constructor(
    private readonly _projectService: ProjectService,
    private readonly _cdr: ChangeDetectorRef,
    private readonly _fb: FormBuilder,
    private readonly _messageService: MessageService,
    private readonly _confirmationService: ConfirmationService,
    private readonly _translate: TranslateService,
    private readonly _router: Router,
  ) {
    this.form = this._fb.group({
      name: ['', Validators.required],
      description: [''],
      environmentName: ['Production', Validators.required],
      baseUrl: ['', [Validators.required, Validators.pattern(HTTP_URL_PATTERN)]],
    });
  }
  // #endregion

  // #region State
  items = signal<ProjectListItemDto[]>([]);
  totalCount = signal(0);
  isLoading = signal(false);
  isSaving = signal(false);
  showModal = signal(false);

  pageSize = DEFAULT_PAGE_SIZE;
  currentPage = 1;
  // #endregion

  // #region Form
  form: FormGroup;
  // #endregion

  // #region Lifecycle
  ngOnInit(): void {
    this.load();
  }
  // #endregion

  // #region Data loading
  load(): void {
    this.isLoading.set(true);
    this._projectService.getAll(this.currentPage, this.pageSize).subscribe({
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
  // #endregion

  // #region Modal
  openCreate(): void {
    this.form.reset({ name: '', description: '', environmentName: 'Production', baseUrl: '' });
    this.showModal.set(true);
  }

  closeModal(): void {
    this.showModal.set(false);
  }

  onDialogShow(): void {
    this._cdr.detectChanges();
  }

  save(): void {
    if (!validateOnSubmit(this.form)) return;
    this.isSaving.set(true);
    const raw = this.form.value;

    this._projectService
      .create({
        name: raw.name!.trim(),
        description: raw.description?.trim() || null,
        monitoring: {
          environments: [
            {
              name: raw.environmentName!.trim(),
              baseUrl: raw.baseUrl!.trim(),
              isDefault: true,
              sortOrder: 0,
              auth: { type: AuthType.None },
            },
          ],
        },
      })
      .subscribe({
        next: (project) => {
          this._messageService.add({
            severity: 'success',
            summary: this._translate.instant('common.save'),
          });
          this.isSaving.set(false);
          this.closeModal();
          void this._router.navigate(['/monitoring/projects', project.id]);
        },
        error: () => this.isSaving.set(false),
      });
  }
  // #endregion

  // #region Navigation
  open(item: ProjectListItemDto): void {
    void this._router.navigate(['/monitoring/projects', item.id]);
  }

  viewEndpoints(item: ProjectListItemDto, event: Event): void {
    event.stopPropagation();
    void this._router.navigate(['/monitoring/endpoints'], { queryParams: { projectId: item.id } });
  }
  // #endregion

  // #region Delete
  confirmDelete(item: ProjectListItemDto, event: Event): void {
    event.stopPropagation();
    this._confirmationService.confirm({
      header: this._translate.instant('common.confirmDeleteTitle'),
      message: this._translate.instant('common.confirmDeleteMessage'),
      accept: () => {
        this._projectService.delete(item.id).subscribe(() => {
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
