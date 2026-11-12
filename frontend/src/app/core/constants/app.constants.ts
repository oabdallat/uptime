/** Relative, so it works from the server that hosts the app and, in development, through the `ng serve` proxy. */
export const API_BASE_URL = '/api/v1';
export const CSRF_HEADER = 'X-Requested-With';
export const CSRF_VALUE = 'Uptime';
export const LAUNCH_TOKEN_HEADER = 'X-Launch-Token';
export const DEV_LAUNCH_TOKEN = 'dev-launch-token';

export const DEFAULT_PAGE_SIZE = 10;
export const HTTP_URL_PATTERN = /^https?:\/\/[^\s/]+/i;

const REPOSITORY_URL = 'https://github.com/oabdallat/uptime';
export const APP_LINKS = {
  repository: REPOSITORY_URL,
  issues: `${REPOSITORY_URL}/issues`,
  license: `${REPOSITORY_URL}/blob/main/LICENSE`,
} as const;
