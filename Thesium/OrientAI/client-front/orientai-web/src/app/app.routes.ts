import { Routes } from '@angular/router';
import { authGuard } from './core/auth.guard';
import { roleGuard } from './core/role.guard';

export const routes: Routes = [
  {
    path: '',
    loadComponent: () => import('./layouts/auth-layout.component').then(m => m.AuthLayoutComponent),
    children: [
      { path: '', pathMatch: 'full', redirectTo: 'login' },
      { path: 'login', loadComponent: () => import('./features/auth/login.component').then(m => m.LoginComponent) },
      { path: 'recuperar-senha', loadComponent: () => import('./features/auth/senha.components').then(m => m.RecuperarSenhaComponent) },
      { path: 'redefinir-senha', loadComponent: () => import('./features/auth/senha.components').then(m => m.RedefinirSenhaComponent) }
    ]
  },
  {
    path: '',
    canActivate: [authGuard],
    loadComponent: () => import('./layouts/shell-layout.component').then(m => m.ShellLayoutComponent),
    children: [
      { path: 'dashboard', loadComponent: () => import('./features/dashboard/dashboard.component').then(m => m.DashboardComponent) },
      { path: 'coordenador', canActivate: [roleGuard(['Coordenador', 'Admin'])], loadComponent: () => import('./features/coordenador/coordenador-dashboard.component').then(m => m.CoordenadorDashboardComponent) },
      { path: 'grupos', loadComponent: () => import('./features/grupos/grupos.component').then(m => m.GruposComponent) },
      { path: 'grupos/:id', loadComponent: () => import('./features/grupos/grupo-detalhe.component').then(m => m.GrupoDetalheComponent) },
      { path: 'grupos/:id/proposta', loadComponent: () => import('./features/propostas/proposta.component').then(m => m.PropostaComponent) },
      { path: 'propostas', loadComponent: () => import('./features/grupos/grupos.component').then(m => m.GruposComponent) },
      { path: 'professores', loadComponent: () => import('./features/professores/professores.component').then(m => m.ProfessoresComponent) },
      { path: 'professores/me', canActivate: [roleGuard(['Professor', 'Admin'])], loadComponent: () => import('./features/professores/perfil-professor.component').then(m => m.PerfilProfessorComponent) },
      { path: 'alunos', canActivate: [roleGuard(['Coordenador', 'Admin'])], loadComponent: () => import('./features/alunos/alunos.component').then(m => m.AlunosComponent) },
      { path: 'matches/:grupoId', canActivate: [roleGuard(['Coordenador', 'Admin'])], loadComponent: () => import('./features/matches/matches.component').then(m => m.MatchesComponent) },
      { path: 'match-hub', canActivate: [roleGuard(['Coordenador', 'Admin'])], loadComponent: () => import('./features/matches/matches.component').then(m => m.MatchesComponent) },
      { path: 'assistente', redirectTo: 'match-hub', pathMatch: 'full' },
      { path: 'usuarios', canActivate: [roleGuard(['Coordenador', 'Admin'])], loadComponent: () => import('./features/admin/usuarios.component').then(m => m.UsuariosComponent) },
      { path: 'cursos', canActivate: [roleGuard(['Coordenador', 'Admin'])], loadComponent: () => import('./features/admin/catalog-crud.component').then(m => m.CatalogCrudComponent), data: { kind: 'cursos' } },
      { path: 'turmas', canActivate: [roleGuard(['Coordenador', 'Admin'])], loadComponent: () => import('./features/admin/catalog-crud.component').then(m => m.CatalogCrudComponent), data: { kind: 'turmas' } },
      { path: 'linhas', canActivate: [roleGuard(['Coordenador', 'Admin'])], loadComponent: () => import('./features/admin/catalog-crud.component').then(m => m.CatalogCrudComponent), data: { kind: 'linhas' } },
      { path: 'areas', canActivate: [roleGuard(['Coordenador', 'Admin'])], loadComponent: () => import('./features/admin/catalog-crud.component').then(m => m.CatalogCrudComponent), data: { kind: 'areas' } },
      { path: 'tecnologias-admin', canActivate: [roleGuard(['Coordenador', 'Admin'])], loadComponent: () => import('./features/admin/catalog-crud.component').then(m => m.CatalogCrudComponent), data: { kind: 'tecnologias' } },
      { path: 'periodos', canActivate: [roleGuard(['Coordenador', 'Admin'])], loadComponent: () => import('./features/admin/catalog-crud.component').then(m => m.CatalogCrudComponent), data: { kind: 'periodos' } },
      { path: 'config-ia', canActivate: [roleGuard(['Coordenador', 'Admin'])], loadComponent: () => import('./features/admin/config-ia.component').then(m => m.ConfigIaComponent) },
      { path: 'auditoria', canActivate: [roleGuard(['Coordenador', 'Admin'])], loadComponent: () => import('./features/admin/auditoria.component').then(m => m.AuditoriaComponent) },
      { path: 'emails', canActivate: [roleGuard(['Coordenador', 'Admin'])], loadComponent: () => import('./features/admin/emails.component').then(m => m.EmailsComponent) },
      { path: 'notificacoes', loadComponent: () => import('./features/notificacoes/notificacoes.component').then(m => m.NotificacoesComponent) },
      { path: 'alterar-senha', loadComponent: () => import('./features/auth/senha.components').then(m => m.AlterarSenhaComponent) },
      { path: 'configuracoes', loadComponent: () => import('./features/configuracoes/configuracoes.component').then(m => m.ConfiguracoesComponent) }
    ]
  },
  { path: '**', redirectTo: 'login' }
];
