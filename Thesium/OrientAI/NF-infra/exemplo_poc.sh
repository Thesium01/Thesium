#!/bin/bash
# POC na AWS: massa demo do OrientAI, ranking embeddings+Qdrant e agentes.
#
# Pré-requisito: infra no ar (./start.sh). Uso:
#   ./exemplo_poc.sh
#   ./exemplo_poc.sh --skip-agents
#   ./exemplo_poc.sh --group "Dashboard LGPD"
#   POC_USE_LLM=1 ./exemplo_poc.sh          # agentes em modo LLM via túnel Ollama
#
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"

SKIP_AGENTS=0
SKIP_TUNNEL=0
GROUP_FILTER=""
TOP_N=5
while [[ $# -gt 0 ]]; do
  case "$1" in
    --skip-agents) SKIP_AGENTS=1; shift ;;
    --skip-tunnel) SKIP_TUNNEL=1; shift ;;
    --group) GROUP_FILTER="${2:-}"; shift 2 ;;
    --top-n) TOP_N="${2:-5}"; shift 2 ;;
    -h|--help)
      sed -n '2,12p' "$0"
      exit 0
      ;;
    *)
      echo "Opção desconhecida: $1" >&2
      exit 1
      ;;
  esac
done

if [[ ! -f inventory.ini ]]; then
  echo "inventory.ini ausente. Rode ./start.sh antes." >&2
  exit 1
fi

APP_URL=$(terraform output -raw app_url)
PUBLIC_IP=$(terraform output -raw frontend_public_ip)
API_IP=$(terraform output -raw api_private_ip)
LAB_ROOT="$(cd "$ROOT/../../../DemoAgentesHuggingFaces" && pwd)"

if [[ -x "$LAB_ROOT/venv/bin/python" ]]; then
  PYTHON="$LAB_ROOT/venv/bin/python"
elif [[ -x "$LAB_ROOT/bin/python" ]]; then
  PYTHON="$LAB_ROOT/bin/python"
else
  PYTHON="python3"
fi

export POC_PUBLIC_IP="$PUBLIC_IP"
export POC_API_IP="$API_IP"
export POC_PBKEY="${POC_PBKEY:-$HOME/.ssh/pbkey-ges}"
export POC_PVKEY="${POC_PVKEY:-$HOME/.ssh/pvkey-ges}"
export POC_LAB_ROOT="$LAB_ROOT"

echo "=============================================================="
echo " POC OrientAI — massa demo + match na AWS + agentes"
echo " App: $APP_URL"
echo " API privada: $API_IP:8080  (match embeddings/Qdrant)"
echo "=============================================================="

echo
echo "[0] Health"
if ! curl -fsS -m 15 "$APP_URL/health"; then
  echo >&2
  echo "API/ALB indisponível em $APP_URL/health" >&2
  exit 1
fi
echo

TUNNEL_PID=""
cleanup() {
  if [[ -n "$TUNNEL_PID" ]] && kill -0 "$TUNNEL_PID" 2>/dev/null; then
    kill "$TUNNEL_PID" 2>/dev/null || true
    wait "$TUNNEL_PID" 2>/dev/null || true
  fi
}
trap cleanup EXIT

if [[ "$SKIP_AGENTS" -eq 0 && "$SKIP_TUNNEL" -eq 0 ]]; then
  echo "[0b] Túnel Ollama:11434 + Qdrant:6333 (para os agentes no laptop)"
  if [[ -x "$ROOT/tunnel-ollama.sh" ]]; then
    "$ROOT/tunnel-ollama.sh" >/tmp/orientai-poc-tunnel.log 2>&1 &
    TUNNEL_PID=$!
    for _ in $(seq 1 20); do
      if curl -fsS -m 2 http://127.0.0.1:11434/api/tags >/dev/null 2>&1; then
        echo "     Ollama ok em localhost:11434"
        break
      fi
      sleep 1
    done
    if curl -fsS -m 2 http://127.0.0.1:6333/healthz >/dev/null 2>&1; then
      echo "     Qdrant ok em localhost:6333"
    fi
  fi
fi

PY_ARGS=(--base-url "$APP_URL" --top-n "$TOP_N" --lab-root "$LAB_ROOT")
if [[ -n "$GROUP_FILTER" ]]; then
  PY_ARGS+=(--group "$GROUP_FILTER")
fi
if [[ "$SKIP_AGENTS" -eq 1 ]]; then
  PY_ARGS+=(--skip-agents)
fi

"$PYTHON" "$ROOT/exemplo_poc.py" "${PY_ARGS[@]}"
