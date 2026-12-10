import { Component, computed, signal } from '@angular/core';
import { NgFor, NgIf } from '@angular/common';
import { NavigationEnd, Router, RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatMenuModule } from '@angular/material/menu';
import { MatBadgeModule } from '@angular/material/badge';
import { MatTooltipModule } from '@angular/material/tooltip';
import { filter } from 'rxjs/operators';
import { AuthService } from '../core/auth.service';
import { ThemeService } from '../core/theme.service';
import { ApiService } from '../core/api.service';

interface NavItem { label: string; path: string; icon: string; roles?: string[]; section?: string; }

@Component({
  selector: 'app-shell-layout',
  standalone: true,
  imports: [
    RouterOutlet, RouterLink, RouterLinkActive, NgFor, NgIf,
    MatButtonModule, MatIconModule, MatMenuModule, MatBadgeModule, MatTooltipModule
  ],
  template: `
    <div class="sidebar-backdrop" [class.open]="navOpen()" (click)="navOpen.set(false)"></div>
    <div class="app-shell">
      <aside class="sidebar" [class.open]="navOpen()">
        <a routerLink="/dashboard" class="brand" (click)="navOpen.set(false)">
          <span class="brand-mark">TH</span>
          <span class="brand-text">
            <span class="brand-name">Thesium</span>
            <span class="brand-tag">Gestão de TCC</span>
          </span>
        </a>
        <ng-container *ngFor="let item of visibleNav()">
          <div class="nav-section" *ngIf="item.section">{{ item.section }}</div>
          <a class="nav-link" [routerLink]="item.path" routerLinkActive="active"
             [routerLinkActiveOptions]="{ exact: item.path === '/dashboard' }"
             (click)="navOpen.set(false)">
            <mat-icon>{{ item.icon }}</mat-icon>
            <span>{{ item.label }}</span>
          </a>
        </ng-container>
      </aside>

      <div class="main-col">
        <header class="topbar">
          <button mat-icon-button type="button" class="menu-toggle" (click)="toggleNav()" aria-label="Menu">
            <mat-icon>menu</mat-icon>
          </button>
          <div class="topbar-context">
            <span class="label">Espaço de trabalho</span>
            <span class="value">{{ workspaceLabel() }}</span>
          </div>
          <span class="spacer"></span>
          <button mat-icon-button type="button" routerLink="/notificacoes"
                  [matBadge]="unread || null" matBadgeColor="warn" matTooltip="Notificações">
            <mat-icon>notifications</mat-icon>
          </button>
          <button mat-icon-button type="button" (click)="theme.toggle()"
                  [matTooltip]="theme.dark() ? 'Tema claro' : 'Tema escuro'">
            <mat-icon>{{ theme.dark() ? 'light_mode' : 'dark_mode' }}</mat-icon>
          </button>
          <button mat-button [matMenuTriggerFor]="menu" class="profile-chip">
            <mat-icon>account_circle</mat-icon>
            <span class="meta">
              <strong>{{ auth.session()?.nome }}</strong>
              <span>{{ auth.session()?.perfil }}</span>
            </span>
          </button>
          <mat-menu #menu="matMenu">
            <button mat-menu-item routerLink="/configuracoes"><mat-icon>settings</mat-icon> Configurações</button>
            <button mat-menu-item routerLink="/alterar-senha"><mat-icon>lock</mat-icon> Alterar senha</button>
            <button mat-menu-item (click)="auth.logout()"><mat-icon>logout</mat-icon> Sair</button>
          </mat-menu>
        </header>
        <main class="content"><router-outlet /></main>
      </div>
    </div>
  `
})
export class ShellLayoutComponent {
  unread = 0;
  readonly navOpen = signal(false);

  private readonly all: NavItem[] = [
    { label: 'Painel', path: '/dashboard', icon: 'dashboard', section: 'Início' },
    { label: 'Coordenador', path: '/coordenador', icon: 'analytics', roles: ['Coordenador', 'Admin'] },
    { label: 'Grupos', path: '/grupos', icon: 'groups', section: 'Ciclo TCC' },
    { label: 'Propostas', path: '/propostas', icon: 'description', roles: ['Coordenador', 'Admin', 'Aluno'] },
    { label: 'Match', path: '/match-hub', icon: 'auto_awesome', roles: ['Coordenador', 'Admin'] },
    { label: 'Professores', path: '/professores', icon: 'school', section: 'Pessoas' },
    { label: 'Alunos', path: '/alunos', icon: 'person', roles: ['Coordenador', 'Admin'] },
    { label: 'Usuários', path: '/usuarios', icon: 'manage_accounts', roles: ['Coordenador', 'Admin'] },
    { label: 'Cursos', path: '/cursos', icon: 'menu_book', roles: ['Coordenador', 'Admin'], section: 'Acadêmico' },
    { label: 'Turmas', path: '/turmas', icon: 'class', roles: ['Coordenador', 'Admin'] },
    { label: 'Períodos', path: '/periodos', icon: 'event', roles: ['Coordenador', 'Admin'] },
    { label: 'Áreas', path: '/areas', icon: 'category', roles: ['Coordenador', 'Admin'] },
    { label: 'Tecnologias', path: '/tecnologias-admin', icon: 'memory', roles: ['Coordenador', 'Admin'] },
    { label: 'Linhas', path: '/linhas', icon: 'science', roles: ['Coordenador', 'Admin'] },
    { label: 'Config. IA', path: '/config-ia', icon: 'tune', roles: ['Coordenador', 'Admin'], section: 'Inteligência' },
    { label: 'Notificações', path: '/notificacoes', icon: 'notifications', section: 'Operação' },
    { label: 'Auditoria', path: '/auditoria', icon: 'history', roles: ['Coordenador', 'Admin'] },
    { label: 'E-mails', path: '/emails', icon: 'email', roles: ['Coordenador', 'Admin'] },
    { label: 'Configurações', path: '/configuracoes', icon: 'settings' }
  ];

  readonly visibleNav = computed(() => {
    const perfil = this.auth.session()?.perfil ?? null;
    return this.all.filter(i => !i.roles || (perfil && i.roles.includes(perfil)));
  });

  readonly workspaceLabel = computed(() => {
    const p = this.auth.session()?.perfil;
    if (p === 'Coordenador' || p === 'Admin') return 'Coordenação acadêmica';
    if (p === 'Professor') return 'Espaço do orientador';
    if (p === 'Aluno') return 'Espaço do aluno';
    return 'Thesium';
  });

  constructor(public auth: AuthService, public theme: ThemeService, api: ApiService, router: Router) {
    api.listarNotificacoes().subscribe({
      next: n => this.unread = n.filter(x => !x.lida).length,
      error: () => this.unread = 0
    });
    router.events.pipe(filter(e => e instanceof NavigationEnd)).subscribe(() => this.navOpen.set(false));
  }

  toggleNav(): void {
    this.navOpen.update(v => !v);
  }
}
