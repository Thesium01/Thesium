# Resultados da avaliação dos modelos de embedding — Thesium/OrientAI

Comparação de três modelos de embedding na recomendação de orientadores de TCC:

- **nomic-embed-text** (Ollama, local, uso geral) — chamado de "Ollama" nas tabelas do artigo;
- **voyage-4-lite** (Voyage AI, voltado à recuperação) — "Voyage";
- **jina-embeddings-v5-text-small** (Jina AI, voltado à recuperação) — "Jina".

## Resumo

- **Ordem:** nos três modelos, a professora da mesma subárea ficou em 1º, a da mesma área em outra subárea no meio e a de outra área por último.
- **Voyage e Jina são mais acurados que o nomic-embed-text**, com diferença estatisticamente significativa em todas as medidas (AUC, NDCG@5, MRR e separação).
- **Voyage e Jina empatam na qualidade do ranking** (AUC 0,966 × 0,964; NDCG@5 0,871 × 0,876; MRR 0,975 × 0,975). As diferenças entre eles não são significativas.
- **O Jina separa mais os grupos**: 4,45 contra 4,07 desvios-padrão, uma diferença de +0,38 com IC 95% de 0,23 a 0,54.
- **A nota absoluta não se compara entre modelos.** O nomic dá notas mais altas a todos (média de 62,3 até para professores de outra área), porque cada modelo trabalha em uma faixa própria de cosseno. A comparação justa usa desvios-padrão ou métricas de ranking.
- **Os prefixos do nomic** (`search_query:` / `search_document:`) mudam quase nada: só a separação melhora, de 2,94 para 3,00.

## Como a nota é calculada

Nota = média dos cossenos de **tema**, **tecnologia** e **experiência**, cada um limitado ao intervalo de 0 a 1, × 100. É o mesmo cálculo do ranking do OrientAI (`EmbeddingMatchingService`).

Modo de chamada de cada modelo:

| Modelo | Consulta (proposta) | Documento (professor) | Dimensão |
| --- | --- | --- | ---: |
| nomic-embed-text | sem prefixo (como no artigo) ou `search_query:` | sem prefixo ou `search_document:` | 768 |
| voyage-4-lite | `input_type = query` | `input_type = document` | 1024 |
| jina-embeddings-v5-text-small | `task = retrieval.query` | `task = retrieval.passage` | 1024 |

---

## Etapa 1 — Uma proposta e três professoras (28/10/2026)

Proposta **T001/PR001/G001**, "Recuperação semântica de orientadores de TCC" (família IA, PLN e recomendação).

| Grau de aderência | Professora | Perfil |
| --- | --- | --- |
| Mesma subárea (cenário S01) | Helena Duarte | busca textual, recomendação por conteúdo, PLN em português |
| Mesma área, outra subárea (S05) | Joana Peixoto | IA e PLN, mineração de opinião e classificação textual |
| Outra área (S12) | Marina Seixas | jogos, interação imersiva, renderização |

### Tabela 3 — Notas de 0 a 100

| Grau | Professora | Ollama | Voyage | Jina |
| --- | --- | ---: | ---: | ---: |
| Mesma subárea | Helena Duarte | 82,32 | 65,85 | 65,29 |
| Mesma área, outra subárea | Joana Peixoto | 69,09 | 52,32 | 43,33 |
| Outra área | Marina Seixas | 64,21 | 37,02 | 25,20 |
| **Queda (Helena − Marina)** | — | **18,11** | **28,83** | **40,09** |

### Intervalos entre os graus (pontos)

| Intervalo | Ollama | Voyage | Jina |
| --- | ---: | ---: | ---: |
| Helena − Joana | 13,23 | 13,53 | 21,96 |
| Joana − Marina | 4,88 | 15,30 | 18,13 |

No nomic, a professora do meio (Joana) fica perto da de outra área: apenas 4,88 pontos acima de Marina.

### A mesma queda medida em desvios-padrão

z = quantos desvios-padrão a nota está acima da média dos 36 professores para essa proposta, no mesmo modelo.

