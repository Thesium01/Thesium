#!/bin/bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"

PROVIDER="${1:-}"
case "$PROVIDER" in
  ollama|voyage|jina) ;;
  *)
    cat <<'EOF'
Uso: ./swap-embedding.sh <ollama|voyage|jina>

Ollama (padrão, sem chave):
  ./swap-embedding.sh ollama

Voyage (crédito grátis; chave no ambiente, não no git):
  export VOYAGE_API_KEY=...
  ./swap-embedding.sh voyage

Jina (crédito grátis; uso não comercial):
  export JINA_API_KEY=...
  ./swap-embedding.sh jina

Recria só o container da API. Cada provedor remoto usa uma coleção Qdrant
própria, então o índice do Ollama não é apagado.
EOF
    exit 1
    ;;
esac

if [[ ! -f inventory.ini ]]; then
  echo "inventory.ini não encontrado. Rode ./start.sh (terraform) antes."
  exit 1
fi

if [[ "$PROVIDER" == "voyage" && -z "${VOYAGE_API_KEY:-}" ]]; then
  echo "VOYAGE_API_KEY ausente no ambiente."
  exit 1
fi

if [[ "$PROVIDER" == "jina" && -z "${JINA_API_KEY:-}" ]]; then
  echo "JINA_API_KEY ausente no ambiente."
  exit 1
fi

# shellcheck disable=SC1091
source "$ROOT/load-env.sh"
echo "[swap-embedding] provider=$PROVIDER"
ansible-playbook -i inventory.ini swap-embedding.yaml \
  -e "embedding_provider=${PROVIDER}"
