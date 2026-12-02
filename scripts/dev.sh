#!/usr/bin/env bash
# Desarrollo local: backend en :8000 (modo demo, sin HTTPS) + Vite en :5173 con proxy a /api
set -euo pipefail
cd "$(dirname "$0")/.."
export HORACULO_DEV=true HORACULO_COOKIE_SECURE=false HORACULO_AI_MOCK=${HORACULO_AI_MOCK:-true} \
       HORACULO_SETUP_TOKEN=${HORACULO_SETUP_TOKEN:-dev-token} HORACULO_DATA_DIR=${HORACULO_DATA_DIR:-./data-dev}
(cd backend && python -m uvicorn app.main:app --reload --port 8000) &
trap 'kill %1' EXIT
cd frontend && npm install && npm run dev