| Modelo | Helena | Joana | Marina | Queda em z | Top 3 do ranking |
| --- | --- | --- | --- | ---: | --- |
| nomic (sem prefixo) | 82,3 (z +3,29, 1º) | 69,1 (z +0,86, **7º**) | 64,2 (z −0,04, 18º) | 3,33 | Helena, Letícia Prado, Cecília Ramos |
| nomic (com prefixo) | 79,7 (z +3,52, 1º) | 69,1 (z +0,83, 6º) | 64,6 (z −0,31, 22º) | 3,83 | Helena, Letícia Prado, Cecília Ramos |
| Voyage | 65,9 (z +4,21, 1º) | 52,3 (z +2,07, 2º) | 37,0 (z −0,36, 23º) | **4,57** | Helena, Joana, Letícia Prado |
| Jina | 65,2 (z +4,06, 1º) | 43,4 (z +1,61, 2º) | 25,2 (z −0,42, 21º) | 4,48 | Helena, Joana, Letícia Prado |

Em pontos, o Jina parece separar mais que o dobro do nomic (40,09 contra 18,11). Em desvios-padrão, a vantagem dos modelos de busca continua, mas é menor (4,48–4,57 contra 3,33), e Voyage e Jina ficam praticamente iguais.

---

## Etapa 2 — Base inteira (16/11/2026)

**60 propostas × 36 professores = 2.160 pares por modelo.**

### Gabarito

O gabarito vem dos metadados da base sintética, e não das notas:

| Relevância | Critério | Média por proposta |
| ---: | --- | ---: |
| 2 | professor cobre a **área principal** da proposta com nível 4 ou 5 | 3,0 |
| 1 | generalista na área principal (nível 3) **ou** cobre uma área secundária | 1,1 |
| 0 | demais | ≈ 31,9 |

### Métricas usadas

| Métrica | O que mede |
| --- | --- |
| **AUC** | Chance de um professor da área certa ficar acima de um de outra área, na mesma proposta (0,5 = acaso; 1 = perfeito). |
| **Separação (d de Cohen)** | Distância entre as notas da área certa e as das demais áreas, em desvios-padrão do próprio modelo. |
| **NDCG@5 / NDCG@10** | Qualidade da ordem dos 5 ou 10 primeiros, pesando a relevância 2 acima da 1. |
| **MRR** | Inverso da posição do primeiro professor com relevância 2 (1 = sempre em 1º). |
| **P@1 / P@3** | Fração de professores da área certa entre os 1 ou 3 primeiros. |

Intervalos de confiança de 95% (entre colchetes) calculados por **bootstrap sobre as propostas**, com 10.000 reamostras e semente 20261116.

### Tabela 4 — Resumo (versão do artigo)

| Medida | Ollama sem prefixo | Ollama com prefixo | Voyage | Jina |
| --- | ---: | ---: | ---: | ---: |
| AUC | 0,919 | 0,918 | **0,966** | 0,964 |
| Separação (desvios-padrão) | 2,94 | 3,00 | 4,07 | **4,45** |
| NDCG@5 | 0,768 | 0,779 | 0,871 | **0,876** |
| MRR | 0,912 | 0,936 | **0,975** | **0,975** |
| Acerto no 1º lugar | 56 de 60 | 57 de 60 | **60 de 60** | **60 de 60** |

### Qualidade do ranking, com intervalos de confiança

| Modelo | AUC | Separação (d) | NDCG@5 | NDCG@10 | MRR | P@1 | P@3 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| nomic (sem prefixo) | 0,919 [0,889; 0,944] | 2,94 [2,53; 3,38] | 0,768 [0,706; 0,824] | 0,820 [0,769; 0,865] | 0,912 [0,851; 0,967] | 0,93 [0,87; 0,98] | 0,72 [0,66; 0,79] |
| nomic (com prefixo) | 0,918 [0,886; 0,945] | 3,00 [2,58; 3,45] | 0,779 [0,723; 0,833] | 0,832 [0,784; 0,877] | 0,936 [0,889; 0,975] | 0,95 [0,88; 1,00] | 0,73 [0,67; 0,79] |
| Voyage | 0,966 [0,954; 0,978] | 4,07 [3,55; 4,63] | 0,871 [0,832; 0,907] | 0,922 [0,896; 0,945] | 0,975 [0,942; 1,000] | 1,00 [1,00; 1,00] | 0,83 [0,77; 0,88] |
| Jina | 0,964 [0,950; 0,976] | 4,45 [3,84; 5,09] | 0,876 [0,840; 0,909] | 0,911 [0,882; 0,937] | 0,975 [0,942; 1,000] | 1,00 [1,00; 1,00] | 0,82 [0,77; 0,88] |

