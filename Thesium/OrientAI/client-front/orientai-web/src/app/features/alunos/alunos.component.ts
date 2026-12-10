import { Component, OnInit } from '@angular/core';
import { NgIf } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatSnackBar, MatSnackBarModule } from '@angular/material/snack-bar';
import { PageHeaderComponent } from '../../shared/page-header.component';
import { DataTableComponent } from '../../shared/data-table.component';
import { ApiService } from '../../core/api.service';
import { Aluno } from '../../core/models';

@Component({
  selector: 'app-alunos',
  standalone: true,
  imports: [
    NgIf, FormsModule, MatButtonModule, MatFormFieldModule, MatInputModule,
    MatSnackBarModule, PageHeaderComponent, DataTableComponent
  ],
  template: `
    <app-page-header title="Alunos" subtitle="Cadastro acadêmico e importação em lote"
      [crumbs]="[{label:'Pessoas'},{label:'Alunos'}]">
      <button mat-stroked-button type="button" (click)="mostrarImport = !mostrarImport">
        {{ mostrarImport ? 'Fechar importação' : 'Importar CSV' }}
      </button>
    </app-page-header>

    <section class="card-panel" *ngIf="mostrarImport" style="margin-bottom:1rem">
      <p class="muted" style="margin-top:0">
        Formato: <code>nome;email;matricula;curso;turma</code> (primeira linha = cabeçalho).
        Senha temporária: <code>Temp@123456</code> (troca no primeiro acesso).
      </p>
      <mat-form-field appearance="outline" style="width:100%">
        <mat-label>Conteúdo CSV</mat-label>
        <textarea matInput rows="6" [(ngModel)]="csv" name="csv"
          placeholder="nome;email;matricula;curso;turma&#10;Maria Silva;maria@ies.br;2024001;ADS;A"></textarea>
      </mat-form-field>
      <div class="toolbar-row">
        <input type="file" accept=".csv,text/csv,text/plain" (change)="onFile($event)" />
        <button mat-flat-button color="primary" type="button" [disabled]="!csv.trim() || importando" (click)="importar()">
          {{ importando ? 'Importando...' : 'Importar' }}
        </button>
      </div>
    </section>

    <div class="toolbar-row">
      <mat-form-field appearance="outline" style="min-width:260px">
        <mat-label>Pesquisar</mat-label>
        <input matInput [(ngModel)]="search" (keyup.enter)="filtrar()" />
      </mat-form-field>
      <button mat-stroked-button type="button" (click)="filtrar()">Buscar</button>
    </div>

    <app-data-table
      [columns]="cols" [rows]="filtrados" [loading]="loading" [showActions]="false"
      [total]="filtrados.length" emptyText="Nenhum aluno cadastrado.">
    </app-data-table>
  `
})
export class AlunosComponent implements OnInit {
  cols = [
    { key: 'nome', label: 'Nome' },
    { key: 'email', label: 'E-mail' },
    { key: 'matricula', label: 'Matrícula' },
    { key: 'curso', label: 'Curso' },
    { key: 'turma', label: 'Turma' }
  ];
  alunos: Aluno[] = [];
  filtrados: Aluno[] = [];
  loading = false;
  search = '';
  mostrarImport = false;
  csv = 'nome;email;matricula;curso;turma\n';
  importando = false;

  constructor(private api: ApiService, private snack: MatSnackBar) {}

  ngOnInit(): void { this.carregar(); }

  carregar(): void {
    this.loading = true;
    this.api.listarAlunos().subscribe({
      next: a => { this.alunos = a; this.filtrar(); this.loading = false; },
      error: () => {
        this.loading = false;
        this.snack.open('Falha ao carregar alunos', 'OK', { duration: 3000 });
      }
    });
  }

  filtrar(): void {
    const q = this.search.trim().toLowerCase();
    this.filtrados = !q
      ? this.alunos
      : this.alunos.filter(a =>
          [a.nome, a.email, a.matricula, a.curso, a.turma]
            .filter(Boolean)
            .some(v => String(v).toLowerCase().includes(q)));
  }

  onFile(ev: Event): void {
    const input = ev.target as HTMLInputElement;
    const file = input.files?.[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => { this.csv = String(reader.result || ''); };
    reader.readAsText(file);
  }

  importar(): void {
    this.importando = true;
    this.api.importarAlunosCsv(this.csv).subscribe({
      next: msg => {
        this.importando = false;
        this.mostrarImport = false;
        this.snack.open(typeof msg === 'string' ? msg : 'Importação concluída', 'OK', { duration: 3500 });
        this.carregar();
      },
      error: e => {
        this.importando = false;
        this.snack.open(e?.error?.erro || 'Falha na importação', 'OK', { duration: 3500 });
      }
    });
  }
}
