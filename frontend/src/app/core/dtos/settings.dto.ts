export type SmtpSecurity = 'starttls' | 'ssl' | 'none';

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

export interface OsTestResultDto {
  readonly success: boolean;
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