### Comparações pareadas (diferença média e IC 95%)

As comparações são pareadas: o bootstrap reamostra as mesmas propostas para os dois modelos. A diferença é significativa quando o intervalo não inclui zero.

**AUC**

| Comparação | Diferença | IC 95% | Significativa? |
| --- | ---: | --- | :---: |
| Voyage − nomic (sem prefixo) | +0,048 | [+0,029; +0,070] | sim |
| Voyage − nomic (com prefixo) | +0,049 | [+0,028; +0,072] | sim |
| Jina − nomic (sem prefixo) | +0,045 | [+0,027; +0,067] | sim |
| Jina − nomic (com prefixo) | +0,046 | [+0,027; +0,068] | sim |
| Jina − Voyage | −0,003 | [−0,009; +0,003] | **não** |
| nomic com − sem prefixo | −0,001 | [−0,007; +0,005] | não |

**Separação (d de Cohen)**

| Comparação | Diferença | IC 95% | Significativa? |
| --- | ---: | --- | :---: |
| Voyage − nomic (sem prefixo) | +1,131 | [+0,872; +1,399] | sim |
| Voyage − nomic (com prefixo) | +1,074 | [+0,815; +1,346] | sim |
| Jina − nomic (sem prefixo) | +1,507 | [+1,202; +1,817] | sim |
| Jina − nomic (com prefixo) | +1,450 | [+1,151; +1,757] | sim |
| Jina − Voyage | +0,376 | [+0,225; +0,541] | **sim** |
| nomic com − sem prefixo | +0,057 | [+0,006; +0,109] | sim (pequena) |

**NDCG@5**

| Comparação | Diferença | IC 95% | Significativa? |
| --- | ---: | --- | :---: |
| Voyage − nomic (sem prefixo) | +0,103 | [+0,059; +0,154] | sim |
| Voyage − nomic (com prefixo) | +0,092 | [+0,054; +0,133] | sim |
| Jina − nomic (sem prefixo) | +0,108 | [+0,069; +0,154] | sim |
| Jina − nomic (com prefixo) | +0,096 | [+0,062; +0,133] | sim |
| Jina − Voyage | +0,005 | [−0,012; +0,022] | **não** |
| nomic com − sem prefixo | +0,012 | [−0,009; +0,034] | não |

**MRR**

| Comparação | Diferença | IC 95% | Significativa? |
| --- | ---: | --- | :---: |
| Voyage − nomic (sem prefixo) | +0,062 | [+0,019; +0,115] | sim |
| Voyage − nomic (com prefixo) | +0,039 | [+0,008; +0,078] | sim |
| Jina − nomic (sem prefixo) | +0,062 | [+0,019; +0,115] | sim |
| Jina − nomic (com prefixo) | +0,039 | [+0,008; +0,078] | sim |
| Jina − Voyage | 0,000 | [0,000; 0,000] | **não** |
| nomic com − sem prefixo | +0,024 | [−0,010; +0,062] | não |

### Faixa das notas (0–100)

| Modelo | Mín | Média | Máx | Média na área certa | Média nas outras áreas | Cossenos < 0 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| nomic (sem prefixo) | 50,9 | 63,5 | 88,9 | 73,2 | 62,3 | 0 |
| nomic (com prefixo) | 54,7 | 65,7 | 85,4 | 73,2 | 64,8 | 0 |
| Voyage | 16,8 | 33,9 | 70,0 | 49,8 | 31,9 | 0 |
| Jina | 9,0 | 25,9 | 76,8 | 46,9 | 23,2 | 0 |

O nomic nunca dá menos de ~51 pontos, nem para professores de outra área. Por isso a nota alta dele não significa aderência maior; reflete a faixa em que o modelo trabalha (anisotropia do espaço de embeddings). Como nenhum cosseno saiu negativo, o corte em 0 não afetou os resultados.

### Só o componente de tema

