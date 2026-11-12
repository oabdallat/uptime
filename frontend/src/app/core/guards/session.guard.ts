import { inject } from '@angular/core';
import { CanActivateFn, Router } from '@angular/router';
import { catchError, map, of } from 'rxjs';
import { RuntimeService } from '../services/runtime.service';
import { SessionService } from '../services/session.service';

/** Sends a visitor who has not signed in to the login page. Does nothing in the desktop app, which has no login. */
export const sessionGuard: CanActivateFn = () => {
  const router = inject(Router);
  const runtime = inject(RuntimeService);
  if (!runtime.loginRequired()) {
    return true;
  }
  if (runtime.setupRequired()) {
    return router.createUrlTree(['/setup']);
  }
  return inject(SessionService)
    .refresh()
    .pipe(
      map((status) => status.isAuthenticated || router.createUrlTree(['/login'])),
      catchError(() => of(router.createUrlTree(['/login']))),
    );
};

/** The login page exists only where signing in does, and only once the server is set up. */
export const loginAvailableGuard: CanActivateFn = () => {
  const runtime = inject(RuntimeService);
  if (runtime.setupRequired()) return inject(Router).createUrlTree(['/setup']);
  return runtime.loginRequired() || inject(Router).createUrlTree(['/']);
};

/** The setup page exists only on a server that has not been set up. */
export const setupAvailableGuard: CanActivateFn = () =>
  inject(RuntimeService).setupRequired() || inject(Router).createUrlTree(['/']);
