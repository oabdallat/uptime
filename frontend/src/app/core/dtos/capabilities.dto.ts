export type AppMode = 'desktop' | 'server';

/** What this deployment can do. The same frontend runs in the desktop app and on a hosted server. */
export interface CapabilitiesDto {
  mode: AppMode;
  /** A new server must be given a database and an admin account before anything else. */
  setupRequired: boolean;
  database: 'sqlite' | 'postgresql';
  /** Export and restore the whole database (SQLite only). */
  backups: boolean;
  /** A hosted server asks for the admin password before anything else. */
  loginRequired: boolean;
  /** Unlock the vault with Windows Hello. */
  windowsLock: boolean;
  /** A notification from the tray icon. */
  osNotifications: boolean;
  /** Start with Windows. */
  autostart: boolean;
  /** Pick folders and files on this computer, instead of browser downloads and uploads. */
  nativeFileAccess: boolean;
}
