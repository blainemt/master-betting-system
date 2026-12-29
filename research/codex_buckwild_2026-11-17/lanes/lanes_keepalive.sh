#!/usr/bin/env bash
# Respawns lanes_supervisor.sh if it ever exits (flock inside prevents duplicates). Deletes nothing.
cd /workspace/master-betting
while true; do bash research/codex_buckwild_2026-11-17/lanes/lanes_supervisor.sh; sleep 120; done
