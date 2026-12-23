#!/bin/sh
# ./run.sh        build and open to this computer only
# ./run.sh phone  same, and also open to phones on your Wi-Fi
# ./run.sh dev    live reload while editing
# ./run.sh test   run every check
set -eu
cd "$(dirname "$0")"
PORT="${PORT:-8000}"
mode="${1:-start}"

need() { command -v "$1" >/dev/null || { echo "Pratyaksh needs $1. Please install it first."; exit 1; }; }
need python3
need npm

[ -x .venv/bin/python ] || python3 -m venv .venv
if ! cmp -s requirements.txt .venv/installed.txt; then
  .venv/bin/python -m pip install --quiet --disable-pip-version-check -r requirements.txt
  cp requirements.txt .venv/installed.txt
fi
if ! cmp -s web/package-lock.json web/node_modules/installed.json; then
  npm --prefix web ci --no-fund --no-audit
  cp web/package-lock.json web/node_modules/installed.json
fi

serve() { exec .venv/bin/python -m uvicorn server.app:app --host "$1" --port "$PORT"; }

case "$mode" in
  start)
    npm --prefix web run build
    echo "Open http://localhost:$PORT"
    serve 127.0.0.1 ;;
  phone)
    npm --prefix web run build
    ip="$(ipconfig getifaddr en0 2>/dev/null || hostname -I 2>/dev/null | cut -d' ' -f1 || true)"
    echo "On this computer:       http://localhost:$PORT"
    echo "On a phone, same Wi-Fi: http://${ip:-YOUR-COMPUTER-IP}:$PORT"
    serve 0.0.0.0 ;;
  dev)
    .venv/bin/python -m uvicorn server.app:app --reload --reload-dir server --port "$PORT" &
    api=$!
    trap 'kill $api 2>/dev/null' EXIT INT TERM
    API_PORT="$PORT" npm --prefix web run dev ;;
  test)
    # The server tests and the web build don't depend on each other.
    .venv/bin/python -m pytest -q &
    tests=$!
    npm --prefix web run build || { wait "$tests" || true; exit 1; }
    wait "$tests"
    npm --prefix web run test:layout ;;
  *) echo "Use: ./run.sh [phone|dev|test]"; exit 1 ;;
esac
