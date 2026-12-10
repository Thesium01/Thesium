#!/bin/bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"

if [[ ! -f inventory.ini ]]; then
  echo "inventory.ini não encontrado. Rode ./start.sh antes."
  exit 1
fi

PUBLIC_IP=$(terraform output -raw frontend_public_ip)
API_IP=$(terraform output -raw api_private_ip)
PBKEY="${HOME}/.ssh/pbkey-ges"
PVKEY="${HOME}/.ssh/pvkey-ges"

cat <<EOF
Túnel AI (não está na internet):
  Ollama  http://127.0.0.1:11434
  Qdrant  http://127.0.0.1:6333
  curl http://127.0.0.1:11434/api/tags
  curl http://127.0.0.1:6333/readyz
  export AGENTLAB_LLM_PROVIDER=ollama
  export AGENTLAB_OLLAMA_URL=http://127.0.0.1:11434
  export AGENTLAB_EMBEDDING_PROVIDER=ollama
  export AGENTLAB_VECTOR_DB=qdrant
  export AGENTLAB_QDRANT_URL=http://127.0.0.1:6333
Ctrl+C fecha o túnel.
EOF

exec ssh -i "$PVKEY" \
  -o StrictHostKeyChecking=no \
  -o ExitOnForwardFailure=yes \
  -o ProxyCommand="ssh -i ${PBKEY} -W %h:%p -o StrictHostKeyChecking=no ubuntu@${PUBLIC_IP}" \
  -N -L 11434:127.0.0.1:11434 -L 6333:127.0.0.1:6333 \
  "ubuntu@${API_IP}"
