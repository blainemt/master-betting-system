#!/bin/bash
cd /workspace/master-betting
D=research/loop_runs/gap_register_2026-10-30
W=$1
echo "$(date) start $W" >> $D/logs/queue.log
cat $D/prompts/COMMON.md $D/prompts/$W.md | sed "s/<WAVE>/$W/g" | timeout ${TO:-21600} codex exec -m gpt-6.1-sol -s danger-full-access --skip-git-repo-check -C /workspace/master-betting > $D/logs/$W.log 2>&1
echo "$(date) end $W rc=$?" >> $D/logs/queue.log
