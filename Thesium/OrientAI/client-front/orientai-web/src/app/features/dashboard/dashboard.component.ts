import { Component, OnInit } from '@angular/core';
import { NgFor, NgIf } from '@angular/common';
import { RouterLink } from '@angular/router';
import { MatIconModule } from '@angular/material/icon';
import { AuthService } from '../../core/auth.service';
import { ApiService } from '../../core/api.service';
import { PageHeaderComponent } from '../../shared/page-header.component';

@Component({
  selector: 'app-dashboard',
  standalone: true,
  imports: [NgIf, NgFor, RouterLink, MatIconModule, PageHeaderComponent],
  template: `
    <app-page-header
      [title]="'Olá, ' + (auth.session()?.nome || '')"
      [subtitle]="saudacao()"
      [crumbs]="[{label:'Início'},{label:'Painel'}]">
    </app-page-header>

    <div class="kpi-grid" *ngIf="kpis.length">
      <div class="card-panel kpi-card" *ngFor="let k of kpis">
        <h3>{{ k.rotulo }}</h3>
        <div class="value">{{ k.valor }}</div>
      </div>
    </div>

    <h2 class="section-title">Atalhos</h2>
    <div class="shortcut-grid">
      <a class="shortcut-tile" *ngFor="let a of atalhoCards" [routerLink]="a.path">
        <mat-icon>{{ a.icon }}</mat-icon>
        <strong>{{ a.label }}</strong>
        <span>{{ a.desc }}</span>
      </a>
    </div>
  `
})
export class DashboardComponent implements OnInit {
  kpis: { rotulo: string; valor: number }[] = [];
  atalhos: string[] = ['/grupos', '/professores', '/notificacoes', '/configuracoes'];

  get atalhoCards() {
    const map: Record<string, { label: string; icon: string; desc: string }> = {
      '/grupos': { label: 'Grupos', icon: 'groups', desc: 'Temas, membros e status do ciclo' },
      '/professores': { label: 'Professores', icon: 'school', desc: 'Perfis, áreas e vagas' },
      '/notificacoes': { label: 'Notificações', icon: 'notifications', desc: 'Avisos do fluxo acadêmico' },
      '/configuracoes': { label: 'Configurações', icon: 'settings', desc: 'Preferências da conta' },
      '/coordenador': { label: 'Painel coordenador', icon: 'analytics', desc: 'KPIs e pendências' },
      '/match-hub': { label: 'Match', icon: 'auto_awesome', desc: 'Sugestões e alocação' },
      '/alunos': { label: 'Alunos', icon: 'person', desc: 'Cadastro e importação' },
      '/propostas': { label: 'Propostas', icon: 'description', desc: 'Documentos e workflow' }
    };
    return this.atalhos.map(path => ({ path, ...(map[path] || { label: path, icon: 'chevron_right', desc: 'Abrir' }) }));
  }

  constructor(public auth: AuthService, private api: ApiService) {}

  ngOnInit(): void {
    this.api.dashboardMe().subscribe({
      next: d => {
        this.kpis = d.kpis || [];
        this.atalhos = d.atalhos?.length ? d.atalhos : this.atalhos;
      },
      error: () => undefined
    });
  }

  saudacao(): string {
    const p = this.auth.session()?.perfil;
    if (p === 'Aluno') return 'Acompanhe seu grupo, proposta e notificações.';
    if (p === 'Professor') return 'Veja orientações, perfil e avisos pendentes.';
    return 'Visão geral do seu espaço no Thesium.';
  }
}
