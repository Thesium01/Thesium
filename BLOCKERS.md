# Bloqueios

## CI no GitHub (issue #33)

O arquivo `.github/workflows/ci.yml` está na branch local `feat/33-ci-agent-lab` e não foi enviado. O `git push` via `gh` respondeu:

`refusing to allow an OAuth App to create or update workflow .github/workflows/ci.yml without workflow scope`

O token ativo tem `gist`, `read:org` e `repo`. `gh auth refresh -s workflow` pede um código no browser; não havia ninguém para autorizar. A chave `~/.ssh/git-login` recebe `Permission denied (publickey)` no GitHub.

Pytest no commit de staging, na máquina: 239 passed. Não há check no GitHub.

Para destravar: `gh auth refresh -s workflow`, depois push de `feat/33-ci-agent-lab` e PR para `staging`. O workflow só roda o pytest offline do `agent_lab`.

## DeepSeek-V4.1-Flash

A chave provisória passou por um chat e foi tratada como queimada. Não foi lida, copiada nem gravada em código, `appsettings`, `group_vars` ou neste arquivo.

O sidecar em staging sobe com placeholder. Intenções determinísticas do chat funcionam. Chamada real de interpretação no modelo `deepseek-flash` não foi validada.

O que falta: rotacionar a chave na DeepSeek e exportar `DEEPSEEK_API_KEY` na máquina que roda o Ansible. O próximo deploy do unit `orientai-chat` pega o valor do ambiente. Não colar a chave no repositório.

## Fora desta sessão

- #15 OpenTelemetry / OTLP. O log continua JSON local.
- #16 segundo estágio semântico dos guardrails. O regex continua sendo o estágio 1.
- `./deploy-rapido.sh --backend` não foi medido de ponta a ponta. O health atual está 200 e o binário da sessão já está na EC2; não recriei o container só para cronometrar.
