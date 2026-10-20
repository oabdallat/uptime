import { Injectable } from '@angular/core';
import { NavigationEnd, Router } from '@angular/router';

const FALLBACK_URL = '/monitoring/dashboard';
const EXCLUDED_PREFIXES = ['/settings', '/unlock'];

@Injectable({ providedIn: 'root' })
export class LastAppRouteService {
  private _url = FALLBACK_URL;

  constructor(router: Router) {
    router.events.subscribe((e) => {
      if (!(e instanceof NavigationEnd)) return;
      if (!EXCLUDED_PREFIXES.some((p) => e.urlAfterRedirects.startsWith(p))) {
        this._url = e.urlAfterRedirects;
      }
    });
  }

  get url(): string {
    return this._url;
  }
}
