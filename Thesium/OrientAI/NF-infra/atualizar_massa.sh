#!/bin/bash
# Recria o lote de temas (grupos + propostas alinhadas aos professores).
# Pré-requisito: infra no ar e inventory.ini.
#
#   ./atualizar_massa.sh
#   ./atualizar_massa.sh --list
#   ./atualizar_massa.sh --keep
#   ./atualizar_massa.sh --no-gerar
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"

if [[ ! -f inventory.ini ]]; then
  echo "inventory.ini ausente. Rode a partir de NF-infra com a AWS no ar." >&2
  exit 1
fi

# shellcheck disable=SC1091
source "$ROOT/load-env.sh"

if [[ -x "$ROOT/../.terraform" ]] || command -v terraform >/dev/null; then
  APP_URL="$(terraform output -raw app_url 2>/dev/null || true)"
fi
if [[ -z "${APP_URL:-}" && -f inventory.ini ]]; then
  APP_URL="http://$(awk -F= '/thesium_alb_dns=/{print $2}' inventory.ini | tail -n1 | tr -d '\r[:space:]')"
fi
APP_URL="${APP_URL:-http://localhost:5000}"

export APP_URL
exec python3 "$ROOT/atualizar_massa.py" --base-url "$APP_URL" "$@"
