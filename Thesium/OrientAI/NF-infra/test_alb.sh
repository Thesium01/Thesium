#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"

ALB_DNS=$(terraform output -raw alb_dns_name)
echo "GET http://$ALB_DNS/"
curl -sI "http://$ALB_DNS/" | head -n 15
echo
echo "GET http://$ALB_DNS/health"
curl -s "http://$ALB_DNS/health"
echo
