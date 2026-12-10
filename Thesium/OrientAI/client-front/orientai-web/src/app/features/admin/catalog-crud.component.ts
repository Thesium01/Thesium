import { Component, OnInit } from '@angular/core';
import { NgIf } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute } from '@angular/router';
import { MatButtonModule } from '@angular/material/button';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatSnackBar, MatSnackBarModule } from '@angular/material/snack-bar';
import { PageHeaderComponent } from '../../shared/page-header.component';
import { DataTableComponent } from '../../shared/data-table.component';
import { ApiService } from '../../core/api.service';

type CatalogKind = 'cursos' | 'turmas' | 'linhas' | 'areas' | 'tecnologias' | 'periodos';

@Component({
  selector: 'app-catalog-crud',
  standalone: true,
  imports: [NgIf, FormsModule, MatButtonModule, MatFormFieldModule, MatInputModule, MatSnackBarModule, PageHeaderComponent, DataTableComponent],
  template: `
    <app-page-header [title]="title" [subtitle]="subtitle" [crumbs]="[{label:'Acadêmico'},{label:title}]">
      <button mat-flat-button color="primary" (click)="showForm=!showForm">{{ showForm ? 'Fechar' : '+ Novo' }}</button>
    </app-page-header>

    <form class="card-panel form-grid" *ngIf="showForm" (ngSubmit)="salvar()" style="margin-bottom:1rem">
      <mat-form-field appearance="outline" *ngIf="kind !== 'periodos'"><mat-label>Nome</mat-label>
        <input matInput [(ngModel)]="form.nome" name="nome" required /></mat-form-field>
      <mat-form-field appearance="outline" *ngIf="kind === 'cursos'"><mat-label>Código</mat-label>
        <input matInput [(ngModel)]="form.codigo" name="codigo" /></mat-form-field>
      <mat-form-field appearance="outline" *ngIf="kind === 'turmas'"><mat-label>Curso ID</mat-label>
        <input matInput [(ngModel)]="form.cursoId" name="cursoId" required /></mat-form-field>
      <mat-form-field appearance="outline" *ngIf="kind === 'turmas'"><mat-label>Ano/Semestre</mat-label>
        <input matInput [(ngModel)]="form.anoSemestre" name="ano" /></mat-form-field>
      <mat-form-field appearance="outline" *ngIf="kind === 'tecnologias'"><mat-label>Categoria</mat-label>
        <input matInput [(ngModel)]="form.categoria" name="cat" /></mat-form-field>
      <mat-form-field appearance="outline" *ngIf="kind === 'areas' || kind === 'linhas' || kind === 'cursos'"><mat-label>Descrição</mat-label>
        <input matInput [(ngModel)]="form.descricao" name="desc" /></mat-form-field>
      <ng-container *ngIf="kind === 'periodos'">
        <mat-form-field appearance="outline"><mat-label>Nome</mat-label>
          <input matInput [(ngModel)]="form.nome" name="pnome" required /></mat-form-field>
        <mat-form-field appearance="outline"><mat-label>Início (yyyy-mm-dd)</mat-label>
          <input matInput [(ngModel)]="form.dataInicio" name="di" required /></mat-form-field>
        <mat-form-field appearance="outline"><mat-label>Fim inscrição</mat-label>
          <input matInput [(ngModel)]="form.dataFimInscricao" name="dfi" required /></mat-form-field>
      </ng-container>
      <button mat-flat-button color="primary" type="submit">Salvar</button>
    </form>

    <app-data-table [columns]="cols" [rows]="rows" [loading]="loading"
      (edit)="onEdit($event)" (toggle)="onToggle($event)"></app-data-table>
  `
})
export class CatalogCrudComponent implements OnInit {
  kind: CatalogKind = 'cursos';
  title = '';
  subtitle = 'Cadastro mestre com ativar/desativar';
  cols: any[] = [];
  rows: any[] = [];
  loading = false;
  showForm = false;
  editingId: string | null = null;
  form: any = {};

  constructor(private route: ActivatedRoute, private api: ApiService, private snack: MatSnackBar) {}

