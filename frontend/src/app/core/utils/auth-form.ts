import { FormBuilder, FormGroup, ValidatorFn, Validators } from '@angular/forms';
import { HTTP_URL_PATTERN } from '../constants/app.constants';
import {
  ApiKeyLocation,
  AuthDto,
  AuthFields,
  AuthType,
  OAuth2ClientAuthentication,
  OAuth2Grant,
  TokenRequestFields,
} from '../dtos/auth.dto';

const HEADER_NAME_PATTERN = /^[!#$%&'*+.^_`|~0-9A-Za-z-]+$/;

const SECRET_CONTROLS: Record<string, { type: AuthType; secret: string }> = {
  basicPassword: { type: AuthType.Basic, secret: 'password' },
  bearerToken: { type: AuthType.Bearer, secret: 'token' },
  apiKeyValue: { type: AuthType.ApiKey, secret: 'value' },
  oauthClientSecret: { type: AuthType.OAuth2, secret: 'clientSecret' },
  oauthPassword: { type: AuthType.OAuth2, secret: 'password' },
};

const DEFAULTS = {
  type: AuthType.None,
  basicUsername: '',
  basicPassword: '',
  bearerToken: '',
  bearerPrefix: 'Bearer',
  apiKeyName: '',
  apiKeyValue: '',
  apiKeyLocation: 'header' as ApiKeyLocation,
  oauthGrantType: 'client_credentials' as OAuth2Grant,
  oauthTokenUrl: '',
  oauthClientId: '',
  oauthClientSecret: '',
  oauthClientAuthentication: 'body' as OAuth2ClientAuthentication,
  oauthScope: '',
  oauthUsername: '',
  oauthPassword: '',
};

type AuthFormValue = typeof DEFAULTS;

export class AuthForm {
  readonly group: FormGroup;
  private _savedType: AuthType = AuthType.None;
  private _savedSecrets: ReadonlySet<string> = new Set();

  constructor(fb: FormBuilder) {
    this.group = fb.group({ ...DEFAULTS });
    this.group.valueChanges.subscribe(() => this._syncValidators());
    this._syncValidators();
  }

  get value(): AuthFormValue {
    return this.group.getRawValue() as AuthFormValue;
  }

  get type(): AuthType {
    return this.value.type;
  }

  set type(type: AuthType) {
    this.group.patchValue({ type });
  }

  isSecretSaved(control: string): boolean {
    const secret = SECRET_CONTROLS[control];
    return !!secret && this._savedType === secret.type && this._savedSecrets.has(secret.secret);
  }

  patch(auth: AuthDto | null): void {
    this._savedType = auth?.type ?? AuthType.None;
    this._savedSecrets = new Set(auth?.secretsSet ?? []);
    const config = auth?.config ?? {};
    const text = (key: string): string =>
      typeof config[key] === 'string' ? (config[key] as string) : '';

    this.group.reset({
      ...DEFAULTS,
      type: this._savedType,
      basicUsername: text('username'),
      bearerPrefix: text('prefix') || DEFAULTS.bearerPrefix,
      apiKeyName: text('name'),
      apiKeyLocation: (text('location') || DEFAULTS.apiKeyLocation) as ApiKeyLocation,
      oauthGrantType: (text('grantType') || DEFAULTS.oauthGrantType) as OAuth2Grant,
      oauthTokenUrl: text('tokenUrl'),
      oauthClientId: text('clientId'),
      oauthClientAuthentication: (text('clientAuthentication') ||
        DEFAULTS.oauthClientAuthentication) as OAuth2ClientAuthentication,
      oauthScope: text('scope'),
      oauthUsername: text('username'),
    });
  }

  toFields(loginRequest?: TokenRequestFields): AuthFields {
    const v = this.value;
    const secret = (text: string): string | undefined => text || undefined;
    switch (v.type) {
      case AuthType.Basic:
        return {
          type: v.type,
          username: v.basicUsername.trim(),
          password: secret(v.basicPassword),
        };
      case AuthType.Bearer:
        return { type: v.type, token: secret(v.bearerToken), prefix: v.bearerPrefix.trim() };
      case AuthType.ApiKey:
        return {
          type: v.type,
          name: v.apiKeyName.trim(),
          value: secret(v.apiKeyValue),
          location: v.apiKeyLocation,
        };
      case AuthType.OAuth2:
        return {
          type: v.type,
          grantType: v.oauthGrantType,
          tokenUrl: v.oauthTokenUrl.trim(),
          clientId: v.oauthClientId.trim() || undefined,
          clientSecret: secret(v.oauthClientSecret),
          clientAuthentication: v.oauthClientAuthentication,
          scope: v.oauthScope.trim() || undefined,
          username: v.oauthGrantType === 'password' ? v.oauthUsername.trim() : undefined,
          password: v.oauthGrantType === 'password' ? secret(v.oauthPassword) : undefined,
        };
      case AuthType.LoginRequest:
        return { type: v.type, tokenRequest: loginRequest ?? {} };
      default:
        return { type: AuthType.None };
    }
  }

  // #region Validators

  private _syncValidators(): void {
    const v = this.value;
    const required = Validators.required;
    const secret = (control: string): ValidatorFn[] =>
      this.isSecretSaved(control) ? [] : [required];
    const usesPassword = v.oauthGrantType === 'password';
    const needsClientId =
      v.oauthGrantType === 'client_credentials' || v.oauthClientAuthentication === 'basic_header';

    const rules: Record<string, ValidatorFn[]> = {
      basicUsername: v.type === AuthType.Basic ? [required, Validators.pattern(/^[^:]*$/)] : [],
      basicPassword: v.type === AuthType.Basic ? secret('basicPassword') : [],
      bearerToken: v.type === AuthType.Bearer ? secret('bearerToken') : [],
      bearerPrefix:
        v.type === AuthType.Bearer ? [required, Validators.pattern(/^[A-Za-z0-9_-]+$/)] : [],
      apiKeyName:
        v.type === AuthType.ApiKey
          ? [
              required,
              ...(v.apiKeyLocation === 'header' ? [Validators.pattern(HEADER_NAME_PATTERN)] : []),
            ]
          : [],
      apiKeyValue: v.type === AuthType.ApiKey ? secret('apiKeyValue') : [],
      oauthTokenUrl:
        v.type === AuthType.OAuth2 ? [required, Validators.pattern(HTTP_URL_PATTERN)] : [],
      oauthClientId: v.type === AuthType.OAuth2 && needsClientId ? [required] : [],
      oauthUsername: v.type === AuthType.OAuth2 && usesPassword ? [required] : [],
      oauthPassword: v.type === AuthType.OAuth2 && usesPassword ? secret('oauthPassword') : [],
    };

    for (const [name, validators] of Object.entries(rules)) {
      const control = this.group.get(name)!;
      control.setValidators(validators);
      control.updateValueAndValidity({ emitEvent: false });
    }
  }

  // #endregion
}
