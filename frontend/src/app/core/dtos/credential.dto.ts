export type CredentialKind = 'secret' | 'certificate';

export type CredentialStatus = 'no_expiry' | 'ok' | 'expiring' | 'expired';

/**
 * One optional early reminder, in days (0 = none). The notice on the expiry day is always sent.
 * The backend accepts any list of 1-365 day values, so older multi-value data still loads.
 */
export const REMIND_DAY_OPTIONS: readonly number[] = [0, 1, 3, 7, 14, 30];

export const DEFAULT_REMIND_DAYS = 7;

/** The offered option closest to a stored value (a certificate saved with several reminders). */
export function nearestRemindOption(days: number): number {
  return REMIND_DAY_OPTIONS.reduce((best, o) => (Math.abs(o - days) < Math.abs(best - days) ? o : best));
}

/** Everything about a credential except its value, which only reveal and the .env export return. */
export interface CredentialDto {
  readonly id: string;
  readonly environmentId: string;
  readonly kind: CredentialKind;
  readonly name: string;
  readonly notes: string | null;
  readonly hasValue: boolean;
  readonly expiresAt: string | null;
  readonly daysLeft: number | null;
  readonly status: CredentialStatus;
  readonly rotatedAt: string | null;
  readonly subject: string | null;
  readonly issuer: string | null;
  readonly fingerprintSha256: string | null;
  readonly notifyDaysBefore: number[];
  readonly createdAt: string;
}

export interface CredentialFields {
  name: string;
  notes: string | null;
  expiresAt: string | null;
  notifyDaysBefore?: number[];
}

export interface CreateCredentialDto extends CredentialFields {
  kind: CredentialKind;
  value: string | null;
}

/** `value` is the replacement; null keeps the stored one. */
export interface UpdateCredentialDto extends CredentialFields {
  value: string | null;
}

export interface CredentialValueDto {
  readonly value: string;
}

export interface EnvFileDto {
  readonly filename: string;
  readonly blob: Blob;
}

export interface ExpiringCredentialDto {
  readonly projectId: string;
  readonly projectName: string;
  readonly environmentId: string;
  readonly environmentName: string;
  readonly credentialId: string;
  readonly name: string;
  readonly kind: CredentialKind;
  readonly expiresAt: string;
  readonly daysLeft: number;
  readonly status: CredentialStatus;
}

export type CredentialAccessMethod = 'password' | 'windows' | 'unavailable';

export interface CredentialAccessStatusDto {
  readonly method: CredentialAccessMethod;
  readonly isGranted: boolean;
  readonly expiresAt: string | null;
}

export interface CredentialAccessGrantDto {
  readonly token: string;
  readonly expiresAt: string;
}

export interface CredentialAccessRequestDto {
  password: string | null;
}
