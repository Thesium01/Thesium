import { Component, OnInit } from '@angular/core';
import { NgFor, NgIf, DatePipe } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatSelectModule } from '@angular/material/select';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { ApiService } from '../../core/api.service';
import { AuthService } from '../../core/auth.service';
import { AreaPesquisa, Proposta, Tecnologia } from '../../core/models';
import { PageHeaderComponent } from '../../shared/page-header.component';
import { StatusTonePipe } from '../../shared/status-tone.pipe';

@Component({
  selector: 'app-proposta',
  standalone: true,
  imports: [
    NgIf, NgFor, FormsModule, RouterLink, MatFormFieldModule, MatInputModule, MatSelectModule,
    MatButtonModule, MatIconModule, DatePipe, PageHeaderComponent, StatusTonePipe
  ],
  template: `
    <app-page-header
      title="Proposta"
      subtitle="Formalize o trabalho do grupo para apoiar o match."
      [crumbs]="[{label:'Ciclo TCC', path:'/grupos'},{label:'Grupo', path:'/grupos/' + grupoId},{label:'Proposta'}]">
      <a mat-stroked-button [routerLink]="['/grupos', grupoId]">Voltar ao grupo</a>
    </app-page-header>

    <section class="card-panel" *ngIf="atual as p" style="margin-bottom:1rem">
      <div style="display:flex;gap:.5rem;flex-wrap:wrap;align-items:center;margin-bottom:.5rem">
        <span class="status-chip" [class]="p.status | statusTone">{{ p.status }}</span>
        <span class="tag">versão {{ p.versao }}</span>
      </div>
      <strong>{{ p.titulo }}</strong>
      <p class="muted" style="margin:.35rem 0 0">{{ p.areaPrincipalNome }}</p>
    </section>

    <form class="card-panel form-grid wide" *ngIf="isAluno" (ngSubmit)="salvar()">
      <mat-form-field appearance="outline"><mat-label>Título</mat-label>
        <input matInput [(ngModel)]="form.titulo" name="titulo" required /></mat-form-field>
      <mat-form-field appearance="outline"><mat-label>Problema</mat-label>
        <textarea matInput rows="3" [(ngModel)]="form.problema" name="problema" required></textarea></mat-form-field>
      <mat-form-field appearance="outline"><mat-label>Objetivos</mat-label>
        <textarea matInput rows="3" [(ngModel)]="form.objetivo" name="objetivo" required></textarea></mat-form-field>
      <mat-form-field appearance="outline"><mat-label>Resumo</mat-label>
        <textarea matInput rows="3" [(ngModel)]="form.resumo" name="resumo" required></textarea></mat-form-field>
      <mat-form-field appearance="outline"><mat-label>Área principal</mat-label>
        <mat-select [(ngModel)]="form.areaPrincipalId" name="area" required>
          <mat-option *ngFor="let a of areas" [value]="a.id">{{ a.nome }}</mat-option>
        </mat-select>
      </mat-form-field>
      <mat-form-field appearance="outline"><mat-label>Tecnologias</mat-label>
        <mat-select [(ngModel)]="form.tecnologiaIds" name="techs" multiple>
          <mat-option *ngFor="let t of tecnologias" [value]="t.id">{{ t.nome }}</mat-option>
        </mat-select>
      </mat-form-field>
      <div class="form-actions">
        <button mat-stroked-button type="submit">Salvar rascunho</button>
        <button mat-flat-button color="primary" type="button" *ngIf="atual?.id" (click)="enviar()">Enviar</button>
      </div>
      <p class="alert ok" *ngIf="mensagem">{{ mensagem }}</p>
    </form>

    <section class="card-panel" *ngIf="atual?.id" style="margin-top:1rem">
      <h2 class="section-title">Comentários / pareceres</h2>
      <div *ngFor="let c of comentarios" class="pendencia">
        <strong>{{ c.autorNome || 'Usuário' }}</strong>
        <span class="muted"> · {{ c.criadoEm | date:'short' }}</span>
        <p style="margin:.35rem 0 0;line-height:1.45">{{ c.texto }}</p>
      </div>
      <div class="empty-state" *ngIf="!comentarios.length" style="padding:1.25rem">
        <p>Nenhum comentário ainda.</p>
      </div>
      <div class="toolbar-row" style="margin-top:.75rem;align-items:flex-start">
        <mat-form-field appearance="outline" style="flex:1">
          <mat-label>Novo comentário</mat-label>
          <textarea matInput rows="2" [(ngModel)]="novoComentario" name="comentario"></textarea>
        </mat-form-field>
        <button mat-stroked-button type="button" [disabled]="!novoComentario.trim()" (click)="comentar()">Enviar</button>
      </div>
    </section>

    <section class="card-panel" *ngIf="atual?.id" style="margin-top:1rem">
      <h2 class="section-title">Documentos</h2>
      <div *ngFor="let d of documentos" class="pendencia" style="display:flex;gap:.5rem;align-items:center">
        <mat-icon class="muted" style="font-size:1.1rem;width:1.1rem;height:1.1rem">attach_file</mat-icon>
        <div>
          <strong>{{ d.nomeArquivo || d.nome }}</strong>
          <span class="muted" *ngIf="d.criadoEm"> · {{ d.criadoEm | date:'short' }}</span>
        </div>
      </div>
      <div class="empty-state" *ngIf="!documentos.length" style="padding:1.25rem">
        <p>Nenhum documento anexado.</p>
      </div>
    </section>
  `
})
export class PropostaComponent implements OnInit {
  grupoId = '';
  atual: Proposta | null = null;
  areas: AreaPesquisa[] = [];
  tecnologias: Tecnologia[] = [];
  comentarios: any[] = [];
  documentos: any[] = [];
  novoComentario = '';
  mensagem = '';
  form = {
    titulo: '',
    problema: '',
    objetivo: '',
    resumo: '',
    areaPrincipalId: '',
    tecnologiaIds: [] as string[]
  };

