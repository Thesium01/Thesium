import { Component, OnInit } from '@angular/core';
import { PageHeaderComponent } from '../../shared/page-header.component';
import { DataTableComponent } from '../../shared/data-table.component';
import { ApiService } from '../../core/api.service';

@Component({
  selector: 'app-auditoria',
  standalone: true,
  imports: [PageHeaderComponent, DataTableComponent],
  template: `
    <app-page-header title="Auditoria" subtitle="Histórico de ações do sistema"
      [crumbs]="[{label:'Operação'},{label:'Auditoria'}]"></app-page-header>
    <app-data-table [columns]="cols" [rows]="rows" [loading]="loading" [page]="page" [total]="total"
      [showActions]="false" (pageChange)="page=$event; carregar()"></app-data-table>
  `
})
export class AuditoriaComponent implements OnInit {
  cols = [
    { key: 'criadoEm', label: 'Data' },
    { key: 'acao', label: 'Ação' },
    { key: 'entidade', label: 'Entidade' },
    { key: 'entidadeId', label: 'Id' },
    { key: 'detalhes', label: 'Detalhes' }
  ];
  rows: any[] = [];
  loading = false;
  page = 1;
  total = 0;
  constructor(private api: ApiService) {}
  ngOnInit(): void { this.carregar(); }
  carregar(): void {
    this.loading = true;
    this.api.listarAuditoria(this.page).subscribe({
      next: r => { this.rows = r.items || []; this.total = r.total || 0; this.loading = false; },
      error: () => this.loading = false
    });
  }
}
