import { inject } from '@angular/core';
import { CanActivateFn, Router } from '@angular/router';
import { firstValueFrom } from 'rxjs';
import { RuntimeService } from '../services/runtime.service';
import { SessionService } from '../services/session.service';
import { SetupService } from '../services/setup.service';
import { VaultStateService } from '../services/vault-state.service';

let setupCompleted = false; // setup never un-completes, so ask the server once

export const unlockedGuard: CanActivateFn = async () => {
  const runtime = inject(RuntimeService);
  const session = inject(SessionService);
  const vaultState = inject(VaultStateService);
  const setup = inject(SetupService);
  const router = inject(Router);

  // Already passed this guard: skip the 3 round-trips on every section switch. A later lock or
  // sign-out is still caught by the 423/401 interceptors on the next API call.
  const knownSignedIn = !runtime.loginRequired() || session.status()?.isAuthenticated;
  if (setupCompleted && knownSignedIn && vaultState.status()?.isUnlocked) return true;

  try {
    if (runtime.loginRequired()) {
      const { isAuthenticated } = await firstValueFrom(session.refresh());
      if (!isAuthenticated) return router.createUrlTree(['/login']);
    }
    const status = await vaultState.refresh();
    if (!status.isUnlocked) return router.createUrlTree(['/unlock']);
    const { isCompleted } = await firstValueFrom(setup.getStatus());
    setupCompleted = isCompleted;
    return isCompleted ? true : router.createUrlTree(['/unlock']);
  } catch {
    return router.createUrlTree(['/unlock']);
  }
};
