import { Component, EventEmitter, Input, Output } from '@angular/core';
import { NgFor, NgIf } from '@angular/common';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatProgressSpinnerModule } from '@angular/material/progress-spinner';

export interface DataColumn {
  key: string;
  label: string;
  sortable?: boolean;
}

@Component({
  selector: 'app-data-table',
  standalone: true,
  imports: [NgIf, NgFor, MatButtonModule, MatIconModule, MatProgressSpinnerModule],
  template: `
    <div class="card-panel" style="padding:0;overflow:hidden">
      <div *ngIf="loading" style="display:flex;justify-content:center;padding:2.5rem">
        <mat-spinner diameter="36"></mat-spinner>
      </div>

      <div class="empty-state" *ngIf="!loading && !rows.length">
        <div class="icon"><mat-icon>inbox</mat-icon></div>
        <h3>Nada por aqui</h3>
        <p>{{ emptyText }}</p>
      </div>

      <div class="table-wrap" *ngIf="!loading && rows.length">
        <table class="data">
          <thead>
            <tr>
              <th *ngFor="let c of columns" (click)="c.sortable !== false && sort.emit(c.key)">{{ c.label }}</th>
              <th *ngIf="showActions" style="width:1%;white-space:nowrap">Ações</th>
            </tr>
          </thead>
          <tbody>
            <tr *ngFor="let row of rows">
              <td *ngFor="let c of columns">{{ cell(row, c.key) }}</td>
              <td *ngIf="showActions" style="white-space:nowrap">
                <button mat-button type="button" color="primary" (click)="edit.emit(row)">Editar</button>
                <button mat-button type="button" (click)="toggle.emit(row)">Ativar/Desativar</button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <div class="toolbar-row" *ngIf="!loading && total > pageSize"
           style="margin:0;padding:0.65rem 1rem;justify-content:flex-end;border-top:1px solid var(--oa-border)">
        <button mat-button type="button" [disabled]="page <= 1" (click)="pageChange.emit(page - 1)">Anterior</button>
        <span class="muted">Página {{ page }} · {{ total }} itens</span>
        <button mat-button type="button" [disabled]="page * pageSize >= total" (click)="pageChange.emit(page + 1)">Próxima</button>
      </div>
    </div>
  `
})
export class DataTableComponent {
  @Input() columns: DataColumn[] = [];
  @Input() rows: any[] = [];
  @Input() loading = false;
  @Input() emptyText = 'Nenhum registro encontrado.';
  @Input() page = 1;
  @Input() pageSize = 25;
  @Input() total = 0;
  @Input() showActions = true;
  @Output() sort = new EventEmitter<string>();
  @Output() pageChange = new EventEmitter<number>();
  @Output() edit = new EventEmitter<any>();
  @Output() toggle = new EventEmitter<any>();

  cell(row: any, key: string): string {
    const v = key.split('.').reduce((acc: any, k: string) => acc?.[k], row);
    if (typeof v === 'boolean') return v ? 'Sim' : 'Não';
    return v === null || v === undefined || v === '' ? '—' : String(v);
  }
}
