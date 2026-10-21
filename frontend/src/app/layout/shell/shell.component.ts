import {
  Component,
  DestroyRef,
  HostListener,
  OnInit,
  computed,
  inject,
  signal,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import {
  ActivatedRoute,
  NavigationEnd,
  Router,
  RouterLink,
  RouterLinkActive,
  RouterOutlet,
} from '@angular/router';
import { TranslatePipe } from '@ngx-translate/core';
import { TooltipModule } from 'primeng/tooltip';
import { timer } from 'rxjs';
import { NAV_SECTIONS, NavSection } from '../../core/constants/nav.constants';
import { SidebarStateService } from '../../core/services/sidebar-state.service';
import { LastAppRouteService } from '../../core/services/last-app-route.service';
import { ProjectService } from '../../core/services/project.service';
import { VaultStateService } from '../../core/services/vault-state.service';
import { TopbarComponent } from '../topbar/topbar.component';

const LOCK_CHECK_INTERVAL_MS = 15_000;

@Component({
  selector: 'app-shell',
  standalone: true,
  imports: [
    RouterOutlet,
    RouterLink,
    RouterLinkActive,
    TranslatePipe,
    TooltipModule,
    TopbarComponent,
  ],
  templateUrl: './shell.component.html',
  styleUrl: './shell.component.scss',
})
export class ShellComponent implements OnInit {
  // #region DI
  constructor(
    private readonly _route: ActivatedRoute,
    private readonly _router: Router,
    private readonly _vaultState: VaultStateService,
    private readonly _projects: ProjectService,
    private readonly _destroyRef: DestroyRef,
    private readonly _lastAppRoute: LastAppRouteService,
  ) {
    this.section.set((this._route.snapshot.data['section'] as NavSection) ?? 'monitoring');
  }
  // #endregion

  // #region Nav config
  private readonly _sidebar = inject(SidebarStateService);
  readonly collapsed = this._sidebar.collapsed;
  readonly iconsOnly = this._sidebar.iconsOnly;
  get tipPosition(): 'left' | 'right' {
    return document.documentElement.dir === 'rtl' ? 'left' : 'right';
  }
  readonly projectCount = signal<number | null>(null);
  readonly section = signal<NavSection>('monitoring');
  readonly sectionConfig = computed(() => NAV_SECTIONS[this.section()]);
  readonly navItems = computed(() => this.sectionConfig().items);
  readonly isSettings = computed(() => this.section() === 'settings');
  // #endregion

  // #region Lifecycle
  ngOnInit(): void {
    this._route.data.subscribe((data) => {
      this.section.set((data['section'] as NavSection) ?? 'monitoring');
    });

    this._router.events
      .pipe(takeUntilDestroyed(this._destroyRef))
      .subscribe((e) => e instanceof NavigationEnd && this._loadProjectCount());
    this._loadProjectCount();

    timer(LOCK_CHECK_INTERVAL_MS, LOCK_CHECK_INTERVAL_MS)
      .pipe(takeUntilDestroyed(this._destroyRef))
      .subscribe(() => void this._redirectIfLocked());
  }
  // #endregion

  // #region Actions
  toggleSidebar(): void {
    this._sidebar.toggle();
  }

  backToApp(): void {
    void this._router.navigateByUrl(this._lastAppRoute.url);
  }

  @HostListener('document:keydown.escape', ['$event'])
  onEscape(event: Event): void {
    if (!this.isSettings() || event.defaultPrevented) return;
    if (document.querySelector('.p-dialog-mask, .p-select-overlay, .p-multiselect-overlay')) return;
    this.backToApp();
  }
  // #endregion

  // #region Private
  private _loadProjectCount(): void {
    this._projects.getAll(1, 1, 'monitoring').subscribe({
      next: (page) => this.projectCount.set(page.totalCount),
      error: () => {},
    });
  }

  private async _redirectIfLocked(): Promise<void> {
    if (!this._vaultState.status()?.isProtected) return;
    try {
      const status = await this._vaultState.refresh();
      if (!status.isUnlocked) void this._router.navigate(['/unlock']);
    } catch {}
  }
  // #endregion
}
