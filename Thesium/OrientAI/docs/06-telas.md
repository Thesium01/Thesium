# OrientAI — Telas

## 1. Login
- **Objetivo:** autenticar e redirecionar por perfil.
- **Campos:** e-mail, senha.
- **Botões:** Entrar.
- **Validações:** e-mail válido; senha obrigatória.
- **Fluxo:** sucesso → Coordenador vai a `/coordenador`; demais a `/dashboard`.

## 2. Dashboard (Aluno/Professor)
- **Objetivo:** atalho para grupos, perfil e notificações.
- **Componentes:** saudação, cards de ação, contagem de não lidas.
- **Fluxo:** links para Grupos / Perfil / Configurações.

## 3. Dashboard Coordenador
- **Objetivo:** visão rápida da situação do período.
- **Componentes:** filtro de período (se houver), 4 KPIs, 2 gráficos (status dos grupos; faixas de score), lista curta de pendências.
- **Botões:** “Ver match” / “Abrir grupo” nas pendências.
- **Estética:** limpa, cards discretos, sem BI excessivo.

## 4. Professores
- **Objetivo:** listar orientadores (nome, vagas, áreas, tecnologias).
- **Fluxo:** Coordenador/Aluno consultam; Professor acessa “Meu perfil”.

## 5. Perfil Professor
- **Campos:** biografia, palavras-chave, vagas, aceita orientação, multi-select áreas e tecnologias.
- **Botões:** Salvar.
- **Validações:** vagas ≥ 0; ao menos uma área recomendada.

## 6. Alunos
- **Objetivo:** coordenador visualiza alunos (nome, matrícula, curso, turma).
- **Componentes:** lista Material simples.

## 7. Grupo (lista + detalhe)
- **Lista:** título, tema, status, orientador; Aluno cria grupo (título, tema, resumo, keywords).
- **Detalhe:** dados, membros, link para proposta e match (coord).
- **Botões:** Criar, Editar, Convidar membro, Ir para proposta/match.

## 8. Proposta
- **Campos:** título, problema, objetivo, resumo, área principal, preferência de professor, tecnologias.
- **Botões:** Salvar rascunho, Enviar.
- **Validações:** campos obrigatórios; envio só em rascunho.

## 9. Resultado do Match
- **Objetivo:** ranking de professores com score e notas parciais.
- **Botões:** Gerar, Aprovar, Rejeitar.
- **Fluxo:** gerar → revisar justificativa/notas → aprovar (alocação) ou rejeitar.

## 10. Configurações
- **Objetivo:** dados da conta (nome, e-mail, perfil) e atalho para perfil acadêmico.
- **Campos:** somente leitura + link para editar perfil aluno/professor.
