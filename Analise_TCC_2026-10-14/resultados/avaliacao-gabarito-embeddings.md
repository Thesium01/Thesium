# Avaliação dos embeddings contra o gabarito da base

Execução: 2026-11-16T22:53:31-03:00. 60 propostas × 36 professores.

Nota = média dos cossenos (cortados em 0–1) de tema, tecnologia e experiência, igual ao ranking do OrientAI.
Gabarito tirado dos metadados da base: 2 = cobre a área principal com nível 4–5; 1 = generalista na área principal ou cobre área secundária; 0 = demais.
Em média, cada proposta tem 3.0 professores nível 2 e 1.1 nível 1.
Intervalos entre colchetes: IC 95% por bootstrap sobre as propostas.

## Faixa das notas (0–100)

| Configuração | Mín | Média | Máx | Média mesma área | Média outra área | Cossenos < 0 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| nomic-embed-text (sem prefixo, como no artigo) | 50.9 | 63.5 | 88.9 | 73.2 | 62.3 | 0 |
| nomic-embed-text (search_query/search_document) | 54.7 | 65.7 | 85.4 | 73.2 | 64.8 | 0 |
| jina-embeddings-v5-text-small (retrieval.query/passage) | 9.0 | 25.9 | 76.8 | 46.9 | 23.2 | 0 |
| voyage-4-lite (query/document) | 16.8 | 33.9 | 70.0 | 49.8 | 31.9 | 0 |

## Qualidade do ranking (independe da escala)

| Configuração | AUC | Separação (d de Cohen) | NDCG@5 | NDCG@10 | MRR | P@1 | P@3 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| nomic-embed-text (sem prefixo, como no artigo) | 0.919 [0.889; 0.944] | 2.94 [2.53; 3.38] | 0.768 [0.706; 0.824] | 0.820 [0.769; 0.865] | 0.912 [0.851; 0.967] | 0.93 [0.87; 0.98] | 0.72 [0.66; 0.79] |
| nomic-embed-text (search_query/search_document) | 0.918 [0.886; 0.945] | 3.00 [2.58; 3.45] | 0.779 [0.723; 0.833] | 0.832 [0.784; 0.877] | 0.936 [0.889; 0.975] | 0.95 [0.88; 1.00] | 0.73 [0.67; 0.79] |
| jina-embeddings-v5-text-small (retrieval.query/passage) | 0.964 [0.950; 0.976] | 4.45 [3.84; 5.09] | 0.876 [0.840; 0.909] | 0.911 [0.882; 0.937] | 0.975 [0.942; 1.000] | 1.00 [1.00; 1.00] | 0.82 [0.77; 0.88] |
| voyage-4-lite (query/document) | 0.966 [0.954; 0.978] | 4.07 [3.55; 4.63] | 0.871 [0.832; 0.907] | 0.922 [0.896; 0.945] | 0.975 [0.942; 1.000] | 1.00 [1.00; 1.00] | 0.83 [0.77; 0.88] |

AUC: chance de um professor da mesma área ficar acima de um de outra área na mesma proposta.
d de Cohen: distância entre as notas da mesma área e de outra área, medida em desvios-padrão do próprio modelo.
MRR: inverso da posição do primeiro professor nível 2. P@k: fração da mesma área entre os k primeiros.

## Só o componente de tema

| Configuração | AUC | d de Cohen | NDCG@5 | MRR | P@1 |
| --- | ---: | ---: | ---: | ---: | ---: |
| nomic-embed-text (sem prefixo, como no artigo) | 0.904 | 2.290 | 0.735 | 0.844 | 0.850 |
| nomic-embed-text (search_query/search_document) | 0.905 | 2.375 | 0.735 | 0.836 | 0.850 |
| jina-embeddings-v5-text-small (retrieval.query/passage) | 0.989 | 4.363 | 0.933 | 0.972 | 1.000 |
| voyage-4-lite (query/document) | 0.982 | 3.791 | 0.901 | 0.956 | 0.950 |

## Comparações pareadas (diferença média, IC 95%)

**auc**

