#!/bin/bash
# Chat conversacional na AWS (sidecar Python + visualização simulada).
#
# Pré-requisito: infra no ar (./start.sh). Uso:
#   ./exemplo_chat.sh
#   CHAT_SIMULATED_RENDER=0 ./exemplo_chat.sh   # sem digitação/passos (modo anexável)
#
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"

if [[ ! -f inventory.ini ]]; then
  echo "inventory.ini ausente. Rode ./start.sh antes." >&2
  exit 1
fi

APP_URL=$(terraform output -raw app_url)
PUBLIC_IP=$(terraform output -raw frontend_public_ip 2>/dev/null || true)
LAB_ROOT="$(cd "$ROOT/../../../DemoAgentesHuggingFaces" && pwd)"
PY="${LAB_ROOT}/venv/bin/python"
if [[ ! -x "$PY" ]]; then
  PY="python3"
fi

export POC_PBKEY="${POC_PBKEY:-$HOME/.ssh/pbkey-ges}"
export POC_PVKEY="${POC_PVKEY:-$HOME/.ssh/pvkey-ges}"
export ORIENTAI_DATASOURCE=api
export ORIENTAI_API_BASE_URL="${APP_URL}/api"
if [[ -z "${ORIENTAI_JWT_KEY:-}" ]]; then echo "Defina ORIENTAI_JWT_KEY" >&2; exit 1; fi
export ORIENTAI_JWT_ISSUER=OrientAI
export ORIENTAI_JWT_AUDIENCE=OrientAI.Client
export AGENTLAB_LLM_PROVIDER="${AGENTLAB_LLM_PROVIDER:-deterministic}"
export AGENTLAB_AGENT_MODE="${AGENTLAB_AGENT_MODE:-deterministic}"
export AGENTLAB_EMBEDDING_PROVIDER="${AGENTLAB_EMBEDDING_PROVIDER:-tfidf}"
export NF_INFRA_ROOT="$ROOT"
export CHAT_SIMULATED_RENDER="${CHAT_SIMULATED_RENDER:-1}"
export CHAT_SIMULATED_UI="${CHAT_SIMULATED_UI:-1}"
CORS_ORIGINS="${APP_URL},http://localhost:4200,http://127.0.0.1:4200"
if [[ -n "${PUBLIC_IP}" ]]; then
  CORS_ORIGINS="${CORS_ORIGINS},http://${PUBLIC_IP}"
fi
export CHAT_PORT="${CHAT_PORT:-8765}"
export CHAT_CORS_ORIGINS="${CHAT_CORS_ORIGINS:-${CORS_ORIGINS}}"

if ! curl -fsS -m 15 "$APP_URL/health" >/dev/null; then
  echo "API/ALB indisponível em $APP_URL/health" >&2
  exit 1
fi

TUNNEL_PID=""
cleanup() {
  if [[ -n "$TUNNEL_PID" ]] && kill -0 "$TUNNEL_PID" 2>/dev/null; then
    kill "$TUNNEL_PID" 2>/dev/null || true
    wait "$TUNNEL_PID" 2>/dev/null || true
  fi
}
trap cleanup EXIT

if [[ -x "$ROOT/tunnel-ollama.sh" ]]; then
  echo "[chat] Túnel Ollama:11434 (troca de modelo e modo LLM opcional)"
  "$ROOT/tunnel-ollama.sh" >/tmp/orientai-chat-tunnel.log 2>&1 &
  TUNNEL_PID=$!
  sleep 2
  if curl -fsS -m 2 http://127.0.0.1:11434/api/tags >/dev/null 2>&1; then
    export AGENTLAB_OLLAMA_URL=http://127.0.0.1:11434
    echo "      Ollama ok"
  fi
fi

"$PY" -c "import fastapi, uvicorn" 2>/dev/null || "$PY" -m pip install -q fastapi uvicorn

echo
echo "Sidecar em http://127.0.0.1:${CHAT_PORT} (o chat no site está em Ciclo TCC → Match)"
echo "Modelo conversacional: Inteligência → Config. IA"
echo "Desligar visualização simulada: CHAT_SIMULATED_RENDER=0"
echo

cd "$LAB_ROOT/agent_lab"
exec "$PY" run_chat.py
