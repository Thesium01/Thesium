import { Injectable } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { environment } from '../../environments/environment';
import {
  Aluno, AreaPesquisa, DashboardCoordenador, Grupo, Membro, Notificacao,
  Periodo, Professor, Proposta, SugestaoMatch, Tecnologia
} from './models';

@Injectable({ providedIn: 'root' })
export class ApiService {
  private readonly base = environment.apiUrl;
  constructor(private http: HttpClient) {}

  listarGrupos() { return this.http.get<Grupo[]>(`${this.base}/grupos`); }
  obterGrupo(id: string) { return this.http.get<Grupo>(`${this.base}/grupos/${id}`); }
  criarGrupo(body: any) { return this.http.post<Grupo>(`${this.base}/grupos`, body); }
  atualizarGrupo(id: string, body: any) { return this.http.put<Grupo>(`${this.base}/grupos/${id}`, body); }
  listarMembros(grupoId: string) { return this.http.get<Membro[]>(`${this.base}/grupos/${grupoId}/membros`); }
  adicionarMembro(grupoId: string, alunoId: string) { return this.http.post(`${this.base}/grupos/${grupoId}/membros`, { alunoId }); }
  aceitarConvite(grupoId: string) { return this.http.post(`${this.base}/grupos/${grupoId}/convites/aceitar`, {}); }
  recusarConvite(grupoId: string) { return this.http.post(`${this.base}/grupos/${grupoId}/convites/recusar`, {}); }

  listarProfessores() { return this.http.get<Professor[]>(`${this.base}/professores`); }
  obterProfessor(id: string) { return this.http.get<Professor>(`${this.base}/professores/${id}`); }
  meuPerfilProfessor() { return this.http.get<Professor>(`${this.base}/professores/me`); }
  atualizarPerfilProfessor(body: any) { return this.http.put<Professor>(`${this.base}/professores/me/perfil`, body); }

  listarAlunos() { return this.http.get<Aluno[]>(`${this.base}/alunos`); }
  meuPerfilAluno() { return this.http.get<Aluno>(`${this.base}/alunos/me`); }
  atualizarPerfilAluno(body: any) { return this.http.put<Aluno>(`${this.base}/alunos/me/perfil`, body); }
  importarAlunosCsv(csv: string) {
    return this.http.post<string>(`${this.base}/admin/alunos/importar-csv`, { csv });
  }

  listarPropostas(grupoId: string) { return this.http.get<Proposta[]>(`${this.base}/propostas/grupo/${grupoId}`); }
  criarProposta(body: any) { return this.http.post<Proposta>(`${this.base}/propostas`, body); }
  atualizarProposta(id: string, body: any) { return this.http.put<Proposta>(`${this.base}/propostas/${id}`, body); }
  enviarProposta(id: string) { return this.http.post<Proposta>(`${this.base}/propostas/${id}/enviar`, {}); }
  listarComentarios(propostaId: string) { return this.http.get<any[]>(`${this.base}/propostas/${propostaId}/comentarios`); }
  adicionarComentario(propostaId: string, texto: string) { return this.http.post(`${this.base}/propostas/${propostaId}/comentarios`, { texto }); }
  listarDocumentos(propostaId: string) { return this.http.get<any[]>(`${this.base}/propostas/${propostaId}/documentos`); }

  listarSugestoes(grupoId: string) { return this.http.get<SugestaoMatch[]>(`${this.base}/matches/grupos/${grupoId}`); }
  gerarMatch(grupoId: string, topN = 5) { return this.http.post<SugestaoMatch[]>(`${this.base}/matches/grupos/${grupoId}/gerar`, { topN }); }
  aprovar(sugestaoId: string, observacao?: string) { return this.http.post(`${this.base}/matches/${sugestaoId}/aprovar`, { observacao }); }
  rejeitar(sugestaoId: string, observacao?: string) { return this.http.post(`${this.base}/matches/${sugestaoId}/rejeitar`, { observacao }); }

  dashboardCoordenador(periodoId?: string) {
    const q = periodoId ? `?periodoId=${periodoId}` : '';
    return this.http.get<DashboardCoordenador>(`${this.base}/dashboard/coordenador${q}`);
  }
  dashboardMe() { return this.http.get<any>(`${this.base}/dashboard/me`); }

  listarNotificacoes() { return this.http.get<Notificacao[]>(`${this.base}/notificacoes`); }
  marcarNotificacaoLida(id: string) { return this.http.post(`${this.base}/notificacoes/${id}/lida`, {}); }

  listarAreas() { return this.http.get<AreaPesquisa[]>(`${this.base}/areas-pesquisa`); }
  listarTecnologias() { return this.http.get<Tecnologia[]>(`${this.base}/tecnologias`); }
  listarPeriodos() { return this.http.get<Periodo[]>(`${this.base}/periodos`); }

