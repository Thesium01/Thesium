export interface AuthResponse {
  usuarioId: string;
  nome: string;
  email: string;
  perfil: string;
  token: string;
}

export interface Professor {
  id: string;
  usuarioId: string;
  nome: string;
  biografia?: string | null;
  palavrasChave?: string | null;
  vagasDisponiveis: number;
  aceitaOrientacao: boolean;
  areas: string[];
  tecnologias: string[];
}

export interface Aluno {
  id: string;
  usuarioId: string;
  nome: string;
  email: string;
  matricula?: string | null;
  curso?: string | null;
  turma?: string | null;
}

export interface Grupo {
  id: string;
  titulo: string;
  tema: string;
  resumo: string;
  palavrasChave?: string | null;
  status: string;
  orientadorId?: string | null;
  periodoId?: string | null;
}

export interface Membro {
  alunoId: string;
  nome: string;
  email: string;
  ehLider: boolean;
  statusConvite: string;
}

export interface Proposta {
  id: string;
  grupoTccId: string;
  titulo: string;
  problema: string;
  objetivo: string;
  resumo: string;
  areaPrincipalId: string;
  areaPrincipalNome: string;
  preferenciaProfessorId?: string | null;
  status: string;
  versao: number;
  tecnologias: string[];
}

export interface SugestaoMatch {
  id: string;
  grupoTccId: string;
  professorId: string;
  professorNome: string;
  score: number;
  ranking: number;
  justificativaIa: string;
  status: string;
  notasParciaisJson?: string | null;
}

export interface NotasParciais {
  tematica: number;
  tecnologias: number;
  area: number;
  experiencia: number;
  disponibilidade: number;
  balanceamento: number;
}

export interface AreaPesquisa {
  id: string;
  nome: string;
  descricao?: string | null;
}

export interface Tecnologia {
  id: string;
  nome: string;
  categoria?: string | null;
}

export interface Periodo {
  id: string;
  nome: string;
  status: string;
  dataInicio: string;
  dataFim?: string | null;
}

export interface KpiItem {
  chave: string;
  rotulo: string;
  valor: number;
}

export interface SerieItem {
  rotulo: string;
  valor: number;
}

export interface PendenciaItem {
  tipo: string;
  titulo: string;
  descricao: string;
  grupoId?: string | null;
  referenciaId?: string | null;
}

export interface DashboardCoordenador {
  kpis: KpiItem[];
  distribuicaoStatus: SerieItem[];
  faixasCompatibilidade: SerieItem[];
  pendencias: PendenciaItem[];
  periodoId?: string | null;
  periodoNome?: string | null;
}

export interface Notificacao {
  id: string;
  titulo: string;
  mensagem: string;
  tipo: string;
  lida: boolean;
  referenciaTipo?: string | null;
  referenciaId?: string | null;
  criadoEm: string;
}
