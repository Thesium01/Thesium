#!/bin/bash
# Caminho curto de deploy. A EC2 não compila.
#
#   ./deploy-rapido.sh --backend    # publish no laptop, tar, imagem aspnet, recria só a API
#   ./deploy-rapido.sh --frontend   # tarball do dist no Nginx já existente
#   ./deploy-rapido.sh --chat       # sidecar, sem recriar a API
#   ./deploy-rapido.sh --full       # fallback: ansible deploy-backend.yaml (SDK na EC2)
#
# Não mexe em Terraform, SQL, Ollama nem Qdrant.
# Senha do SQL e JWT vêm de ORIENTAI_SQL_SA_PASSWORD e ORIENTAI_JWT_KEY
# (ou de ~/.config/orientai/qa.env). Nunca entram no git.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"
REPO="$(cd "$ROOT/../../.." && pwd)"
APP="$ROOT/.."
INVENTORY="$ROOT/inventory.ini"

if [[ ! -f "$INVENTORY" ]]; then
  echo "inventory.ini ausente. Rode o terraform (./start.sh) antes." >&2
  exit 1
fi

MODE="backend"
for arg in "$@"; do
  case "$arg" in
    --backend) MODE="backend" ;;
    --frontend) MODE="frontend" ;;
    --chat) MODE="chat" ;;
    --full) MODE="full" ;;
    -h|--help)
      sed -n '2,12p' "$0"
      exit 0
      ;;
    *)
      echo "Flag desconhecida: $arg" >&2
      exit 1
      ;;
  esac
done

# shellcheck disable=SC1091
source "$ROOT/load-env.sh"

inv() {
  awk -F= -v key="$1" '$1 ~ key { gsub(/[[:space:]]/, "", $2); print $2; exit }' "$INVENTORY"
}

PUBLIC_IP="$(awk '/^\[frontend\]/{getline; print $1; exit}' "$INVENTORY")"
API_IP="$(awk '/^\[backend\]/{getline; print $1; exit}' "$INVENTORY")"
SSH_FRONT=(ssh -i "$HOME/.ssh/pbkey-ges" -o StrictHostKeyChecking=accept-new "ubuntu@${PUBLIC_IP}")
SSH_API=(ssh -i "$HOME/.ssh/pvkey-ges" -o StrictHostKeyChecking=accept-new
  -o ProxyCommand="ssh -i $HOME/.ssh/pbkey-ges -W %h:%p ubuntu@${PUBLIC_IP}"
  "ubuntu@${API_IP}")
SCP_API=(scp -i "$HOME/.ssh/pvkey-ges" -o StrictHostKeyChecking=accept-new
  -o ProxyCommand="ssh -i $HOME/.ssh/pbkey-ges -W %h:%p ubuntu@${PUBLIC_IP}")

find_dotnet() {
  if command -v dotnet >/dev/null 2>&1; then
    command -v dotnet
    return
  fi
  if [[ -x "$HOME/.dotnet/dotnet" ]]; then
    echo "$HOME/.dotnet/dotnet"
    return
  fi
  return 1
}

publish_backend() {
  local dotnet_bin
  dotnet_bin="$(find_dotnet)" || {
    echo "Sem dotnet no laptop. Instale o SDK 8 em ~/.dotnet ou use ./deploy-rapido.sh --full." >&2
    exit 1
  }
  local out="$APP/publish"
  rm -rf "$out"
  echo "[publish] $dotnet_bin publish (cache NuGet local)"
  "$dotnet_bin" publish "$APP/src/OrientAI.API/OrientAI.API.csproj" -c Release -o "$out"
  test -f "$out/OrientAI.API.dll"
}

ship_backend() {
  local stamp
  stamp="$(tar -C "$APP" -czf - publish | sha256sum | awk '{print $1}')"
  echo "[pack] publish sha256=${stamp:0:12}"
  tar -C "$APP" -czf /tmp/backend-publish.tgz publish
  echo "[scp] um tarball para a API privada"
  "${SCP_API[@]}" /tmp/backend-publish.tgz "ubuntu@${API_IP}:/tmp/backend-publish.tgz"
  "${SCP_API[@]}" "$ROOT/backend.runtime.dockerfile" "ubuntu@${API_IP}:/tmp/Dockerfile.runtime"
  echo "[image] aspnet only, sem SDK e sem pull forçado"
  "${SSH_API[@]}" "sudo bash -s" <<'EOF'
set -euo pipefail
rm -rf /opt/thesium/publish
tar -C /opt/thesium -xzf /tmp/backend-publish.tgz
cp /tmp/Dockerfile.runtime /opt/thesium/Dockerfile.runtime
if docker image inspect mcr.microsoft.com/dotnet/aspnet:8.0 >/dev/null 2>&1; then
  docker build --pull=false -f /opt/thesium/Dockerfile.runtime -t thesium-api:latest /opt/thesium
else
  docker build -f /opt/thesium/Dockerfile.runtime -t thesium-api:latest /opt/thesium
fi
rm -f /tmp/backend-publish.tgz /tmp/Dockerfile.runtime
EOF
  if [[ -z "${ORIENTAI_SQL_SA_PASSWORD:-}" || -z "${ORIENTAI_JWT_KEY:-}" ]]; then
    echo "Defina ORIENTAI_SQL_SA_PASSWORD e ORIENTAI_JWT_KEY para recriar o container." >&2
    exit 1
  fi
  echo "[container] só backend-container.yml"
  ansible-playbook -i inventory.ini deploy-backend-runtime.yaml
}

ship_frontend() {
  local dist="$APP/client-front/orientai-web/dist/orientai-web/browser"
  if [[ ! -f "$dist/index.html" ]]; then
    echo "dist ausente. Rode npm run build em client-front/orientai-web." >&2
    exit 1
  fi
  tar -C "$dist" -czf /tmp/orientai-web.tgz .
  scp -i "$HOME/.ssh/pbkey-ges" -o StrictHostKeyChecking=accept-new \
    /tmp/orientai-web.tgz "ubuntu@${PUBLIC_IP}:/tmp/orientai-web.tgz"
  "${SSH_FRONT[@]}" "sudo bash -s" <<'EOF'
set -euo pipefail
rm -rf /opt/thesium/web
mkdir -p /opt/thesium/web
tar -C /opt/thesium/web -xzf /tmp/orientai-web.tgz
rm -f /tmp/orientai-web.tgz
EOF
  echo "[frontend] arquivos trocados no volume do Nginx. Container não foi recriado."
}

case "$MODE" in
  full)
    echo "[full] fallback: build do SDK dentro da EC2"
    ansible-playbook -i inventory.ini deploy-backend.yaml
    ;;
  backend)
    publish_backend
    ship_backend
    ;;
  frontend)
    ship_frontend
    ;;
  chat)
    ./redeploy-chat.sh --skip-tests
    ;;
esac

echo "deploy-rapido ($MODE) concluído"
