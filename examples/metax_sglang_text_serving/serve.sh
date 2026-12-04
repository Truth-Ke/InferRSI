#!/usr/bin/env bash
# Launch a single-node SGLang server on the caller's MetaX devices.
set -euo pipefail

: "${MODEL_PATH:?set MODEL_PATH}"
: "${SGLANG_PYTHON:?set SGLANG_PYTHON}"
: "${GPUS:?set GPUS to comma-separated device IDs}"
: "${PORT:=30000}"
: "${SERVED_MODEL_NAME:=model}"

if [[ ! "$GPUS" =~ ^(0|[1-9][0-9]*)(,(0|[1-9][0-9]*))*$ ]]; then
  echo "GPUS must contain comma-separated device IDs" >&2
  exit 2
fi
IFS=',' read -r -a gpu_ids <<< "$GPUS"
: "${TP_SIZE:=${#gpu_ids[@]}}"
if [[ "$TP_SIZE" != "${#gpu_ids[@]}" ]]; then
  echo "GPUS must name one device per tensor-parallel rank" >&2
  exit 2
fi
declare -A seen=()
for gpu in "${gpu_ids[@]}"; do
  if [[ -v "seen[$gpu]" ]]; then
    echo "Duplicate GPU ID: $gpu" >&2
    exit 2
  fi
  seen[$gpu]=1
done

if [[ -n "${SGLANG_SOURCE:-}" ]]; then
  export PYTHONPATH="$SGLANG_SOURCE${PYTHONPATH:+:$PYTHONPATH}"
fi
export MACA_VISIBLE_DEVICES="$GPUS" CUDA_VISIBLE_DEVICES="$GPUS"
export NO_PROXY="127.0.0.1,localhost,::1${NO_PROXY:+,$NO_PROXY}"
export no_proxy="$NO_PROXY"

exec "$SGLANG_PYTHON" -u -m sglang.launch_server "$@" \
  --model-path "$MODEL_PATH" --served-model-name "$SERVED_MODEL_NAME" \
  --tp-size "$TP_SIZE" --host 127.0.0.1 --port "$PORT"