| Modelo | AUC | d de Cohen | NDCG@5 | MRR | P@1 |
| --- | ---: | ---: | ---: | ---: | ---: |
| nomic (sem prefixo) | 0,904 | 2,29 | 0,735 | 0,844 | 0,85 |
| nomic (com prefixo) | 0,905 | 2,38 | 0,735 | 0,836 | 0,85 |
| Voyage | 0,982 | 3,79 | 0,901 | 0,956 | 0,95 |
| Jina | **0,989** | **4,36** | **0,933** | **0,972** | **1,00** |

Considerando só o tema, a vantagem dos modelos de busca sobre o nomic aumenta. Nesse componente isolado, o Jina fica um pouco à frente do Voyage.

### Custo e tempo

| Modelo | Tokens (2.160 pares) | Tempo da execução | Custo (USD) |
| --- | ---: | ---: | ---: |
| nomic (sem prefixo) | 53.705 | 220,4 s | 0 (local) |
| nomic (com prefixo) | 54.857 | 218,8 s | 0 (local) |
| Voyage | 39.825 | 33,8 s* | ≈ 0,0008 |
| Jina | 40.689 | 7,9 s | ≈ 0,0020 |

\* Voyage enviado em lotes de 24 com pausas de 22 s, por causa do limite da conta gratuita (cerca de 3 requisições por minuto); o tempo de espera não está incluído. Na etapa 1, o tempo do Voyage por chamada variou de 1,54 s a 63,86 s, e o modelo local ficou em torno de 5 s. Os tempos do nomic incluem o túnel SSH até o Ollama na AWS.

---

## Respostas às perguntas da pesquisa

**"Nota maior no grupo sabidamente mais aderente = mais acurado?"**
Só faz sentido **dentro do mesmo modelo**. A medida correta é se o modelo coloca o grupo aderente acima do resto (AUC, NDCG, MRR), e não o valor da nota. Entre modelos, a nota absoluta não se compara: o nomic deu notas mais altas e foi o **menos** acurado.

**"Notas mais distantes entre si indicam algo?"**
Sim, desde que a distância seja medida **na escala de cada modelo** (desvios-padrão / d de Cohen), e não em pontos. Medida assim, ela indica uma separação mais nítida entre aderentes e não aderentes. Mesmo assim, separação maior não significa ranking melhor: o Jina separa mais que o Voyage, mas os dois ordenam igualmente bem.

**Qual modelo é mais acurado?**
**Voyage e Jina, empatados na ordenação**, ambos claramente acima do nomic-embed-text. Se o critério for separação entre grupos, o **Jina** leva vantagem pequena, mas significativa. Se o critério for custo, o Voyage sai mais barato.

## Limitações

- **Base sintética:** os textos de proposta e de professor trazem o nome da área, o que facilita o acerto de todos os modelos e tende a inflar as métricas absolutas.
- **Gabarito por área:** não ordena os professores dentro da mesma área. Para isso, seria preciso relevância anotada por especialistas.
- **Só computação/TI** (12 famílias). O comportamento em outras áreas não foi testado.
- **Português:** a avaliação pública do nomic-embed-text é sobretudo em inglês. O desempenho em português, aqui, se apoia apenas nesta base.
- **Não foi feita a comparação** entre alocação manual (C1), palavras-chave (C2) e Thesium (C3), prevista na seção 3.6.1 do artigo.

## Reprodução

```bash
cd Analise_TCC_2026-10-14
set -a && source ~/.config/orientai/qa.env && set +a   # VOYAGE_API_KEY e JINA_API_KEY
# Ollama em http://127.0.0.1:11434 (padrão) ou em OLLAMA_BASE_URL, por exemplo via túnel SSH

# etapa 1 (proposta PR001 e três professoras)
./rodar_cenarios_embeddings.sh --aderencia

# etapa 2 (60 propostas × 36 professores; usa cache de vetores)
python3 avaliar_embeddings_gabarito.py
python3 avaliar_embeddings_gabarito.py --sem-chamadas   # recalcula só a partir do cache
```

Arquivos de saída:

- `resultados/comparacao-aderencia-embeddings.md` / `.json` — etapa 1
- `resultados/avaliacao-gabarito-embeddings.md` / `.json` — etapa 2
- `resultados/_cache_vetores/` — vetores salvos de cada modelo
