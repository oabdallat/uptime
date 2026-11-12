import { HttpInterceptorFn } from '@angular/common/http';
import { inject } from '@angular/core';
import { CSRF_HEADER, CSRF_VALUE, LAUNCH_TOKEN_HEADER } from '../constants/app.constants';
import { ApiBridgeService } from '../services/api-bridge.service';

/**
 * Points relative URLs at the API and proves the call comes from this app: a server rejects state changes
 * without the CSRF header, and the desktop backend rejects calls without the window's launch token.
 */
export const apiInterceptor: HttpInterceptorFn = (req, next) => {
  if (!req.url.startsWith('/')) {
    return next(req);
  }

  const bridge = inject(ApiBridgeService);
  const headers: Record<string, string> = { [CSRF_HEADER]: CSRF_VALUE };
  if (bridge.token) {
    headers[LAUNCH_TOKEN_HEADER] = bridge.token;
  }
  return next(req.clone({ url: `${bridge.apiBaseUrl}${req.url}`, setHeaders: headers }));
};
