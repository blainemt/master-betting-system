You are working in /workspace/master-betting. Follow research/self_loop/BLAINE.md: commit locally only, never push, place NO bets/orders/RFQs, never alter frozen lists or existing data/real_bets, don't restart :8787/recorder, never delete. Other Codex runs active; git add ONLY your new files under research/codex_nov5_today_only/ and research/live_snipe/nov5/today_only/. DISK TIGHT (~17GB free): no multi-MB dumps; eligible cands + exclusion counts only; no bulk market dumps.

CONTEXT (Blaine Nov 5 ~5:02 PM PT):
[t846u] "And when you put the kalshi bets in for the day I want them to be game and player props for THAT day"
[t847u] "Yes so can you remake some for $1.5 for TODAY"
Parent authorized THREE NEW tickets: targets >=100x, >=250x, >=500x at actual fill, MAX $1.50 all-in EACH (fees included), $4.50 extra today. Prior 7 filled tickets stay. Speculative; do NOT edit/fake cert files; do NOT invent probabilities or claim calibrated joint hit chance.

CRITICAL SAME-DAY RULE (this is why earlier builds failed his intent):
- EVERY leg's event must start on calendar date 2026-11-05 in America/Los_Angeles.
- Independently verify tip times from ESPN/official schedule (see research/codex_nov5_today_only/today_ok_games.json as a seed — re-verify live).
- DO NOT include Sun Nov 8 / Mon NFL or any future-day games to pad multipliers.
- Still-pregame at selection AND leave >=20 min buffer before tip. Exclude anything live or <20 min.
Verified remaining usable slate at ~5:03 PM PT (re-check):
  NBA ORL@PHX ~6:00 PM PT; MIA@GSW ~7:00 PM PT
  NHL NSH@COL ~6:30 PM PT
  CBB PENN@ILL ~5:30 (tight), BCU@TTU ~6:00, CP@ARIZ ~7:30 — only if still pregame with buffer
EXCLUDE: JAX@BAL (~5:15, too close), all 4–5 PM NHL/CFB/CBB already started or <20 min.

TASK: build for place_ab.py:
 - research/live_snipe/nov5/today_only/chosen_T100.json  (posted high enough that a fill can clear >=100x; aim posted >=~140x)
 - research/live_snipe/nov5/today_only/chosen_T250.json  (posted for >=250x fill; aim >=~360x)
 - research/live_snipe/nov5/today_only/chosen_T500.json  (posted for >=500x fill; aim >=~720x)
Same JSON shape as research/live_snipe/nov5/spec_alts/chosen_X100.json. Each leg `p` = OUR model prob (never market as p). Drop unscorable markets.

ONE pool: all remaining SAME-DAY player props AND game lines (NBA/NHL/CBB/CFB if any still OK). Rank by model_p vs live yes_ask; no sport quotas; no silent weekend NFL. Prefer 1 leg/game when possible; allow >1/game only if needed for multipliers AND weakly correlated. Overlap tickets OK (T500 extends T250 extends T100).

If a target cannot be reached with honest same-day model-scored legs, write chosen_T*.blocked.json with reason — NEVER pull in future-day games, NEVER invent p, NEVER quietly deliver below-target. Partial success (e.g. only T100+T250) is fine.

Reuse/adapt research/codex_nov5_best_mix/run.py and research/codex_nov5_spec_alts/{capture,score,build}_spec.py but HARD-FILTER start date == 2026-11-05 PT. Auth GETs: exec(open('/tmp/kq.py').read().split('import sys')[0]).

Deliverables:
- chosen_T*.json and/or chosen_T*.blocked.json
- research/live_snipe/nov5/today_only/cands_eligible.json (eligible only, small)
- research/live_snipe/nov5/today_only/exclusion_summary.json (counts; include same_day_filter / future_day_rejected counts)
- research/codex_nov5_today_only/REPORT.md with: every leg's local tip PT date, prop vs game mix, NBA/NHL prop inclusion/exclusion reasons, posted mult, suggested MIN_MULT (=100/250/500)
Speed: PENN@ILL ~5:30 if used; ORL tip 6:00. Write chosen files ASAP. Commit locally only your new files.
DO NOT place/RFQ/accept/touch data/real_bets.
