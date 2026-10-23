export type SmtpSecurity = 'starttls' | 'ssl' | 'none';

export type ChannelKind = 'telegram' | 'slack' | 'discord' | 'matrix' | 'ntfy';

export interface ChannelSettingsDto {
  readonly kind: ChannelKind;
  readonly enabled: boolean;
  readonly isConfigured: boolean;
  readonly fields: Record<string, string>;
  readonly secretsSet: string[];
}

export interface AppSettingsDto {
  readonly isEmailConfigured: boolean;
  readonly smtpHost: string | null;
  readonly smtpPort: number;
  readonly smtpSecurity: SmtpSecurity;
  readonly smtpUsername: string | null;
  readonly hasSmtpPassword: boolean;
  readonly senderEmail: string | null;
  readonly osEnabled: boolean;
  readonly emailEnabled: boolean;
  readonly emailRecipients: string[];
  readonly renotifyAfterHours: number;
  readonly checkRunRetentionDays: number;
  readonly defaultEndpointTimeoutSeconds: number;
  readonly channels: ChannelSettingsDto[];
}

export interface UpdateNotificationSettingsDto {
  osEnabled: boolean;
  emailEnabled: boolean;
  emailRecipients: string[];
  renotifyAfterHours: number;
}

export interface UpdateMonitoringSettingsDto {
  checkRunRetentionDays: number;
  defaultEndpointTimeoutSeconds: number;
}

export type EmailTestErrorCode =
  | 'connection_failed'
  | 'timeout'
  | 'tls_failed'
  | 'unsupported'
  | 'auth_failed'
  | 'sender_refused'
  | 'recipient_refused'
  | 'unknown';

export interface EmailTestResultDto {
  readonly success: boolean;
  readonly errorCode: EmailTestErrorCode | null;
  readonly detail: string | null;
}

export interface SendTestEmailDto {
  smtpHost: string;
  smtpPort: number;
  smtpSecurity: SmtpSecurity;
  smtpUsername: string | null;
  smtpPassword: string | null;
  senderEmail: string;
  recipient: string;
}

export interface SetEmailSettingsDto {
  smtpHost: string | null;
  smtpPort: number;
  smtpSecurity: SmtpSecurity;
  smtpUsername: string | null;
  smtpPassword: string | null;
  senderEmail: string | null;
}

export type ChannelErrorCode =
  | 'incomplete'
  | 'timeout'
  | 'connection_failed'
  | 'tls_failed'
  | 'auth_failed'
  | 'not_found'
  | 'rate_limited'
  | 'rejected'
  | 'unknown';

export interface SetChannelDto {
  kind: ChannelKind;
  enabled: boolean;
  fields: Record<string, string | null>;
}

export interface SendTestChannelDto {
  kind: ChannelKind;
  fields: Record<string, string | null>;
}

export interface ChannelTestResultDto {
  readonly success: boolean;
  readonly errorCode: ChannelErrorCode | null;
  readonly detail: string | null;
}
