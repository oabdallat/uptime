import { Injectable, signal } from '@angular/core';
import { firstValueFrom } from 'rxjs';
import { VaultStatusDto } from '../dtos/vault.dto';
import { VaultService } from './vault.service';

@Injectable({ providedIn: 'root' })
export class VaultStateService {
  // #region DI
  constructor(private readonly _vaultService: VaultService) {}
  // #endregion

  // #region State
  readonly status = signal<VaultStatusDto | null>(null);
  // #endregion

  // #region Commands
  async refresh(): Promise<VaultStatusDto> {
    const status = await firstValueFrom(this._vaultService.getStatus());
    this.status.set(status);
    return status;
  }
  // #endregion
}
