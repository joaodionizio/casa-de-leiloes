#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "$0")" && pwd)"

echo "=== Backend: Ruff check ==="
cd "$REPO_ROOT/backend"
uv run ruff check .

echo "=== Backend: Ruff format --check ==="
uv run ruff format --check .

echo "=== Infra: Docker e PostgreSQL ==="
if ! command -v docker >/dev/null 2>&1 || ! docker info >/dev/null 2>&1; then
  echo "verify.sh: Docker não está instalado ou o daemon não está rodando." >&2
  exit 1
fi
if ! docker compose version >/dev/null 2>&1; then
  echo "verify.sh: Docker Compose v2 (docker compose) não está disponível." >&2
  exit 1
fi
cd "$REPO_ROOT"
if ! docker compose -f "$REPO_ROOT/compose.yaml" up -d --wait postgres; then
  echo "verify.sh: o PostgreSQL não subiu ou não ficou saudável." >&2
  exit 1
fi

# Fixed local targets: inherited production URLs must never win.
export DATABASE_URL="postgresql://casa:casa_local_dev@127.0.0.1:5432/casa_de_leiloes_dev"
export TEST_DATABASE_URL="postgresql://casa:casa_local_dev@127.0.0.1:5432/casa_de_leiloes_test"
# The normal gate never writes via a real-stack endpoint inherited from a shell.
unset E2E_REAL_BASE_URL
# Origem do Vite local (valor fictício, não é segredo); a aplicação exige APP_ORIGIN.
export APP_ORIGIN="${APP_ORIGIN:-http://localhost:5173}"

echo "=== Backend: pytest ==="
cd "$REPO_ROOT/backend"
uv run pytest

echo "=== Frontend: lint ==="
cd "$REPO_ROOT/frontend"
npm run lint

echo "=== Frontend: typecheck ==="
npm run typecheck

echo "=== Frontend: test ==="
npm test

echo "=== Frontend: build ==="
npm run build

# Testes de navegador (Playwright): opt-in. Exigem o Chromium do Playwright
# (`npx playwright install chromium`, ~100 MB) e sobem o `vite preview`; por isso não
# entram no verify padrão, que só precisa de Docker e Node. Rode antes de mexer em
# navegação, foco ou layout: VERIFY_E2E=1 ./verify.sh (ou `npm run test:e2e`).
if [ "${VERIFY_E2E:-0}" = "1" ]; then
  echo "=== Frontend: e2e (Playwright) ==="
  npm run test:e2e
fi

echo "=== Imagem: docker build ==="
cd "$REPO_ROOT"
docker build -t casa-de-leiloes:verify .

echo ""
echo "verify.sh: todas as etapas passaram."
