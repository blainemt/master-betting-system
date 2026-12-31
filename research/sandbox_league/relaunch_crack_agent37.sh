#!/usr/bin/env bash
set -euo pipefail
cd /workspace/master-betting
exec python3 research/sandbox_league/relaunch_crack_league.py \
  --compute agent37 \
  --seed 20261231 \
  --pop 1500 \
  --gens 8 \
  --max-cost 1.0 \
  "$@"
