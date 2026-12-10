#!/bin/bash
# Carrega os segredos locais antes de qualquer playbook que sobe SQL ou API.
# A chave JWT e a senha do SQL não ficam no git. Sem elas o container sobe,
# morre na hora e o Nginx devolve 502 no login.

ENV_FILE="${ORIENTAI_ENV_FILE:-${HOME}/.config/orientai/qa.env}"

if [[ -f "$ENV_FILE" ]]; then
  set -a
  # shellcheck disable=SC1090
  source "$ENV_FILE"
  set +a
fi

jwt="${ORIENTAI_JWT_KEY-}"
sql="${ORIENTAI_SQL_SA_PASSWORD-}"

if [[ "${#jwt}" -lt 32 ]]; then
  echo "ORIENTAI_JWT_KEY ausente ou curta (mínimo 32 caracteres)." >&2
  echo "Defina em ${ENV_FILE} antes de ./start.sh ou ./deploy.sh." >&2
  exit 1
fi

if [[ "${#sql}" -lt 8 ]]; then
  echo "ORIENTAI_SQL_SA_PASSWORD ausente ou curta (mínimo 8 caracteres)." >&2
  echo "Defina em ${ENV_FILE} antes de ./start.sh ou ./deploy.sh." >&2
  exit 1
fi
