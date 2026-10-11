export type UnlockMethod = 'none' | 'password' | 'windows';

export interface VaultStatusDto {
  /** True for any unlock method, a master password or the Windows lock. */
  isProtected: boolean;
  isUnlocked: boolean;
  keyError: boolean;
  unlockMethod: UnlockMethod;
}

export interface WindowsLockDto {
  isAvailable: boolean;
}

export interface SetVaultPasswordDto {
  newPassword: string;
}

export interface ChangeVaultPasswordDto {
  currentPassword: string;
  newPassword: string;
}

export interface RemoveVaultPasswordDto {
  currentPassword: string;
}

export interface UnlockVaultDto {
  password: string;
}

export type AutoLockMode = 'never' | 'after_idle' | 'on_window_close';

export interface VaultAutoLockDto {
  mode: AutoLockMode;
  minutes: number;
}
