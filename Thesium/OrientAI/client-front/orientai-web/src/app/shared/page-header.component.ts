import { Component, Input } from '@angular/core';
import { NgFor, NgIf } from '@angular/common';
import { RouterLink } from '@angular/router';

@Component({
  selector: 'app-page-header',
  standalone: true,
  imports: [NgIf, NgFor, RouterLink],
  template: `
    <nav class="breadcrumb" *ngIf="crumbs?.length" aria-label="Breadcrumb">
      <ng-container *ngFor="let c of crumbs; let last = last; let i = index">
        <a *ngIf="c.path && !last" [routerLink]="c.path">{{ c.label }}</a>
        <span *ngIf="!c.path || last" [attr.aria-current]="last ? 'page' : null">{{ c.label }}</span>
        <span class="sep" *ngIf="!last">/</span>
      </ng-container>
    </nav>
    <div class="page-header">
      <div>
        <h1>{{ title }}</h1>
        <p class="sub" *ngIf="subtitle">{{ subtitle }}</p>
      </div>
      <div class="actions"><ng-content /></div>
    </div>
  `
})
export class PageHeaderComponent {
  @Input() title = '';
  @Input() subtitle = '';
  @Input() crumbs: { label: string; path?: string }[] = [];
}
