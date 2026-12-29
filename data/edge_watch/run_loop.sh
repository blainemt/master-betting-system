#!/bin/bash
cd /workspace/master-betting
while true; do
  h=$(date +%H); m=$(date +%H%M)
  if [ $h -ge 9 ] && [ $h -le 20 ] && { [ $m -lt 1420 ] || [ $m -gt 1450 ]; }; then
    timeout 120 python3 research/grok_work/edge_hunts_2026-11-14/news_latency_watch.py >> data/edge_watch/watch.log 2>&1
  fi
  sleep 180
done
