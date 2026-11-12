import { TestBed } from '@angular/core/testing';
import { ActivatedRouteSnapshot, Router, RouterStateSnapshot, UrlTree, provideRouter } from '@angular/router';
import { Observable, of, throwError } from 'rxjs';
import { RuntimeService } from '../services/runtime.service';
import { SessionService } from '../services/session.service';
import { loginAvailableGuard, sessionGuard } from './session.guard';

function setup(loginRequired: boolean, session: Partial<SessionService> = {}) {
  TestBed.configureTestingModule({
    providers: [
      provideRouter([]),
      { provide: RuntimeService, useValue: { loginRequired: () => loginRequired, setupRequired: () => false } },
      { provide: SessionService, useValue: session },
    ],
  });
  return TestBed.inject(Router);
}

const run = (guard: typeof sessionGuard) =>
  TestBed.runInInjectionContext(() =>
    guard({} as ActivatedRouteSnapshot, {} as RouterStateSnapshot),
  );

describe('sessionGuard', () => {
  it('lets everyone through in the desktop app, which has no login', () => {
    setup(false);

    expect(run(sessionGuard)).toBe(true);
  });

  it('lets a signed-in visitor through', async () => {
    setup(true, { refresh: () => of({ isAuthenticated: true }) });

    expect(await toPromise(run(sessionGuard))).toBe(true);
  });

  it('sends a visitor who is not signed in to the login page', async () => {
    const router = setup(true, { refresh: () => of({ isAuthenticated: false }) });

    const result = await toPromise(run(sessionGuard));

    expect(router.serializeUrl(result as UrlTree)).toBe('/login');
  });

  it('sends the visitor to the login page when the session cannot be checked', async () => {
    const router = setup(true, { refresh: () => throwError(() => new Error('offline')) });

    const result = await toPromise(run(sessionGuard));

    expect(router.serializeUrl(result as UrlTree)).toBe('/login');
  });
});

describe('loginAvailableGuard', () => {
  it('opens the login page where signing in exists', () => {
    setup(true);

    expect(run(loginAvailableGuard)).toBe(true);
  });

  it('turns the desktop app away from a login page it does not have', () => {
    const router = setup(false);

    expect(router.serializeUrl(run(loginAvailableGuard) as UrlTree)).toBe('/');
  });
});

function toPromise(value: unknown): Promise<unknown> {
  return new Promise((resolve) => (value as Observable<unknown>).subscribe(resolve));
}
