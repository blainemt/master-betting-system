#!/usr/bin/env bash
# Runs after loop.sh finishes; continues rounds forever with storage hygiene. Paper only.
cd /workspace/master-betting
D=research/codex_buckwild_2026-11-17
while pgrep -f "$D/loop.sh" >/dev/null; do sleep 120; done
cleanup(){
  # safe space freeing only: caches, temp, gzip old logs. No research/data deletion.
  rm -rf ~/.cache/pip /tmp/pip-* 2>/dev/null; npm cache clean --force >/dev/null 2>&1
  find /tmp -maxdepth 1 -mtime +2 -user "$(id -un)" -exec rm -rf {} + 2>/dev/null
  find data/logs research -name '*.log' -size +5M -mtime +1 -exec gzip -q {} \; 2>/dev/null
  echo "$(date) cleanup: $(df -h / | tail -1 | awk '{print $4" free, "$5" used"}')" >> $D/STATUS.txt
}
i=13
while true; do
  R=$D/round_$i; mkdir -p $R
  if [ ! -f $R/REPORT.md ]; then
    printf '%s\n\nROUND %s. Critique every prior round as Blaine would; brainstorm at least 5 unconventional hypotheses; pick the highest-value one; preregister it; run it. Every ~4th round instead consolidate: re-grade all settled real/paper legs, refresh calibration on the latest out-of-sample data, and score any preregs whose forward sets have now settled (never peek early). Also free disk if under 25 GB free: compress or archive bulky derived files you made (no deleting raw data or others files). Write %s/PREREG.md before testing and %s/REPORT.md after. git add only your files; commit locally.\n' "$(cat $D/BRIEF.md)" "$i" "$R" "$R" > $R/PROMPT.md
    timeout 3h nice -n 5 codex exec --dangerously-bypass-approvals-and-sandbox -C /workspace/master-betting -c model_reasoning_effort=xhigh "$(cat $R/PROMPT.md)" > $R/codex.log 2>&1 < /dev/null
    if rg -q "usage_limit_exceeded" $R/codex.log; then echo "$(date) codex usage limit at round $i; sleeping 1h" >> $D/STATUS.txt; mv $R/codex.log $R/codex.limit.$(date +%s).log; sleep 3600; continue; fi
    echo "$(date) round $i done" >> $D/STATUS.txt
  fi
  cleanup; i=$((i+1))
done
