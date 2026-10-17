export const DEV_API_BASE_URL = 'http://127.0.0.1:47291/api/v1';
export const DEV_LAUNCH_TOKEN = 'dev-launch-token';

export const DEFAULT_PAGE_SIZE = 10;
export const HTTP_URL_PATTERN = /^https?:\/\/[^\s/]+/i;

const REPOSITORY_URL = 'https://github.com/oabdallat/uptime';
export const APP_LINKS = {
  repository: REPOSITORY_URL,
  issues: `${REPOSITORY_URL}/issues`,
  license: `${REPOSITORY_URL}/blob/main/LICENSE`,
} as const;
