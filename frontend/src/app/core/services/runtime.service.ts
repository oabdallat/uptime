import { HttpClient } from '@angular/common/http';
import { Injectable, computed, inject, signal } from '@angular/core';
import { firstValueFrom } from 'rxjs';
import { CapabilitiesDto } from '../dtos/capabilities.dto';
import { ApiBridgeService } from './api-bridge.service';

const DESKTOP_CLASS = 'desktop';

/**
 * Which deployment this is: the desktop app or a hosted server. The backend decides (it is chosen when the
 * app is deployed, never by the user), so one frontend build serves both and hides what does not apply.
 */
@Injectable({ providedIn: 'root' })
export class RuntimeService {
  // #region DI
  private readonly _http = inject(HttpClient);
  private readonly _bridge = inject(ApiBridgeService);
  // #endregion

  // #region State
  readonly capabilities = signal<CapabilitiesDto>(this._fallback());

  readonly isDesktop = computed(() => this.capabilities().mode === 'desktop');
  readonly setupRequired = computed(() => this.capabilities().setupRequired);
  readonly hasBackups = computed(() => this.capabilities().backups);
  readonly loginRequired = computed(() => this.capabilities().loginRequired);
  readonly hasWindowsLock = computed(() => this.capabilities().windowsLock);
  readonly hasOsNotifications = computed(() => this.capabilities().osNotifications);
  readonly hasAutostart = computed(() => this.capabilities().autostart);
  readonly hasNativeFileAccess = computed(() => this.capabilities().nativeFileAccess);
  // #endregion

  // #region Lifecycle
  async load(): Promise<void> {
    await this._bridge.ready();
    try {
      this.capabilities.set(await firstValueFrom(this._http.get<CapabilitiesDto>('/capabilities')));
    } catch {
      this.capabilities.set(this._fallback()); // the backend is unreachable; the pages say so themselves
    }
    document.documentElement.classList.toggle(DESKTOP_CLASS, this.isDesktop());
  }
  // #endregion

  // #region Private
  /** Used until the backend answers: the PyWebView window is the desktop app, any other browser is a server. */
  private _fallback(): CapabilitiesDto {
    const desktop = this._bridge.isDesktopMode;
    return {
      mode: desktop ? 'desktop' : 'server',
      setupRequired: false,
      database: 'sqlite',
      backups: true,
      loginRequired: !desktop,
      windowsLock: desktop,
      osNotifications: desktop,
      autostart: desktop,
      nativeFileAccess: desktop,
    };
  }
  // #endregion
}
