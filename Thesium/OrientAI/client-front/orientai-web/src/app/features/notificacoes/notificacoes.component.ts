import { Component, OnInit } from '@angular/core';
import { NgFor, NgIf } from '@angular/common';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { PageHeaderComponent } from '../../shared/page-header.component';
import { ApiService } from '../../core/api.service';
import { Notificacao } from '../../core/models';

@Component({
  selector: 'app-notificacoes',
  standalone: true,
  imports: [NgIf, NgFor, MatButtonModule, MatIconModule, PageHeaderComponent],
  template: `
    <app-page-header
      title="Central de notificações"
      subtitle="Avisos do ciclo: convites, propostas, match e alocações."
      [crumbs]="[{label:'Operação'},{label:'Notificações'}]">
    </app-page-header>

    <section class="card-panel" *ngIf="items.length">
      <div class="notif-row" *ngFor="let n of items" [class.unread]="!n.lida">
        <span class="notif-dot" aria-hidden="true"></span>
        <div style="flex:1;min-width:0">
          <strong>{{ n.titulo }}</strong>
          <p class="muted" style="margin:.25rem 0 .5rem;line-height:1.45">{{ n.mensagem }}</p>
          <button mat-stroked-button color="primary" *ngIf="!n.lida" type="button" (click)="lida(n)">
            Marcar como lida
          </button>
        </div>
      </div>
    </section>

    <div class="card-panel empty-state" *ngIf="!items.length">
      <div class="icon"><mat-icon>notifications_none</mat-icon></div>
      <h3>Caixa vazia</h3>
      <p>Quando houver convites ou decisões, elas aparecem aqui.</p>
    </div>
  `
})
export class NotificacoesComponent implements OnInit {
  items: Notificacao[] = [];
  constructor(private api: ApiService) {}
  ngOnInit(): void {
    this.api.listarNotificacoes().subscribe(n => this.items = n);
  }
  lida(n: Notificacao): void {
    this.api.marcarNotificacaoLida(n.id).subscribe(() => n.lida = true);
  }
}
