#!/bin/bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"
# shellcheck disable=SC1091
source "$ROOT/load-env.sh"

if [[ -f "$HOME/.aws/credentials" ]]; then
  AWS_ACCESS_KEY_ID=$(awk -F ' = ' '/^aws_access_key_id/ {print $2; exit}' "$HOME/.aws/credentials")
  AWS_SECRET_ACCESS_KEY=$(awk -F ' = ' '/^aws_secret_access_key/ {print $2; exit}' "$HOME/.aws/credentials")
  AWS_SESSION_TOKEN=$(awk -F ' = ' '/^aws_session_token/ {print $2; exit}' "$HOME/.aws/credentials")
  export AWS_ACCESS_KEY_ID AWS_SECRET_ACCESS_KEY AWS_SESSION_TOKEN
fi

echo "[1] Terraform init + apply"
terraform init
terraform apply -var-file="envs/dev.tfvars" -auto-approve

PUBLIC_IP=$(terraform output -raw frontend_public_ip)
API_IP=$(terraform output -raw api_private_ip)
DB_IP=$(terraform output -raw db_private_ip)
ALB_DNS=$(terraform output -raw alb_dns_name)

echo "[2] Aguardando SSH no frontend ($PUBLIC_IP)"
for _ in $(seq 1 30); do
  if ssh -i "$HOME/.ssh/pbkey-ges" -o StrictHostKeyChecking=no -o ConnectTimeout=5 "ubuntu@$PUBLIC_IP" "echo ok" >/dev/null 2>&1; then
    break
  fi
  sleep 10
done

ssh-keyscan -H "$PUBLIC_IP" >> "$HOME/.ssh/known_hosts" 2>/dev/null || true

echo "[3] Build local do Angular (sem GitHub)"
WEB_DIR="$ROOT/../client-front/orientai-web"
if [[ ! -f "$WEB_DIR/package.json" ]]; then
  echo "Frontend não encontrado em $WEB_DIR"
  exit 1
fi
(cd "$WEB_DIR" && npm ci && npm run build)

echo "[4] Ansible — Docker, SQL Server, Ollama, Qdrant, API, Nginx"
ansible-galaxy collection install -r requirements.yml >/dev/null
ansible-playbook -i inventory.ini site.yaml

echo
echo "Thesium no ar"
echo "  ALB:       http://$ALB_DNS"
echo "  Frontend:  http://$PUBLIC_IP"
echo "  API (VPC): $API_IP:8080"
echo "  SQL (VPC): $DB_IP:1433"
echo "  Ollama:    127.0.0.1:11434 na API (não público) — ./tunnel-ollama.sh"
echo "  Qdrant:    127.0.0.1:6333 na API (não público) — mesmo túnel, porta 6333"
echo "  Ranking:   embeddings nomic-embed-text + Qdrant"
echo "  Trocar LLM: ./swap-llm.sh qwen2.5:3b-instruct"
echo "  Swagger:   http://$ALB_DNS/swagger"
