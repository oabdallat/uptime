import { Component, OnInit } from '@angular/core';
import { Router, RouterLink, RouterLinkActive } from '@angular/router';
import { TranslatePipe } from '@ngx-translate/core';
import { TooltipModule } from 'primeng/tooltip';
import { SidebarStateService } from '../../core/services/sidebar-state.service';
import { VaultService } from '../../core/services/vault.service';
import { VaultStateService } from '../../core/services/vault-state.service';

@Component({
  selector: 'app-topbar',
  standalone: true,
  imports: [RouterLink, RouterLinkActive, TranslatePipe, TooltipModule],
  templateUrl: './topbar.component.html',
  styleUrl: './topbar.component.scss',
})
export class TopbarComponent implements OnInit {
  // #region DI
  constructor(
    private readonly _router: Router,
    private readonly _vaultService: VaultService,
    protected readonly vaultState: VaultStateService,
    sidebar: SidebarStateService,
  ) {
    this.iconsOnly = sidebar.iconsOnly;
  }

  readonly iconsOnly;
  get tipPosition(): 'left' | 'right' {
    return document.documentElement.dir === 'rtl' ? 'left' : 'right';
  }
  // #endregion

  // #region Lifecycle
  ngOnInit(): void {
    void this.vaultState.refresh();
  }
  // #endregion

  // #region Actions
  lock(): void {
    this._vaultService.lock().subscribe((status) => {
      this.vaultState.status.set(status);
      void this._router.navigate(['/unlock']);
    });
  }
  // #endregion
}