  ngOnInit(): void {
    this.kind = (this.route.snapshot.data['kind'] || 'cursos') as CatalogKind;
    const map: Record<CatalogKind, { title: string; cols: any[] }> = {
      cursos: { title: 'Cursos', cols: [{ key: 'nome', label: 'Nome' }, { key: 'codigo', label: 'Código' }, { key: 'ativo', label: 'Ativo' }] },
      turmas: { title: 'Turmas', cols: [{ key: 'nome', label: 'Nome' }, { key: 'cursoNome', label: 'Curso' }, { key: 'anoSemestre', label: 'Período' }, { key: 'ativo', label: 'Ativo' }] },
      linhas: { title: 'Linhas de pesquisa', cols: [{ key: 'nome', label: 'Nome' }, { key: 'areaNome', label: 'Área' }, { key: 'ativo', label: 'Ativo' }] },
      areas: { title: 'Áreas', cols: [{ key: 'nome', label: 'Nome' }, { key: 'descricao', label: 'Descrição' }, { key: 'ativo', label: 'Ativo' }] },
      tecnologias: { title: 'Tecnologias', cols: [{ key: 'nome', label: 'Nome' }, { key: 'categoria', label: 'Categoria' }, { key: 'ativo', label: 'Ativo' }] },
      periodos: { title: 'Períodos de TCC', cols: [{ key: 'nome', label: 'Nome' }, { key: 'status', label: 'Status' }, { key: 'dataInicio', label: 'Início' }] }
    };
    this.title = map[this.kind].title;
    this.cols = map[this.kind].cols;
    this.carregar();
  }

  carregar(): void {
    this.loading = true;
    const done = (rows: any[]) => { this.rows = rows; this.loading = false; };
    const fail = () => { this.loading = false; this.snack.open('Falha ao carregar', 'OK', { duration: 2500 }); };
    switch (this.kind) {
      case 'cursos': this.api.listarCursos().subscribe({ next: done, error: fail }); break;
      case 'turmas': this.api.listarTurmas().subscribe({ next: done, error: fail }); break;
      case 'linhas': this.api.listarLinhas().subscribe({ next: done, error: fail }); break;
      case 'areas': this.api.listarAreas().subscribe({ next: r => done(r.map(a => ({ ...a, ativo: true }))), error: fail }); break;
      case 'tecnologias': this.api.listarTecnologias().subscribe({ next: r => done(r.map(t => ({ ...t, ativo: true }))), error: fail }); break;
      case 'periodos': this.api.listarPeriodos().subscribe({ next: done, error: fail }); break;
    }
  }

  salvar(): void {
    const ok = () => { this.showForm = false; this.editingId = null; this.form = {}; this.snack.open('Salvo', 'OK', { duration: 2000 }); this.carregar(); };
    const err = (e: any) => this.snack.open(e?.error?.erro || 'Erro ao salvar', 'OK', { duration: 3000 });
    switch (this.kind) {
      case 'cursos': this.api.salvarCurso(this.form, this.editingId || undefined).subscribe({ next: ok, error: err }); break;
      case 'turmas': this.api.salvarTurma(this.form, this.editingId || undefined).subscribe({ next: ok, error: err }); break;
      case 'linhas': this.api.salvarLinha(this.form, this.editingId || undefined).subscribe({ next: ok, error: err }); break;
      case 'areas': this.api.salvarArea(this.form, this.editingId || undefined).subscribe({ next: ok, error: err }); break;
      case 'tecnologias': this.api.salvarTech(this.form, this.editingId || undefined).subscribe({ next: ok, error: err }); break;
      case 'periodos': this.api.salvarPeriodo(this.form, this.editingId || undefined).subscribe({ next: ok, error: err }); break;
    }
  }

  onEdit(row: any): void {
    this.editingId = row.id;
    this.form = { ...row };
    this.showForm = true;
  }

  onToggle(row: any): void {
    const ativar = !row.ativo;
    const ok = () => { this.snack.open('Atualizado', 'OK', { duration: 2000 }); this.carregar(); };
    const err = (e: any) => this.snack.open(e?.error?.erro || 'Erro', 'OK', { duration: 3000 });
    switch (this.kind) {
      case 'cursos': this.api.alternarCurso(row.id, ativar).subscribe({ next: ok, error: err }); break;
      case 'turmas': this.api.alternarTurma(row.id, ativar).subscribe({ next: ok, error: err }); break;
      case 'linhas': this.api.alternarLinha(row.id, ativar).subscribe({ next: ok, error: err }); break;
      case 'areas': this.api.alternarArea(row.id, ativar).subscribe({ next: ok, error: err }); break;
      case 'tecnologias': this.api.alternarTech(row.id, ativar).subscribe({ next: ok, error: err }); break;
      case 'periodos': this.api.encerrarPeriodo(row.id).subscribe({ next: ok, error: err }); break;
    }
  }
}
