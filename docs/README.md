# Índice documental

Porta de entrada do repositório. Comece aqui. Não carregue a nota longa de arquitetura nem um contexto de sessão se o índice já responde onde está cada coisa.

## O que é canônico

| Pergunta | Fonte canônica |
|---|---|
| Por onde entrar | Este arquivo (`docs/README.md`) |
| Produto OrientAI (como é, como roda, API, telas, match) | [`Thesium/OrientAI/docs/`](../Thesium/OrientAI/docs/) — comece por [`01-arquitetura.md`](../Thesium/OrientAI/docs/01-arquitetura.md) e [`COMO-RODAR.md`](../Thesium/OrientAI/docs/COMO-RODAR.md) |
| Código do produto | [`Thesium/OrientAI/`](../Thesium/OrientAI/) |
| Código dos agentes | [`DemoAgentesHuggingFaces/agent_lab/`](../DemoAgentesHuggingFaces/agent_lab/) — o modo de rodar o laboratório está no [`README` do agent_lab](../DemoAgentesHuggingFaces/agent_lab/README.md) |
| Especificação da pipeline de agentes | [`DemoAgentesHuggingFaces/arquitetura_agentes_matching_tcc.md`](../DemoAgentesHuggingFaces/arquitetura_agentes_matching_tcc.md) |

A spec de agentes tem cerca de 2468 linhas. Ela permanece nessa pasta. Não foi movida. Não a abra como primeiro arquivo de contexto.

## Onde está cada bloco

- **agent_lab:** `DemoAgentesHuggingFaces/agent_lab/`. Entrega do que foi implementado: [`AGENTES_IMPLEMENTACAO.md`](../DemoAgentesHuggingFaces/AGENTES_IMPLEMENTACAO.md). Lacunas de endpoint: [`PENDENCIAS_ENDPOINTS_BACKEND.md`](../DemoAgentesHuggingFaces/PENDENCIAS_ENDPOINTS_BACKEND.md).
- **Docs do OrientAI:** `Thesium/OrientAI/docs/` (`01-arquitetura.md` a `07-ia-e-match.md`, `COMO-RODAR.md`, `ERP-ONDAS.md`, `MASSA-DEMO.md`). READMEs de módulo ficam junto do código (`Thesium/OrientAI/README.md`, `database/`, `scripts/`, `NF-infra/`). A infra AWS está em `Thesium/OrientAI/NF-infra/`, não em `scripts/`.
- **Nota longa de arquitetura:** `DemoAgentesHuggingFaces/arquitetura_agentes_matching_tcc.md`. O PDF homônimo na mesma pasta e o `arquitetura_agente_matching_tcc.pdf` da raiz não substituem esse markdown.

## Contextos que se sobrepõem

`CONTEXTO_PROJETO.md` (raiz) e `DemoAgentesHuggingFaces/CONTEXTO_SESSAO_AGENTES.md` **se sobrepõem**. Nenhum dos dois é o índice.

- `CONTEXTO_PROJETO.md` descreve o ciclo de revisão do TCC (visão de produto).
- `CONTEXTO_SESSAO_AGENTES.md` é a nota de uma sessão de construção dos agentes (pedido, mapa da época, decisões).

Não trate os dois como a mesma fonte. Se discordarem deste índice, prevalece este índice para localizar arquivos e a spec em `arquitetura_agentes_matching_tcc.md` para a pipeline de agentes.

## PDFs de reunião

Os PDFs de reunião continuam na raiz do repositório (`Reunião de Alinhamento com Alex.pdf`, `Reunião de Alinhamento Com Petry.pdf`, e os demais binários soltos). **A mudança desses PDFs para `docs/` fica adiada.** Não os mova nesta organização.
