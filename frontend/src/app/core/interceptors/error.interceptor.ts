import { HttpContextToken, HttpErrorResponse, HttpInterceptorFn } from '@angular/common/http';
import { inject } from '@angular/core';
import { MessageService } from 'primeng/api';
import { catchError, from, map, mergeMap, retry, throwError, timer } from 'rxjs';

const SILENT_STATUSES = new Set([423]);
/** A request that shows its own error message sets this, so no toast is added on top. */
export const HANDLES_OWN_ERRORS = new HttpContextToken<boolean>(() => false);

// Codes the app handles itself everywhere: the session interceptor sends the person to the login page,
// and the credentials panel asks for the password again.
const HANDLED_CODES = new Set([
  'session.required',
  'credentials.access_required',
  'credentials.verification_failed',
  'credentials.verification_unavailable',
]);
const NETWORK_FAILURE_RETRIES = 3;
const NETWORK_FAILURE_RETRY_DELAY_MS = 400;
const RETRYABLE_METHODS = new Set(['GET', 'HEAD', 'OPTIONS']);

interface ErrorBody {
  message?: string;
  message_code?: string;
}

/** Downloads ask for a blob, so their error bodies arrive as one too. */
async function readBody(error: HttpErrorResponse): Promise<ErrorBody | null> {
  if (!(error.error instanceof Blob)) return error.error as ErrorBody | null;
  try {
    return JSON.parse(await error.error.text()) as ErrorBody;
  } catch {
    return null;
  }
}

export const errorInterceptor: HttpInterceptorFn = (req, next) => {
  const messageService = inject(MessageService);

  return next(req).pipe(
    retry({
      count: NETWORK_FAILURE_RETRIES,
      delay: (error: HttpErrorResponse) =>
        error.status === 0 && RETRYABLE_METHODS.has(req.method)
          ? timer(NETWORK_FAILURE_RETRY_DELAY_MS)
          : throwError(() => error),
    }),
    catchError((error: HttpErrorResponse) =>
      from(readBody(error)).pipe(
        map((body) => {
          const handled = req.context.get(HANDLES_OWN_ERRORS) || HANDLED_CODES.has(body?.message_code ?? '');
          if (!SILENT_STATUSES.has(error.status) && !handled) {
            const detail = body?.message ?? error.message ?? 'Request failed';
            messageService.add({ severity: 'error', summary: 'Error', detail });
          }
        }),
        mergeMap(() => throwError(() => error)),
      ),
    ),
  );
};
