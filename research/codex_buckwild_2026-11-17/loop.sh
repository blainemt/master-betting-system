#!/usr/bin/env bash
cd /workspace/master-betting
D=research/codex_buckwild_2026-11-17
for i in $(seq 1 12); do
  R=$D/round_$i; mkdir -p $R
  [ -f $R/REPORT.md ] && continue
  case $i in
    1) EXTRA="ROUND 1 FOCUS: repair first. Fix the failing daily grading (data/iteration, models/iterate.py), grade every unsettled real and paper leg from Nov 15-16 from recorded finals, and settle the Nov 16 H_SPREAD/GAPBLEND data that exists (note that the 15:30 capture was missed; don't fabricate it). Then start the first improvement experiment.";;
    *) EXTRA="Critique every prior round as Blaine would, brainstorm at least 5 unconventional hypotheses (market microstructure, line movement, closing-line value, injury/news lag, cross-market coherence, player usage, correlation-aware joint pricing, better calibration on top of market prices), pick the highest-value one, preregister it, then run it.";;
  esac
  printf '%s\n\n%s\n\nWrite your preregistration to %s/PREREG.md before testing, run it fully, then write %s/REPORT.md (what you tried, OOS results with CIs, promoted or not, honest edge estimate, best next step). git add only your files and commit locally.\n' "$(cat $D/BRIEF.md)" "$EXTRA" "$R" "$R" > $R/PROMPT.md
  timeout 3h nice -n 5 codex exec --dangerously-bypass-approvals-and-sandbox -C /workspace/master-betting -c model_reasoning_effort=xhigh "$(cat $R/PROMPT.md)" > $R/codex.log 2>&1 < /dev/null
  if rg -q "usage_limit_exceeded" $R/codex.log; then echo "$(date) codex usage limit hit at round $i" >> $D/STATUS.txt; exit 0; fi
  echo "$(date) round $i done" >> $D/STATUS.txt
done
