# Imagem de produção (AD-28): um só artefato serve a API e a SPA na mesma origem.

# --- Estágio 1: build do front-end -------------------------------------------
FROM node:24-alpine@sha256:deb5d6677935319519001805859a80efb24b45a7e9e291f574809f3b938eba6f AS frontend

# Atualiza os pacotes do sistema no estágio descartável de build.
RUN apk upgrade --no-cache

WORKDIR /build/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --ignore-scripts
COPY frontend/ ./
RUN npm run build

# uv é uma ferramenta de build; o mount não a inclui na imagem final.
FROM ghcr.io/astral-sh/uv:0.13.5@sha256:32a7bb39b496babbd997b0a39a4d66c126bdaf5661b302bf6f06abda8deca6ff AS uv

# --- Estágio 2: runtime ------------------------------------------------------
FROM python:3.13-alpine@sha256:2dafa4c95926379dcc636436837cce19e084c7c42cf65f141e011529febca06e AS runtime

# Aplica correções disponíveis no repositório da versão da base.
RUN apk upgrade --no-cache

# Bytecode compilado no build: em execução a aplicação não grava nada em disco.
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/app/backend/.venv/bin:$PATH"

WORKDIR /app/backend

# Dependências primeiro (camada reaproveitada enquanto os lockfiles não mudam).
COPY backend/pyproject.toml backend/uv.lock ./
RUN --mount=from=uv,source=/uv,target=/usr/local/bin/uv \
    uv sync --frozen --no-dev

# O runtime usa o ambiente instalado e não precisa de pip ou ensurepip.
RUN /usr/local/bin/python -m pip uninstall -y pip \
    && rm -rf /usr/local/lib/python3.13/ensurepip

COPY backend/app ./app
COPY backend/migrations ./migrations
COPY backend/alembic.ini ./alembic.ini
COPY --chmod=755 backend/scripts/start.sh ./scripts/start.sh

# Build da SPA; o valor de SPA_DIST_DIR é definido aqui, não no código.
COPY --from=frontend /build/frontend/dist /app/frontend-dist
ENV SPA_DIST_DIR=/app/frontend-dist

RUN adduser -D -H -u 10001 -s /sbin/nologin app
USER app

# A porta vem de PORT (Render); o padrão 8000 está no start.sh.
CMD ["./scripts/start.sh"]
