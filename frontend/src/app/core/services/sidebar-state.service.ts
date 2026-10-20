import { Injectable, computed, signal } from '@angular/core';

const STORAGE_KEY = 'uptime.sidebar-collapsed';
const NARROW_QUERY = '(max-width: 900px)'; // matches the shell's CSS: the sidebar folds to icons

@Injectable({ providedIn: 'root' })
export class SidebarStateService {
  readonly collapsed = signal(this._resolveInitial());
  private readonly _narrow = signal(false);
  readonly iconsOnly = computed(() => this.collapsed() || this._narrow());

  constructor() {
    const query = window.matchMedia?.(NARROW_QUERY);
    if (!query) return;
    this._narrow.set(query.matches);
    query.addEventListener('change', (e) => this._narrow.set(e.matches));
  }

  toggle(): void {
    this.set(!this.collapsed());
  }

  set(collapsed: boolean): void {
    this.collapsed.set(collapsed);
    try {
      localStorage.setItem(STORAGE_KEY, collapsed ? '1' : '0');
    } catch {}
  }

  private _resolveInitial(): boolean {
    try {
      return localStorage.getItem(STORAGE_KEY) === '1';
    } catch {
      return false;
    }
  }
}
