#!/bin/bash
# Keeps the side-first shadow logger running (research only, no orders).
cd /workspace/master-betting
while true; do
  python3 research/creative/shadow_logger.py --loop --interval 1800 >> research/creative/work/shadow_logger.log 2>&1
  sleep 60
done
