import { Component, OnInit } from '@angular/core';
import { NgFor, NgIf, DecimalPipe } from '@angular/common';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatSnackBar, MatSnackBarModule } from '@angular/material/snack-bar';
import { PageHeaderComponent } from '../../shared/page-header.component';
import { ApiService } from '../../core/api.service';
import { Grupo, NotasParciais, SugestaoMatch } from '../../core/models';
import { StatusTonePipe } from '../../shared/status-tone.pipe';
import { MatchChatComponent } from './match-chat.component';

@Component({
  selector: 'app-matches',
  standalone: true,
  imports: [
    NgIf, NgFor, RouterLink, MatButtonModule, MatIconModule, MatSnackBarModule,
    PageHeaderComponent, StatusTonePipe, DecimalPipe, MatchChatComponent
  ],
  template: `
    <ng-container *ngIf="!grupoId; else detalhe">
      <app-page-header
        title="Match"
        subtitle="Escolha um grupo para gerar ranking ou revisar sugestões."
        [crumbs]="[{label:'Ciclo TCC'},{label:'Match'}]">
      </app-page-header>

      <div class="list-stack" *ngIf="grupos.length">
        <a class="list-item interactive" *ngFor="let g of grupos" [routerLink]="['/matches', g.id]">
          <div>
            <h3>{{ g.titulo }}</h3>
            <p class="muted" style="margin:0">{{ g.tema }}</p>
            <div style="margin-top:.5rem">
              <span class="status-chip" [class]="g.status | statusTone">{{ g.status }}</span>
            </div>
          </div>
          <mat-icon class="muted">chevron_right</mat-icon>
        </a>
      </div>
      <div class="card-panel empty-state" *ngIf="!grupos.length">
        <div class="icon"><mat-icon>auto_awesome</mat-icon></div>
        <h3>Sem grupos</h3>
        <p>Não há grupos disponíveis para matching.</p>
      </div>

      <app-match-chat (chatAction)="onChatAction($event)" />
    </ng-container>

    <ng-template #detalhe>
      <app-page-header
        title="Resultado do Match"
        subtitle="Ranking ponderado com notas parciais e justificativa."
        [crumbs]="[{label:'Ciclo TCC'},{label:'Match', path:'/match-hub'},{label:'Ranking'}]">
        <a mat-button [routerLink]="['/grupos', grupoId]">Grupo</a>
        <a mat-button routerLink="/match-hub">Hub</a>
        <button mat-flat-button color="primary" (click)="gerar()" [disabled]="loading">
          {{ loading ? 'Gerando…' : 'Gerar / reprocessar' }}
        </button>
      </app-page-header>

      <div class="list-stack" *ngIf="sugestoes.length">
        <article class="list-item" *ngFor="let s of sugestoes">
          <div style="flex:1;min-width:0">
            <div style="display:flex;gap:.65rem;flex-wrap:wrap;align-items:center;margin-bottom:.35rem">
              <h3 style="margin:0">#{{ s.ranking }} · {{ s.professorNome }}</h3>
              <span class="status-chip" [class]="s.status | statusTone">{{ s.status }}</span>
            </div>
            <div class="score-ring">{{ s.score | number:'1.0-1' }} <small>/ 100</small></div>
            <p class="muted" style="margin:.55rem 0 0;line-height:1.45">{{ s.justificativaIa }}</p>
            <div class="match-score-grid" *ngIf="parseNotas(s) as n">
              <div><span class="muted">Temática</span><strong>{{ n.tematica }}</strong></div>
              <div><span class="muted">Tecnologias</span><strong>{{ n.tecnologias }}</strong></div>
              <div><span class="muted">Área</span><strong>{{ n.area }}</strong></div>
              <div><span class="muted">Experiência</span><strong>{{ n.experiencia }}</strong></div>
              <div><span class="muted">Disponibilidade</span><strong>{{ n.disponibilidade }}</strong></div>
              <div><span class="muted">Balanceamento</span><strong>{{ n.balanceamento }}</strong></div>
            </div>
          </div>
          <div class="actions" *ngIf="s.status === 'Pendente'">
            <button mat-stroked-button color="warn" type="button" (click)="rejeitar(s)">Rejeitar</button>
            <button mat-flat-button color="primary" type="button" (click)="aprovar(s)">Aprovar</button>
          </div>
        </article>
      </div>

      <div class="card-panel empty-state" *ngIf="!sugestoes.length && !loading">
        <div class="icon"><mat-icon>psychology</mat-icon></div>
        <h3>Nenhuma sugestão</h3>
        <p>Gere o match para este grupo e compare os professores ranqueados.</p>
      </div>

      <app-match-chat [grupoId]="grupoId" [grupoTitulo]="grupoTitulo" (chatAction)="onChatAction($event)" />
    </ng-template>
  `
})
export class MatchesComponent implements OnInit {
  grupoId = '';
  grupoTitulo = '';
  grupos: Grupo[] = [];
  sugestoes: SugestaoMatch[] = [];
  loading = false;

  constructor(private route: ActivatedRoute, private api: ApiService, private snack: MatSnackBar) {}

  ngOnInit(): void {
    this.grupoId = this.route.snapshot.paramMap.get('grupoId') || '';
    if (this.grupoId) this.carregar();
    else this.api.listarGrupos().subscribe(g => this.grupos = g);
  }

  onChatAction(event: { refreshGroupId?: string; refreshGroups?: boolean }): void {
    if (this.grupoId && event.refreshGroupId === this.grupoId) {
      this.carregar();
    }
    if (!this.grupoId && event.refreshGroups) {
      this.api.listarGrupos().subscribe(g => this.grupos = g);
    }
  }

  carregar(): void {
    this.api.obterGrupo(this.grupoId).subscribe({
      next: g => { this.grupoTitulo = g.titulo || ''; },
      error: () => undefined
    });
    this.api.listarSugestoes(this.grupoId).subscribe(s => this.sugestoes = s);
  }

  gerar(): void {
    this.loading = true;
    this.api.gerarMatch(this.grupoId).subscribe({
      next: s => {
        this.sugestoes = s;
        this.loading = false;
        this.snack.open('Sugestões geradas', 'OK', { duration: 2500 });
      },
      error: e => {
        this.loading = false;
        this.api.listarSugestoes(this.grupoId).subscribe({
          next: s => { this.sugestoes = s; },
          error: () => undefined
        });
        const detalhe = e?.error?.erro || (e?.status === 401
          ? 'Sessão expirada. Entre novamente.'
          : 'Falha ao gerar match');
        this.snack.open(detalhe, 'OK', { duration: 3500 });
      }
    });
  }

  aprovar(s: SugestaoMatch): void {
    this.api.aprovar(s.id).subscribe({
      next: () => { this.snack.open('Alocação confirmada', 'OK', { duration: 2500 }); this.carregar(); },
      error: e => this.snack.open(e?.error?.erro || 'Falha ao aprovar', 'OK', { duration: 3000 })
    });
  }

  rejeitar(s: SugestaoMatch): void {
    this.api.rejeitar(s.id).subscribe({
      next: () => { this.snack.open('Sugestão rejeitada', 'OK', { duration: 2500 }); this.carregar(); },
      error: e => this.snack.open(e?.error?.erro || 'Falha ao rejeitar', 'OK', { duration: 3000 })
    });
  }

  parseNotas(s: SugestaoMatch): NotasParciais | null {
    if (!s.notasParciaisJson) return null;
    try { return JSON.parse(s.notasParciaisJson) as NotasParciais; }
    catch { return null; }
  }
}
