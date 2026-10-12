import { Component, OnInit } from '@angular/core';
import { Router, RouterLink } from '@angular/router';
import { TranslatePipe } from '@ngx-translate/core';
import { ButtonModule } from 'primeng/button';
import { ToolbarModule } from 'primeng/toolbar';
import { TooltipModule } from 'primeng/tooltip';
import { LogoComponent } from '../../core/components/logo/logo.component';
import { LANGUAGES, Language, LanguageService } from '../../core/services/language.service';
import { ThemeService } from '../../core/services/theme.service';
import { VaultService } from '../../core/services/vault.service';
import { VaultStateService } from '../../core/services/vault-state.service';

@Component({
  selector: 'app-topbar',
  standalone: true,
  imports: [RouterLink, TranslatePipe, ButtonModule, ToolbarModule, TooltipModule, LogoComponent],
  templateUrl: './topbar.component.html',
  styleUrl: './topbar.component.scss',
})
export class TopbarComponent implements OnInit {
  // #region DI
  constructor(
    private readonly _router: Router,
    private readonly _vaultService: VaultService,
    protected readonly theme: ThemeService,
    protected readonly language: LanguageService,
    protected readonly vaultState: VaultStateService,
  ) {}
  // #endregion

  // #region State
  readonly languages = LANGUAGES;
  // #endregion

  // #region Lifecycle
  ngOnInit(): void {
    void this.vaultState.refresh();
  }
  // #endregion

  // #region Actions
  toggleLanguage(): void {
    const next: Language = this.language.current() === 'en' ? 'ar' : 'en';
    void this.language.set(next);
  }

  lock(): void {
    this._vaultService.lock().subscribe((status) => {
      this.vaultState.status.set(status);
      void this._router.navigate(['/unlock']);
    });
  }
  // #endregion
}
