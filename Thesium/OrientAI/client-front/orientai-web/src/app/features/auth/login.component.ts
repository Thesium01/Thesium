import { Component } from '@angular/core';
import { NgIf } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatButtonModule } from '@angular/material/button';
import { AuthService } from '../../core/auth.service';

@Component({
  selector: 'app-login',
  standalone: true,
  imports: [NgIf, FormsModule, RouterLink, MatFormFieldModule, MatInputModule, MatButtonModule],
  template: `
    <h1>Entrar</h1>
    <p class="page-sub" style="margin-bottom:1.25rem">Use sua conta institucional para acessar o ciclo de TCC.</p>

    <form class="form-grid" (ngSubmit)="submit()">
      <mat-form-field appearance="outline">
        <mat-label>E-mail</mat-label>
        <input matInput type="email" [(ngModel)]="email" name="email" autocomplete="username" required />
      </mat-form-field>

      <mat-form-field appearance="outline">
        <mat-label>Senha</mat-label>
        <input matInput type="password" [(ngModel)]="senha" name="senha" autocomplete="current-password" required />
      </mat-form-field>

      <div class="form-actions">
        <button mat-flat-button color="primary" type="submit" [disabled]="loading" style="min-width:120px">
          {{ loading ? 'Entrando…' : 'Entrar' }}
        </button>
        <a mat-button routerLink="/recuperar-senha">Esqueci a senha</a>
      </div>
      <p class="alert error" *ngIf="erro as e">{{ e }}</p>
    </form>

    <p class="auth-hint">
      Demo coordenação: <strong>coordenador&#64;thesium.local</strong> / <strong>Coord&#64;123</strong>
    </p>
  `
})
export class LoginComponent {
  email = 'coordenador@thesium.local';
  senha = 'Coord@123';
  loading = false;
  erro: string | null = null;

  constructor(private auth: AuthService, private router: Router) {}

  submit(): void {
    this.loading = true;
    this.erro = null;
    this.auth.login(this.email, this.senha).subscribe({
      next: res => {
        this.loading = false;
        if ((res as any).deveTrocarSenha) {
          this.router.navigateByUrl('/alterar-senha');
          return;
        }
        const dest = ['Coordenador', 'Admin'].includes(res.perfil) ? '/coordenador' : '/dashboard';
        this.router.navigateByUrl(dest);
      },
      error: err => {
        this.loading = false;
        if (err?.status === 0) {
          this.erro = 'Não foi possível conectar à API. Confirme se o backend está em http://localhost:5049.';
          return;
        }
        this.erro = err?.error?.erro || `Falha ao autenticar (HTTP ${err?.status || '?'}).`;
      }
    });
  }
}
