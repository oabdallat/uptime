import { Injectable, signal } from '@angular/core';

export const FONT_SIZES = ['small', 'medium', 'large'] as const;
export type FontSize = (typeof FONT_SIZES)[number];

const STORAGE_KEY = 'uptime.font-size';

@Injectable({ providedIn: 'root' })
export class FontSizeService {
  // #region State
  readonly current = signal<FontSize>(this._resolveInitial());
  // #endregion

  constructor() {
    this._apply(this.current());
  }

  // #region Commands
  set(size: FontSize): void {
    this.current.set(size);
    this._apply(size);
    try {
      localStorage.setItem(STORAGE_KEY, size);
    } catch {}
  }
  // #endregion

  // #region Private
  private _apply(size: FontSize): void {
    document.documentElement.dataset['fontSize'] = size;
  }

  private _resolveInitial(): FontSize {
    try {
      const stored = localStorage.getItem(STORAGE_KEY);
      return FONT_SIZES.find((s) => s === stored) ?? 'medium';
    } catch {
      return 'medium';
    }
  }
  // #endregion
}
