import { Pipe, PipeTransform } from '@angular/core';

/** Maps domain status strings to chip CSS modifiers. */
@Pipe({ name: 'statusTone', standalone: true })
export class StatusTonePipe implements PipeTransform {
  transform(status: string | null | undefined): string {
    const s = (status || '').toLowerCase();
    if (['orientado', 'aprovada', 'confirmada', 'enviada', 'aceito', 'aceita', 'ativo', 'aberto', 'sim'].some(x => s.includes(x)))
      return 'ok';
    if (['pendente', 'emanalise', 'em análise', 'aguardando', 'rascunho'].some(x => s.replace(/\s/g, '').includes(x.replace(/\s/g, ''))))
      return 'warn';
    if (['rejeitad', 'cancelad', 'bloquead', 'recusad', 'inativo', 'encerrado', 'indispon', 'não', 'nao'].some(x => s.includes(x)))
      return 'danger';
    if (['substituid', 'arquivad'].some(x => s.includes(x)))
      return 'neutral';
    return 'info';
  }
}
