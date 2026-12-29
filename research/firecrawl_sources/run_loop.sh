#!/usr/bin/env bash
# Recurring Firecrawl collection loop (Nov 24 2026). Standalone: touches only research/firecrawl_sources.
# Start: nohup research/firecrawl_sources/run_loop.sh >/dev/null 2>&1 &   Stop: kill $(cat research/firecrawl_sources/run_loop.pid)
cd "$(dirname "$0")" || exit 1
exec 9>/tmp/fc_sources_loop.lock; flock -n 9 || exit 0
echo $$ > run_loop.pid; mkdir -p logs
while true; do nice -n 10 python3 run_once.py >> logs/run_loop.err 2>&1; sleep 600; done
