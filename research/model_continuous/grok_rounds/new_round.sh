#!/usr/bin/env bash
# Creates the next grok_rounds/round_NNN folder (NEW files only) and prints context. Touches nothing else.
set -u
D=/workspace/master-betting/research/model_continuous/grok_rounds
n=$(ls -1d "$D"/round_[0-9][0-9][0-9] 2>/dev/null | sed 's/.*round_//' | sort -n | tail -1)
n=$((10#${n:-0}+1)); r=$(printf '%s/round_%03d' "$D" "$n"); mkdir -p "$r"
echo "created $r"; echo "--- last verdicts"; for f in $(ls -1d "$D"/round_[0-9][0-9][0-9] | tail -2); do echo "$f"; tail -n 1 "$f/REPORT.md" 2>/dev/null | cut -c1-400; done
echo "--- codex usage: locked until 2026-12-15 21:53 PT (per Blaine/agents)"; date
