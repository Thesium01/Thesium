import { Component, OnInit } from '@angular/core';
import { NgFor, NgIf } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatSelectModule } from '@angular/material/select';
import { MatCheckboxModule } from '@angular/material/checkbox';
import { MatButtonModule } from '@angular/material/button';
import { ApiService } from '../../core/api.service';
import { AreaPesquisa, Tecnologia } from '../../core/models';

@Component({
  selector: 'app-perfil-professor',
  standalone: true,
  imports: [NgFor, NgIf, FormsModule, MatFormFieldModule, MatInputModule, MatSelectModule, MatCheckboxModule, MatButtonModule],
  template: `
    <h1 class="page-title">Meu perfil</h1>
    <p class="page-sub">Atualize áreas, tecnologias e disponibilidade.</p>

    <form class="card-panel form-grid" (ngSubmit)="salvar()">
      <mat-form-field appearance="outline">
        <mat-label>Biografia</mat-label>
        <textarea matInput rows="4" [(ngModel)]="biografia" name="bio"></textarea>
      </mat-form-field>
      <mat-form-field appearance="outline">
        <mat-label>Palavras-chave</mat-label>
        <input matInput [(ngModel)]="palavrasChave" name="kw" />
      </mat-form-field>
      <mat-form-field appearance="outline">
        <mat-label>Vagas disponíveis</mat-label>
        <input matInput type="number" min="0" [(ngModel)]="vagasDisponiveis" name="vagas" />
      </mat-form-field>
      <mat-checkbox [(ngModel)]="aceitaOrientacao" name="aceita">Aceita orientação</mat-checkbox>

      <mat-form-field appearance="outline">
        <mat-label>Áreas de pesquisa</mat-label>
        <mat-select [(ngModel)]="areaIds" name="areas" multiple>
          <mat-option *ngFor="let a of areas" [value]="a.id">{{ a.nome }}</mat-option>
        </mat-select>
      </mat-form-field>

      <mat-form-field appearance="outline">
        <mat-label>Tecnologias</mat-label>
        <mat-select [(ngModel)]="tecnologiaIds" name="techs" multiple>
          <mat-option *ngFor="let t of tecnologias" [value]="t.id">{{ t.nome }}</mat-option>
        </mat-select>
      </mat-form-field>

      <button mat-flat-button color="primary" type="submit">Salvar</button>
      <p class="muted" *ngIf="mensagem">{{ mensagem }}</p>
    </form>
  `
})
export class PerfilProfessorComponent implements OnInit {
  biografia = '';
  palavrasChave = '';
  vagasDisponiveis = 3;
  aceitaOrientacao = true;
  areaIds: string[] = [];
  tecnologiaIds: string[] = [];
  areas: AreaPesquisa[] = [];
  tecnologias: Tecnologia[] = [];
  mensagem = '';

  constructor(private api: ApiService) {}

  ngOnInit(): void {
    this.api.listarAreas().subscribe(a => this.areas = a);
    this.api.listarTecnologias().subscribe(t => this.tecnologias = t);
    this.api.meuPerfilProfessor().subscribe(p => {
      this.biografia = p.biografia || '';
      this.palavrasChave = p.palavrasChave || '';
      this.vagasDisponiveis = p.vagasDisponiveis;
      this.aceitaOrientacao = p.aceitaOrientacao;
      this.areaIds = this.areas.filter(a => p.areas.includes(a.nome)).map(a => a.id);
      this.tecnologiaIds = this.tecnologias.filter(t => p.tecnologias.includes(t.nome)).map(t => t.id);
      // Retry mapping after catalogs load if needed
      setTimeout(() => {
        this.areaIds = this.areas.filter(a => p.areas.includes(a.nome)).map(a => a.id);
        this.tecnologiaIds = this.tecnologias.filter(t => p.tecnologias.includes(t.nome)).map(t => t.id);
      }, 300);
    });
  }

  salvar(): void {
    this.api.atualizarPerfilProfessor({
      biografia: this.biografia,
      palavrasChave: this.palavrasChave,
      vagasDisponiveis: this.vagasDisponiveis,
      aceitaOrientacao: this.aceitaOrientacao,
      areaIds: this.areaIds,
      tecnologiaIds: this.tecnologiaIds
    }).subscribe({
      next: () => this.mensagem = 'Perfil atualizado.',
      error: err => this.mensagem = err?.error?.erro || 'Falha ao salvar.'
    });
  }
}
