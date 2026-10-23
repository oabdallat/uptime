export const COMMON_HEADERS: readonly string[] = [
  'Accept',
  'Accept-Encoding',
  'Accept-Language',
  'Authorization',
  'Cache-Control',
  'Content-Type',
  'Cookie',
  'If-Modified-Since',
  'If-None-Match',
  'Origin',
  'Referer',
  'User-Agent',
  'X-API-Key',
  'X-Correlation-ID',
  'X-Forwarded-For',
  'X-Request-ID',
  'X-Requested-With',
];

export const COMMON_HEADER_VALUES: Readonly<Record<string, readonly string[]>> = {
  accept: ['application/json', 'text/html', 'text/plain', 'application/xml', '*/*'],
  'accept-encoding': ['gzip, deflate, br', 'identity'],
  'accept-language': ['en-US,en;q=0.9', 'ar'],
  'cache-control': ['no-cache', 'no-store', 'max-age=0'],
  'content-type': [
    'application/json',
    'application/x-www-form-urlencoded',
    'multipart/form-data',
    'text/plain',
    'application/xml',
  ],
  'x-requested-with': ['XMLHttpRequest'],
};
