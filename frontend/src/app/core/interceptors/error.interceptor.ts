import { HttpInterceptorFn } from '@angular/common/http';
import { catchError, throwError } from 'rxjs';

export const errorInterceptor: HttpInterceptorFn = (req, next) => {
  return next(req).pipe(
    catchError((error) => {
      const serverMsg =
        error?.error?.error?.message ||
        error?.error?.detail ||
        error?.message ||
        'Unexpected network error';
      console.error('[MoodAI HTTP Error]', req.url, serverMsg);
      return throwError(() => new Error(serverMsg));
    })
  );
};
