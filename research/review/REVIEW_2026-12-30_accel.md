# Manager Review: accel / GB-221 accuracy-jump attribution (2026-12-30)

Reviewer: Analysis Manager (The Auditor). Reviewed Dec 30 2026, ~10:50 PM PT.
Reviewed: `research/accel/ACCEL_FINDINGS_2026-12-30.md`, `build_tickets.py`, `build_legs.py`, `analyze.py`, `changepoint.py`, `periods.py`, `decompose.py`, `legs.json`, `daily_series.json`, `periods.json`, `decomposition.json`, `multiple_testing_ledger.jsonl`.
Checklist: `research/review/ANALYSIS_REVIEW_CHECKLIST.md`.
Reviewer scripts (scratch, not committed): `/workspace/gb222_review/accel2.py`, `accel3.py`, `accel4.py`.

## Verdict: PASS WITH FIXES

The core period comparison and the Dec 27 mix-shift attribution reproduce and are directionally robust. The report changes no live default. Fixes are needed on labeling (daily table includes manual tickets), on sports causality, on the 2x2, and on holdout use for the Dec 30 recommendation. Nothing here should change the Dec 31 9:30 AM PT ladder by itself.

## Verified (reviewer re-computed from legs.json using periods.py's dedup: first occurrence across all tickets, then drop manual)
| Claim | Report | Reviewer | Status |
|---|---|---|---|
| P0 all unique legs | 3,956, 85.4% | 3,956, 85.39% | Verified |
| P0 85%+ | 2,177, 89.7% | 2,177, 89.66% | Verified |
| P1 all | 1,209, 90.8% | 1,209, 90.82% | Verified |
| P1 85%+ | 453, 90.7% | 453, 90.73% | Verified |
| Dec 30 all | 95, 95.8% | 95, 95.79% | Verified |
| Dec 30 after 8:45 AM | 71, 98.6% | 71, 98.59% | Verified |
| P0 -> P1 ask-band decomposition | mix +5.1pp, within +0.6pp of +5.7pp | decomposition.json: mix +5.10, within +0.55 of +5.65 | Verified |
| Ask-band shares P0 -> P1 | 0.90-0.95: 30% -> 66%; < 0.85: 21% -> 4%; no ask 16% -> 0% | 30.1% -> 65.2%; 20.5% -> 4.4%; 16.2% -> 0% | Verified |
| P0 -> D30 85%+ by market group | mix +5.6pp, within +0.5pp of +6.1pp | mix +5.57, within +0.54 | Verified |
| D30 market mix 85%+ | props 84% -> 6%; team totals 31%; spreads 26%; totals 21%; period 16% | P0 props 89.3%; D30 props 6.3%, team_total 30.5%, spread 26.3%, total 21.1%, period 15.8% | Verified |

Note: `legs.json` was rewritten at 10:11 PM PT, after `periods.json` (10:04 PM). Re-running with the bot-first dedup gives P0 3,960 and P1 1,237, a drift of a few legs. Conclusions unchanged, but the snapshot used should be pinned.

## Errors found

### A1: daily table labeled "bot tickets" but includes manual tickets
- Section 1 header: "Daily series (unique legs, bot tickets)". Its counts match `daily_series.json` field `unique` (all tickets), not `unique_bot`: Dec 25 284 (bot 234), Dec 26 526 (bot 462), Dec 27 475 (bot 447), Dec 29 770 (bot 587).
- Dec 30 shows 96 unique legs in the daily table but 95 in the period table (a leg first placed on an earlier day). Minor, but inconsistent.
- Period and change-point analyses are bot-only and correct. Fix the table label or the numbers.

### A2: dedup lets manual tickets remove bot legs
- `periods.py` dedups across all tickets first, then filters manual. 32 legs first seen on a Blaine-manual/untracked ticket but also placed by a bot are dropped from the bot series (27 on Dec 29). Small; dedup within bot tickets instead.

### A3: timestamp formats
- `placed_at` mixes ISO with offset, `Z` (UTC, 22 legs on Nov 28) and `"YYYY-MM-DD HH:MM:SS PT"` with a space (85 legs on Dec 25). String ordering puts the space-format legs before "T"-format legs on the same day, and Z times are 8 hours off. No period boundary falls on Dec 25 or Nov 28, so period results are unaffected, but ordering-based change points and first-placement dedup can be. Normalize to PT.

