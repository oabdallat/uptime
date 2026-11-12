import { Injectable, isDevMode } from '@angular/core';
import { API_BASE_URL, DEV_LAUNCH_TOKEN } from '../constants/app.constants';

export type SaveFileResult = 'saved' | 'cancelled' | 'error';

declare global {
  interface Window {
    pywebview?: {
      api: {
        get_token(): Promise<string>;
        get_api_base_url(): Promise<string>;
        pick_directory(start_dir?: string | null): Promise<string | null>;
        pick_file(start_dir?: string | null, file_types?: string[]): Promise<string | null>;
        pick_files(start_dir?: string | null, file_types?: string[]): Promise<string[] | null>;
        open_data_folder(): Promise<boolean>;
        set_theme(theme: 'dark' | 'light'): Promise<boolean>;
        open_external(url: string): Promise<boolean>;
        save_file(suggested_name: string, content: string): Promise<SaveFileResult>;
        window_minimize(): Promise<void>;
        window_toggle_maximize(): Promise<boolean>;
        window_is_maximized(): Promise<boolean>;
        window_close(): Promise<void>;
        window_begin_resize(edge: string): Promise<void>;
        window_begin_drag(): Promise<void>;
      };
    };
  }
}

@Injectable({ providedIn: 'root' })
export class ApiBridgeService {
  // #region DI
  private _token: string | null = null;
  private _apiBaseUrl: string | null = null;
  private _readyPromise: Promise<void> | null = null;
  isDesktopMode = false;
  // #endregion

  // #region Public API
  ready(): Promise<void> {
    if (!this._readyPromise) {
      this._readyPromise = this._initialize();
    }
    return this._readyPromise;
  }

  get token(): string {
    if (this._token === null) {
      throw new Error('ApiBridgeService used before ready() resolved');
    }
    return this._token;
  }

  get apiBaseUrl(): string {
    if (this._apiBaseUrl === null) {
      throw new Error('ApiBridgeService used before ready() resolved');
    }
    return this._apiBaseUrl;
  }

  pickDirectory(startDir?: string | null): Promise<string | null> {
    if (!this.isDesktopMode) return Promise.resolve(null);
    return window.pywebview!.api.pick_directory(startDir ?? null);
  }

  pickFile(fileTypes?: string[], startDir?: string | null): Promise<string | null> {
    if (!this.isDesktopMode) return Promise.resolve(null);
    return window.pywebview!.api.pick_file(startDir ?? null, fileTypes);
  }

  pickFiles(fileTypes?: string[], startDir?: string | null): Promise<string[] | null> {
    if (!this.isDesktopMode) return Promise.resolve(null);
    return window.pywebview!.api.pick_files(startDir ?? null, fileTypes);
  }

  saveFile(suggestedName: string, content: string): Promise<SaveFileResult | null> {
    if (!this.isDesktopMode) return Promise.resolve(null);
    return window.pywebview!.api.save_file(suggestedName, content);
  }

  saveTheme(isDark: boolean): void {
    if (!this.isDesktopMode) return;
    void window.pywebview!.api.set_theme(isDark ? 'dark' : 'light').catch(() => {});
  }

  openExternal(url: string): void {
    if (!this.isDesktopMode) {
      window.open(url, '_blank', 'noopener,noreferrer');
      return;
    }
    void window.pywebview!.api.open_external(url);
  }

  minimizeWindow(): void {
    if (this.isDesktopMode) void window.pywebview!.api.window_minimize();
  }

  toggleMaximizeWindow(): Promise<boolean> {
    if (!this.isDesktopMode) return Promise.resolve(false);
    return window.pywebview!.api.window_toggle_maximize();
  }

  isWindowMaximized(): Promise<boolean> {
    if (!this.isDesktopMode) return Promise.resolve(false);
    return window.pywebview!.api.window_is_maximized();
  }

  closeWindow(): void {
    if (this.isDesktopMode) void window.pywebview!.api.window_close();
  }

  beginWindowDrag(): void {
    if (this.isDesktopMode) void window.pywebview!.api.window_begin_drag();
  }

  beginWindowResize(edge: string): void {
    if (this.isDesktopMode) void window.pywebview!.api.window_begin_resize(edge);
  }

  openDataFolder(): Promise<boolean> {
    if (!this.isDesktopMode) return Promise.resolve(false);
    return window.pywebview!.api.open_data_folder();
  }
  // #endregion

  // #region Private
  private async _initialize(): Promise<void> {
    if (!(await this._waitForPywebview())) {
      // A plain browser: a hosted server (same origin), or `ng serve` going through its proxy.
      this._token = isDevMode() ? DEV_LAUNCH_TOKEN : '';
      this._apiBaseUrl = API_BASE_URL;
      return;
    }
    this._token = await window.pywebview!.api.get_token();
    this._apiBaseUrl = await window.pywebview!.api.get_api_base_url();
    this.isDesktopMode = true;
  }

  private _waitForPywebview(): Promise<boolean> {
    if (window.pywebview?.api) {
      return Promise.resolve(true);
    }
    return new Promise((resolve) => {
      const timeoutId = setTimeout(() => resolve(!!window.pywebview?.api), 2000);
      window.addEventListener(
        'pywebviewready',
        () => {
          clearTimeout(timeoutId);
          resolve(true);
        },
        { once: true },
      );
    });
  }
  // #endregion
}
