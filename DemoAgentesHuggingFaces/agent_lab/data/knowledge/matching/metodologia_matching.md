---
domain: matching
course_id: default
document_type: manual
version: 1
effective_from: 2026-01-01
source: metodologia_matching_v1.md
access_level: student
---

# Metodologia de Matching Aluno ↔ Orientador

## Visão geral

O matching é calculado em oito fases: normalização dos dados, aplicação das restrições
obrigatórias, recuperação de candidatos por similaridade semântica, cálculo de scores por
dimensão, re-ranqueamento, geração de explicação, validação e resultado.

Regras determinísticas ficam em código. O modelo de linguagem participa apenas da
interpretação e da explicação, nunca do cálculo do ranking nem da decisão de elegibilidade.

## Dimensões de compatibilidade

**Aderência temática.** Proximidade semântica entre o tema/proposta do grupo e as áreas de
pesquisa declaradas pelo professor. É a dimensão de maior peso.

**Compatibilidade técnica.** Proximidade entre as tecnologias previstas pelo grupo e as
tecnologias de domínio do professor, temperada pelo alinhamento de preferência técnica
declarada por ambos os lados.

**Aderência de negócio.** Proximidade entre o contexto de negócio do trabalho e os tipos de
projeto que o professor prefere orientar, temperada pelo alinhamento de preferência de
negócio.

**Compatibilidade metodológica.** Proximidade entre a metodologia pretendida pelo grupo e as
metodologias com que o professor trabalha.

**Interesses em comum.** Proximidade entre palavras-chave do grupo e interesses declarados
pelo professor.

**Área de pesquisa.** Interseção sobre união (índice de Jaccard) entre as áreas do grupo e as
áreas cadastradas do professor. Cálculo determinístico, sem embeddings.

**Experiência.** Combinação de anos de experiência e amplitude de áreas e tecnologias
cadastradas.

**Disponibilidade.** Derivada das vagas livres: zero vaga pontua zero; uma vaga pontua 0,40;
duas vagas pontuam 0,70; três ou mais pontuam 1,00.

**Balanceamento.** Derivado da carga atual: sem orientações pontua 1,00; uma orientação 0,80;
duas 0,60; três 0,40; quatro ou mais 0,20.

## Pesos

O perfil de pesos padrão mantém paridade com o cálculo do produto: aderência temática 0,40;
compatibilidade técnica 0,25; área de pesquisa 0,15; experiência 0,10; disponibilidade 0,05;
balanceamento 0,05. A soma dos pesos é sempre 1.

Existe também um perfil alternativo puramente semântico, em que disponibilidade e
balanceamento saem do score e são tratados apenas como restrição e re-ranqueamento.

## Preferência técnica versus preferência de negócio

Tecnologia e negócio são medidos separadamente, e não colapsados num único número. Um grupo
com forte inclinação de negócio e um professor com forte inclinação técnica podem ter alta
similaridade textual de tema e ainda assim ser um par ruim — a separação evita que uma única
similaridade esconda essa divergência.

## Re-ranqueamento

Após o score ponderado, aplicam-se ajustes de política: penalidade proporcional à carga atual
do professor, limitada a um teto; bônus quando o grupo declarou preferência por aquele
professor na proposta; e corte por score mínimo, para não recomendar pares irrelevantes.

## Critérios de desempate

Em caso de empate no score final, a ordem de desempate é: maior aderência temática; maior
compatibilidade técnica; maior balanceamento (menor carga atual); maior quantidade de vagas
livres. A regra existe para que o resultado seja reproduzível.

## Restrições obrigatórias

São verificadas antes de qualquer cálculo semântico e eliminam o candidato imediatamente:
professor inativo; professor não aceitando orientação; capacidade atingida; limite
institucional alcançado; professor com impedimento registrado; professor de outro curso
quando a política exige mesmo curso; grupo incompleto; grupo acima do máximo de integrantes;
grupo já com orientador; conflito de agenda.

## Alocação global

A alocação de todos os grupos é um problema de emparelhamento bipartido com capacidade,
resolvido pelo algoritmo Hungarian com expansão de vagas: um professor com capacidade 2 entra
na matriz como duas colunas independentes. O objetivo é maximizar o score total, não o score
de um grupo isolado.

## Glossário

**Elegibilidade.** Resultado da verificação das restrições obrigatórias. Binário.

**Score.** Número entre 0 e 1 que expressa compatibilidade. O produto persiste o valor
equivalente na escala de 0 a 100.

**Evidência.** Trecho de documento institucional recuperado, com fonte, seção e versão, que
fundamenta uma afirmação.

**Recomendação.** Par grupo↔professor ranqueado, com scores por dimensão e justificativa.

**Alocação.** Vínculo oficial entre grupo e orientador, existente somente após aprovação
humana registrada.
