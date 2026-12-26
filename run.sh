#!/bin/sh
# ./run.sh        build and open to this computer only
# ./run.sh phone  same, and also open to phones on your Wi-Fi (needed for the camera)
# ./run.sh demo   example sites with the clock set to 9:30 pm; add "phone" to open it to phones
# ./run.sh dev    live reload while editing
# ./run.sh test   run every check
# ./run.sh examples  check four simulated night videos and explain each answer
# ./run.sh results   measure the night checker again, then with each part switched off (takes several minutes)
set -eu
cd "$(dirname "$0")"
PORT="${PORT:-8000}"
mode="${1:-start}"
extra="${2:-}"

need() { command -v "$1" >/dev/null || { echo "Pratyaksh needs $1. Please install it first."; exit 1; }; }
need python3

[ -x .venv/bin/python ] || python3 -m venv .venv
if ! cmp -s requirements.txt .venv/installed.txt; then
  .venv/bin/python -m pip install --quiet --disable-pip-version-check -r requirements.txt
  cp requirements.txt .venv/installed.txt
fi
case "$mode" in
  examples) exec .venv/bin/python -m eval.examples ;;
  results)
    .venv/bin/python -m eval.night_checker final
    .venv/bin/python -m eval.slow_torch
    exec .venv/bin/python -m eval.ablation ;;
esac

# Demo data goes to a new temporary folder, so it never mixes with real records.
if [ "$mode" = demo ] || [ "$extra" = demo ]; then
  PRATYAKSH_DATA="$(mktemp -d "${TMPDIR:-/tmp}/pratyaksh-demo.XXXXXX")"
  export PRATYAKSH_DATA PRATYAKSH_DEMO_CLOCK=21:30 PRATYAKSH_CODE="${PRATYAKSH_CODE:-example}"
  [ "$mode" = demo ] && mode="${extra:-start}"
  demo=yes
fi

need npm
if ! cmp -s web/package-lock.json web/node_modules/installed.json; then
  npm --prefix web ci --no-fund --no-audit
  cp web/package-lock.json web/node_modules/installed.json
fi

serve() {
  host="$1"; shift
  [ "${demo:-}" = yes ] && .venv/bin/python -m eval.demo
  echo "Engineer code, needed once to create an engineer account: $(.venv/bin/python -m server.access)"
  exec .venv/bin/python -m uvicorn server.app:app --host "$host" --port "$PORT" "$@"
}

case "$mode" in
  start)
    npm --prefix web run build
    echo "Open http://localhost:$PORT"
    serve 127.0.0.1 ;;
  phone)
    need openssl
    npm --prefix web run build
    ip="$(ipconfig getifaddr en0 2>/dev/null || hostname -I 2>/dev/null | cut -d' ' -f1 || true)"
    [ -n "$ip" ] || { echo "Connect this computer to Wi-Fi first."; exit 1; }
    # Phones only allow the camera and location on https, so make a certificate for this address.
    cert="data/local/https-$ip"
    if ! openssl x509 -checkend 86400 -noout -in "$cert.crt" >/dev/null 2>&1; then
      mkdir -p data/local
      (umask 077; openssl req -x509 -newkey rsa:2048 -nodes -days 90 -subj "/CN=Pratyaksh" \
        -addext "subjectAltName=IP:$ip,DNS:localhost" -keyout "$cert.key" -out "$cert.crt" 2>/dev/null)
    fi
    echo "On a phone, same Wi-Fi: https://$ip:$PORT"
    echo "The phone will warn that the connection isn't private, because this computer made its own"
    echo "certificate. That is expected here: choose Advanced, then continue."
    serve 0.0.0.0 --ssl-keyfile "$cert.key" --ssl-certfile "$cert.crt" ;;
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
    npm --prefix web run test:pages ;;
  *) echo "Use: ./run.sh [phone|demo|dev|test|examples|results]"; exit 1 ;;
esac
