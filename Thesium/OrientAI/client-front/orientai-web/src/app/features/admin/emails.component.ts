import { Component, OnInit } from '@angular/core';
import { PageHeaderComponent } from '../../shared/page-header.component';
import { DataTableComponent } from '../../shared/data-table.component';
import { ApiService } from '../../core/api.service';

@Component({
  selector: 'app-emails',
  standalone: true,
  imports: [PageHeaderComponent, DataTableComponent],
  template: `
    <app-page-header title="E-mails" subtitle="Fila de e-mails transacionais (outbox)"
      [crumbs]="[{label:'Operação'},{label:'E-mails'}]"></app-page-header>
    <app-data-table [columns]="cols" [rows]="rows" [loading]="loading" [page]="page" [total]="total"
      [showActions]="false" (pageChange)="page=$event; carregar()"></app-data-table>
  `
})
export class EmailsComponent implements OnInit {
  cols = [
    { key: 'destinatario', label: 'Destinatário' },
    { key: 'assunto', label: 'Assunto' },
    { key: 'status', label: 'Status' },
    { key: 'criadoEm', label: 'Criado' }
  ];
  rows: any[] = [];
  loading = false;
  page = 1;
  total = 0;
  constructor(private api: ApiService) {}
  ngOnInit(): void { this.carregar(); }
  carregar(): void {
    this.loading = true;
    this.api.listarEmails(this.page).subscribe({
      next: r => { this.rows = r.items || []; this.total = r.total || 0; this.loading = false; },
      error: () => this.loading = false
    });
  }
}
