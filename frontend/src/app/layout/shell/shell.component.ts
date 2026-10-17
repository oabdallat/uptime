import { Component, DestroyRef, OnInit, computed, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import {
  ActivatedRoute,
  Router,
  RouterLink,
  RouterLinkActive,
  RouterOutlet,
} from '@angular/router';
import { TranslatePipe } from '@ngx-translate/core';
import { TooltipModule } from 'primeng/tooltip';
import { timer } from 'rxjs';
import { LogoComponent } from '../../core/components/logo/logo.component';
import { TooltipLabelDirective } from '../../core/directives/tooltip-label.directive';
import { NAV_SECTIONS, NavSection } from '../../core/constants/nav.constants';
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
    TooltipLabelDirective,
    LogoComponent,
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
    private readonly _destroyRef: DestroyRef,
  ) {
    this.section.set((this._route.snapshot.data['section'] as NavSection) ?? 'monitoring');
  }
  // #endregion

  // #region Nav config
  readonly section = signal<NavSection>('monitoring');
  readonly sectionConfig = computed(() => NAV_SECTIONS[this.section()]);
  readonly navItems = computed(() => this.sectionConfig().items);
  // #endregion

  // #region Lifecycle
  ngOnInit(): void {
    this._route.data.subscribe((data) => {
      this.section.set((data['section'] as NavSection) ?? 'monitoring');
    });

    timer(LOCK_CHECK_INTERVAL_MS, LOCK_CHECK_INTERVAL_MS)
      .pipe(takeUntilDestroyed(this._destroyRef))
      .subscribe(() => void this._redirectIfLocked());
  }
  // #endregion

  // #region Private
  private async _redirectIfLocked(): Promise<void> {
    if (!this._vaultState.status()?.isProtected) return;
    try {
      const status = await this._vaultState.refresh();
      if (!status.isUnlocked) void this._router.navigate(['/unlock']);
    } catch {}
  }
  // #endregion
}
