---
domain: coordination
course_id: default
document_type: policy
version: 2
effective_from: 2026-01-01
source: politica_alocacao_v2.md
access_level: coordination
---

# Política de Alocação de Orientadores

## Princípio geral

A inteligência artificial **sugere**; a coordenação **decide**. Nenhuma alocação é efetivada
sem aprovação humana registrada, contendo o par grupo↔professor, o responsável pela decisão e
a justificativa.

## Ordem de verificação

A alocação obedece a esta ordem, sem exceção:

1. restrições obrigatórias verificadas por código (atividade, aceite, capacidade, limite
   institucional, vínculo com o curso, completude do grupo, impedimentos, conflito de
   agenda);
2. recuperação de candidatos semanticamente próximos ao tema;
3. cálculo de scores por dimensão;
4. re-ranqueamento com políticas de carga e preferência;
5. explicação em linguagem natural;
6. validação automática do resultado;
7. decisão humana.

Similaridade semântica nunca substitui restrição obrigatória. Um professor com altíssima
aderência temática mas sem vaga é inelegível, ponto.

## Critérios de priorização

Quando a capacidade total é menor que a demanda de grupos, a coordenação prioriza:

1. grupos com proposta submetida e completa;
2. grupos em período regular de conclusão;
3. grupos cuja melhor alternativa de orientador seja significativamente superior às demais,
   para não desperdiçar pares de alta aderência;
4. balanceamento de carga entre orientadores.

## Balanceamento de carga

A política penaliza a concentração de orientações em poucos professores. Cada orientação já
em andamento reduz levemente o score do professor no re-ranqueamento, até um limite. O
objetivo é distribuir a carga sem prejudicar materialmente a qualidade do par.

## Alocação global versus recomendação individual

A recomendação individual responde "quais professores são melhores para este grupo". A
alocação global responde "como alocar todos os grupos considerando todos os professores" e é
resolvida por otimização de grafo bipartido com capacidade.

O resultado global pode diferir do melhor par individual: um grupo pode receber sua segunda
melhor opção para que o conjunto todo fique melhor alocado. Esse comportamento é esperado e
deve ser explicado aos envolvidos.

## Exceções de capacidade

A alocação acima do limite institucional é permitida somente com aprovação explícita da
coordenação e justificativa registrada. O sistema sinaliza o excesso, mas não o autoriza por
conta própria.

## Auditoria

Toda decisão é registrada com: identificação do ator, papel, ação, entidade afetada,
timestamp, scores utilizados, pesos vigentes, documentos recuperados e versões de modelo,
prompt, política e algoritmo. O registro permite reproduzir e contestar qualquer
recomendação.

## Revisão de critérios

Os pesos das dimensões de compatibilidade são configuração, não código. Alterações de peso
exigem registro de versão e reavaliação contra o conjunto de casos de avaliação antes de
entrar em vigor.
