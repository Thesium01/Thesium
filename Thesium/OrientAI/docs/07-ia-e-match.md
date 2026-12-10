# OrientAI — IA e Algoritmo de Match

## Entrada da IA

Tema do grupo: título, resumo, tecnologias, objetivos e palavras-chave.  
Perfil do professor: biografia, áreas, tecnologias, palavras-chave.

## Saída JSON (OpenAI)

```json
{
  "sugestoes": [
    {
      "professorId": "guid",
      "tematica": 0,
      "tecnologias": 0,
      "experiencia": 0,
      "justificativa": "texto"
    }
  ]
}
```

Notas 0–100. Provider configurável na infra (`matching_engine` / `llm_provider` em `NF-infra/group_vars/all.yml`):

- `embeddings` (default AWS) — provedor em `Embeddings:Provider`: `ollama` (`nomic-embed-text`, coleção `matching_professors`), `voyage` ou `jina`. Busca cosseno no **Qdrant** (vetores nomeados `theme` / `technical` / `experience`). Voyage e Jina ganham coleção própria, com o nome do modelo no sufixo, para não misturar vetores. Área, vagas e balanceamento continuam determinísticos. Troca de LLM permanece `./swap-llm.sh`. Troca de embedding: `Embeddings:Provider` ou `./swap-embedding.sh`.
- `ollama` / `openai` via `llm_provider` — só entram no ranking se `matching_engine` for `llm` ou `auto` (depois do vetorial).
- `heuristic` — Jaccard local com as mesmas notas parciais (também é o fallback se embeddings/Qdrant falharem).

`OpenAI:JsonMode` fica `false` no Ollama (modelos pequenos ignoram `response_format`); o parser aceita JSON puro ou cerca de markdown.

## Pesos (Prompt 8)

| Critério | Peso | Origem |
|----------|------|--------|
| Temática | 40% | IA / heurística |
| Tecnologias | 25% | IA / heurística |
| Área | 15% | Local (Jaccard áreas) |
| Experiência | 10% | IA / heurística |
| Disponibilidade | 5% | Local (`VagasDisponiveis`) |
| Balanceamento | 5% | Local (carga de orientações) |

```
final = 0.40*T + 0.25*Tec + 0.15*A + 0.10*E + 0.05*D + 0.05*B
```

Persistido em `SugestoesMatch.Score` e `NotasParciaisJson`.

## Pseudocódigo

```
para cada professor elegível:
  upsert vetores (tema, tech, experiência) no Qdrant
  (tematica, tecnologias, experiencia) ← busca cosseno no Qdrant
                  (fallback: LLM ou Jaccard)
  area ← Jaccard(areas_grupo, areas_prof) * 100
  disponibilidade ← MapVagas(vagas)          // 0→0, 1→40, 2→70, 3+→100
  balanceamento ← MapCarga(orientacoes)      // 0→100, 1→80, 2→60, 3→40, 4+→20
  score ← CalcularFinal(tematica, tecnologias, area, experiencia, disponibilidade, balanceamento)
ordenar por score desc; retornar TopN
```

## Implementação C#

- `OrientAI.Application.Matches.MatchScoreCalculator`
- `OrientAI.Infrastructure.Matching.EmbeddingMatchingService` (Ollama, Voyage ou Jina + Qdrant)
- `OrientAI.Infrastructure.Embeddings.EmbeddingClientFactory` escolhe o cliente por `Embeddings:Provider`
- `OrientAI.Infrastructure.OpenAI.OpenAiMatchingService` (BaseUrl configurável: Ollama ou OpenAI; fallback)
- `GerarSugestoesMatchCommand` persiste `NotasParciaisJson`

## Princípio

A IA **sugere**; o coordenador **decide**. Aprovação cria `Alocacao`, histórico e notificação.
