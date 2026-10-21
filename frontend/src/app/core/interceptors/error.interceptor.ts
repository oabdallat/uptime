import { HttpErrorResponse, HttpInterceptorFn } from '@angular/common/http';
import { inject } from '@angular/core';
import { MessageService } from 'primeng/api';
import { catchError, retry, throwError, timer } from 'rxjs';

const SILENT_STATUSES = new Set([423]);
const NETWORK_FAILURE_RETRIES = 3;
const NETWORK_FAILURE_RETRY_DELAY_MS = 400;
const RETRYABLE_METHODS = new Set(['GET', 'HEAD', 'OPTIONS']);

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
    catchError((error: HttpErrorResponse) => {
      if (!SILENT_STATUSES.has(error.status)) {
        const detail =
          (error.error as { message?: string } | null)?.message ??
          error.message ??
          'Request failed';
        messageService.add({ severity: 'error', summary: 'Error', detail });
      }
      return throwError(() => error);
    }),
  );
};
