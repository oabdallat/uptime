import { HttpInterceptorFn } from '@angular/common/http';
import { inject } from '@angular/core';
import { ApiBridgeService } from '../services/api-bridge.service';

export const launchTokenInterceptor: HttpInterceptorFn = (req, next) => {
  if (!req.url.startsWith('/')) {
    return next(req);
  }

  const bridge = inject(ApiBridgeService);
  return next(
    req.clone({
      url: `${bridge.apiBaseUrl}${req.url}`,
      setHeaders: { 'X-Launch-Token': bridge.token },
    }),
  );
};
