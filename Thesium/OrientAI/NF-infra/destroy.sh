#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"

if [[ -f "$HOME/.aws/credentials" ]]; then
  AWS_ACCESS_KEY_ID=$(awk -F ' = ' '/^aws_access_key_id/ {print $2; exit}' "$HOME/.aws/credentials")
  AWS_SECRET_ACCESS_KEY=$(awk -F ' = ' '/^aws_secret_access_key/ {print $2; exit}' "$HOME/.aws/credentials")
  AWS_SESSION_TOKEN=$(awk -F ' = ' '/^aws_session_token/ {print $2; exit}' "$HOME/.aws/credentials")
  export AWS_ACCESS_KEY_ID AWS_SECRET_ACCESS_KEY AWS_SESSION_TOKEN
fi

terraform destroy -var-file="envs/dev.tfvars" -auto-approve
