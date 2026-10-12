import { HttpErrorResponse, HttpInterceptorFn } from '@angular/common/http';
import { inject } from '@angular/core';
import { Router } from '@angular/router';
import { catchError, throwError } from 'rxjs';

const HTTP_LOCKED = 423;

export const lockedInterceptor: HttpInterceptorFn = (req, next) => {
  const router = inject(Router);

  return next(req).pipe(
    catchError((error: HttpErrorResponse) => {
      if (error.status === HTTP_LOCKED && !router.url.startsWith('/unlock')) {
        void router.navigate(['/unlock']);
      }
      return throwError(() => error);
    }),
  );
};
