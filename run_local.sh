#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

if [ ! -d ".venv" ]; then
  echo "[RAKSHAK-AI] Creating Python 3.12 virtual environment..."
  python3.12 -m venv .venv
fi

source .venv/bin/activate

echo "[RAKSHAK-AI] Installing Python dependencies..."
pip install -r requirements.txt

echo "[RAKSHAK-AI] Generating synthetic sample assets..."
python data/generate_sample_assets.py

if command -v npm >/dev/null 2>&1; then
  echo "[RAKSHAK-AI] Installing and building Highway Signage frontend..."
  pushd frontend >/dev/null
  if [ ! -d "node_modules" ]; then
    npm install
  fi
  npm run build
  popd >/dev/null
fi

echo "[RAKSHAK-AI] Starting FastAPI backend on port 8000..."
uvicorn api:app --host 127.0.0.1 --port 8000 &
UVICORN_PID=$!

cleanup() {
  echo "[RAKSHAK-AI] Stopping FastAPI backend (PID $UVICORN_PID)..."
  kill "$UVICORN_PID" 2>/dev/null || true
}
trap cleanup EXIT

if [ -d "frontend/node_modules" ]; then
  echo "[RAKSHAK-AI] Starting Vite Highway Signage UI on http://localhost:5173 ..."
  npm --prefix frontend run dev -- --port 5173 &
  VITE_PID=$!
  trap 'kill "$UVICORN_PID" "$VITE_PID" 2>/dev/null || true' EXIT
fi

echo "[RAKSHAK-AI] Starting Streamlit fallback UI on http://localhost:8501 ..."
streamlit run app.py --server.port 8501
