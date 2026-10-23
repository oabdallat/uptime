import { FormBuilder } from '@angular/forms';
import { AuthDto, AuthType } from '../dtos/auth.dto';
import { AuthForm } from './auth-form';

function savedAuth(type: AuthType, config: Record<string, unknown>, secretsSet: string[]): AuthDto {
  return { type, config, secretsSet, hasCachedToken: false, loginRequest: null };
}

describe('AuthForm', () => {
  let form: AuthForm;

  beforeEach(() => {
    form = new AuthForm(new FormBuilder());
  });

  it('starts without authentication and is valid', () => {
    expect(form.type).toBe(AuthType.None);
    expect(form.group.valid).toBe(true);
    expect(form.toFields()).toEqual({ type: AuthType.None });
  });

  it('requires the secret of a new method', () => {
    form.patch(null);
    form.type = AuthType.Bearer;

    expect(form.group.get('bearerToken')!.valid).toBe(false);

    form.group.patchValue({ bearerToken: 'abc' });
    expect(form.group.valid).toBe(true);
    expect(form.toFields()).toEqual({ type: AuthType.Bearer, token: 'abc', prefix: 'Bearer' });
  });

  it('lets a saved secret stay blank and leaves it out of the request', () => {
    form.patch(savedAuth(AuthType.Basic, { username: 'ada' }, ['password']));

    expect(form.isSecretSaved('basicPassword')).toBe(true);
    expect(form.group.valid).toBe(true);
    expect(form.toFields()).toEqual({ type: AuthType.Basic, username: 'ada', password: undefined });
  });

  it('asks for the secret again when the method changes', () => {
    form.patch(savedAuth(AuthType.Basic, { username: 'ada' }, ['password']));
    form.type = AuthType.OAuth2;
    form.group.patchValue({
      oauthGrantType: 'password',
      oauthTokenUrl: 'https://auth.example.com/t',
    });
    form.group.patchValue({ oauthUsername: 'ada' });

    expect(form.isSecretSaved('oauthPassword')).toBe(false);
    expect(form.group.get('oauthPassword')!.valid).toBe(false);
  });

  it('validates the fields that belong to the chosen method only', () => {
    form.type = AuthType.ApiKey;
    form.group.patchValue({ apiKeyName: 'bad header', apiKeyValue: 'k' });
    expect(form.group.get('apiKeyName')!.valid).toBe(false);

    form.group.patchValue({ apiKeyLocation: 'query' });
    expect(form.group.get('apiKeyName')!.valid).toBe(true);

    form.type = AuthType.None;
    expect(form.group.valid).toBe(true);
  });

  it('rejects a Basic username with a colon', () => {
    form.type = AuthType.Basic;
    form.group.patchValue({ basicUsername: 'a:b', basicPassword: 'pw' });
    expect(form.group.get('basicUsername')!.valid).toBe(false);
  });

  it('builds OAuth 2 fields for the chosen grant', () => {
    form.type = AuthType.OAuth2;
    form.group.patchValue({
      oauthTokenUrl: 'https://auth.example.com/t ',
      oauthClientId: 'cid',
      oauthClientSecret: 'cs',
      oauthScope: 'read',
      oauthUsername: 'ignored',
    });

    expect(form.group.valid).toBe(true);
    expect(form.toFields()).toEqual({
      type: AuthType.OAuth2,
      grantType: 'client_credentials',
      tokenUrl: 'https://auth.example.com/t',
      clientId: 'cid',
      clientSecret: 'cs',
      clientAuthentication: 'body',
      scope: 'read',
      username: undefined,
      password: undefined,
    });
  });

  it('restores the visible settings of a saved method', () => {
    form.patch(savedAuth(AuthType.ApiKey, { name: 'key', location: 'query' }, ['value']));

    expect(form.value.apiKeyName).toBe('key');
    expect(form.value.apiKeyLocation).toBe('query');
    expect(form.value.apiKeyValue).toBe('');
  });

  it('passes the login request through for the login request method', () => {
    form.type = AuthType.LoginRequest;

    expect(form.toFields({ path: '/login' })).toEqual({
      type: AuthType.LoginRequest,
      tokenRequest: { path: '/login' },
    });
  });
});
