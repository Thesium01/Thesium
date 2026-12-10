import { Component, OnInit } from '@angular/core';
import { NgFor, NgIf } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatSelectModule } from '@angular/material/select';
import { MatSnackBar, MatSnackBarModule } from '@angular/material/snack-bar';
import { PageHeaderComponent } from '../../shared/page-header.component';
import { ApiService } from '../../core/api.service';

@Component({
  selector: 'app-config-ia',
  standalone: true,
  imports: [
    NgFor, NgIf, FormsModule, MatButtonModule, MatFormFieldModule, MatInputModule,
    MatSelectModule, MatSnackBarModule, PageHeaderComponent
  ],
  template: `
    <app-page-header title="Configuração da IA"
      subtitle="Pesos do match e modelo conversacional. Esta tela é interna — o chat vive na página de Match."
      [crumbs]="[{label:'Inteligência'},{label:'Config. IA'}]"></app-page-header>
    <form class="card-panel form-grid wide" (ngSubmit)="salvar()">
      <p class="muted" style="margin:0 0 .5rem">A soma dos pesos deve aproximar 1.0 (40/25/15/10/5/5 por padrão).</p>
      <mat-form-field appearance="outline" *ngFor="let k of keys">
        <mat-label>{{ k }}</mat-label>
        <input matInput type="number" step="0.01" [(ngModel)]="pesos[k]" [name]="k" />
      </mat-form-field>
      <mat-form-field appearance="outline">
        <mat-label>Modelo conversacional</mat-label>
        <mat-select [(ngModel)]="modelo" name="modelo">
          <mat-option *ngFor="let m of modelos" [value]="m">{{ m }}</mat-option>
        </mat-select>
      </mat-form-field>
      <p class="muted" *ngIf="instalados.length">Já na VPC: {{ instalados.join(', ') }}</p>
      <div class="form-actions">
        <button mat-flat-button color="primary" type="submit" [disabled]="salvando">
          {{ salvando ? 'Aplicando na AWS…' : 'Salvar e aplicar na AWS' }}
        </button>
      </div>
    </form>
  `
})
export class ConfigIaComponent implements OnInit {
  keys = ['tematica', 'tecnologias', 'area', 'experiencia', 'disponibilidade', 'balanceamento'];
  pesos: any = { tematica: 0.4, tecnologias: 0.25, area: 0.15, experiencia: 0.1, disponibilidade: 0.05, balanceamento: 0.05 };
  modelo = '';
  modelos: string[] = [];
  instalados: string[] = [];
  salvando = false;

  constructor(private api: ApiService, private snack: MatSnackBar) {}

  ngOnInit(): void {
    this.api.obterConfig('MatchPesos').subscribe({
      next: c => { try { this.pesos = JSON.parse(c.valorJson); } catch { /* keep defaults */ } },
      error: () => undefined
    });
    this.api.listarLlm().subscribe({
      next: cat => {
        this.instalados = cat.installed || [];
        this.modelos = Array.from(new Set([...(cat.allowed || []), ...this.instalados]));
        if (cat.active) this.modelo = cat.active;
      },
      error: () => {
        this.api.obterConfig('ChatModel').subscribe({
          next: c => { try { this.modelo = JSON.parse(c.valorJson).model || this.modelo; } catch { this.modelo = c.valorJson; } },
          error: () => undefined
        });
      }
    });
  }

  salvar(): void {
    this.salvando = true;
    this.api.salvarConfig({ chave: 'MatchPesos', valorJson: JSON.stringify(this.pesos), descricao: 'Pesos do match' }).subscribe({
      next: () => this.api.ativarLlm(this.modelo).subscribe({
        next: () => {
          this.salvando = false;
          this.snack.open('Pesos salvos e modelo conversacional aplicado na AWS', 'OK', { duration: 2800 });
        },
        error: e => {
          this.salvando = false;
          this.snack.open(e?.error?.erro || 'Falha ao aplicar o modelo', 'OK', { duration: 4000 });
        }
      }),
      error: e => {
        this.salvando = false;
        this.snack.open(e?.error?.erro || 'Erro', 'OK', { duration: 3000 });
      }
    });
  }
}
