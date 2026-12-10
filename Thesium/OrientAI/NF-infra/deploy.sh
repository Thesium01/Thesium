#!/bin/bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"
# shellcheck disable=SC1091
source "$ROOT/load-env.sh"

WEB_DIR="$ROOT/../client-front/orientai-web"
echo "[1] Build local do Angular"
(cd "$WEB_DIR" && npm ci && npm run build)

echo "[2] Playbooks Ansible"
ansible-galaxy collection install -r requirements.yml >/dev/null
ansible-playbook -i inventory.ini site.yaml
