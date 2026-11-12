import { HttpErrorResponse, HttpInterceptorFn } from '@angular/common/http';
import { inject } from '@angular/core';
import { Router } from '@angular/router';
import { catchError, throwError } from 'rxjs';

const HTTP_UNAUTHORIZED = 401;
const SESSION_REQUIRED = 'session.required';

export const sessionInterceptor: HttpInterceptorFn = (req, next) => {
  const router = inject(Router);

  return next(req).pipe(
    catchError((error: HttpErrorResponse) => {
      const code = (error.error as { message_code?: string } | null)?.message_code;
      if (error.status === HTTP_UNAUTHORIZED && code === SESSION_REQUIRED) {
        if (!router.url.startsWith('/login')) void router.navigate(['/login']);
      }
      return throwError(() => error);
    }),
  );
};
