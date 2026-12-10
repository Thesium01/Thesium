import { Component, OnInit } from '@angular/core';
import { NgFor, NgIf } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatSelectModule } from '@angular/material/select';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { ApiService } from '../../core/api.service';
import { DashboardCoordenador, Periodo } from '../../core/models';
import { PageHeaderComponent } from '../../shared/page-header.component';

@Component({
  selector: 'app-coordenador-dashboard',
  standalone: true,
  imports: [
    NgIf, NgFor, FormsModule, RouterLink, MatFormFieldModule, MatSelectModule,
    MatButtonModule, MatIconModule, PageHeaderComponent
  ],
  template: `
    <app-page-header
      title="Painel do Coordenador"
      [subtitle]="data?.periodoNome ? 'Período: ' + data?.periodoNome : 'Visão operacional do ciclo de TCC'"
      [crumbs]="[{label:'Início'},{label:'Coordenador'}]">
      <mat-form-field appearance="outline" *ngIf="periodos.length > 1" style="min-width:220px;margin:0">
        <mat-label>Período</mat-label>
        <mat-select [(ngModel)]="periodoId" (selectionChange)="carregar()">
          <mat-option [value]="''">Período ativo</mat-option>
          <mat-option *ngFor="let p of periodos" [value]="p.id">{{ p.nome }}</mat-option>
        </mat-select>
      </mat-form-field>
    </app-page-header>

    <div class="kpi-grid" *ngIf="data">
      <div class="card-panel kpi-card" *ngFor="let k of data.kpis">
        <h3>{{ k.rotulo }}</h3>
        <div class="value">{{ formatKpi(k.valor) }}</div>
      </div>
    </div>

    <div class="charts-row" *ngIf="data">
      <section class="card-panel">
        <h2 class="section-title">Status dos grupos</h2>
        <div *ngFor="let s of data.distribuicaoStatus" class="bar-row">
          <span class="muted">{{ s.rotulo }}</span>
          <div class="bar-track"><div class="bar-fill" [style.width.%]="pct(s.valor, maxStatus)"></div></div>
          <strong>{{ s.valor }}</strong>
        </div>
        <div class="empty-state" *ngIf="!data.distribuicaoStatus.length" style="padding:1.5rem">
          <p>Sem dados de status neste período.</p>
        </div>
      </section>
      <section class="card-panel">
        <h2 class="section-title">Compatibilidade (sugestões)</h2>
        <div *ngFor="let s of data.faixasCompatibilidade" class="bar-row">
          <span class="muted">{{ s.rotulo }}</span>
          <div class="bar-track"><div class="bar-fill" [style.width.%]="pct(s.valor, maxFaixa)"></div></div>
          <strong>{{ s.valor }}</strong>
        </div>
        <div class="empty-state" *ngIf="!data.faixasCompatibilidade.length" style="padding:1.5rem">
          <p>Gere matches para ver faixas de score.</p>
        </div>
      </section>
    </div>

    <section class="card-panel" *ngIf="data">
      <h2 class="section-title">Pontos de atenção</h2>
      <div class="empty-state" *ngIf="!data.pendencias.length" style="padding:1.75rem">
        <div class="icon"><mat-icon>check_circle</mat-icon></div>
        <h3>Tudo em dia</h3>
        <p>Nenhuma pendência crítica no momento.</p>
      </div>
      <div *ngFor="let p of data.pendencias" class="pendencia">
        <strong>{{ p.titulo }}</strong>
        <p class="muted" style="margin:.25rem 0 .5rem">{{ p.descricao }}</p>
        <a mat-stroked-button color="primary" *ngIf="p.grupoId" [routerLink]="['/matches', p.grupoId]">Ver match</a>
        <a mat-button *ngIf="p.grupoId" [routerLink]="['/grupos', p.grupoId]">Abrir grupo</a>
      </div>
    </section>
  `
})
export class CoordenadorDashboardComponent implements OnInit {
  data: DashboardCoordenador | null = null;
  periodos: Periodo[] = [];
  periodoId = '';

  get maxStatus(): number {
    return Math.max(1, ...(this.data?.distribuicaoStatus.map(s => s.valor) ?? [1]));
  }

  get maxFaixa(): number {
    return Math.max(1, ...(this.data?.faixasCompatibilidade.map(s => s.valor) ?? [1]));
  }

  constructor(private api: ApiService) {}

  ngOnInit(): void {
    this.api.listarPeriodos().subscribe({
      next: p => this.periodos = p,
      error: () => this.periodos = []
    });
    this.carregar();
  }

  carregar(): void {
    this.api.dashboardCoordenador(this.periodoId || undefined).subscribe({
      next: d => this.data = d,
      error: () => this.data = null
    });
  }

  pct(valor: number, max: number): number {
    return Math.round((valor / max) * 100);
  }

  formatKpi(v: number): string {
    return Number.isInteger(v) ? String(v) : v.toFixed(1);
  }
}
