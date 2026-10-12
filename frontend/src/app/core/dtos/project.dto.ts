export type ProjectCapability = 'monitoring';

// #region Monitoring capability
export interface ProjectEnvironmentDto {
  readonly id: string;
  readonly name: string;
  readonly baseUrl: string;
  readonly isDefault: boolean;
  readonly sortOrder: number;
  readonly hasTokenRequest: boolean;
  readonly tokenRequestMethod: string | null;
  readonly tokenRequestPath: string | null;
  readonly tokenRequestHeaders: Record<string, string>;
  readonly tokenRequestQueryParams: Record<string, string>;
  readonly tokenRequestBody: string | null;
  readonly tokenAccessField: string | null;
  readonly tokenRefreshField: string | null;
  readonly hasRefreshRequest: boolean;
  readonly refreshRequestMethod: string | null;
  readonly refreshRequestPath: string | null;
  readonly refreshRequestHeaders: Record<string, string>;
  readonly refreshRequestQueryParams: Record<string, string>;
  readonly refreshRequestBody: string | null;
  readonly hasCachedToken: boolean;
}

export interface ProjectMonitoringProfileDto {
  readonly environments: ProjectEnvironmentDto[];
}

// #endregion

// #region Project — list / details
export interface ProjectListItemDto {
  readonly id: string;
  readonly name: string;
  readonly description: string | null;
  readonly icon: string | null;
  readonly color: string | null;
  readonly isActive: boolean;
  readonly hasMonitoring: boolean;
  readonly endpointCount: number;
  readonly createdAt: string;
}

export interface ProjectDetailsDto {
  readonly id: string;
  readonly name: string;
  readonly description: string | null;
  readonly icon: string | null;
  readonly color: string | null;
  readonly isActive: boolean;
  readonly monitoring: ProjectMonitoringProfileDto | null;
  readonly createdAt: string;
  readonly updatedAt: string;
}

// #endregion

// #region Requests — identity

export interface CreateProjectDto {
  name: string;
  description?: string | null;
  icon?: string | null;
  color?: string | null;
  monitoring?: EnableMonitoringDto;
}

export interface UpdateProjectDto {
  name: string;
  description?: string | null;
  icon?: string | null;
  color?: string | null;
  isActive: boolean;
}

// #endregion

// #region Requests — monitoring capability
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

export interface EnableMonitoringDto {
  environments?: ProjectEnvironmentFields[];
}

export interface ProjectEnvironmentFields {
  name: string;
  baseUrl: string;
  isDefault: boolean;
  sortOrder: number;
  tokenRequest?: TokenRequestFields;
}

export type AddProjectEnvironmentDto = ProjectEnvironmentFields;
export type UpdateProjectEnvironmentDto = ProjectEnvironmentFields;

// #endregion
