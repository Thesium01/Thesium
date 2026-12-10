import { Injectable, signal, effect } from '@angular/core';

@Injectable({ providedIn: 'root' })
export class ThemeService {
  readonly dark = signal(localStorage.getItem('orientai.theme') === 'dark');

  constructor() {
    effect(() => {
      const dark = this.dark();
      document.body.classList.toggle('theme-dark', dark);
      localStorage.setItem('orientai.theme', dark ? 'dark' : 'light');
    });
  }

  toggle(): void {
    this.dark.update(v => !v);
  }
}
