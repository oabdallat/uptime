import { Component } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';
import packageJson from '../../../../../package.json';
import { LogoComponent } from '../../../core/components/logo/logo.component';
import { APP_LINKS } from '../../../core/constants/app.constants';
import { ApiBridgeService } from '../../../core/services/api-bridge.service';

@Component({
  selector: 'app-settings-about',
  standalone: true,
  imports: [TranslatePipe, LogoComponent],
  templateUrl: './about.component.html',
  styleUrl: './about.component.scss',
})
export class AboutComponent {
  // #region DI
  constructor(private readonly _apiBridge: ApiBridgeService) {}
  // #endregion

  // #region State
  readonly version: string = packageJson.version;
  readonly links = APP_LINKS;
  // #endregion

  // #region Actions
  open(event: Event, url: string): void {
    event.preventDefault();
    this._apiBridge.openExternal(url);
  }
  // #endregion
}