  // Admin ERP
  listarUsuarios(page = 1, search = '') {
    let params = new HttpParams().set('page', page).set('pageSize', 25);
    if (search) params = params.set('search', search);
    return this.http.get<any>(`${this.base}/usuarios`, { params });
  }
  criarUsuario(body: any) { return this.http.post(`${this.base}/usuarios`, body); }
  atualizarUsuario(id: string, body: any) { return this.http.put(`${this.base}/usuarios/${id}`, body); }
  acaoUsuario(id: string, acao: string) { return this.http.post(`${this.base}/usuarios/${id}/acao`, { acao }); }

  listarCursos() { return this.http.get<any[]>(`${this.base}/cursos`); }
  salvarCurso(body: any, id?: string) {
    return id ? this.http.put(`${this.base}/cursos/${id}`, body) : this.http.post(`${this.base}/cursos`, body);
  }
  alternarCurso(id: string, ativar: boolean) {
    return this.http.post(`${this.base}/cursos/${id}/${ativar ? 'ativar' : 'desativar'}`, {});
  }

  listarTurmas(cursoId?: string) {
    const params = cursoId ? new HttpParams().set('cursoId', cursoId) : undefined;
    return this.http.get<any[]>(`${this.base}/turmas`, { params });
  }
  salvarTurma(body: any, id?: string) {
    return id ? this.http.put(`${this.base}/turmas/${id}`, body) : this.http.post(`${this.base}/turmas`, body);
  }
  alternarTurma(id: string, ativar: boolean) {
    return this.http.post(`${this.base}/turmas/${id}/${ativar ? 'ativar' : 'desativar'}`, {});
  }

  listarLinhas() { return this.http.get<any[]>(`${this.base}/linhas-pesquisa`); }
  salvarLinha(body: any, id?: string) {
    return id ? this.http.put(`${this.base}/linhas-pesquisa/${id}`, body) : this.http.post(`${this.base}/linhas-pesquisa`, body);
  }
  alternarLinha(id: string, ativar: boolean) {
    return this.http.post(`${this.base}/linhas-pesquisa/${id}/${ativar ? 'ativar' : 'desativar'}`, {});
  }

  salvarPeriodo(body: any, id?: string) {
    return id ? this.http.put(`${this.base}/periodos/${id}`, body) : this.http.post(`${this.base}/periodos`, body);
  }
  encerrarPeriodo(id: string) { return this.http.post(`${this.base}/periodos/${id}/encerrar`, {}); }

  salvarArea(body: any, id?: string) {
    return id ? this.http.put(`${this.base}/admin/areas/${id}`, body) : this.http.post(`${this.base}/admin/areas`, body);
  }
  alternarArea(id: string, ativar: boolean) {
    return this.http.post(`${this.base}/admin/areas/${id}/${ativar ? 'ativar' : 'desativar'}`, {});
  }
  salvarTech(body: any, id?: string) {
    return id ? this.http.put(`${this.base}/admin/tecnologias/${id}`, body) : this.http.post(`${this.base}/admin/tecnologias`, body);
  }
  alternarTech(id: string, ativar: boolean) {
    return this.http.post(`${this.base}/admin/tecnologias/${id}/${ativar ? 'ativar' : 'desativar'}`, {});
  }

  obterConfig(chave: string) { return this.http.get<any>(`${this.base}/admin/config/${chave}`); }
  salvarConfig(body: any) { return this.http.put(`${this.base}/admin/config`, body); }
  chatStatus() { return this.http.get<any>(`${this.base}/chat/status`); }
  chatMensagem(body: { message: string; sessionId?: string; mode?: string; groupId?: string; groupTitle?: string }) {
    return this.http.post<any>(`${this.base}/chat/mensagens`, body);
  }
  listarLlm() { return this.http.get<any>(`${this.base}/admin/llm`); }
  ativarLlm(name: string) { return this.http.post<any>(`${this.base}/admin/llm`, { name, applyOnAws: true }); }
  listarAuditoria(page = 1) { return this.http.get<any>(`${this.base}/admin/auditoria`, { params: { page, pageSize: 25 } }); }
  listarEmails(page = 1) { return this.http.get<any>(`${this.base}/admin/emails`, { params: { page, pageSize: 25 } }); }

  alterarSenha(senhaAtual: string, novaSenha: string) {
    return this.http.post(`${this.base}/auth/alterar-senha`, { senhaAtual, novaSenha });
  }
  recuperarSenha(email: string) { return this.http.post(`${this.base}/auth/recuperar-senha`, { email }); }
  redefinirSenha(token: string, novaSenha: string) {
    return this.http.post(`${this.base}/auth/redefinir-senha`, { token, novaSenha });
  }
}
