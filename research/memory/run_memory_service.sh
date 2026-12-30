#!/usr/bin/env bash
# Lightweight restart loop for Blaine Instruction Memory Service (127.0.0.1:8798).
# Does NOT touch forever2.sh, stall_watchdog, recorder, or :8787.
set -u

export BLAINE_MEMORY_HOST="${BLAINE_MEMORY_HOST:-127.0.0.1}"
export BLAINE_MEMORY_PORT="${BLAINE_MEMORY_PORT:-8798}"
export BLAINE_MEMORY_DATA_DIR="${BLAINE_MEMORY_DATA_DIR:-/var/tmp/memory_bench/hybrid_v2_data}"
export FASTEMBED_CACHE_PATH="${FASTEMBED_CACHE_PATH:-/var/tmp/memory_bench/hf_cache/fastembed}"
export HF_HOME="${HF_HOME:-/var/tmp/memory_bench/hf_cache}"

PY="/var/tmp/memory_bench/venv_base/bin/python"
SVC="/workspace/master-betting/research/memory/memory_service.py"
LOG="/var/tmp/memory_bench/memory_service.log"
PIDFILE="/var/tmp/memory_bench/memory_service_loop.pid"

echo "$$" > "$PIDFILE"
echo "[$(date -Iseconds)] Starting Blaine Memory Service supervisor on ${BLAINE_MEMORY_HOST}:${BLAINE_MEMORY_PORT}" >> "$LOG"

while true; do
  "$PY" "$SVC" >> "$LOG" 2>&1
  EC=$?
  echo "[$(date -Iseconds)] memory_service exited (code=$EC); restarting in 2s..." >> "$LOG"
  sleep 2
done
