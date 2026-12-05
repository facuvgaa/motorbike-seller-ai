#!/bin/sh
set -e

ollama serve &
SERVER_PID=$!

trap 'kill -TERM "$SERVER_PID"; wait "$SERVER_PID"' TERM INT

until ollama list >/dev/null 2>&1; do
  sleep 1
done

if ! ollama list | awk 'NR>1 {print $1}' | grep -Eq '^qwen-router(:latest)?$'; then
  if [ -f /models/Qwen2.5-1.5B-Instruct.Q4_K_M.gguf ]; then
    echo "Creando modelo qwen-router desde /models/Qwen2.5-1.5B-Instruct.Q4_K_M.gguf..."
    (cd /models && ollama create qwen-router -f Modelfile)
  else
    HF_BASE="${OLLAMA_HF_MODEL:-hf.co/facuvgaa/qwen-intent-security-router-motorbike:Q4_K_M}"
    echo "Archivo .gguf local no encontrado; descargando router fine-tuneado desde Hugging Face (${HF_BASE})..."
    ollama pull "$HF_BASE"
    sed "s|^FROM .*|FROM ${HF_BASE}|" /models/Modelfile > /tmp/Modelfile.hf
    ollama create qwen-router -f /tmp/Modelfile.hf
    rm -f /tmp/Modelfile.hf
  fi
fi

wait "$SERVER_PID"
