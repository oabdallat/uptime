import { AuthFields, EndpointAuthMode } from './auth.dto';

export interface TryHttpRequestDto {
  method: string;
  url: string;
  headers?: Record<string, string>;
  queryParams?: Record<string, string>;
  body?: string | null;
  verifySsl?: boolean;
  authMode?: EndpointAuthMode;
  auth?: AuthFields;
  projectId?: string;
  environmentId?: string;
}

export interface TryHttpRequestResultDto {
  readonly statusCode: number | null;
  readonly headers: Record<string, string>;
  readonly body: string | null;
  readonly durationMs: number;
  readonly error: string | null;
  readonly certificateError: boolean;
}
