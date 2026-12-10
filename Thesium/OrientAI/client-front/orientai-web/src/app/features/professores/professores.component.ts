import { Component, OnInit } from '@angular/core';
import { NgFor, NgIf } from '@angular/common';
import { RouterLink } from '@angular/router';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { ApiService } from '../../core/api.service';
import { AuthService } from '../../core/auth.service';
import { Professor } from '../../core/models';
import { PageHeaderComponent } from '../../shared/page-header.component';
import { StatusTonePipe } from '../../shared/status-tone.pipe';

@Component({
  selector: 'app-professores',
  standalone: true,
  imports: [NgIf, NgFor, RouterLink, MatButtonModule, MatIconModule, PageHeaderComponent, StatusTonePipe],
  template: `
    <app-page-header
      title="Professores"
      subtitle="Competências, tecnologias e disponibilidade para orientação."
      [crumbs]="[{label:'Pessoas'},{label:'Professores'}]">
      <a mat-flat-button color="primary" *ngIf="isProfessor" routerLink="/professores/me">Meu perfil</a>
    </app-page-header>

    <div class="list-stack" *ngIf="professores.length">
      <article class="list-item" *ngFor="let p of professores">
        <div>
          <h3>{{ p.nome }}</h3>
          <p class="muted" style="margin:0;max-width:62ch;line-height:1.45">{{ p.biografia || 'Sem biografia cadastrada.' }}</p>
          <div class="tag-row">
            <span class="status-chip" [class]="(p.aceitaOrientacao ? 'Sim' : 'Não') | statusTone">
              {{ p.aceitaOrientacao ? 'Aceita orientação' : 'Indisponível' }}
            </span>
            <span class="tag">{{ p.vagasDisponiveis }} vaga(s)</span>
          </div>
          <div class="tag-row" *ngIf="p.areas?.length">
            <span class="tag" *ngFor="let a of p.areas">{{ a }}</span>
          </div>
          <div class="tag-row" *ngIf="p.tecnologias?.length">
            <span class="tag" *ngFor="let t of p.tecnologias">{{ t }}</span>
          </div>
        </div>
      </article>
    </div>

    <div class="card-panel empty-state" *ngIf="!professores.length">
      <div class="icon"><mat-icon>school</mat-icon></div>
      <h3>Nenhum professor</h3>
      <p>Cadastre professores pelo módulo de usuários ou seed demo.</p>
    </div>
  `
})
export class ProfessoresComponent implements OnInit {
  professores: Professor[] = [];

  get isProfessor(): boolean {
    const p = this.auth.perfil();
    return p === 'Professor' || p === 'Admin';
  }

  constructor(private api: ApiService, public auth: AuthService) {}

  ngOnInit(): void {
    this.api.listarProfessores().subscribe(p => this.professores = p);
  }
}
