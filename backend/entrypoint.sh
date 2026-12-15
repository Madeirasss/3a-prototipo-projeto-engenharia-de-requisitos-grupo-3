#!/usr/bin/env sh
set -e

mkdir -p "${STORAGE_ROOT:-/storage}/originais" "${STORAGE_ROOT:-/storage}/cofre" "${STORAGE_ROOT:-/storage}/keys"

echo "[GIC] A aplicar migrações Alembic..."
alembic upgrade head

if [ "${AUTO_SEED:-true}" = "true" ]; then
  echo "[GIC] A executar seed idempotente..."
  python -m app.seed
fi

echo "[GIC] A iniciar API FastAPI..."
exec uvicorn app.main:app --host 0.0.0.0 --port 8000
