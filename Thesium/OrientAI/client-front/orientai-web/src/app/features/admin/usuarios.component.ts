import { Component, OnInit } from '@angular/core';
import { NgIf } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatSelectModule } from '@angular/material/select';
import { MatSnackBar, MatSnackBarModule } from '@angular/material/snack-bar';
import { PageHeaderComponent } from '../../shared/page-header.component';
import { DataTableComponent } from '../../shared/data-table.component';
import { ApiService } from '../../core/api.service';

@Component({
  selector: 'app-usuarios',
  standalone: true,
  imports: [NgIf, FormsModule, MatButtonModule, MatFormFieldModule, MatInputModule, MatSelectModule, MatSnackBarModule, PageHeaderComponent, DataTableComponent],
  template: `
    <app-page-header title="Usuários" subtitle="Gestão de contas e perfis"
      [crumbs]="[{label:'Pessoas'},{label:'Usuários'}]">
      <button mat-flat-button color="primary" (click)="novo = !novo">{{ novo ? 'Fechar' : '+ Novo' }}</button>
    </app-page-header>

    <form class="card-panel form-grid" *ngIf="novo" (ngSubmit)="criar()" style="margin-bottom:1rem">
      <mat-form-field appearance="outline"><mat-label>Nome</mat-label>
        <input matInput [(ngModel)]="form.nome" name="nome" required /></mat-form-field>
      <mat-form-field appearance="outline"><mat-label>E-mail</mat-label>
        <input matInput [(ngModel)]="form.email" name="email" required /></mat-form-field>
      <mat-form-field appearance="outline"><mat-label>Senha temporária</mat-label>
        <input matInput [(ngModel)]="form.senhaTemporaria" name="senha" /></mat-form-field>
      <mat-form-field appearance="outline"><mat-label>Perfil</mat-label>
        <mat-select [(ngModel)]="form.perfil" name="perfil">
          <mat-option value="Aluno">Aluno</mat-option>
          <mat-option value="Professor">Professor</mat-option>
          <mat-option value="Coordenador">Coordenador</mat-option>
          <mat-option value="Admin">Admin</mat-option>
        </mat-select>
      </mat-form-field>
      <button mat-flat-button color="primary" type="submit">Salvar</button>
    </form>

    <div class="toolbar-row">
      <mat-form-field appearance="outline" style="min-width:260px">
        <mat-label>Pesquisar</mat-label>
        <input matInput [(ngModel)]="search" (keyup.enter)="carregar()" />
      </mat-form-field>
      <button mat-stroked-button type="button" (click)="carregar()">Buscar</button>
    </div>

    <app-data-table
      [columns]="cols" [rows]="rows" [loading]="loading" [page]="page" [total]="total"
      (pageChange)="page=$event; carregar()"
      (edit)="editar($event)"
      (toggle)="acao($event,'desativar')">
    </app-data-table>
    <div class="toolbar-row" *ngIf="selected">
      <button mat-button (click)="acao(selected,'ativar')">Ativar</button>
      <button mat-button (click)="acao(selected,'bloquear')">Bloquear</button>
      <button mat-button (click)="acao(selected,'desbloquear')">Desbloquear</button>
      <button mat-button color="warn" (click)="acao(selected,'reset')">Reset senha</button>
    </div>
  `
})
export class UsuariosComponent implements OnInit {
  cols = [
    { key: 'nome', label: 'Nome' },
    { key: 'email', label: 'E-mail' },
    { key: 'perfil', label: 'Perfil' },
    { key: 'ativo', label: 'Ativo' },
    { key: 'bloqueado', label: 'Bloqueado' }
  ];
  rows: any[] = [];
  loading = false;
  page = 1;
  total = 0;
  search = '';
  novo = false;
  selected: any = null;
  form = { nome: '', email: '', senhaTemporaria: 'Temp@123456', perfil: 'Aluno' };

  constructor(private api: ApiService, private snack: MatSnackBar) {}
  ngOnInit(): void { this.carregar(); }

  carregar(): void {
    this.loading = true;
    this.api.listarUsuarios(this.page, this.search).subscribe({
      next: r => { this.rows = r.items || []; this.total = r.total || 0; this.loading = false; },
      error: () => { this.loading = false; this.snack.open('Falha ao carregar usuários', 'OK', { duration: 3000 }); }
    });
  }

  criar(): void {
    this.api.criarUsuario(this.form).subscribe({
      next: () => { this.novo = false; this.snack.open('Usuário criado', 'OK', { duration: 2500 }); this.carregar(); },
      error: e => this.snack.open(e?.error?.erro || 'Erro', 'OK', { duration: 3000 })
    });
  }

  editar(row: any): void { this.selected = row; this.snack.open(`Selecionado: ${row.nome}`, 'OK', { duration: 2000 }); }

  acao(row: any, acao: string): void {
    this.api.acaoUsuario(row.id, acao).subscribe({
      next: () => { this.snack.open('Ação aplicada', 'OK', { duration: 2000 }); this.carregar(); },
      error: e => this.snack.open(e?.error?.erro || 'Erro', 'OK', { duration: 3000 })
    });
  }
}
