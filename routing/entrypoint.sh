#!/bin/sh
set -e

ollama serve &
SERVER_PID=$!

trap 'kill -TERM "$SERVER_PID"; wait "$SERVER_PID"' TERM INT

until ollama list >/dev/null 2>&1; do
  sleep 1
done

if ! ollama list | awk 'NR>1 {print $1}' | grep -Eq '^qwen-router(:latest)?$'; then
  echo "Creando modelo qwen-router desde /models/Modelfile..."
  (cd /models && ollama create qwen-router -f Modelfile)
fi

wait "$SERVER_PID"