### A4: Dec 27 attribution is robust in direction, but "price mix, not skill" is slightly too strong
- Reviewer standardization: P1's ask-band mix scored at P0 band rates gives 89.93% vs P0 actual 85.39% (about +4.5pp from mix); P0 mix at P1 band rates gives 85.29% vs P1 actual 90.82%. Mix explains most of the step either way.
- But within bands it is not uniform: the 0.85-0.90 band fell 86.7% -> 82.6%, while 0.90-0.95 rose 90.1% -> 92.5%. And P1 legs had no recorded ask drop out entirely (16% -> 0%), so part of the "mix" is a data-recording change.
- Model-source mix changed sharply (P1: 44.5% no model, 12.2% market-derived). The model_grp decomposition shows mix -1.2pp, so it does not explain the gain, but it should be mentioned.
- The report already says the gain did not beat the market (actual - ask: P0 -1.3pp, P1 +0.0pp) and did not lift 85%+ legs (+1.1pp, CI [-3.0, +4.8]). That is the right reading.

### A5: Dec 30 attribution uses holdout dates to recommend a direction
- Dec 28-30 are inside the holdout (Dec 28 2026 - Feb 25 2027). The report labels them descriptive and says no threshold was tuned. But build-list item 2 (extend team/period markets to all sports) rests largely on one holdout slate (Dec 30, 95 legs, 28 games) plus P1. Treat it as a hypothesis to confirm on forward shadow slates, not a validated driver. The report's own "expect give-back, ~92-94% repeatable" caveat is appropriate.

### A6: sharp-sourced legs
- Dec 30 had 39 of 95 unique legs market-derived (sharp-sourced). Build item 3 says give them an in-house model so they qualify on merit, which is consistent with "our own model's odds". Make that condition explicit: sharp-sourced legs should not be promoted on sharp price alone.

## Checklist coverage
| Area | Status |
|---|---|
| Data integrity | Good dedup definition, unique vs ticket-leg distinction, public settlement cross-check (13,785 agree). Daily table mislabeled (A1); dedup/manual issue (A2); timestamp formats (A3) |
| Leakage | Pre-holdout for change points; holdout described and labeled. Recommendation leans on holdout slate (A5). Recal curve replay caveat disclosed |
| Stats | Wilson and game-cluster bootstrap CIs: good. Ledger has 38 entries but no p-values/FDR flags for most. Variance vs skill handled (actual vs ask, one-slate caveat). Mix-shift handled via Kitagawa |
| Sports causality | **Missing.** Attribution is entirely market/price/mix/selection. No box scores, minutes, blowouts, fouls, injuries, pace, OT, refs, matchups or role changes for why Dec 30 legs hit or the 4 misses lost (AUB team-total NO, OAK spread NO, Shamet 1+ threes YES are named but not explained in sports terms) |
| Full 2x2 | Partial: placed vs unplaced pool legs by day (Dec 30 placed 95.8% vs unplaced 91.4%). Not split into hit/miss with reasons; skipped winners/losers not explained |
| Niche factors | Not searched (e.g. defender matchups on Shamet) |
| Six-sport extrapolation | Build list covers NHL periods, MLB F5, NBA/NCAAB halves, NFL/NCAAF halves. Dec 30 had no NFL or MLB legs; say so |
| Widening-first | Respected: recommends adding legs and markets, converting accuracy into more legs per ticket for 250x-1000x |
| Blaine's rules | Side-first discussed honestly (logged only Dec 30, on for the AM batch that missed). Own-model rule: see A6. Pool size given for replays |
| Recommendations | 8 items with owner lanes and expected impact: good |
| Shadow vs live | Clear: nothing changes a live default. Later untracked folders (grader, ladder, scoreboard) appeared after the report; not reviewed here |

## Prioritized fixes

### Must-fix before this is reported as final
1. Fix the daily table label or switch it to `unique_bot` numbers (A1). Owner: accel lane.
2. Add the sports post-mortem: for Dec 30 hits and the 4 misses, and for skipped pool legs that hit/missed, give the game reasons (minutes, blowouts, pace, OT, injuries, matchups). Owner: accel lane + Loss Autopsy / Results & Grading.
3. Mark the Dec 30 market-mix driver as a hypothesis pending forward shadow confirmation, since it is drawn from holdout dates (A5). Owner: accel lane.

### Nice-to-have
- Dedup within bot tickets (A2); normalize timestamps to PT (A3).
- Report within-band changes and the no-ask recording change alongside the mix share (A4).
- Add FDR flags to the accel ledger.
- Pin the legs.json snapshot (hash or timestamp) in the report.
- State explicitly that sharp-sourced legs need an in-house model before they count as model legs (A6).
