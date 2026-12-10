# Progresso — OrientAI staging

Atualizado ao fim da sessão autônoma. A `main` não foi alvo e continua em `6b17b1f`.

## Estado

- Staging no GitHub: `d18019b` (PRs #35–#39 em squash, em cima de `47970a9`).
- URL: http://thesium-alb-1898727465.us-east-1.elb.amazonaws.com
- `/health`, Swagger e a raiz respondem 200 depois dos merges. Não houve redeploy: o working tree desta sessão já estava na AWS.
- Pytest do `agent_lab` no commit de staging: 239 passed.
- Playwright contra a URL: 9 passed em 42,6 s, `retries: 0`, sem `test.skip`, sem 5xx.

## Backlog

| Item | Status |
|---|---|
| API compilar (`MatchingProvenance`) | mergeado, PR #35, issue #30 fechada |
| Catálogo na imagem e no sidecar | mergeado, PR #36, issue #31 fechada |
| Prompt do Thesium e guardrail de aprovação | mergeado, PR #37, issue #32 fechada. Pytest 239 |
| Deploy rápido | mergeado, PR #38, issue #29 fechada. `--chat` ~52 s. `--backend` não cronometrado |
| Playwright login, cadastro, match e chat | mergeado, PR #39, issue #34 fechada. 9/9 na URL |
| CI no GitHub | bloqueado, issue #33 aberta. Ver BLOCKERS.md |
| Chave DeepSeek no unit do chat | bloqueado, ver BLOCKERS.md |
| OpenTelemetry (#15) e segundo estágio de guardrail (#16) | adiados de propósito |

## Decisões

- Cadastro público não existe na UI. O E2E cobre o cadastro da coordenação em Usuários, com erro de e-mail duplicado.
- Playwright roda contra a URL, `retries: 0`. O log automático do Chromium para HTTP 4xx não conta como falha: os casos de erro provocam 400. 5xx e `pageerror` falham o teste.
- O E2E não entra no CI. A URL da Academy expira.
- Issues não fecham sozinhas em PR contra `staging`, porque a default do repositório é `main`. Fechei #29, #30, #31, #32 e #34 na mão.
- Não aumentei instância nem criei serviço. Não toquei na VPC default. Não mergeei na `main`.
- `Sobre IA agêntica.pdf` ficou de fora do git.
