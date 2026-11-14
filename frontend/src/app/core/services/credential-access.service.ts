import { HttpClient, HttpContext, HttpHeaders } from '@angular/common/http';
import { Injectable, signal } from '@angular/core';
import { Observable, tap } from 'rxjs';
import { HANDLES_OWN_ERRORS } from '../interceptors/error.interceptor';
import {
  CredentialAccessGrantDto,
  CredentialAccessMethod,
  CredentialAccessRequestDto,
  CredentialAccessStatusDto,
} from '../dtos/credential.dto';

export const CREDENTIAL_GRANT_HEADER = 'X-Credential-Grant';

/** Error codes meaning "confirm it's you again"; the panel handles them itself instead of a toast. */
export const ACCESS_REQUIRED_CODE = 'credentials.access_required';

/**
 * The short-lived proof that the owner just re-authenticated. It is kept in memory only (never in
 * storage), lasts a few minutes, and is dropped whenever the credentials view is left.
 */
@Injectable({ providedIn: 'root' })
export class CredentialAccessService {
  // #region DI
  constructor(private readonly _http: HttpClient) {}
  // #endregion

  // #region State
  /** How this deployment asks the owner to verify; null until the first status call answers. */
  readonly method = signal<CredentialAccessMethod | null>(null);
  readonly isGranted = signal(false);
  readonly expiresAt = signal<string | null>(null);

  private _token: string | null = null;
  private _expiryTimer: ReturnType<typeof setTimeout> | null = null;
  // #endregion

  // #region Queries
  refresh(): Observable<CredentialAccessStatusDto> {
    return this._http
      .get<CredentialAccessStatusDto>('/credential-access', { headers: this.grantHeaders() })
      .pipe(
        tap((status) => {
          this.method.set(status.method);
          if (status.isGranted && this._token) this._remember(this._token, status.expiresAt);
          else this._forget();
        }),
      );
  }

  /** The header that proves a recent verification, or none when there is no grant. */
  grantHeaders(): HttpHeaders {
    return this._token ? new HttpHeaders({ [CREDENTIAL_GRANT_HEADER]: this._token }) : new HttpHeaders();
  }
  // #endregion

  // #region Commands
  verify(password: string | null): Observable<CredentialAccessGrantDto> {
    const body: CredentialAccessRequestDto = { password };
    return this._http
      // The panel shows its own message for a refused check (wrong password, Windows prompt denied or missing).
      .post<CredentialAccessGrantDto>('/credential-access', body, {
        context: new HttpContext().set(HANDLES_OWN_ERRORS, true),
      })
      .pipe(tap((grant) => this._remember(grant.token, grant.expiresAt)));
  }

  /** Ends the grant on the server and here. Safe to call when there is none. */
  revoke(): void {
    const headers = this.grantHeaders();
    const hadGrant = this._token !== null;
    this._forget();
    if (hadGrant) this._http.delete<void>('/credential-access', { headers }).subscribe({ error: () => {} });
  }

  /** The server refused our grant (expired, or the vault locked); ask again. */
  markExpired(): void {
    this._forget();
  }
  // #endregion

  // #region Private
  private _remember(token: string, expiresAt: string | null): void {
    this._token = token;
    this.isGranted.set(true);
    this.expiresAt.set(expiresAt);
    this._clearTimer();
    if (expiresAt) {
      const remaining = Math.max(0, new Date(expiresAt).getTime() - Date.now());
      this._expiryTimer = setTimeout(() => this._forget(), remaining);
    }
  }

  private _forget(): void {
    this._token = null;
    this.isGranted.set(false);
    this.expiresAt.set(null);
    this._clearTimer();
  }

  private _clearTimer(): void {
    if (this._expiryTimer !== null) clearTimeout(this._expiryTimer);
    this._expiryTimer = null;
  }
  // #endregion
}
