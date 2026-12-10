#!/bin/bash
# Redeploy só do sidecar de chat (agent_lab) + smoke dos cenários atuais.
#
# Uso:
#   ./redeploy-chat.sh              # testes locais → Ansible sidecar → smoke no ALB
#   ./redeploy-chat.sh --skip-tests # sem pytest
#   ./redeploy-chat.sh --api        # também recria o container da API .NET
#   ./redeploy-chat.sh --smoke-only # só valida os cenários no ALB (já deployado)
#
# Não sobe Angular nem SQL. Se o chat precisar de contrato/UI novos, o script avisa.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"

# shellcheck disable=SC1091
source "$ROOT/load-env.sh"

SKIP_TESTS=0
REDEPLOY_API=false
SMOKE_ONLY=0
for arg in "$@"; do
  case "$arg" in
    --skip-tests) SKIP_TESTS=1 ;;
    --api) REDEPLOY_API=true ;;
    --smoke-only) SMOKE_ONLY=1 ;;
    -h|--help)
      sed -n '2,14p' "$0"
      exit 0
      ;;
    *)
      echo "Flag desconhecida: $arg" >&2
      exit 1
      ;;
  esac
done

REPO="$(cd "$ROOT/../../.." && pwd)"
LAB="$REPO/DemoAgentesHuggingFaces/agent_lab"
PY="${REPO}/DemoAgentesHuggingFaces/venv/bin/python"
if [[ ! -x "$PY" ]]; then
  PY="python3"
fi

if [[ ! -f inventory.ini ]]; then
  echo "inventory.ini ausente. Suba a AWS com ./start.sh antes." >&2
  exit 1
fi

ALB_DNS="$(awk -F= '/thesium_alb_dns=/{print $2}' inventory.ini | tail -n1 | tr -d '\r\n[:space:]')"
APP_URL="http://${ALB_DNS}"
EMAIL="${CHAT_SMOKE_EMAIL:-coordenador@thesium.local}"
SENHA="${CHAT_SMOKE_PASSWORD:-Coord@123}"

warn_other_deploys() {
  local changed
  changed="$(git -C "$REPO" diff --name-only -- \
    'Thesium/OrientAI/src' \
    'Thesium/OrientAI/client-front' \
    2>/dev/null || true)"
  echo
  echo "[aviso] Este script NÃO sobe API .NET nem Angular."
  if [[ -n "$changed" ]]; then
    echo "        Há mudanças locais fora do sidecar. Para o chat no site refletir tudo:"
    if printf '%s\n' "$changed" | grep -q 'Thesium/OrientAI/src/'; then
      echo "          ansible-playbook -i inventory.ini deploy-backend.yaml"
    fi
    if printf '%s\n' "$changed" | grep -q 'Thesium/OrientAI/client-front/'; then
      echo "          ansible-playbook -i inventory.ini deploy-frontend.yaml"
      echo "          (ou ./deploy.sh se quiser rebuild + site inteiro)"
    fi
  else
    echo "        Se botões, filtros de professor ou contrato HTTP mudarem, avise:"
    echo "          deploy-backend.yaml  e/ou  deploy-frontend.yaml"
  fi
}

if [[ "$SKIP_TESTS" -eq 0 && "$SMOKE_ONLY" -eq 0 ]]; then
  echo "[1] Pytest do sidecar (regressão de intenção)"
  "$PY" -m pytest "$LAB/tests/test_chat_scope.py" -q --tb=short
else
  echo "[1] Pytest pulado"
fi

if [[ "$SMOKE_ONLY" -eq 0 ]]; then
  if [[ -z "${DEEPSEEK_API_KEY:-}" || "${DEEPSEEK_API_KEY}" == "CHANGE_ME" ]]; then
    echo "DEEPSEEK_API_KEY ausente. O nome no qa.env tem de ser exatamente DEEPSEEK_API_KEY. Sem isso o unit sobe com CHANGE_ME." >&2
    exit 1
  fi
  echo "[2] Ansible: só sidecar (API=${REDEPLOY_API})"
  ansible-playbook -i inventory.ini deploy-chat.yaml -e "chat_redeploy_api=${REDEPLOY_API}"
else
  echo "[2] Deploy pulado (--smoke-only)"
fi

echo "[3] Smoke no ALB ${APP_URL}"
export APP_URL EMAIL SENHA
"$PY" - <<'PY'
import json, os, sys, urllib.error, urllib.request

app = os.environ["APP_URL"].replace("\r", "").strip().rstrip("/")
email = os.environ["EMAIL"]
senha = os.environ["SENHA"]

def post(path, body, token=None, timeout=90):
    req = urllib.request.Request(
        f"{app}{path}",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", **({"Authorization": f"Bearer {token}"} if token else {})},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode())

try:
    auth = post("/api/auth/login", {"email": email, "senha": senha}, timeout=20)
except urllib.error.HTTPError as exc:
    print(f"  login falhou: HTTP {exc.code} {exc.read()[:240]!r}", file=sys.stderr)
    sys.exit(1)
except Exception as exc:
    print(f"  login falhou: {exc}", file=sys.stderr)
    sys.exit(1)

token = auth.get("token") or auth.get("Token")
if not token:
    print(f"  login sem token: {auth}", file=sys.stderr)
    sys.exit(1)

cases = [
    (
        "temas aguardando orientação",
        "Me trás todos os temas aguardando orientação",
        {"UNASSIGNED_GROUPS", "REACT", "LLM"},
    ),
    (
        "ranking salvo Pipeline .NET",
        "Me trás o ranking da Pipeline .NET de qualidadade para monorepo",
        {"SHOW_RANKING", "REACT", "LLM"},
    ),
    (
        "gerar ranking Pipeline .NET",
        "Faz o ranking da Pipeline .NET de qualidade para monorepo",
        {"RUN_GROUP_MATCHING", "REACT", "LLM"},
    ),
    (
        "sim como confirmação",
        "Sim",
        {"CONFIRM", "REACT", "LLM"},
    ),
]

failed = 0
for name, message, wanted in cases:
    try:
        data = post(
            "/api/chat/mensagens",
            {"message": message, "sessionId": f"smoke_{name.replace(' ', '_')}"},
            token=token,
        )
    except urllib.error.HTTPError as exc:
        body = exc.read()[:400]
        print(f"  FAIL  {name}: HTTP {exc.code} {body!r}")
        failed += 1
        continue
    except Exception as exc:
        print(f"  FAIL  {name}: {exc}")
        failed += 1
        continue
    intent = str(data.get("intent") or data.get("Intent") or "")
    answer = str(data.get("answer") or data.get("Answer") or "")
    bad = (
        "não identifiquei" in answer.lower()
        or "justificativa fundamentada" in answer.lower()
    )
    ok = intent in wanted and not bad and bool(answer.strip())
    preview = " ".join(answer.split())[:140]
    mark = "OK  " if ok else "FAIL"
    print(f"  {mark} {name}: intent={intent} → {preview}")
    if not ok:
        failed += 1

if failed:
    print(f"\n{failed} cenário(s) falharam no ALB. Ajuste o sidecar e rode de novo.")
    sys.exit(1)
print("  todos os cenarios ok")
PY

warn_other_deploys
echo
echo "[ok] Sidecar no ar. Chat no site: ${APP_URL}  (Match → Assistente)"
