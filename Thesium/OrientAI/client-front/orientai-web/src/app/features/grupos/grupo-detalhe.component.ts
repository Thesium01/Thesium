import { Component, OnInit } from '@angular/core';
import { NgFor, NgIf } from '@angular/common';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatSnackBar, MatSnackBarModule } from '@angular/material/snack-bar';
import { ApiService } from '../../core/api.service';
import { AuthService } from '../../core/auth.service';
import { Grupo, Membro } from '../../core/models';
import { PageHeaderComponent } from '../../shared/page-header.component';
import { StatusTonePipe } from '../../shared/status-tone.pipe';

@Component({
  selector: 'app-grupo-detalhe',
  standalone: true,
  imports: [
    NgIf, NgFor, RouterLink, MatButtonModule, MatIconModule, MatSnackBarModule,
    PageHeaderComponent, StatusTonePipe
  ],
  template: `
    <ng-container *ngIf="grupo as g">
      <app-page-header
        [title]="g.titulo"
        [subtitle]="g.tema"
        [crumbs]="[{label:'Ciclo TCC', path:'/grupos'},{label:'Grupos', path:'/grupos'},{label:g.titulo}]">
        <a mat-stroked-button [routerLink]="['/grupos', g.id, 'proposta']">Proposta</a>
        <a mat-flat-button color="primary" *ngIf="isCoord" [routerLink]="['/matches', g.id]">Resultado do match</a>
      </app-page-header>

      <section class="card-panel" style="margin-bottom:1rem">
        <div style="display:flex;gap:.5rem;flex-wrap:wrap;align-items:center;margin-bottom:.75rem">
          <span class="status-chip" [class]="g.status | statusTone">{{ g.status }}</span>
          <span class="tag" *ngIf="g.palavrasChave">{{ g.palavrasChave }}</span>
        </div>
        <p style="margin:0;line-height:1.5">{{ g.resumo }}</p>
      </section>

      <section class="card-panel" *ngIf="meuConvitePendente" style="margin-bottom:1rem;border-color:color-mix(in srgb, var(--oa-warn) 35%, var(--oa-border))">
        <h2 class="section-title">Convite pendente</h2>
        <p class="muted" style="margin:0 0 .85rem">Você foi convidado para este grupo. Aceite para participar do ciclo.</p>
        <div class="form-actions">
          <button mat-flat-button color="primary" type="button" (click)="aceitar()">Aceitar</button>
          <button mat-stroked-button color="warn" type="button" (click)="recusar()">Recusar</button>
        </div>
      </section>

      <section class="card-panel">
        <h2 class="section-title">Membros</h2>
        <div *ngFor="let m of membros" class="pendencia" style="display:flex;justify-content:space-between;gap:1rem;flex-wrap:wrap;align-items:center">
          <div>
            <strong>{{ m.nome }}</strong>
            <span class="muted"> · {{ m.email }}</span>
            <div class="tag-row">
              <span class="tag" *ngIf="m.ehLider">Líder</span>
              <span class="status-chip" [class]="m.statusConvite | statusTone">{{ m.statusConvite }}</span>
            </div>
          </div>
        </div>
        <div class="empty-state" *ngIf="!membros.length" style="padding:1.5rem">
          <p>Nenhum membro listado.</p>
        </div>
      </section>
    </ng-container>
  `
})
export class GrupoDetalheComponent implements OnInit {
  grupoId = '';
  grupo: Grupo | null = null;
  membros: Membro[] = [];
  meuConvitePendente = false;

  get isCoord(): boolean {
    const p = this.auth.perfil();
    return p === 'Coordenador' || p === 'Admin';
  }

  constructor(
    private route: ActivatedRoute,
    private api: ApiService,
    public auth: AuthService,
    private snack: MatSnackBar
  ) {}

  ngOnInit(): void {
    this.grupoId = this.route.snapshot.paramMap.get('id')!;
    this.api.obterGrupo(this.grupoId).subscribe(g => this.grupo = g);
    this.carregarMembros();
  }

  carregarMembros(): void {
    this.api.listarMembros(this.grupoId).subscribe(m => {
      this.membros = m;
      const email = this.auth.session()?.email?.toLowerCase();
      this.meuConvitePendente = !!email && m.some(
        x => x.email.toLowerCase() === email && x.statusConvite === 'Pendente'
      );
    });
  }

  aceitar(): void {
    this.api.aceitarConvite(this.grupoId).subscribe({
      next: () => { this.snack.open('Convite aceito', 'OK', { duration: 2500 }); this.carregarMembros(); },
      error: e => this.snack.open(e?.error?.erro || 'Falha ao aceitar', 'OK', { duration: 3000 })
    });
  }

  recusar(): void {
    this.api.recusarConvite(this.grupoId).subscribe({
      next: () => { this.snack.open('Convite recusado', 'OK', { duration: 2500 }); this.carregarMembros(); },
      error: e => this.snack.open(e?.error?.erro || 'Falha ao recusar', 'OK', { duration: 3000 })
    });
  }
}
