import { Component, inject, signal } from '@angular/core';
import { NavigationEnd, Router } from '@angular/router';
import { TranslatePipe } from '@ngx-translate/core';
import { TooltipModule } from 'primeng/tooltip';
import { LogoComponent } from '../../core/components/logo/logo.component';
import { SessionService } from '../../core/services/session.service';
import { SearchComponent } from '../search/search.component';

const PUBLIC_ROUTES = ['/login', '/unlock', '/setup'];

@Component({
  selector: 'app-header',
  standalone: true,
  imports: [TranslatePipe, LogoComponent, SearchComponent, TooltipModule],
  templateUrl: './header.component.html',
  styleUrl: './header.component.scss',
})
export class HeaderComponent {
  // #region DI
  private readonly _router = inject(Router);
  private readonly _session = inject(SessionService);

  constructor() {
    this._router.events.subscribe((e) => {
      if (!(e instanceof NavigationEnd)) return;
      const isPublic = PUBLIC_ROUTES.some((route) => e.urlAfterRedirects.startsWith(route));
      this.showSearch.set(!isPublic);
      this.showSignOut.set(!['/login', '/setup'].some((r) => e.urlAfterRedirects.startsWith(r)));
    });
  }
  // #endregion

  // #region State
  readonly showSearch = signal(false);
  readonly showSignOut = signal(false);
  // #endregion

  // #region Actions
  goHome(): void {
    void this._router.navigateByUrl('/');
  }

  signOut(): void {
    this._session.logout().subscribe(() => void this._router.navigate(['/login']));
  }
  // #endregion
}
