import { AfterViewChecked, Component, ElementRef, EventEmitter, Input, OnChanges, OnInit, Output, SimpleChanges, ViewChild } from '@angular/core';
import { NgFor, NgIf } from '@angular/common';
import { HttpClient } from '@angular/common/http';
import { FormsModule } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { firstValueFrom, of } from 'rxjs';
import { catchError } from 'rxjs/operators';
import { ApiService } from '../../core/api.service';
import { AuthService } from '../../core/auth.service';
import { environment } from '../../../environments/environment';

interface ChatAction {
  id: string;
  label: string;
  prompt: string;
  kind?: string;
}

interface ChatMsg {
  role: 'user' | 'bot';
  text: string;
  blocked?: boolean;
  degraded?: boolean;
  engine?: string;
  actions?: ChatAction[];
}

@Component({
  selector: 'app-match-chat',
  standalone: true,
  imports: [NgIf, NgFor, FormsModule, MatButtonModule, MatFormFieldModule, MatInputModule],
  template: `
    <section class="card-panel match-chat">
      <h2 class="section-title">Assistente do match</h2>
      <p class="muted match-chat-lead">{{ grupoId
        ? 'Leads, ranking e restrições deste grupo. Modelo e pesos ficam em Config. IA.'
        : 'Pergunte sobre grupos, temas, ranking ou restrições de matching.' }}</p>

      <div class="match-chat-thread" #thread>
        <div
          class="pendencia"
          *ngFor="let m of messages"
          [class.match-chat-blocked]="m.blocked">
          <strong>{{ m.role === 'user' ? 'Você' : 'Assistente' }}</strong>
          <span class="muted"> · {{ m.blocked ? 'indisponível' : (m.role === 'user' ? 'pergunta' : 'resposta') }}</span>
          <span class="muted" *ngIf="m.degraded"> · resultado degradado ({{ m.engine || 'heurística' }})</span>
          <p>{{ m.text }}</p>
          <div class="match-chat-msg-actions" *ngIf="m.actions?.length">
            <button
              mat-flat-button
              type="button"
              *ngFor="let a of m.actions"
              [color]="a.kind === 'confirm' ? 'primary' : a.kind === 'cancel' ? 'warn' : undefined"
              [disabled]="enviando"
              (click)="enviar(a.prompt)">{{ a.label }}</button>
          </div>
        </div>
        <div class="pendencia" *ngIf="enviando">
          <strong>Assistente</strong>
          <span class="muted"> · consultando</span>
          <p class="muted">Consultando o ranking…</p>
        </div>
      </div>

      <div class="tag-row" *ngIf="suggestions.length">
        <button
          mat-stroked-button
          type="button"
          *ngFor="let s of suggestions"
          [disabled]="enviando"
          (click)="enviar(s.prompt)">{{ s.label }}</button>
      </div>

      <form class="toolbar-row match-chat-composer" (ngSubmit)="enviar()">
        <mat-form-field appearance="outline" class="match-chat-field" subscriptSizing="dynamic">
          <mat-label>{{ placeholder }}</mat-label>
          <textarea matInput rows="2" [(ngModel)]="rascunho" name="msg" [disabled]="enviando"></textarea>
        </mat-form-field>
        <button
          mat-stroked-button
          type="submit"
          [disabled]="enviando || !rascunho.trim()">
          {{ enviando ? 'Enviando…' : 'Enviar' }}
        </button>
      </form>

      <div class="match-chat-steps" *ngIf="simulatedRender && steps.length">
        <h2 class="section-title">Como chegou nesta resposta</h2>
        <div class="pendencia" *ngFor="let step of steps">
          <strong>{{ step.label }}</strong>
          <p class="muted">{{ step.detail }}</p>
        </div>
      </div>
    </section>
  `
})
export class MatchChatComponent implements OnInit, OnChanges, AfterViewChecked {
  @Input() grupoId = '';
  @Input() grupoTitulo = '';
  @Output() chatAction = new EventEmitter<{ refreshGroupId?: string; refreshGroups?: boolean }>();
  @ViewChild('thread') private thread?: ElementRef<HTMLElement>;

  simulatedRender = environment.simulatedChatRender !== false;
  sidecarUrl = environment.chatSidecarUrl || 'http://127.0.0.1:8765';
  sessionId?: string;
  rascunho = '';
  enviando = false;
  messages: ChatMsg[] = [];
  suggestions: { id?: string; label: string; prompt: string }[] = [];
  steps: { label: string; detail: string }[] = [];
  private stickToBottom = true;

  constructor(private api: ApiService, private http: HttpClient, private auth: AuthService) {}

  get placeholder(): string {
    return this.grupoTitulo
      ? `Pergunte sobre o match de “${this.grupoTitulo}”`
      : this.grupoId
        ? 'Pergunte sobre o ranking, leads ou restrições deste grupo'
        : 'Pergunte sobre grupos, ranking ou regras de TCC';
  }

  ngOnChanges(changes: SimpleChanges): void {
    if (!changes['grupoTitulo'] || this.messages.length !== 1 || this.messages[0].role !== 'bot') return;
    this.messages[0].text = this.welcomeText();
  }

  private welcomeText(): string {
    if (this.grupoTitulo) {
      return `Posso ranquear leads e explicar o match de “${this.grupoTitulo}”.`;
    }
    if (this.grupoId) {
      return 'Posso ranquear leads e explicar o match deste grupo.';
    }
    return 'Escolha um grupo acima ou pergunte sobre temas, ranking e restrições de matching.';
  }