- nomic_sem_prefixo - voyage: -0.048 [-0.070; -0.029] — significativa
- nomic_com_prefixo - nomic_sem_prefixo: -0.001 [-0.007; +0.005] — não significativa
- nomic_com_prefixo - voyage: -0.049 [-0.072; -0.028] — significativa
- jina - nomic_sem_prefixo: +0.045 [+0.027; +0.067] — significativa
- jina - nomic_com_prefixo: +0.046 [+0.027; +0.068] — significativa
- jina - voyage: -0.003 [-0.009; +0.003] — não significativa

**cohen_d**

- nomic_sem_prefixo - voyage: -1.131 [-1.399; -0.872] — significativa
- nomic_com_prefixo - nomic_sem_prefixo: +0.057 [+0.006; +0.109] — significativa
- nomic_com_prefixo - voyage: -1.074 [-1.346; -0.815] — significativa
- jina - nomic_sem_prefixo: +1.507 [+1.202; +1.817] — significativa
- jina - nomic_com_prefixo: +1.450 [+1.151; +1.757] — significativa
- jina - voyage: +0.376 [+0.225; +0.541] — significativa

**ndcg_5**

- nomic_sem_prefixo - voyage: -0.103 [-0.154; -0.059] — significativa
- nomic_com_prefixo - nomic_sem_prefixo: +0.012 [-0.009; +0.034] — não significativa
- nomic_com_prefixo - voyage: -0.092 [-0.133; -0.054] — significativa
- jina - nomic_sem_prefixo: +0.108 [+0.069; +0.154] — significativa
- jina - nomic_com_prefixo: +0.096 [+0.062; +0.133] — significativa
- jina - voyage: +0.005 [-0.012; +0.022] — não significativa

**mrr**

- nomic_sem_prefixo - voyage: -0.062 [-0.115; -0.019] — significativa
- nomic_com_prefixo - nomic_sem_prefixo: +0.024 [-0.010; +0.062] — não significativa
- nomic_com_prefixo - voyage: -0.039 [-0.078; -0.008] — significativa
- jina - nomic_sem_prefixo: +0.062 [+0.019; +0.115] — significativa
- jina - nomic_com_prefixo: +0.039 [+0.008; +0.078] — significativa
- jina - voyage: +0.000 [+0.000; +0.000] — não significativa

## Trio do artigo (PR001)

| Configuração | Helena | Joana | Marina | Queda em z (Helena − Marina) | Top 3 |
| --- | ---: | ---: | ---: | ---: | --- |
| nomic-embed-text (sem prefixo, como no artigo) | 82.3 (z +3.29, 1º) | 69.1 (z +0.86, 7º) | 64.2 (z -0.04, 18º) | 3.33 | Helena Duarte, Letícia Prado, Cecília Ramos |
| nomic-embed-text (search_query/search_document) | 79.7 (z +3.52, 1º) | 69.1 (z +0.83, 6º) | 64.6 (z -0.31, 22º) | 3.83 | Helena Duarte, Letícia Prado, Cecília Ramos |
| jina-embeddings-v5-text-small (retrieval.query/passage) | 65.2 (z +4.06, 1º) | 43.4 (z +1.61, 2º) | 25.2 (z -0.42, 21º) | 4.48 | Helena Duarte, Joana Peixoto, Letícia Prado |
| voyage-4-lite (query/document) | 65.9 (z +4.21, 1º) | 52.3 (z +2.07, 2º) | 37.0 (z -0.36, 23º) | 4.57 | Helena Duarte, Joana Peixoto, Letícia Prado |

z = quantos desvios-padrão a nota está acima da média daquela proposta nos 36 professores do mesmo modelo.

## Custo desta execução

| Configuração | Dimensão | Tokens | Tempo (s) | USD |
| --- | ---: | ---: | ---: | ---: |
| nomic-embed-text (sem prefixo, como no artigo) | 768 | 53705 | 220.4 | 0.000000 |
| nomic-embed-text (search_query/search_document) | 768 | 54857 | 218.8 | 0.000000 |
| jina-embeddings-v5-text-small (retrieval.query/passage) | 1024 | 40689 | 7.9 | 0.002034 |
| voyage-4-lite (query/document) | 1024 | 39825 | 33.8 | 0.000797 |
