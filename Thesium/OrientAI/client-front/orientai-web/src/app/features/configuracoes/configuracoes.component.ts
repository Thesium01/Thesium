import { Component, OnInit } from '@angular/core';
import { NgIf } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatButtonModule } from '@angular/material/button';
import { AuthService } from '../../core/auth.service';
import { ApiService } from '../../core/api.service';
import { PageHeaderComponent } from '../../shared/page-header.component';

@Component({
  selector: 'app-configuracoes',
  standalone: true,
  imports: [NgIf, FormsModule, RouterLink, MatFormFieldModule, MatInputModule, MatButtonModule, PageHeaderComponent],
  template: `
    <app-page-header
      title="Configurações"
      subtitle="Conta, perfil acadêmico e atalhos de segurança."
      [crumbs]="[{label:'Operação'},{label:'Configurações'}]">
      <a mat-stroked-button routerLink="/alterar-senha">Alterar senha</a>
    </app-page-header>

    <section class="card-panel" *ngIf="auth.session() as s">
      <h2 class="section-title">Conta</h2>
      <div class="stack" style="gap:.35rem">
        <p style="margin:0"><span class="muted">Nome</span><br><strong>{{ s.nome }}</strong></p>
        <p style="margin:0"><span class="muted">E-mail</span><br><strong>{{ s.email }}</strong></p>
        <p style="margin:0"><span class="muted">Perfil</span><br><span class="status-chip info">{{ s.perfil }}</span></p>
      </div>
      <div class="form-actions" style="margin-top:1rem">
        <a mat-flat-button color="primary" *ngIf="s.perfil === 'Professor' || s.perfil === 'Admin'" routerLink="/professores/me">
          Editar perfil de professor
        </a>
      </div>
    </section>

    <section class="card-panel" style="margin-top:1rem" *ngIf="isAluno">
      <h2 class="section-title">Perfil de aluno</h2>
      <form class="form-grid" (ngSubmit)="salvarAluno()">
        <mat-form-field appearance="outline"><mat-label>Matrícula</mat-label>
          <input matInput [(ngModel)]="matricula" name="mat" /></mat-form-field>
        <mat-form-field appearance="outline"><mat-label>Curso</mat-label>
          <input matInput [(ngModel)]="curso" name="curso" /></mat-form-field>
        <mat-form-field appearance="outline"><mat-label>Turma</mat-label>
          <input matInput [(ngModel)]="turma" name="turma" /></mat-form-field>
        <div class="form-actions">
          <button mat-flat-button color="primary" type="submit">Salvar</button>
        </div>
        <p class="alert ok" *ngIf="mensagem">{{ mensagem }}</p>
      </form>
    </section>
  `
})
export class ConfiguracoesComponent implements OnInit {
  matricula = '';
  curso = '';
  turma = '';
  mensagem = '';

  get isAluno(): boolean {
    const p = this.auth.perfil();
    return p === 'Aluno' || p === 'Admin';
  }

  constructor(public auth: AuthService, private api: ApiService) {}

  ngOnInit(): void {
    if (this.isAluno) {
      this.api.meuPerfilAluno().subscribe({
        next: a => {
          this.matricula = a.matricula || '';
          this.curso = a.curso || '';
          this.turma = a.turma || '';
        },
        error: () => undefined
      });
    }
  }

  salvarAluno(): void {
    this.api.atualizarPerfilAluno({
      matricula: this.matricula,
      curso: this.curso,
      turma: this.turma
    }).subscribe({
      next: () => this.mensagem = 'Perfil atualizado.',
      error: err => this.mensagem = err?.error?.erro || 'Falha ao salvar.'
    });
  }
}