  ngOnInit(): void {
    this.suggestions = this.grupoId
      ? [
          { id: 'rank', label: 'Ver ranking', prompt: 'Me mostra o ranking atual deste grupo.' },
          { id: 'generate', label: 'Gerar / refinar', prompt: 'Gere o ranking deste grupo.' },
          { id: 'explain', label: 'Explicar ranking', prompt: 'Por que esses professores foram recomendados para este grupo?' },
          { id: 'weights', label: 'Critérios', prompt: 'Quais são os pesos e critérios do match?' }
        ]
      : [
          { id: 'unassigned', label: 'Grupos sem orientador', prompt: 'Quais grupos estão sem orientador?' },
          { id: 'pending', label: 'Rankings salvos', prompt: 'Quais rankings já foram gerados?' },
          { id: 'generate', label: 'Gerar ranking', prompt: 'Gere o ranking do grupo que ainda está em análise.' },
          { id: 'slots', label: 'Professores com vaga', prompt: 'Quais professores ainda têm vaga para orientar?' }
        ];
    this.messages.push({ role: 'bot', text: this.welcomeText() });
    this.api.chatStatus().subscribe({
      next: s => {
        if (typeof s.simulatedRender === 'boolean') this.simulatedRender = s.simulatedRender;
        const url = String(s.agentLabBaseUrl || '');
        if (!s.enabled && /^https?:\/\/(127\.0\.0\.1|localhost)(:\d+)?\b/.test(url)) {
          this.sidecarUrl = url;
        }
      },
      error: () => undefined
    });
  }

  ngAfterViewChecked(): void {
    if (!this.stickToBottom || !this.thread) return;
    this.thread.nativeElement.scrollTop = this.thread.nativeElement.scrollHeight;
    this.stickToBottom = false;
  }

  enviar(texto?: string): void {
    const raw = (texto || this.rascunho || '').trim();
    if (!raw || this.enviando) return;
    this.rascunho = '';
    this.messages.push({ role: 'user', text: raw });
    this.stickToBottom = true;
    const message = this.grupoId
      ? `No grupo ${this.grupoTitulo || this.grupoId} (id ${this.grupoId}): ${raw}`
      : raw;
    this.enviando = true;
    void this.postTurn(message)
      .then(data => {
        this.enviando = false;
        this.stickToBottom = true;
        if (!data) {
          this.messages.push({
            role: 'bot',
            text: 'Assistente indisponível no momento. Tente de novo em instantes.',
            blocked: true
          });
          return;
        }
        this.sessionId = data.sessionId;
        if (data.suggestions?.length && !this.grupoId) {
          this.suggestions = data.suggestions.filter((item: { id?: string }) => item.id !== 'leads').slice(0, 4);
        }
        if ((data.intent === 'RUN_GROUP_MATCHING' || data.intent === 'SHOW_RANKING') && this.grupoId) {
          this.ensureApproveChip();
        }
        this.steps = this.simulatedRender ? (data.presentation?.steps || []) : [];
        this.messages.push({
          role: 'bot',
          text: data.answer || data.erro || '(sem texto)',
          blocked: !!data.blocked,
          degraded: !!data.degraded,
          engine: data.engine,
          actions: data.ui?.actions || []
        });
        if (data.ui?.refreshGroupId || data.ui?.refreshGroups) {
          this.chatAction.emit({
            refreshGroupId: data.ui.refreshGroupId,
            refreshGroups: !!data.ui.refreshGroups
          });
        }
      })
      .catch(err => {
        this.enviando = false;
        this.stickToBottom = true;
        const detalhe = err?.error?.erro || err?.error?.detail || 'Não foi possível falar com o assistente.';
        this.messages.push({ role: 'bot', text: detalhe, blocked: true });
      });
  }

  private ensureApproveChip(): void {
    if (this.suggestions.some(item => item.id === 'approve-first')) return;
    this.suggestions = [
      ...this.suggestions.slice(0, 3),
      { id: 'approve-first', label: 'Aprovar o 1º', prompt: 'Aprove o primeiro do ranking' }
    ];
  }

  private chatBody(message: string) {
    return {
      message,
      sessionId: this.sessionId,
      groupId: this.grupoId || undefined,
      groupTitle: this.grupoTitulo || undefined
    };
  }

  private async postTurn(message: string): Promise<any> {
    const body = this.chatBody(message);
    const streamed = await this.readStream(`${environment.apiUrl}/chat/mensagens/stream`, body);
    if (streamed) return streamed;
    try {
      return await firstValueFrom(this.api.chatMensagem(body));
    } catch (err: any) {
      if (err?.status === 501 || err?.status === 0 || err?.status === 404) {
        const sidecar = await this.readStream(`${this.sidecarUrl}/v1/chat/turn/stream`, body);
        if (sidecar) return sidecar;
        return firstValueFrom(
          this.http.post<any>(`${this.sidecarUrl}/v1/chat/turn`, body).pipe(catchError(() => of(null)))
        );
      }
      throw err;
    }
  }

  private async readStream(url: string, body: Record<string, unknown>): Promise<any | null> {
    const token = this.auth.token();
    try {
      const response = await fetch(url, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          ...(token ? { Authorization: `Bearer ${token}` } : {})
        },
        body: JSON.stringify(body)
      });
      if (!response.ok || !response.body) return null;
      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = '';
      let donePayload: any = null;
      while (true) {
        const chunk = await reader.read();
        if (chunk.done) break;
        buffer += decoder.decode(chunk.value, { stream: true });
        const parts = buffer.split('\n\n');
        buffer = parts.pop() || '';
        for (const block of parts) {
          const event = /event:\s*(\w+)/.exec(block)?.[1];
          const dataLine = block.split('\n').find(line => line.startsWith('data:'));
          if (!dataLine) continue;
          try {
            const data = JSON.parse(dataLine.slice(5).trim());
            if (event === 'done') donePayload = data;
          } catch {
            continue;
          }
        }
      }
      return donePayload;
    } catch {
      return null;
    }
  }
}
