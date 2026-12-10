# OrientAI — Catálogo da API REST

Base: `/api` · Auth: `Authorization: Bearer {jwt}` · Content-Type: `application/json`

Erros de validação/negócio: **400** `{ "erro": "...", "erros": ["..."] }` · Não autenticado: **401** · Sem permissão: **403**.

---

## `/auth`

| Método | Rota | Auth | Request | Response 200 | Validações |
|--------|------|------|---------|--------------|------------|
| POST | `/auth/login` | Público | `{ email, senha }` | `{ token, usuarioId, nome, email, perfil }` | E-mail obrigatório; senha obrigatória |
| POST | `/auth/register` | Público | `{ nome, email, senha, perfil }` | Idem login | Nome ≥ 3; e-mail válido único; senha ≥ 6; perfil Aluno/Professor/Coordenador |

---

## `/professores`

| Método | Rota | Auth | Request | Response | Validações |
|--------|------|------|---------|----------|------------|
| GET | `/professores` | Autenticado | — | `ProfessorDto[]` | — |
| GET | `/professores/{id}` | Autenticado | — | `ProfessorDto` | Id existente |
| GET | `/professores/me` | Professor | — | `ProfessorDto` | Perfil professor |
| PUT | `/professores/me/perfil` | Professor | `{ biografia, palavrasChave, vagasDisponiveis, aceitaOrientacao, areaIds[], tecnologiaIds[] }` | `ProfessorDto` | Vagas ≥ 0; áreas/techs válidas |

---

## `/alunos`

| Método | Rota | Auth | Request | Response | Validações |
|--------|------|------|---------|----------|------------|
| GET | `/alunos` | Coordenador | — | `AlunoDto[]` | — |
| GET | `/alunos/{id}` | Autenticado | — | `AlunoDto` | Id existente |
| GET | `/alunos/me` | Aluno | — | `AlunoDto` | — |
| PUT | `/alunos/me/perfil` | Aluno | `{ matricula, curso, turma }` | `AlunoDto` | Campos ≤ 100 |

---

## `/grupos`

| Método | Rota | Auth | Request | Response | Validações |
|--------|------|------|---------|----------|------------|
| GET | `/grupos` | Autenticado | — | `GrupoDto[]` | — |
| GET | `/grupos/{id}` | Autenticado | — | `GrupoDto` | Id existente |
| POST | `/grupos` | Aluno | `{ titulo, tema, resumo, palavrasChave? }` | `GrupoDto` 200 | Título/tema/resumo obrigatórios |
| PUT | `/grupos/{id}` | Aluno (líder) | `{ titulo, tema, resumo, palavrasChave? }` | `GrupoDto` | Grupo sem orientador |
| POST | `/grupos/{id}/membros` | Aluno (líder) | `{ alunoId }` | 200 | Aluno existente; não duplicado |
| GET | `/grupos/{id}/membros` | Autenticado | — | `MembroDto[]` | — |

---

## `/propostas`

| Método | Rota | Auth | Request | Response | Validações |
|--------|------|------|---------|----------|------------|
| GET | `/propostas/grupo/{grupoId}` | Autenticado | — | `PropostaDto[]` | — |
| GET | `/propostas/{id}` | Autenticado | — | `PropostaDto` | — |
| POST | `/propostas` | Aluno | `{ grupoId, titulo, problema, objetivo, resumo, areaPrincipalId, preferenciaProfessorId?, tecnologiaIds[] }` | `PropostaDto` | Campos obrigatórios; área válida |
| PUT | `/propostas/{id}` | Aluno | Idem (sem grupoId) | `PropostaDto` | Status rascunho |
| POST | `/propostas/{id}/enviar` | Aluno | — | `PropostaDto` | Status rascunho |

---

## `/matches` (módulo match)

| Método | Rota | Auth | Request | Response | Validações |
|--------|------|------|---------|----------|------------|
| POST | `/matches/grupos/{grupoId}/gerar` | Coordenador | `{ topN? }` | `SugestaoMatchDto[]` | TopN 1–10; grupo sem orientador; há elegíveis |
| GET | `/matches/grupos/{grupoId}` | Autenticado | — | `SugestaoMatchDto[]` | — |
| POST | `/matches/{sugestaoId}/aprovar` | Coordenador | `{ observacao? }` | 200 | Pendente; professor elegível |
| POST | `/matches/{sugestaoId}/rejeitar` | Coordenador | `{ observacao? }` | 200 | Pendente |

`SugestaoMatchDto`: `{ id, grupoTccId, professorId, professorNome, score, ranking, justificativaIa, status, notasParciaisJson }`

---

## `/dashboard`

| Método | Rota | Auth | Request | Response | Validações |
|--------|------|------|---------|----------|------------|
| GET | `/dashboard/coordenador` | Coordenador | `?periodoId=` opcional | `DashboardCoordenadorDto` | — |

DTO: KPIs (grupos sem orientador, professores com vagas, média score pendente, alocações no período), `distribuicaoStatus[]`, `faixasCompatibilidade[]`, `pendencias[]`.

---

## `/notificacoes`

| Método | Rota | Auth | Request | Response | Validações |
|--------|------|------|---------|----------|------------|
| GET | `/notificacoes` | Autenticado | — | `NotificacaoDto[]` | — |
| POST | `/notificacoes/{id}/lida` | Autenticado | — | 200 | Pertence ao usuário |

---

## Auxiliares

| Método | Rota | Auth | Response |
|--------|------|------|----------|
| GET | `/areas-pesquisa` | Autenticado | `AreaDto[]` |
| GET | `/tecnologias` | Autenticado | `TecnologiaDto[]` |
| GET | `/periodos` | Autenticado | `PeriodoDto[]` |
