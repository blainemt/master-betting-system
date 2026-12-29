# Grok round 059 PREREG — forward held-out scoring of already-frozen rules (no tuning)

Written Dec 16 2026 ~7:40 AM PT, committed BEFORE any step below is run. Paper only: no bets, orders, RFQs or quotes; no protected DB opened (master.db, odds_hist.db, pm.db, snapshots.db); no process touched; no ticket-building change.

## Context
Round 057 (synthesis) recommends pausing exposed scoring; the next useful step is held-out scoring of FROZEN rules on new slates. Round 058 scored nothing forward. This round scores only rules whose freeze commit predates the games, exactly as frozen.

Pre-run data check (counts only, no outcomes): research/forward_tracker/log.jsonl has, for tip dates Dec 14+, only NCAAB rows (Dec 14: 1,355 legs; Dec 15: 5 moneyline legs; Dec 16–17: pregame, unplayed). No NHL or NBA tracker rows after Dec 13.

## Steps (all unchanged frozen code)
1. Round 001 held-out (frozen Dec 9, PREREG/AMENDMENT): `heldout_r001.py --from 2026-12-10 --to 2026-12-15 --out heldout_2026-12-10_2026-12-15`. Pass = K=12 date-bootstrap CI of realized/ask-product entirely below 1.0 on >= 5 held-out dates (direction "asks overstate"). Also, descriptive only, round 001's frozen R_ask single ticket (K=12, top 12 games by best-leg ask, one ticket per date; code copied verbatim from round_001/run_r001_amended.py) on the same held-out rows: misses per date, all-hit count, excess misses vs Σ(1−ask). At most 6 tickets: no call.
2. `score_day.py --date 2026-12-15` (Dec 15 has no daily/ folder).
3. Item — interim held-out scoring of two frozen leg-level rules never scored past Dec 10:
   a. Round 003 (frozen Dec 10 1:26 AM PT, commit 8484d0687): `round_003/run_r003.py --from 2026-12-10 --to 2026-12-15`. Frozen bar: need >= 5 dates with >= 100 YES legs; pass = Q1 YES (overs y − ask) game-CI entirely below 0. Frozen window is Dec 10–16, so Dec 16 is still missing: this is an INTERIM read; a pass on the interim is reported as interim, not final.
   b. Round 008 (frozen Dec 10 9:50 PM PT, HELDOUT_FREEZE.md, commit 76332de6c): `round_008/run_r008.py --from 2026-12-11 --to 2026-12-15`. Frozen bar: PASS if pooled EDGE (p ≥ ask+.03) y−ask game-CI upper < 0 with >= 5 dates and >= 300 EDGE legs; FAIL if point ≥ 0; else INCONCLUSIVE. Window Dec 11–17: INTERIM only; the freeze says the verdict needs the full window.
   c. Supplementary (not the frozen bar): date-clustered bootstrap CI (2,000, seed 20261210) for r003 Q1 YES and D, from a copy of run_r003.py's row construction (supp_r003_dateci.py). r008 already prints date CIs.
4. Readiness count (no scoring) for the NHL/prop freezes: FREEZE_R028_SEL, FREEZE_R036_PAIR, FREEZE_R037_PAIR_50_100, FREEZE_R038_PAIR_500 (all Dec 16+ only, Dec 15 excluded, need a settled NHL pool with placement asks outside snapshots.db and DFO captures), round 022 HELDOUT_FREEZE_R022 (Dec 15–21, complete KXNBAPTS/3PT/NHLPTS/AST pool with ask age ≤ 3 h), round 050 proposal (not frozen). Expected: 0 scoreable held-out dates for each (Dec 16 games unplayed at run time). DFO capture recency checked read-only on data/lineups.db (single MAX query, mode=ro; not a protected DB).

## Look accounting / honesty
Held-out dates Dec 10–14 were already scored leg-level by score_day (daily/ reports show ncaab/total/yes vs ask by date) and r001 Q1 by round 013. So these outcomes are not unseen by the loop, but no rule here was changed after Dec 9/10; the rules are frozen and are applied verbatim. Few dates (≤ 6) → any call carries a date-count caveat; < 5 eligible dates = INCONCLUSIVE by rule.

## Decision on ticket building
Only a frozen-bar PASS (final, not interim) may be cited as support for a ticket-building change, and even then this round changes nothing.
