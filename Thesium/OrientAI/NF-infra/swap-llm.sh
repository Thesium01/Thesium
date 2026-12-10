#!/bin/bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"

MODEL="${1:-}"
if [[ -z "$MODEL" ]]; then
  cat <<'EOF'
Uso: ./swap-llm.sh <modelo>

Exemplos (Ollama Hub):
  ./swap-llm.sh qwen2.5:1.5b
  ./swap-llm.sh llama3.2:1b
  ./swap-llm.sh qwen2.5:3b-instruct
  ./swap-llm.sh phi3:mini

Hugging Face GGUF:
  ./swap-llm.sh hf.co/bartowski/Qwen2.5-1.5B-Instruct-GGUF:Q4_K_M

O modelo é baixado na EC2 privada e passa a ser o tool-calling local.
A interpretação default continua `deepseek-flash` fora deste script.
t3.medium (4 GB): tool-calling em 1B–1.5B. Não use este script para o chat.
EOF
  exit 1
fi

if [[ ! -f inventory.ini ]]; then
  echo "inventory.ini não encontrado. Rode ./start.sh (terraform) antes."
  exit 1
fi

# shellcheck disable=SC1091
source "$ROOT/load-env.sh"
echo "[swap-llm] provider=ollama  modelo=$MODEL"
ansible-playbook -i inventory.ini swap-llm.yaml \
  -e ollama_enabled=true \
  -e llm_provider=ollama \
  -e "ollama_model=${MODEL}"
