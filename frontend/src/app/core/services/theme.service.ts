import { Injectable, inject, signal } from '@angular/core';
import { ApiBridgeService } from './api-bridge.service';

const STORAGE_KEY = 'uptime.dark-mode';
const DARK_CLASS = 'app-dark';

@Injectable({ providedIn: 'root' })
export class ThemeService {
  // #region State
  private readonly _bridge = inject(ApiBridgeService);
  readonly isDark = signal(this._resolveInitialTheme());
  // #endregion

  constructor() {
    this._applyClass(this.isDark());
  }

  // #region Commands
  toggle(): void {
    this.set(!this.isDark());
  }

  set(isDark: boolean): void {
    this.isDark.set(isDark);
    this._applyClass(isDark);
    localStorage.setItem(STORAGE_KEY, isDark ? 'dark' : 'light');
  }
  // #endregion

  // #region Private
  private _applyClass(isDark: boolean): void {
    document.documentElement.classList.toggle(DARK_CLASS, isDark);
    void this._bridge.ready().then(() => this._bridge.saveTheme(isDark));
  }

  private _resolveInitialTheme(): boolean {
    const stored = localStorage.getItem(STORAGE_KEY);
    if (stored) return stored === 'dark';
    return window.matchMedia?.('(prefers-color-scheme: dark)').matches ?? false;
  }
  // #endregion
}