  get isAluno(): boolean {
    const p = this.auth.perfil();
    return p === 'Aluno' || p === 'Admin';
  }

  constructor(private route: ActivatedRoute, private api: ApiService, public auth: AuthService) {}

  ngOnInit(): void {
    this.grupoId = this.route.snapshot.paramMap.get('id')!;
    this.api.listarAreas().subscribe(a => this.areas = a);
    this.api.listarTecnologias().subscribe(t => this.tecnologias = t);
    this.api.listarPropostas(this.grupoId).subscribe(list => {
      this.atual = list[0] ?? null;
      if (this.atual) {
        this.form.titulo = this.atual.titulo;
        this.form.problema = this.atual.problema;
        this.form.objetivo = this.atual.objetivo;
        this.form.resumo = this.atual.resumo;
        this.form.areaPrincipalId = this.atual.areaPrincipalId;
        this.carregarExtras();
        setTimeout(() => {
          this.form.tecnologiaIds = this.tecnologias
            .filter(t => this.atual!.tecnologias.includes(t.nome))
            .map(t => t.id);
        }, 250);
      }
    });
  }

  carregarExtras(): void {
    if (!this.atual?.id) return;
    this.api.listarComentarios(this.atual.id).subscribe({ next: c => this.comentarios = c, error: () => this.comentarios = [] });
    this.api.listarDocumentos(this.atual.id).subscribe({ next: d => this.documentos = d, error: () => this.documentos = [] });
  }

  salvar(): void {
    if (this.atual?.id && this.atual.status === 'Rascunho') {
      this.api.atualizarProposta(this.atual.id, this.form).subscribe({
        next: p => { this.atual = p; this.mensagem = 'Rascunho atualizado.'; },
        error: err => this.mensagem = err?.error?.erro || 'Falha ao salvar.'
      });
    } else {
      this.api.criarProposta({ grupoId: this.grupoId, ...this.form }).subscribe({
        next: p => { this.atual = p; this.mensagem = 'Proposta criada.'; this.carregarExtras(); },
        error: err => this.mensagem = err?.error?.erro || 'Falha ao criar.'
      });
    }
  }

  enviar(): void {
    if (!this.atual?.id) return;
    this.api.enviarProposta(this.atual.id).subscribe({
      next: p => { this.atual = p; this.mensagem = 'Proposta enviada.'; },
      error: err => this.mensagem = err?.error?.erro || 'Falha ao enviar.'
    });
  }

  comentar(): void {
    if (!this.atual?.id || !this.novoComentario.trim()) return;
    this.api.adicionarComentario(this.atual.id, this.novoComentario.trim()).subscribe({
      next: () => { this.novoComentario = ''; this.carregarExtras(); },
      error: err => this.mensagem = err?.error?.erro || 'Falha ao comentar.'
    });
  }
}
