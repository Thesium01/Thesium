import { Injectable, signal } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Router } from '@angular/router';
import { tap } from 'rxjs/operators';
import { environment } from '../../environments/environment';

export interface AuthResponse {
  usuarioId: string;
  nome: string;
  email: string;
  perfil: string;
  token: string;
}

@Injectable({ providedIn: 'root' })
export class AuthService {
  private readonly storageKey = 'orientai.auth';
  readonly session = signal<AuthResponse | null>(this.read());

  constructor(private http: HttpClient, private router: Router) {}

  isAuthenticated(): boolean {
    return !!this.session()?.token;
  }

  perfil(): string | null {
    return this.session()?.perfil ?? null;
  }

  login(email: string, senha: string) {
    return this.http.post<AuthResponse>(`${environment.apiUrl}/auth/login`, { email, senha }).pipe(
      tap(res => this.persist(res))
    );
  }

  register(payload: { nome: string; email: string; senha: string; perfil: string }) {
    return this.http.post<AuthResponse>(`${environment.apiUrl}/auth/register`, payload).pipe(
      tap(res => this.persist(res))
    );
  }

  logout(): void {
    localStorage.removeItem(this.storageKey);
    this.session.set(null);
    this.router.navigateByUrl('/login');
  }

  token(): string | null {
    return this.session()?.token ?? null;
  }

  private persist(res: AuthResponse): void {
    localStorage.setItem(this.storageKey, JSON.stringify(res));
    this.session.set(res);
  }

  private read(): AuthResponse | null {
    const raw = localStorage.getItem(this.storageKey);
    if (!raw) return null;
    try { return JSON.parse(raw) as AuthResponse; }
    catch { return null; }
  }
}
