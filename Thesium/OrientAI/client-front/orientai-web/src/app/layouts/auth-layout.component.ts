import { Component } from '@angular/core';
import { RouterOutlet } from '@angular/router';

@Component({
  selector: 'app-auth-layout',
  standalone: true,
  imports: [RouterOutlet],
  template: `
    <div class="auth-shell">
      <aside class="auth-hero">
        <div class="auth-hero-brand">Thesium</div>
        <div class="auth-hero-copy">
          <h2>Orientação de TCC com critério, clareza e rastreio.</h2>
          <p>
            Cadastros acadêmicos, propostas, matching assistido por IA e alocação
            oficial — em um fluxo único para coordenação, professores e alunos.
          </p>
        </div>
        <div class="auth-hero-meta">
          <span>Instituição única</span>
          <span>Match ponderado</span>
          <span>Auditoria pronta</span>
        </div>
      </aside>
      <section class="auth-panel">
        <div class="auth-card">
          <router-outlet />
        </div>
      </section>
    </div>
  `
})
export class AuthLayoutComponent {}
