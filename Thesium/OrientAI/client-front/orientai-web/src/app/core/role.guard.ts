import { inject } from '@angular/core';
import { CanActivateFn, Router } from '@angular/router';
import { AuthService } from './auth.service';

export const roleGuard = (roles: string[]): CanActivateFn => () => {
  const auth = inject(AuthService);
  const router = inject(Router);
  const perfil = auth.perfil();
  if (perfil && roles.includes(perfil)) return true;
  return router.createUrlTree(['/dashboard']);
};
