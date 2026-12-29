#!/bin/bash
# Detached, resumable, zero-Grok-token Reddit alpha harvester.
# Usage: ./run_reddit_alpha_continuous.sh            (continuous, every 12h)
#        ./run_reddit_alpha_continuous.sh --batch     (single pass)
# PullPush is slow/rate-limited, so background expansion leans on Firecrawl search + raw/ ingest.
cd "$(dirname "$0")" || exit 1
MODE="${1:---continuous}"
exec python3 harvest_reddit_alpha.py "$MODE" --interval-hours 12 --pages 2 --pages-adjacent 1 \
  --pp-gap 8 --comments 40 --enrich-links 15 >> continuous.out 2>&1
