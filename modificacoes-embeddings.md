# Modificações de embedding — OrientAI

Pacote das alterações feitas para trocar o embedding do ranking, medir tokens/tempo/custo e rodar os cenários da base Thesium. O commit anterior do chat (`b634e4e`) não entra aqui.

A base em `Analise_TCC_2026-10-14/` (JSON, planilhas, catálogo) já existia. Este pacote leva só os dois scripts novos dessa pasta. Não leva PDF, imagens de arquitetura, pacotes Python nem o resultado da execução em que o Ollama estava desligado.

## O que passou a existir

1. O ranking continua no Qdrant. O vetor sai de `Embeddings:Provider`: `ollama` (padrão, `nomic-embed-text`), `voyage` (`voyage-4-lite`) ou `jina` (`jina-embeddings-v5-text-small`).
2. Voyage e Jina usam coleção própria (`matching_professors__provedor-modelo`). A coleção do Ollama não é apagada.
3. `./swap-embedding.sh ollama|voyage|jina` recria só o container da API na AWS.
4. `./analisar-embeddings.sh` mede uma amostra de um match: tokens, tempo e USD de lista.
5. `Analise_TCC_2026-10-14/rodar_cenarios_embeddings.sh` roda a matriz de cenários na base de 36 professores e 60 propostas e grava o mesmo registro em `resultados/`.

Chaves ficam no ambiente: `VOYAGE_API_KEY` e `JINA_API_KEY`. Nada de chave no git.

Tarifas de lista usadas na conta, em USD por 1 milhão de tokens: Ollama 0, Voyage 0,02, Jina 0,05. A da Jina é catálogo de outubro de 2026. Crédito grátis e imposto não entram.

## Arquivos no ZIP

Novos:

- `Thesium/OrientAI/src/OrientAI.Infrastructure/Embeddings/EmbeddingClientFactory.cs`
- `Thesium/OrientAI/src/OrientAI.Infrastructure/Embeddings/OpenAiCompatibleEmbeddingClient.cs`
- `Thesium/OrientAI/src/OrientAI.Infrastructure/Embeddings/EmbeddingCostProbe.cs`
- `Thesium/OrientAI/src/OrientAI.EmbeddingProbe/OrientAI.EmbeddingProbe.csproj`
- `Thesium/OrientAI/src/OrientAI.EmbeddingProbe/Program.cs`
- `Thesium/OrientAI/NF-infra/swap-embedding.sh`
- `Thesium/OrientAI/NF-infra/swap-embedding.yaml`
- `Thesium/OrientAI/NF-infra/analisar-embeddings.sh`
- `Thesium/OrientAI/docs/troca-provedor-embedding.md`
- `Analise_TCC_2026-10-14/rodar_cenarios_embeddings.py`
- `Analise_TCC_2026-10-14/rodar_cenarios_embeddings.sh`

Alterados (versão completa desta cópia, mais o diff em `modificacoes.patch`):

- `Thesium/OrientAI/src/OrientAI.Application/Interfaces/IEmbeddingClient.cs`
- `Thesium/OrientAI/src/OrientAI.Infrastructure/DependencyInjection.cs`
- `Thesium/OrientAI/src/OrientAI.Infrastructure/Matching/EmbeddingMatchingService.cs`
- `Thesium/OrientAI/src/OrientAI.Infrastructure/VectorStore/QdrantVectorIndex.cs`
- `Thesium/OrientAI/src/OrientAI.API/appsettings.json`
- `Thesium/OrientAI/src/OrientAI.API/appsettings.Production.json`
- `Thesium/OrientAI/OrientAI.sln`
- `Thesium/OrientAI/NF-infra/group_vars/all.yml`
- `Thesium/OrientAI/NF-infra/tasks/backend-container.yml`
- `Thesium/OrientAI/NF-infra/README.md`
- `Thesium/OrientAI/docs/07-ia-e-match.md`
- `Thesium/OrientAI/docs/COMO-RODAR.md`

`OllamaEmbeddingClient.cs` não mudou.

## O que cada alteração faz

