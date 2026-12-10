# Troca de embedding: Ollama, Voyage e Jina

Este arquivo lista o que mudou nesta cópia e traz o prompt para repetir a mesma capacidade numa máquina com versão anterior do OrientAI. Essa outra cópia não tem este diff. O prompt pede para encaixar o comportamento no código que existir lá, sem colar linha por linha.

## Arquivos

Novos:

- `src/OrientAI.Infrastructure/Embeddings/EmbeddingClientFactory.cs`
- `src/OrientAI.Infrastructure/Embeddings/OpenAiCompatibleEmbeddingClient.cs`
- `src/OrientAI.Infrastructure/Embeddings/EmbeddingCostProbe.cs`
- `src/OrientAI.EmbeddingProbe/` (programa de medição)
- `NF-infra/analisar-embeddings.sh`
- `NF-infra/swap-embedding.sh`
- `NF-infra/swap-embedding.yaml`
- `docs/troca-provedor-embedding.md`

Modificados:

- `src/OrientAI.Application/Interfaces/IEmbeddingClient.cs`
- `src/OrientAI.Infrastructure/DependencyInjection.cs`
- `src/OrientAI.Infrastructure/Matching/EmbeddingMatchingService.cs`
- `src/OrientAI.Infrastructure/VectorStore/QdrantVectorIndex.cs`
- `src/OrientAI.API/appsettings.json`
- `src/OrientAI.API/appsettings.Production.json`
- `NF-infra/group_vars/all.yml`
- `NF-infra/tasks/backend-container.yml`
- `NF-infra/README.md`
- `docs/07-ia-e-match.md`
- `docs/COMO-RODAR.md`

`OllamaEmbeddingClient.cs` não foi alterado. O chat, o `swap-llm.sh` e o agent_lab ficam fora.

`appsettings.json` e `appsettings.Production.json` também ganharam `Embeddings:PricingUsdPerMillion` (ollama 0, voyage 0,02, jina 0,05).

## Medição

Na pasta `NF-infra`, com o Ollama local ligado e as chaves no ambiente se for medir Voyage e Jina:

```bash
export VOYAGE_API_KEY=...
export JINA_API_KEY=...
./analisar-embeddings.sh --professores 8
```

O comando chama os três provedores com a carga de um match e imprime tokens, tempo, dimensão e custo de lista. `--out arquivo.md` grava a tabela. Sem chave, a linha remota sai com tokens estimados e o motivo, sem derrubar as outras.

## Prompt

Copie o bloco abaixo na outra máquina, na raiz do repositório dessa versão. Se levar os arquivos novos desta cópia, use-os só como referência de comportamento.

```text
O OrientAI desta máquina é uma versão anterior. Ele ainda não troca o modelo de embedding do ranking. Implemente essa troca aqui, lendo o código que existe agora e adaptando os nomes e os pontos de extensão que você encontrar. Não aplique um diff cego e não reescreva o ranking, o Qdrant nem o chat.

Objetivo: o matching vetorial continua igual (tema, tecnologia e experiência no Qdrant; área, vagas e balanceamento determinísticos). O que passa a ser configurável é quem gera o vetor.

Provedores, com ollama como padrão:
- ollama: cliente atual (hoje OllamaEmbeddingClient), modelo nomic-embed-text, sem chave. Coleção Qdrant permanece a que já existe (matching_professors, salvo se VectorDb:Collection disser outro nome).
- voyage: API compatível com OpenAI em https://api.voyageai.com/v1/embeddings, modelo voyage-4-lite, header Authorization Bearer. Campo extra input_type: "query" no texto do grupo e "document" no texto do professor.
- jina: https://api.jina.ai/v1/embeddings, modelo jina-embeddings-v5-text-small, Bearer. Campo extra task: "retrieval.query" no grupo e "retrieval.passage" no professor.

Troca fácil:
- Config Embeddings:Provider = ollama | voyage | jina. Vazio ou desconhecido continua ollama.
- Variável de ambiente Embeddings__Provider faz o mesmo.
- Na AWS, ./swap-embedding.sh ollama|voyage|jina recria só o container da API, no mesmo estilo do swap-llm.sh se ele existir. Exija VOYAGE_API_KEY ou JINA_API_KEY no ambiente quando o provedor não for ollama. Não grave chave em appsettings, yaml versionado ou git. ApiKey no json fica string vazia. A chave da seção vazia cai na variável de ambiente.

Regras de implementação:
- Ache IEmbeddingClient, o cliente Ollama, o registro no DependencyInjection, EmbeddingMatchingService e o índice Qdrant. Se algum nome divergir, use o equivalente que o ranking já chama.
- Acrescente um papel Document/Query no contrato de embedding, com implementação padrão que ignora o papel. Assim o cliente Ollama antigo continua compilando.
- Separe a chamada do matching: os três textos do grupo são Query; os textos dos professores são Document. Pesos, notas e busca cosseno não mudam. No Ollama o resultado numérico deve permanecer o mesmo.
- Voyage e Jina podem compartilhar um cliente HTTP no formato data[].embedding, reordenado por index, em lotes de no máximo 64 textos. Sem chave, falhe com mensagem que cita a variável de ambiente. Não logue a chave nem o texto dos alunos.
- Coleção Qdrant: ollama não ganha sufixo. voyage e jina usam "{coleção}__{provider}-{modelo}", para um vetor de 1024 dimensões de um modelo não cair no índice do outro. Não apague a coleção antiga do Ollama.
- Embeddings:BaseUrl e Embeddings:Model continuam apontando para o Ollama. O catálogo local de modelos, se usar essa URL, não pode passar a chamar a Voyage. Modelo, URL e chave de Voyage e Jina ficam em Embeddings:Voyage e Embeddings:Jina.
- No deploy Ansible, se existir tasks/backend-container.yml, Embeddings__Provider deixa de ser a string fixa ollama e passa a vir de embedding_provider (default ollama) em group_vars/all.yml. Inclua Embeddings__Voyage__* e Embeddings__Jina__*, com a chave lida de VOYAGE_API_KEY e JINA_API_KEY. Não mexa em SQL, LLM de chat nem no pull do Ollama.
- Atualize appsettings.json e appsettings.Production.json. Provider permanece ollama. Se a documentação do match (docs/07-ia-e-match.md, COMO-RODAR.md, NF-infra/README.md) existir, registre os três provedores e o script numa frase. Não invente tela nem seletor na interface.
- Compile o projeto da API (.NET 8) e corrija o que quebrar. Não commite.

Critério de pronto: com Provider ollama, o fluxo atual de sugestão segue de pé. Com voyage ou jina e a chave no ambiente, o próximo match cria a coleção sufixada e o log mostra o modelo usado. Sem chave, o erro é explícito e o fallback já existente do motor de matching continua valendo.
```
