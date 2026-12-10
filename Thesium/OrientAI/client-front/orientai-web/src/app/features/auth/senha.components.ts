import { Component } from '@angular/core';
import { NgIf } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { MatButtonModule } from '@angular/material/button';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { ApiService } from '../../core/api.service';

@Component({
  selector: 'app-recuperar-senha',
  standalone: true,
  imports: [NgIf, FormsModule, RouterLink, MatButtonModule, MatFormFieldModule, MatInputModule],
  template: `
    <h1 class="page-title">Recuperar senha</h1>
    <p class="page-sub">Enviaremos um token de redefinição para o e-mail cadastrado.</p>
    <form class="form-grid" (ngSubmit)="enviar()">
      <mat-form-field appearance="outline"><mat-label>E-mail</mat-label>
        <input matInput type="email" [(ngModel)]="email" name="email" required /></mat-form-field>
      <button mat-flat-button color="primary" type="submit">Enviar</button>
      <a mat-button routerLink="/login">Voltar ao login</a>
      <p class="muted" *ngIf="msg">{{ msg }}</p>
    </form>
  `
})
export class RecuperarSenhaComponent {
  email = '';
  msg = '';
  constructor(private api: ApiService) {}
  enviar(): void {
    this.api.recuperarSenha(this.email).subscribe({
      next: () => this.msg = 'Se o e-mail existir, o token foi gerado (veja outbox de e-mails no admin).',
      error: () => this.msg = 'Falha ao solicitar recuperação.'
    });
  }
}

@Component({
  selector: 'app-redefinir-senha',
  standalone: true,
  imports: [NgIf, FormsModule, RouterLink, MatButtonModule, MatFormFieldModule, MatInputModule],
  template: `
    <h1 class="page-title">Redefinir senha</h1>
    <form class="form-grid" (ngSubmit)="enviar()">
      <mat-form-field appearance="outline"><mat-label>Token</mat-label>
        <input matInput [(ngModel)]="token" name="token" required /></mat-form-field>
      <mat-form-field appearance="outline"><mat-label>Nova senha</mat-label>
        <input matInput type="password" [(ngModel)]="novaSenha" name="nova" required /></mat-form-field>
      <button mat-flat-button color="primary" type="submit">Salvar</button>
      <a mat-button routerLink="/login">Login</a>
      <p class="muted" *ngIf="msg">{{ msg }}</p>
    </form>
  `
})
export class RedefinirSenhaComponent {
  token = '';
  novaSenha = '';
  msg = '';
  constructor(private api: ApiService) {}
  enviar(): void {
    this.api.redefinirSenha(this.token, this.novaSenha).subscribe({
      next: () => this.msg = 'Senha redefinida. Faça login.',
      error: e => this.msg = e?.error?.erro || 'Token inválido.'
    });
  }
}

@Component({
  selector: 'app-alterar-senha',
  standalone: true,
  imports: [NgIf, FormsModule, MatButtonModule, MatFormFieldModule, MatInputModule],
  template: `
    <h1 class="page-title">Alterar senha</h1>
    <form class="card-panel form-grid" (ngSubmit)="enviar()">
      <mat-form-field appearance="outline"><mat-label>Senha atual</mat-label>
        <input matInput type="password" [(ngModel)]="atual" name="atual" required /></mat-form-field>
      <mat-form-field appearance="outline"><mat-label>Nova senha</mat-label>
        <input matInput type="password" [(ngModel)]="nova" name="nova" required /></mat-form-field>
      <button mat-flat-button color="primary" type="submit">Salvar</button>
      <p class="muted" *ngIf="msg">{{ msg }}</p>
    </form>
  `
})
export class AlterarSenhaComponent {
  atual = '';
  nova = '';
  msg = '';
  constructor(private api: ApiService) {}
  enviar(): void {
    this.api.alterarSenha(this.atual, this.nova).subscribe({
      next: () => this.msg = 'Senha alterada.',
      error: e => this.msg = e?.error?.erro || 'Falha.'
    });
  }
}
