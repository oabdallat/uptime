import { Component, OnInit } from '@angular/core';
import { Router, RouterLink } from '@angular/router';
import { TranslatePipe } from '@ngx-translate/core';
import { ButtonModule } from 'primeng/button';
import { TooltipModule } from 'primeng/tooltip';
import { TooltipLabelDirective } from '../../core/directives/tooltip-label.directive';
import { VaultService } from '../../core/services/vault.service';
import { VaultStateService } from '../../core/services/vault-state.service';

@Component({
  selector: 'app-topbar',
  standalone: true,
  imports: [RouterLink, TranslatePipe, ButtonModule, TooltipModule, TooltipLabelDirective],
  templateUrl: './topbar.component.html',
  styleUrl: './topbar.component.scss',
})
export class TopbarComponent implements OnInit {
  // #region DI
  constructor(
    private readonly _router: Router,
    private readonly _vaultService: VaultService,
    protected readonly vaultState: VaultStateService,
  ) {}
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