- `IEmbeddingClient.cs` ganha `EmbeddingInputKind` (`Document` / `Query`). O método novo tem implementação padrão, então o cliente Ollama antigo ignora o papel.
- `OpenAiCompatibleEmbeddingClient` chama `POST {base}/embeddings` com Bearer. Voyage manda `input_type`; Jina manda `task`. Lotes de 64. Sem chave, o erro cita a variável de ambiente.
- `EmbeddingClientFactory` escolhe o cliente por `Embeddings:Provider`. Qualquer valor vazio ou desconhecido continua Ollama. `CollectionName` só acrescenta sufixo em Voyage e Jina.
- `DependencyInjection` deixa de registrar `OllamaEmbeddingClient` direto e passa a usar a fábrica. `Embeddings:BaseUrl` segue sendo o Ollama, para o catálogo local.
- `EmbeddingMatchingService` manda os 3 textos do grupo como consulta e os dos professores como documento.
- `QdrantVectorIndex` usa o nome de coleção da fábrica.
- `appsettings` ganha as seções `Voyage`, `Jina` e `PricingUsdPerMillion`. `Provider` permanece `ollama`. `ApiKey` fica vazio.
- `group_vars/all.yml` e `backend-container.yml` passam `embedding_provider` e as variáveis `Embeddings__Voyage__*` / `Embeddings__Jina__*`. Modelo e URL do Ollama não mudam.
- `OrientAI.sln` inclui o projeto `OrientAI.EmbeddingProbe`.
- `analisar-embeddings.sh` mede uma amostra (padrão: 1 grupo e 8 professores).
- `rodar_cenarios_embeddings.py` lê `base_dados/Base_Thesium.json` e `05_Matriz_de_cenarios.csv`. S01–S19 usam embedding. S20–S30 só conferem cadastro e não gastam token. A base não tem orientador gabarito: o relatório mostra quem ficou em primeiro.

## Como usar nesta cópia

```bash
cd Thesium/OrientAI/NF-infra
export VOYAGE_API_KEY=...
export JINA_API_KEY=...
./analisar-embeddings.sh --professores 8
./swap-embedding.sh voyage

cd ../../Analise_TCC_2026-10-14
./rodar_cenarios_embeddings.sh
```

O cenário grava `resultados/cenarios-AAAAMMDD-HHMMSS.md` e o `.json` correspondente, além de `resultados/ultima.md`.

## Prompt para a versão anterior

Cole na raiz da outra cópia. Ela não tem este diff. Não sobrescreva arquivo às cegas: leia o código que existir e encaixe o comportamento. Os arquivos deste ZIP servem de referência. `modificacoes.patch` só aplica se a outra base ainda estiver igual à desta antes da mudança.

```text
O OrientAI desta máquina é anterior a esta mudança. Implemente a troca de embedding do ranking e a medição de tokens, tempo e custo, adaptando ao código que existe aqui. Não reescreva o chat, o swap-llm nem o Qdrant além do nome da coleção.

Ranking: Embeddings:Provider = ollama | voyage | jina. Padrão ollama, modelo nomic-embed-text, sem chave, coleção atual (matching_professors). Voyage: https://api.voyageai.com/v1/embeddings, modelo voyage-4-lite, input_type query no grupo e document no professor, chave VOYAGE_API_KEY. Jina: https://api.jina.ai/v1/embeddings, modelo jina-embeddings-v5-text-small, task retrieval.query / retrieval.passage, chave JINA_API_KEY. Chave vazia no json. Coleção dos remotos: {coleção}__{provider}-{modelo}, sem apagar a do Ollama.

No matching, separe os 3 textos do grupo (consulta) dos textos dos professores (documento). O cliente Ollama pode ignorar o papel. Embeddings:BaseUrl continua no Ollama.

Na AWS, se existir tasks/backend-container.yml, Embeddings__Provider vem de embedding_provider (default ollama) e entram Embeddings__Voyage__* e Embeddings__Jina__*. Script swap-embedding.sh no estilo do swap-llm.sh, recriando só o container.

Medição: um comando que chame os três provedores na carga de um match e registre tokens (da resposta, ou caracteres/4 se faltar), tempo da chamada e USD de lista (ollama 0, voyage-4-lite 0,02, jina-embeddings-v5-text-small 0,05 por 1M tokens). Sem chave, a linha sai com erro e não derruba as outras.

Se existir a pasta Analise_TCC_2026-10-14 com Base_Thesium.json e 05_Matriz_de_cenarios.csv, um segundo script roda S01–S19 nessa massa (36 professores, 60 propostas) nos mesmos três modelos e grava tokens, tempo e USD em resultados/. S20–S30 só conferem cadastro. Não invente orientador esperado.

Não commite chave. Compile a API (.NET 8).
```
