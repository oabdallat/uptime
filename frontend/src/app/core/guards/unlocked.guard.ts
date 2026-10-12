import { inject } from '@angular/core';
import { CanActivateFn, Router } from '@angular/router';
import { firstValueFrom } from 'rxjs';
import { SetupService } from '../services/setup.service';
import { VaultStateService } from '../services/vault-state.service';

export const unlockedGuard: CanActivateFn = async () => {
  const vaultState = inject(VaultStateService);
  const setup = inject(SetupService);
  const router = inject(Router);

  try {
    const status = await vaultState.refresh();
    if (!status.isUnlocked) return router.createUrlTree(['/unlock']);
    const { isCompleted } = await firstValueFrom(setup.getStatus());
    return isCompleted ? true : router.createUrlTree(['/unlock']);
  } catch {
    return router.createUrlTree(['/unlock']);
  }
};
