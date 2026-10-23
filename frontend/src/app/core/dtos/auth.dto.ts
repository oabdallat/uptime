// Values mirror the backend enums.
export enum AuthType {
  None = 'none',
  Basic = 'basic',
  Bearer = 'bearer',
  ApiKey = 'api_key',
  OAuth2 = 'oauth2',
  LoginRequest = 'login_request',
}

export enum EndpointAuthMode {
  Inherit = 'inherit',
  None = 'none',
  Custom = 'custom',
}

export type ApiKeyLocation = 'header' | 'query';
export type OAuth2Grant = 'client_credentials' | 'password';
export type OAuth2ClientAuthentication = 'body' | 'basic_header';

// #region Responses

export interface RefreshRequestDto {
  readonly method: string;
  readonly path: string;
  readonly headers: Record<string, string>;
  readonly queryParams: Record<string, string>;
  readonly body: string | null;
}

export interface LoginRequestDto {
  readonly method: string;
  readonly path: string;
  readonly headers: Record<string, string>;
  readonly queryParams: Record<string, string>;
  readonly body: string | null;
  readonly accessField: string | null;
  readonly refreshField: string | null;
  readonly refreshRequest: RefreshRequestDto | null;
}

export interface AuthDto {
  readonly type: AuthType;
  readonly config: Record<string, unknown>;
  readonly secretsSet: string[];
  readonly hasCachedToken: boolean;
  readonly loginRequest: LoginRequestDto | null;
}

// #endregion

// #region Requests

export interface RefreshRequestFields {
  method?: string;
  path?: string;
  headers?: Record<string, string>;
  queryParams?: Record<string, string>;
  body?: string;
}

export interface TokenRequestFields {
  method?: string;
  path?: string;
  headers?: Record<string, string>;
  queryParams?: Record<string, string>;
  body?: string;
  accessField?: string;
  refreshField?: string;
  refreshRequest?: RefreshRequestFields;
}

export interface NoAuthFields {
  type: AuthType.None;
}

export interface BasicAuthFields {
  type: AuthType.Basic;
  username: string;
  password?: string;
}

export interface BearerAuthFields {
  type: AuthType.Bearer;
  token?: string;
  prefix: string;
}

export interface ApiKeyAuthFields {
  type: AuthType.ApiKey;
  name: string;
  value?: string;
  location: ApiKeyLocation;
}

export interface OAuth2AuthFields {
  type: AuthType.OAuth2;
  grantType: OAuth2Grant;
  tokenUrl: string;
  clientId?: string;
  clientSecret?: string;
  clientAuthentication: OAuth2ClientAuthentication;
  scope?: string;
  username?: string;
  password?: string;
}

export interface LoginRequestAuthFields {
  type: AuthType.LoginRequest;
  tokenRequest: TokenRequestFields;
}

export type AuthFields =
  | NoAuthFields
  | BasicAuthFields
  | BearerAuthFields
  | ApiKeyAuthFields
  | OAuth2AuthFields
  | LoginRequestAuthFields;

// #endregion
