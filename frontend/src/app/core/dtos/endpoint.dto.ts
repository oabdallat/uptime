import { AuthDto, AuthFields, AuthType, EndpointAuthMode } from './auth.dto';

export enum ResponseMatchMode {
  StatusOnly = 'status_only',
  JsonShape = 'json_shape',
  JsonSchema = 'json_schema',
}

export enum EndpointStatus {
  Unknown = 'unknown',
  Healthy = 'healthy',
  Corrupted = 'corrupted',
  Unreachable = 'unreachable',
}

export interface EndpointListItemDto {
  readonly id: string;
  readonly projectId: string;
  readonly environmentId: string;
  readonly environmentName: string | null;
  readonly name: string;
  readonly method: string;
  readonly path: string;
  readonly expectedStatus: number;
  readonly matchMode: ResponseMatchMode;
  readonly authMode: EndpointAuthMode;
  readonly authType: AuthType | null;
  readonly encryptRequestData: boolean;
  readonly isActive: boolean;
  readonly status: EndpointStatus;
  readonly lastCheckedAt: string | null;
  readonly lastError: string | null;
  readonly createdAt: string;
}

export interface EndpointDetailsDto {
  readonly id: string;
  readonly projectId: string;
  readonly environmentId: string;
  readonly name: string;
  readonly method: string;
  readonly path: string;
  readonly baseUrlOverride: string | null;
  readonly headers: Record<string, string>;
  readonly queryParams: Record<string, string>;
  readonly disabledHeaders: Record<string, string>;
  readonly disabledQueryParams: Record<string, string>;
  readonly body: unknown;
  readonly encryptRequestData: boolean;
  readonly authMode: EndpointAuthMode;
  readonly auth: AuthDto | null;
  readonly timeoutSeconds: number;
  readonly verifySsl: boolean;
  readonly expectedStatus: number;
  readonly matchMode: ResponseMatchMode;
  readonly expectedResponse: unknown;
  readonly isActive: boolean;
  readonly status: EndpointStatus;
  readonly lastCheckedAt: string | null;
  readonly lastCheckAttemptedAt: string | null;
  readonly lastError: string | null;
  readonly createdAt: string;
  readonly updatedAt: string;
}

export interface CreateEndpointDto {
  projectId: string;
  environmentId: string;
  name: string;
  method: string;
  path: string;
  baseUrlOverride?: string | null;
  headers?: Record<string, string>;
  queryParams?: Record<string, string>;
  disabledHeaders?: Record<string, string>;
  disabledQueryParams?: Record<string, string>;
  body?: unknown;
  encryptRequestData?: boolean;
  authMode?: EndpointAuthMode;
  auth?: AuthFields;
  timeoutSeconds?: number;
  verifySsl?: boolean;
  expectedStatus?: number;
  matchMode?: ResponseMatchMode;
  expectedResponse?: unknown;
}

export interface UpdateEndpointDto {
  name: string;
  method: string;
  path: string;
  baseUrlOverride?: string | null;
  headers?: Record<string, string>;
  queryParams?: Record<string, string>;
  disabledHeaders?: Record<string, string>;
  disabledQueryParams?: Record<string, string>;
  body?: unknown;
  encryptRequestData?: boolean;
  authMode?: EndpointAuthMode;
  auth?: AuthFields;
  timeoutSeconds?: number;
  verifySsl?: boolean;
  expectedStatus?: number;
  matchMode?: ResponseMatchMode;
  expectedResponse?: unknown;
  isActive: boolean;
}
