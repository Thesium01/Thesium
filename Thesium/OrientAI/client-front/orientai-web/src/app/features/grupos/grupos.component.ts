import { Component, OnInit } from '@angular/core';
import { NgFor, NgIf } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { MatButtonModule } from '@angular/material/button';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatIconModule } from '@angular/material/icon';
import { MatSnackBar, MatSnackBarModule } from '@angular/material/snack-bar';
import { AuthService } from '../../core/auth.service';
import { ApiService } from '../../core/api.service';
import { Grupo } from '../../core/models';
import { PageHeaderComponent } from '../../shared/page-header.component';
import { StatusTonePipe } from '../../shared/status-tone.pipe';

@Component({
  selector: 'app-grupos',
  standalone: true,
  imports: [
    NgIf, NgFor, FormsModule, RouterLink, MatButtonModule, MatFormFieldModule,
    MatInputModule, MatIconModule, MatSnackBarModule, PageHeaderComponent, StatusTonePipe
  ],
  template: `
    <app-page-header
      title="Grupos de TCC"
      subtitle="Temas, status do ciclo e atalhos para proposta e match."
      [crumbs]="[{label:'Ciclo TCC'},{label:'Grupos'}]">
      <button mat-flat-button color="primary" *ngIf="isAluno" type="button" (click)="showForm = !showForm">
        {{ showForm ? 'Fechar' : '+ Novo grupo' }}
      </button>
    </app-page-header>

    <section class="card-panel" *ngIf="isAluno && showForm" style="margin-bottom:1.15rem">
      <h2 class="section-title">Criar grupo</h2>
      <form class="form-grid wide" (ngSubmit)="criar()">
        <mat-form-field appearance="outline"><mat-label>Título</mat-label>
          <input matInput [(ngModel)]="form.titulo" name="titulo" required /></mat-form-field>
        <mat-form-field appearance="outline"><mat-label>Tema</mat-label>
          <input matInput [(ngModel)]="form.tema" name="tema" required /></mat-form-field>
        <mat-form-field appearance="outline"><mat-label>Resumo</mat-label>
          <textarea matInput rows="3" [(ngModel)]="form.resumo" name="resumo" required></textarea></mat-form-field>
        <mat-form-field appearance="outline"><mat-label>Palavras-chave</mat-label>
          <input matInput [(ngModel)]="form.palavrasChave" name="kw" placeholder="IA, matching, ERP" /></mat-form-field>
        <div class="form-actions">
          <button mat-flat-button color="primary" type="submit">Salvar grupo</button>
        </div>
      </form>
    </section>

    <div class="list-stack" *ngIf="grupos.length">
      <article class="list-item" *ngFor="let g of grupos">
        <div>
          <h3>{{ g.titulo }}</h3>
          <p class="muted" style="margin:0">{{ g.tema }}</p>
          <div style="margin-top:.55rem;display:flex;gap:.4rem;flex-wrap:wrap;align-items:center">
            <span class="status-chip" [class]="g.status | statusTone">{{ g.status }}</span>
            <span class="tag" *ngIf="g.palavrasChave">{{ g.palavrasChave }}</span>
          </div>
        </div>
        <div class="actions">
          <a mat-stroked-button [routerLink]="['/grupos', g.id]">Detalhe</a>
          <a mat-button [routerLink]="['/grupos', g.id, 'proposta']">Proposta</a>
          <a mat-flat-button color="primary" *ngIf="isCoord" [routerLink]="['/matches', g.id]">Match</a>
        </div>
      </article>
    </div>

    <div class="card-panel empty-state" *ngIf="!grupos.length">
      <div class="icon"><mat-icon>groups</mat-icon></div>
      <h3>Nenhum grupo ainda</h3>
      <p>Crie um grupo para iniciar proposta e matching de orientação.</p>
    </div>
  `
})
export class GruposComponent implements OnInit {
  grupos: Grupo[] = [];
  showForm = false;
  form = { titulo: '', tema: '', resumo: '', palavrasChave: '' };

  get isAluno(): boolean {
    const p = this.auth.perfil();
    return p === 'Aluno' || p === 'Admin';
  }

  get isCoord(): boolean {
    const p = this.auth.perfil();
    return p === 'Coordenador' || p === 'Admin';
  }

  constructor(private api: ApiService, public auth: AuthService, private snack: MatSnackBar) {}

  ngOnInit(): void { this.carregar(); }

  carregar(): void {
    this.api.listarGrupos().subscribe(g => this.grupos = g);
  }

  criar(): void {
    this.api.criarGrupo(this.form).subscribe({
      next: () => {
        this.form = { titulo: '', tema: '', resumo: '', palavrasChave: '' };
        this.showForm = false;
        this.snack.open('Grupo criado', 'OK', { duration: 2500 });
        this.carregar();
      },
      error: e => this.snack.open(e?.error?.erro || 'Falha ao criar grupo', 'OK', { duration: 3000 })
    });
  }
}
