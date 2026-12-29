# Grok round 013 PREREG — last-hour drift toward favorites in the top band? (falsification of r010 watch item)

Written 2026-12-15 ~9:40 PM PT by Grok, before running. Paper only. EXPOSED dates (Dec 3–10 PT tips), not OOS.
State: steps 1–2 this round run heldout_r001.py --from 2026-12-10 --to 2026-12-14 and score_day.py for Dec 11–14 (Dec 15 games in progress). Frozen r003/r008/r009/r010 (Dec 11–17), r011/r012 (Dec 12–18) windows are NOT complete → not run (no partial-window runs). Round 450 untouched. No Dec 11+ quote data used here.
Item: IDEA_QUEUE CURRENT/P items are DONE / BLOCKED / WAITING (Scout #243 is IN PROGRESS by Codex round 496, not taken). This falsifies the claim in round_010/REPORT.md (carried as a watch item through r012): "inside the top band the ≤1 h sub-bucket leans negative (−1.0pp) while 1–3 h is +1.7pp; pooled near zero could hide a last-hour drift toward favorites."

Look rule: forward-tracker Dec 3–10 legs are CLOSED (3 looks). Use the r012 DISJOINT leg set (quote_time_log tickers never in forward_tracker/log.jsonl); look #2 on that set, new question (lead-time drift, not spread width).
Design (within-leg, removes leg-mix confound of r010's between-leg split): for each (ticker, side), LATE = snapshot with 5 ≤ minutes_to_tip ≤ 60 closest to 30 min; EARLY = snapshot with 90 ≤ minutes_to_tip ≤ 180 closest to 120 min. bid > 0, 1c ≤ spread ≤ 15c at each snapshot. Result yes/no from results.jsonl or public Kalshi markets (finalized/settled). Lead quantiles (tip − snapshot) printed first.
Primary cohort: late mid in [.95, .995], one side per ticker. A = y − mid_late; B = y − mid_early (same legs); A − B = mid_early − mid_late. Game-cluster bootstrap 5000, seed 20261215.
Decision: SUPPORTED (drift real) if A CI upper < 0 AND A − B CI upper < 0; FALSIFIED if both A CI and A − B CI include 0; else INCONCLUSIVE.
Secondary (descriptive): cohort banded by EARLY mid (avoids selecting legs that drifted up), y − ask_late, LODO A − B, sport × market (n ≥ 30).
No ticket change from this round (exposed). Script: run_r013.py (committed with this file).
