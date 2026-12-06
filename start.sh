#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

if docker info >/dev/null 2>&1; then
  echo "Starting PostgreSQL + backend + frontend with Docker Compose..."
  docker compose up -d --build
  echo "Frontend: http://localhost:8080"
  echo "API docs: http://localhost:8000/docs"
  exit 0
fi

echo "Docker is not running; falling back to local development (SQLite + Vite)."

if [ ! -d backend/.venv ]; then
  python3 -m venv backend/.venv
  backend/.venv/bin/python -m pip install --upgrade pip -q
  backend/.venv/bin/python -m pip install -r backend/requirements.txt -q
fi

if [ ! -d frontend/node_modules ]; then
  (cd frontend && npm install --no-audit --no-fund)
fi

(cd backend && .venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload) &
(cd frontend && npm run dev) &

echo "Frontend: http://localhost:5173"
echo "API docs: http://localhost:8000/docs"
wait
