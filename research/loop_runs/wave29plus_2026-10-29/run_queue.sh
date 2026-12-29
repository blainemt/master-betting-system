#!/bin/bash
cd /workspace/master-betting
D=research/loop_runs/wave29plus_2026-10-29
for W in W29 W30 W31 W32; do
  [ -f $D/${W}_SUMMARY.md ] && continue
  bash /workspace/codex-usage.sh >> $D/logs/queue.log 2>&1 || { echo "codex budget low, stop" >> $D/logs/queue.log; exit 1; }
  echo "$(date) start $W" >> $D/logs/queue.log
  cat $D/prompts/COMMON.md $D/prompts/$W.md | timeout 7200 codex exec -m gpt-6.1-sol -s danger-full-access --skip-git-repo-check -C /workspace/master-betting > $D/logs/$W.log 2>&1
  echo "$(date) end $W rc=$?" >> $D/logs/queue.log
done
echo "$(date) queue done" >> $D/logs/queue.log
