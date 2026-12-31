historical results can only KILL an idea or NOMINATE it for a forward paper test. Nothing goes live without Blaine's approval.

# CLA-830 Failure-Mode and Post-Mortem Review — Follow-through on CLA-802 (pass 3)

**Verdict: KILL the current CLA-802-compliant game-line ticket universe as a source of positive after-fee hit-rate edge in this historical graded-leg corpus; NOMINATE only two zero-stake forward shadow candidates (NCAAB tight-spread legs/slips; NCAAF high-ask + NO-only shadow) plus the pre-bet audit fixes.** No rule reaches the forward promotion bar (`t >= 3`), no live changes, and no claim of profitability. Research/spec only; no bets, RFQs, production edits, databases, credentials, commits, or pushes.

## 0. Scope, reference-input availability, and data

- The brief named `research/claude_handoff/real_tickets_export.csv` and `real_ticket_legs_export.csv`, and derived JSONL/CSV postmortem files. **Those files are not present in this cloud worktree** (searched the worktree and project tree). Therefore this review uses the **SHA-256-verified graded-leg corpus** as the post-mortem leg panel and uses the embedded CLA-802 report for the ticket-level/live-layer findings. No ticket-level counts are invented; simulated 16-leg slips below are explicitly labeled.
- Dataset: `/home/node/Projects/daex-cloud-bundles/.daex/worktrees/lane2-combo-multiplier-5fb10a73/data/kalshi_legs/kalshi_legs_85_95_pregame_2025-11-03_2026-12-26.csv.gz`; SHA-256 `1c2ae1c77fc68815651d1cb57133ef42b8ee41e9ae0ece7c909fb7845d5dca28` verified (**50,022 rows**; columns exactly the required 13).
- Filters: core 6 sports only (NBA, NFL, NHL, NCAAB, NCAAF, MLB); rows dated after 2026-12-26 discarded; asks 0.85-0.95 inclusive. All 50,022 rows retained; **0 excluded** (0 unsupported sport, 0 after date cap, 0 ticker/sport mismatch, 0 bad ask/outcome, 0 duplicate quote key). 23 ticker prefixes each map uniquely to one sport. MLB has **0 rows**; soccer, tennis and UFC are absent.
- All historical dates were previously researched; nothing here is confirmatory or live. Entry = ask; taker fee per contract = `0.07 * P * (1 - P)` dollars (never ×100); net profit = `outcome_hit - ask - fee`. Standard errors cluster separately by game and date; the larger available SE is reported. Splits: train `<= 2026-09-30`; test `2026-10-01..2026-11-30`; holdout `2026-12-01..2026-12-26`. Selection uses train only.
- **Strict sport isolation:** every metric, rule, calibration, slip, and counterfactual is computed separately per sport. No cross-sport features, fitted models, rankings, calibration, or pooled claims. No soccer/tennis/UFC.

## 1. Baseline and failure-mode definitions

### 1.1 CLA-802-compliant baseline B0

B0 is the pre-bet game-line universe that corresponds to CLA-802's compliant families inside this 0.85-0.95 file:

- leg is a **game line** (`leg_type in {game_total, game_team}`), which covers CLA-802 boosters (tail-total NO, alt-spread NO, moneyline NO) and core game lines (moneyline/spread/total YES);
- `0.90 <= ask <= 0.95` (the K4/pass-3 floor for game-line boosters; the file has no ask >= 0.96 anchors);
- `ask - bid <= 0.02`;
- `10 <= quote_minutes_before_start <= 360`;
- protected-picks guard is irrelevant for game lines; it remains mandatory for every Kalshi ticket. **YES player props are anchors only with exact `*PROT` and ask >= 0.96**, neither of which exists in this file (`protected_tag_present_rows = 0`); all player_yes rows are excluded from B0. Player_no ceilings are outside CLA-802's compliant family set (CLA-802 §3.1 notes player NO ceilings were banned/misleading) and are also excluded.

Failure review is two-sided:

- **Included failures (misses / false positives):** B0 legs with `outcome_hit = 0`, especially classes whose misses exceed what the ask price implies (`excess_misses_vs_ask = misses - sum(1 - ask)` > 0).
- **Excluded winners (passed winners / false negatives):** non-B0 legs with `outcome_hit = 1`, tallied by exclusion reason (missing `*PROT`/ask<96c, player_no, ask<0.90, spread>0.02, quote window). A cohort with many excluded winners is only a useful counterfactual if its cohort hit rate exceeds cost; counts alone are misleading.

### 1.2 Graded-leg coverage by sport and split

| Sport | train (legs / games / dates) | test | holdout | B0 train / test / holdout |
|---|---:|---:|---:|---:|
| NBA | 0 / 0 / 0 | 4,657 / 248 / 33 | 8,958 / 145 / 22 | 0 / 2,113 / 1,477 |
| NFL | 402 / 7 / 2 | 5,005 / 65 / 27 | 503 / 39 / 12 | 0 / 0 / 261 |
| NHL | 0 / 0 / 0 | 702 / 232 / 32 | 1,501 / 141 / 19 | 0 / 288 / 203 |
| NCAAB | 2,004 / 1,115 / 132 | 9,644 / 1,168 / 28 | 5,830 / 729 / 19 | 913 / 1,928 / 2,235 |
| NCAAF | 523 / 362 / 15 | 10,293 / 944 / 43 | 0 / 0 / 0 | 246 / 3,530 / 0 |
| MLB | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |

Note the population breaks: NBA/NHL do not appear before Oct 21, 2026; NFL train is 7 player-prop-heavy games on 2 dates while its holdout is game lines only; NCAAF has no holdout; NCAAB train is the prior 2025-26 season; MLB is absent.

### 1.3 B0 baseline results (the failure to explain)

| Sport | Split | B0 n | Games | Dates | Hit rate | Mean ask | Gap (hit-ask) | Net $/leg | Misses | Excess misses vs price | Brier | Larger cluster SE | t |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA | test | 2,113 | 230 | 32 | 0.9134 | 0.9266 | -0.0132 | -0.0180 | 183 | +27.99 | 0.0791 | 0.00858 | -2.10 |
| NBA | holdout | 1,477 | 134 | 20 | 0.9127 | 0.9287 | -0.0160 | -0.0206 | 129 | +23.66 | 0.0797 | 0.01557 | -1.32 |
| NFL | holdout | 261 | 34 | 8 | 0.9349 | 0.9259 | +0.0090 | +0.0042 | 17 | -2.35 | 0.0609 | 0.0212 | +0.20 |
| NHL | test | 288 | 214 | 31 | 0.9132 | 0.9213 | -0.0081 | -0.0132 | 25 | +2.34 | 0.0791 | 0.01678 | -0.79 |
| NHL | holdout | 203 | 138 | 19 | 0.8966 | 0.9205 | -0.0239 | -0.0290 | 21 | +4.86 | 0.0940 | 0.02176 | -1.33 |
| NCAAB | train | 913 | 504 | 116 | 0.9398 | 0.9260 | +0.0137 | +0.0089 | 55 | -12.53 | 0.0567 | 0.01099 | +0.81 |
| NCAAB | test | 1,928 | 730 | 27 | 0.9253 | 0.9246 | +0.0007 | -0.0041 | 144 | -1.37 | 0.0689 | 0.00757 | -0.54 |
| NCAAB | holdout | 2,235 | 605 | 17 | 0.9078 | 0.9259 | -0.0180 | -0.0228 | 206 | +40.31 | 0.0837 | 0.01054 | -2.16 |
| NCAAF | train | 246 | 198 | 14 | 0.9390 | 0.9220 | +0.0170 | +0.0120 | 15 | -4.19 | 0.0577 | 0.01629 | +0.74 |
| NCAAF | test | 3,530 | 601 | 43 | 0.9127 | 0.9230 | -0.0102 | -0.0152 | 308 | +36.03 | 0.0792 | 0.00770 | -1.98 |
| MLB | all | 0 | 0 | 0 | NA | NA | NA | NA | 0 | NA | NA | NA | NA |

- In every split with sample size, B0's excess misses are positive except NFL holdout (n=261, t=0.20, not significant) and NCAAB train/test (near-zero or favorable before fee; test still loses after fee and holdout degrades sharply).
- NCAAB train→test→holdout decays from +0.0137 gap to +0.0007 to -0.0180. NCAAF train +0.0170 becomes test -0.0102. This is the central post-mortem failure: **historical favorable calibration did not persist across season/regime**, and fee drag turns even near-zero gaps into losses.

## 2. Two-sided counterfactuals: what failed, what was passed, and what would have helped

### 2.1 Included losers by class (B0 only; misses and excess misses)

| Sport/split | Class | B0 n | B0 misses | Excess misses vs ask | Read |
|---|---|---:|---:|---:|---|
| NBA test | alt-spread NO | 1,054 | 104 | +27.03 | Worst included class; pays high ask, misses too often |
| NBA test | total-floor YES | 583 | 57 | +14.19 | Second failure |
| NBA test | tail-total NO | 470 | 22 | -12.67 | Better than price (only strong NBA cell) |
| NBA holdout | alt-spread NO | 733 | 75 | +23.75 | Failure repeats |
| NBA holdout | total-floor YES | 388 | 34 | +6.29 | Failure repeats |
| NBA holdout | tail-total NO | 356 | 20 | -6.37 | Repeats favorable |
| NHL test | tail-total NO | 187 | 16 | +2.05 | Main booster miss source |
| NHL test | alt-spread NO | 47 | 5 | +1.15 | Small |
| NHL test | total-floor YES | 54 | 4 | -0.86 | Better than price |
| NHL holdout | tail-total NO | 123 | 13 | +3.73 | Repeats failure |
| NHL holdout | alt-spread NO | 42 | 3 | -0.42 | Small |
| NHL holdout | total-floor YES | 38 | 5 | +1.55 | Small |
| NCAAB holdout | alt-spread NO | 801 | 75 | +18.58 | Failure |
| NCAAB holdout | tail-total NO | 531 | 52 | +10.67 | Failure |
| NCAAB holdout | total-floor YES | 712 | 65 | +11.11 | Failure |
| NCAAB holdout | spread YES | 145 | 8 | -2.60 | Only favorable NCAAB holdout class (but test was negative) |
| NCAAF test | alt-spread NO | 1,989 | 174 | +22.18 | Main failure; massive sample |
| NCAAF test | tail-total NO | 661 | 50 | -1.29 | Slightly better than price, still loses after fee |
| NCAAF test | total-floor YES | 618 | 56 | +7.80 | Failure |
| NCAAF test | spread YES | 121 | 12 | +2.02 | Failure |
| NCAAF test | moneyline NO / YES | 69 / 72 | 8 / 8 | +2.79 / +2.53 | Small samples |

Key counterfactual read: **tail-total NO is the least-bad booster in NBA and NCAAF, but not in NHL holdout/NCAAB holdout; alt-spread NO is a repeated offender in NBA and NCAAF and in NCAAB holdout; total-floor YES is a repeated failure in NBA and NCAAF/NCAAB.** The fix cannot be "boosters yes/no" globally; it must be class- and sport-specific and pass a forward calibration gate.

### 2.2 Passed winners by exclusion reason (two-sided check; winners alone do not justify inclusion)

| Sport/split | Excluded cohort | n | Hit rate | Mean ask / gap | Winners passed | Losers passed | Verdict |
|---|---|---:|---:|---:|---:|---:|---|
| NBA holdout | protected star floor YES (player_yes) | 2,048 | 0.8940 | 0.8958 / -0.0017 | 1,831 | 217 | Many winners, but hit rate below fee-adjusted cost; no *PROT tag; do not lower anchor guard |
| NBA holdout | player_no ceiling | 4,057 | 0.8928 | 0.9002 / -0.0074 | 3,622 | 435 | Passed cohort is worse than its price; keep excluded |
| NBA holdout | game lines ask < 0.90 | 1,004 | 0.8616 | 0.8713 / -0.0097 | 865 | 139 | Excluded correctly |
| NBA holdout | game lines spread > 0.02 | 221 | 0.9186 | 0.9293 / -0.0107 | 203 | 18 | Excluded correctly |
| NBA holdout | game lines outside quote window | 151 | 0.9338 | 0.9354 / -0.0016 | 141 | 10 | Excluded correctly |
| NFL test | protected star floor YES (player_yes) | 538 | 0.9052 | 0.8810 / +0.0242 | 487 | 51 | Positive test cohort, but no train support/holdout, 0 *PROT tags; hypothetical only |
| NFL test | player_no ceiling | 4,467 | 0.9028 | 0.9090 / -0.0061 | 4,033 | 434 | Keep excluded |
| NFL holdout | game lines ask < 0.90 | 204 | 0.8627 | 0.8707 / -0.0080 | 176 | 28 | Excluded correctly |
| NHL holdout | player_no ceiling | 1,058 | 0.8904 | 0.8994 / -0.0090 | 942 | 116 | Keep excluded |
| NCAAB test | game lines ask < 0.90 | 3,607 | 0.8464 | 0.8709 / -0.0245 | 3,053 | 554 | Excluded correctly |
| NCAAB test | game lines spread > 0.02 | 4,102 | 0.8971 | 0.9290 / -0.0319 | 3,680 | 422 | Excluded correctly; wide spread is bad |
| NCAAB holdout | game lines ask < 0.90 | 2,168 | 0.8649 | 0.8709 / -0.0061 | 1,875 | 293 | Excluded correctly |
| NCAAB holdout | game lines spread > 0.02 | 1,408 | 0.9119 | 0.9276 / -0.0157 | 1,284 | 124 | Excluded correctly |
| NCAAF test | game lines ask < 0.90 | 4,672 | 0.8433 | 0.8709 / -0.0275 | 3,940 | 732 | Excluded correctly |
| NCAAF test | game lines spread > 0.02 | 2,074 | 0.8713 | 0.9287 / -0.0574 | 1,807 | 267 | Excluded correctly |

- **Protected star floors:** the historical file contains no `*PROT` tag (`protected_tag_present_rows = 0`; the only 10 "PROT" substrings are player surname Protas, not tags) and no ask >= 0.96, so anchors cannot be evaluated under the real standing rule. Treating all 0.90-0.95 player_yes rows as hypothetical anchors (counterfactual `F_ADD_PLAYER_YES_PROXY`) does **not** rescue the ticket: NBA holdout delta hit rate -0.0019 and delta profit only +$0.0008/leg (cohort still loses after fee); NFL test proxy n=127 had +0.0069 gap but t=0.05 and no holdout. The occasional excluded star winner (e.g., 1,831 NBA holdout player_yes winners) is balanced by 217 losers at a worse-than-cost rate. **Do not relax exact `*PROT` or the ask >= 0.96 anchor bar.** The correct fix is to evaluate real tagged anchors separately in the 96c+ feed, not to admit untagged props here.
- **Player_no ceilings:** even with thousands of passed winners, every available cohort has negative calibration gap (NBA -0.0074, NHL -0.0090, NFL -0.0061, NFL train +0.0012); adding them does not improve hit rate. Keep them out of CLA-802-compliant tickets.
- **Right-tail breakouts (YES game lines):** the `F_CORE_YES_ONLY` slice is negative in NBA test (-0.010 hit vs B0, -$0.0099/leg), NCAAB test/holdout small mixed (-0.0022 test profit, -0.0171 holdout), NCAAF test -$0.0051/leg; NFL holdout has a tiny 53-leg slice +0.046 hit (t=2.56) and NHL test n=54 +0.010 profit but holdout -0.0466; these are small unstable cells, not a rule. Net: right-tail YES breakouts should remain capped and pass the same per-sport calibration/hit gate; they are not a source of broad ticket rescue.

### 2.3 Predeclared leg-rule counterfactuals (all splits logged in `variant_ledger.csv`)

All 17 leg-rule variants × 6 sports × 3 splits are logged (306 rows), plus 6 slip variants × 6 sports × 3 splits (108 rows); 414 rows total. Selection uses the predeclared train gate only (`n>=200`, `games>=50`, `dates>=5`, gap>=+0.010, net profit>0, cluster t>=1.0; lowest train Brier wins).

Train-selected fixes:

| Sport | Selected train variant | Train n / hit / profit / t | Test n / hit / gap / profit / t | Holdout n / hit / gap / profit / t | Verdict |
|---|---|---|---:|---|---|
| NCAAB | `F_TIGHT_SPREAD_1C` (B0 + spread <= $0.01) | 768 / 0.9492 / +$0.0191 / 1.86 | 725 / 0.9338 / +0.00956 / +$0.00468 / 0.41 | 875 / 0.9177 / -0.00671 / -$0.01158 / -1.02 | Improves OOS vs B0 (+0.0085/+0.0099 hit; +$0.0088/+$0.0112/leg) but holdout still negative; **no promotion** |
| NCAAF | `F_NO_TOTAL_YES` (B0 + veto total-floor YES) | 217 / 0.9447 / +$0.0171 / 1.02 | 2,912 / 0.9135 / -0.00969 / -$0.01464 / -1.64 | 0 rows | Fails test; **no promotion** |

Other notable counterfactuals (descriptive, not train-selected; no live claim):

- **NCAAB tight spread** is the strongest measured fix: test profit +$0.00468/leg vs B0 -$0.0041 (+$0.0088 delta), holdout -$0.01158 vs -$0.0228 (+$0.0112 delta), hit rate +0.85pp test/+0.99pp holdout, calibration gap +0.0096 test/-0.0067 holdout. It still loses money in holdout and has t=0.41/-1.02. It is an excellent **forward shadow nomination**, not a live rule.
- **NCAAF ask >= 0.93 (`F_ASK_GE_93`)** raises test hit rate by +2.30pp (0.9357 vs 0.9127) and profit by +$0.0082/leg (-$0.0070 vs -$0.0152), but remains negative and has no holdout; no train selection (it did not pass the train gate; train `F_TIGHT_SPREAD_1C` was not picked; NCAAF only `F_NO_TOTAL_YES` qualified). Keep as forward shadow hypothesis, not promoted.
- **NBA `F_TOTALS_ONLY`** (drop alt-spread NO while keeping tail-total NO and total-floor YES) improves test profit by +$0.0118/leg (-$0.0062 vs -$0.0180) and holdout by +$0.0160/leg (-$0.0046 vs -$0.0206); both still negative after fee. `F_NO_YES_GAME_LINES` improves test +$0.0038 but holdout ~0. `F_TIGHT_SPREAD_1C` is negative for NBA (-$0.0087 test, -$0.0029 holdout vs B0). NBA has no train rows, so none is selectable.
- **NHL**: no fix consistently works; tight spread hurts test profit (-$0.0066 vs B0), though slightly helps holdout (+$0.0045); yes-only is +$0.0234 test but -$0.0175 holdout. No train rows; keep shadow only.
- **NFL**: B0 only exists in holdout (261 legs). Counterfactual deltas cannot be computed on train/test (B0 n=0); `F_CORE_YES_ONLY` holdout n=53 is +$0.0494/leg t=2.56 but tiny and test has no game-line B0; `F_QMIN_GE_30` n=67 t=0.73; no train selection. NFL train is 7 games/2 dates, far below support floor.
- **MLB**: zero rows in every split; no counterfactual can be evaluated. All rules are untested for MLB.

## 3. Dabble 16-leg accuracy and combo multiplier efficiency

### 3.1 Simulated strictly-per-sport 16-leg slips (exactly 16 legs, never padded)

Each sport/date builds a 16-leg slip from B0 candidates using **mid descending**, deterministic tie-break, capped legs per game. Slips are never mixed across sports and never padded: if fewer than 16 candidates survive the per-game cap, the date is SHORT and produces no slip. This mirrors CLA-802's structure while using the 0.85-0.95 graded file as the post-mortem panel. All 502 slips are in `dabble_slips.csv`.

| Sport | Split | Variant | Full slips | Slip all-hit rate (hits) | Leg hit rate | Mean ask | Expected all-hit/slip (prod ask) | Realized / expected all-hit | Gross 16-leg multiplier | Net multiplier | Fee efficiency | Profit per $1 slip | Slip t (date) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA | test | CAP2 baseline | 15 | 0.2000 (3) | 0.9250 | 0.9484 | 0.4283 | 0.4669 | 2.34 | 2.21 | 0.9439 | -0.5660 | -2.44 |
| NBA | test | CAP3 shadow | 21 | 0.1905 (4) | 0.9256 | 0.9484 | 0.4283 | 0.4448 | 2.34 | 2.21 | 0.9439 | -0.5825 | -3.03 |
| NBA | test | CAP2 NO-YES-only | 15 | 0.4000 (6) | 0.9333 | 0.9466 | 0.4161 | 0.9614 | 2.41 | 2.27 | 0.9421 | -0.1188 | -0.41 |
| NBA | holdout | CAP2 baseline | 9 | 0.2222 (2) | 0.9306 | 0.9479 | 0.4257 | 0.5220 | 2.36 | 2.22 | 0.9434 | -0.4786 | -1.38 |
| NBA | holdout | CAP3 shadow | 11 | 0.2727 (3) | 0.9318 | 0.9473 | 0.4213 | 0.6473 | 2.39 | 2.25 | 0.9428 | -0.3603 | -1.08 |
| NBA | holdout | CAP2 NO-YES-only | 9 | 0.2222 (2) | 0.9306 | 0.9466 | 0.4173 | 0.5326 | 2.42 | 2.28 | 0.9421 | -0.4655 | -1.31 |
| NFL | holdout | CAP2 / CAP3 | 2 / 2 | 0.5000 (1) / 0.5000 (1) | 0.9062 / 0.9375 | 0.9497 / 0.9500 | 0.4378 / 0.4401 | 1.1420 / 1.1360 | 2.28 / 2.27 | 2.16 / 2.15 | 0.9453 / 0.9456 | +0.0849 / +0.0743 | 0.08 / 0.07 |
| NHL | test | CAP2 / CAP3 | 4 / 6 | 0.0000 (0) / 0.0000 (0) | 0.8750 / 0.8854 | 0.9236 / 0.9241 | 0.2801 / 0.2824 | 0.0000 / 0.0000 | 3.57 / 3.55 | 3.28 / 3.26 | 0.9182 / 0.9187 | -1.0000 / -1.0000 | NA |
| NHL | holdout | CAP2 / CAP3 | 2 / 5 | 0.0000 (0) / 0.0000 (0) | 0.9062 / 0.8750 | 0.9241 / 0.9204 | 0.2820 / 0.2650 | 0.0000 / 0.0000 | 3.55 / 3.79 | 3.26 / 3.46 | 0.9187 / 0.9149 | -1.0000 / -1.0000 | NA |
| NCAAB | train | CAP2 (CAP3 identical) | 12 | 0.5833 (7) | 0.9323 | 0.9310 | 0.3193 | 1.8269 | 3.15 | 2.92 | 0.9259 | +0.7258 | 1.63 |
| NCAAB | test | CAP2 / CAP3 | 23 / 23 | 0.5217 (12) / 0.5217 (12) | 0.9429 / 0.9457 | 0.9440 / 0.9442 | 0.4013 / 0.4021 | 1.3003 / 1.2974 | 2.54 / 2.54 | 2.39 / 2.38 | 0.9394 / 0.9396 | +0.2063 / +0.2043 | 0.83 / 0.82 |
| NCAAB | holdout | CAP2 / CAP3 | 17 / 17 | 0.2353 (4) / 0.2353 (4) | 0.9154 / 0.9118 | 0.9473 / 0.9475 | 0.4211 / 0.4226 | 0.5587 / 0.5567 | 2.38 / 2.37 | 2.24 / 2.24 | 0.9428 / 0.9430 | -0.4691 / -0.4704 | -1.96 / -1.97 |
| NCAAB | holdout | CAP2 tight spread (<=0.01) | 16 | 0.3750 (6) | 0.9531 | 0.9404 | 0.3770 | 0.9948 | 2.70 | 2.53 | 0.9356 | -0.0245 | -0.07 |
| NCAAF | train | CAP2 / CAP3 | 5 / 5 | 0.2000 (1) / 0.2000 (1) | 0.9250 / 0.9125 | 0.9366 / 0.9369 | 0.3533 / 0.3545 | 0.5661 / 0.5642 | 2.88 / 2.87 | 2.68 / 2.67 | 0.9317 / 0.9319 | -0.4963 / -0.4963 | -0.99 / -0.99 |
| NCAAF | test | CAP2 / CAP3 | 10 / 12 | 0.5000 (5) / 0.5000 (6) | 0.9500 / 0.9427 | 0.9489 / 0.9479 | 0.4321 / 0.4254 | 1.1570 / 1.1755 | 2.32 / 2.36 | 2.19 / 2.23 | 0.9444 / 0.9434 | +0.0897 / +0.1000 | 0.25 / 0.30 |
| NCAAF | test | CAP2 NO-YES-only | 10 | 0.6000 (6) | 0.9625 | 0.9484 | 0.4292 | 1.3978 | 2.34 | 2.21 | 0.9440 | +0.3091 | 0.87 |
| NCAAF | train | CAP2 NO-YES-only | 4 | 0.5000 (2) | 0.9531 | 0.9334 | 0.3322 | 1.5052 | 3.02 | 2.80 | 0.9283 | +0.3821 | 0.48 |

Read:

- **CAP3 adds slip supply but not quality.** NBA CAP3 increases full slips 15→21 test and 9→11 holdout, but all-hit rate/E[profit] stays negative and worse in test (-0.583 vs -0.566; fold). NCAAF CAP3 adds 2 test slips (10→12), both hit in this small sample; NCAAB/NHL CAP3 adds no meaningful hit improvement; NHL slips are 0/17 across CAP2/CAP3 (at expected ~0.28/slip this is unlucky but still consistent with weak calibration). Mirrors CLA-802 D802-1: keep CAP3 shadow-only, do not use to fill SHORT live.
- **Right-tail YES exclusion helps NBA and NCAAF slips in this panel.** NBA CAP2 NO-YES test all-hit rises 20%→40%, profit -0.566→-0.119; NCAAF NO-YES test 50%→60%, profit +0.090→+0.309. Holdout NBA NO-YES is still negative (-0.466) and NCAAF has no holdout; this is a forward shadow hypothesis, not promotion.
- **NCAAB tight spread is the best measured slip fix.** Holdout leg hit 95.31% vs 91.54%, all-hit 37.5% vs 23.5%, realized/expected all-hit 0.995 vs 0.559, EV -$0.0245 vs -$0.4691; train/test remain positive (60%/+0.882; 53.8%/+0.384). Still not profitable enough for promotion (holdout t=-0.07, negative) and only 16 holdout slips; nominate forward paper only.
- **Sample sizes are tiny** (most cells 2-23 slips, NFL 2 slips, MLB none); slip-level t values are descriptive, none near t>=3.

### 3.2 Combo multiplier efficiency and independence

Two multipliers matter for a Kalshi protected combo (100x/250x/500x/1000x ladders) and Dabble 16:

1. **Fee efficiency:** buying each leg at ask+fee gives net 16-leg multiplier = `prod(1/(ask+fee))` versus gross `prod(1/ask)`. At mean asks 0.921-0.950, 16-leg fee efficiency is only **0.915-0.946** — roughly **5.4%-8.5% of the multiplier is lost to fees**, before any leg misses.
2. **Calibration efficiency:** `(hit_rate / mean_ask)^16` compares actual leg calibration compounded over 16 legs. It is **0.757-0.794 NBA, 0.656-0.868 NHL, 0.730-1.012 NCAAB, 0.837 NCAAF, 1.168 NFL holdout (n=2 slips, meaningless)**. Realized slip all-hit / expected all-hit matches (NBA 0.47-0.52, NHL 0, NCAAB 0.56-1.30, NCAAF 1.16); the 16-leg product amplifies small per-leg miscalibration.

| Sport / split | B0 hit / ask | Fee eff 16 legs | Gross ×16 | Net ×16 | Calibration ratio ×16 | Realized/expected slips CAP2 | Ladder max legs 100x / 250x / 500x / 1000x |
|---|---|---:|---:|---:|---:|---:|---|
| NBA test | 0.9134 / 0.9266 | 0.9216 | 3.38 | 3.12 | 0.7942 | 0.4669 | 50 / 60 / 68 / 76 |
| NBA holdout | 0.9127 / 0.9287 | 0.9237 | 3.27 | 3.02 | 0.7570 | 0.5220 | 50 / 60 / 68 / 75 |
| NFL holdout | 0.9349 / 0.9259 | 0.9208 | 3.43 | 3.16 | 1.1675 | 1.1420 | 68 / 81 / 92 / 102 |
| NHL test | 0.9132 / 0.9213 | 0.9161 | 3.71 | 3.40 | 0.8679 | 0.0000 | 50 / 60 / 68 / 76 |
| NHL holdout | 0.8966 / 0.9205 | 0.9153 | 3.76 | 3.45 | 0.6560 | 0.0000 | 42 / 50 / 56 / 63 |
| NCAAB test | 0.9253 / 0.9246 | 0.9196 | 3.51 | 3.22 | 1.0124 | 1.3003 | 59 / 71 / 80 / 88 |
| NCAAB holdout | 0.9078 / 0.9259 | 0.9208 | 3.43 | 3.16 | 0.7300 | 0.5587 | 47 / 57 / 64 / 71 |
| NCAAF test | 0.9127 / 0.9230 | 0.9178 | 3.61 | 3.31 | 0.8370 | 1.1570 | 50 / 60 / 68 / 75 |

Ladder max legs = `floor(ln(1/M)/ln(hit_rate))`, the largest number of independent equal-probability legs at which target M (100x/250x/500x/1000x) is non-negative gross at that hit rate. Fees and the 2-cent selection gate tighten these further; if Kalshi offers a ladder with more legs than the max for that sport's calibrated hit rate, its multiplier is below fair value and should be rejected. Those numbers **already ignore fee efficiency**; applying the ~8% 16-leg net haircut cuts the effective multiplier for 16 legs from ~3.3x gross to ~3.0x net and makes any ladder/parlay that relies on uncalibrated `ask^16` efficiency substantially worse.

Independence check (same-game pairs vs deterministic cross-game pairs; excess = joint hit rate − implied product of asks; `same_*` categories):

| Sport/split | same NO/NO pairs / excess | same YES/YES pairs / excess | same mixed pairs / excess | cross all pairs / excess |
|---|---:|---:|---:|---:|
| NBA test | 4,741 / -0.0035 | 571 / +0.0255 | 3,965 / -0.0404 | 5,000 / -0.0207 |
| NBA holdout | 4,503 / -0.0176 | 490 / +0.0474 | 3,402 / -0.0340 | 4,431 / -0.0290 |
| NFL holdout | 561 / +0.0179 | 24 / +0.1449 | 316 / +0.0630 | 783 / +0.0163 |
| NHL test | 45 / -0.0037 | 0 / NA | 41 / -0.0179 | 720 / -0.0169 |
| NHL holdout | 41 / +0.0040 | 0 / NA | 37 / -0.0416 | 609 / -0.0444 |
| NCAAB test | 952 / +0.0066 | 268 / +0.0250 | 1,268 / -0.0242 | 4,820 / +0.0022 |
| NCAAB holdout | 1,253 / -0.0393 | 593 / +0.0411 | 2,034 / -0.0246 | 5,000 / -0.0344 |
| NCAAF test | 6,329 / +0.0206 | 525 / +0.0185 | 3,602 / -0.0235 | 5,000 / -0.0218 |

**Same-game same-side legs are positively correlated vs the product-of-asks benchmark; mixed opposite-side pairs are negatively correlated** (e.g., NCAAF test NO/NO +2.1pp, YES/YES +1.9pp, mixed -2.4pp; NCAAB holdout YES/YES +4.1pp; NFL holdout YES/YES +14.5pp on only 24 pairs). Therefore: keep per-game caps and independence checks; do not stack same-game same-side boosters (tail-total NO + alt-spread NO) as if independent, and do not use mixed-side same-game pairs to rescue a parlay multiplier without an explicit correlation model. B0 has 36,019 same-game pair combinations across the corpus; naive leg independence is demonstrably wrong.

## 4. Per-sport findings and fixes (strict isolation)

### NBA
- B0: test 2,113 legs, hit 0.9134 vs ask 0.9266 (gap -0.0132, net -$0.0180, t=-2.10); holdout 1,477, hit 0.9127 vs 0.9287 (gap -0.0160, net -$0.0206, t=-1.32). No train rows.
- Main failure: alt-spread NO (+27.03/+23.75 excess misses in test/holdout) and total-floor YES (+14.19/+6.29); tail-total NO is the strongest class (excess misses -12.67/-6.37). Excluded YES player props have 1,831 holdout winners but hit 0.8940 vs 0.8958 ask (loses after fee), so the missing `*PROT` guard is not the binding failure.
- Counterfactual fixes: `F_TOTALS_ONLY` improves B0 by +$0.0118/leg test and +$0.0160/leg holdout but still -$0.0062/-$0.0046; `F_NO_YES_GAME_LINES` +$0.0038 test/0 holdout; tight spread hurts. NBA CAP2 NO-YES slip all-hit improves 20%→40% test and EV -0.566→-0.119, holdout ~unchanged negative.
- Recommendation: no NBA rule promotion (0 train rows). Forward shadow: log `F_TOTALS_ONLY` vs B0 and `D_CAP2_NO_YES` vs CAP2; keep alt-spread NO and total-floor YES on a watch list; do not admit player_yes without exact `*PROT` and ask >= 0.96.

### NFL
- No B0 rows in train/test because those rows are 100% player props; holdout is game lines only (261 B0 legs, hit 0.9349 vs ask 0.9259, gap +0.0090, net +$0.0042, t=0.20). Train has only 7 games/2 dates → no train selection possible.
- Player props: excluded player_yes (hypothetical no-tag) test n=538, hit 0.9052 vs ask 0.8810 (+0.0242 gap, +$0.0169/leg) is interesting but fails the standing `*PROT`/ask>=0.96 anchor rule (no tag present) and has no holdout/train support; player_no test n=4,467 loses after fee (gap -0.0061). Holdout right-tail YES n=53 +$0.0494/leg t=2.56 is tiny and has no test counterpart.
- Recommendation: no NFL fix promoted; collect forward B0/anchor data first; log only.

### NHL
- No train rows. B0 test 288 legs hit 0.9132 vs ask 0.9213 (gap -0.0081, -$0.0132, t=-0.79); holdout 203 hit 0.8966 vs 0.9205 (gap -0.0239, -$0.0290, t=-1.33). Tail-total NO is the main holdout failure (+3.73 excess misses); alt-spread NO small; total-floor YES mixed.
- Simulated 16-leg slips: 0/6 test (CAP2/CAP3) and 0/7 holdout; expected ~0.28 all-hit per slip; leg hit rate 87.5-90.6%, below product ask. No counterfactual fix is consistently positive (tight spread hurts test, yes-only flips sign).
- Recommendation: no promotion; shadow data only.

### NCAAB
- Only train-supported sport with large samples: train B0 913 legs (93.98% vs ask 92.60%, +$0.0089/leg, t=0.81), test 1,928 (92.53% vs 92.46%, -$0.0041, t=-0.54), holdout 2,235 (90.78% vs 92.59%, -$0.0228, t=-2.16).
- **Train-selected fix `F_TIGHT_SPREAD_1C`** (spread <= $0.01): train 768 legs hit 0.9492, +$0.0191/leg, t=1.86; test 725 hit 0.9338, +$0.0047/leg, t=0.41; holdout 875 hit 0.9177, -$0.0116/leg, t=-1.02. It beats B0 by +0.99pp hit/+0.0112 net in holdout and +0.85pp/+0.0088 in test; the direction replicates in both later splits but holdout remains negative, so no live promotion.
- **16-leg tight-spread slip** (`D_CAP2_TIGHT`): train 10 slips/6 hits (60%, +$0.882/$1), test 13/7 (53.8%, +$0.384), holdout 16/6 (37.5%, -$0.0245) versus baseline CAP2 holdout 17/4 (23.5%, -$0.4691). Realized/expected all-hit moves 0.56→0.995; leg hit 95.31% vs 91.54%. This is the best measured progress toward winning 16-leg parlays in the entire corpus, but holdout is barely negative and sample t=-0.07; nominal forward paper test only.
- Other NCAAB counterfactuals: `F_ADD_PLAYER_*` has no rows (no player props in file); spread>0.02 and ask<0.90 excluded pools are correctly excluded (bad calibration). Keep player props out; monitor holdout spread YES (+0.0211 gap n=291) but it was negative in test -0.0259; unstable.

### NCAAF
- Train B0 246 legs (93.90% vs 92.20%, +$0.0120/leg, t=0.74); test 3,530 (91.27% vs 92.30%, -$0.0152, t=-1.98); no holdout.
- Train-selected `F_NO_TOTAL_YES`: train 217, hit 0.9447, +$0.0171, t=1.02; test 2,912, hit 0.9135, gap -0.0097, -$0.0146/leg, t=-1.64 → killed.
- Main test failure classes: alt-spread NO B0 n=1,989, excess misses +22.18; total-floor YES +7.80; spread YES +2.02; tail-total NO slightly better than price (-1.29) but still loses after fee.
- Counterfactual `F_ASK_GE_93`: test n=1,571, hit 0.9357, gap -0.0030, net -$0.0070, t=-0.83, improvement +2.30pp hit/+$0.0082/leg over B0 (not train-selected; no holdout). Simulated CAP2 NO-YES slip test 10 slips/6 hits (60%) +$0.309/$1 vs CAP2 10/5 (50%) +$0.090; train 4/2 (50%) +$0.382; CAP3 adds 2 test slips both hit.
- Recommendation: promote nothing live. Forward shadow candidates: NCAAF ask >= 0.93 gate, NO-only slip, and B0 with ask>=0.92/30+min checks; require forward holdout before any claim. Excluded ask<0.90 and spread>0.02 cohorts are correctly rejected (hit 0.843/0.871 vs asks 0.871/0.929).

### MLB
- Zero rows in train/test/holdout. No B0, no slips, no counterfactual, no MLB-specific thresholds can be estimated. All MLB numbers are N/A; do not infer from other sports. Collect forward data separately.

## 5. Concrete pass-3 fixes, thresholds, and prototype

### 5.1 Exact pre-bet feature and rule definitions

- `b0_included = (leg_type in {game_total, game_team}) AND (0.90 <= ask <= 0.95) AND (ask - bid <= 0.02) AND (10 <= quote_minutes_before_start <= 360)`.
- `fee = 0.07 * ask * (1 - ask)`; `profit = outcome_hit - ask - fee` (post-settlement only; never a pre-bet feature).
- `leg_class`: `protected_star_floor_yes` (player_yes), `player_no_ceiling` (player_no), `tail_total_no_booster` (game_total NO), `total_floor_yes` (game_total YES), `alt_spread_no_booster` (game_team Spread NO), `spread_yes` (game_team Spread YES), `moneyline_no_booster` (game_team ML NO), `moneyline_yes` (game_team ML YES).
- `exclusion_reason`: priority `PROTECTED_STAR_FLOOR_YES_NO_PROT_TAG_OR_ASK_LT_96` → `PLAYER_NO_CEILING_NOT_IN_CLA802_FAMILIES` → `GAME_LINE_ASK_BELOW_0.90` → `GAME_LINE_SPREAD_ABOVE_0.02` → `GAME_LINE_QUOTE_WINDOW_OUTSIDE_10_360` → `B0_INCLUDED`.
- Standing guards unchanged: core 6 only; reject soccer/tennis/UFC; exact `*PROT` required on every YES player prop and anchor ask >= 96c; Dabble exactly 16 legs (SHORT, never padded); plain dollar stakes; auto cash-out locked OFF; capped safer-ceiling replacement uses a different player at same tier, never a tighter rung; Kalshi Protected Picks enabled; no live without Blaine.

### 5.2 Counterfactual fixes to implement as shadow rules (zero stake)

1. **AUDIT-FIX-1 (mandatory, no promotion needed):** gate every preposition by integer half-cents, not float:
   - `mid_hc = round((bid + ask) * 100)` (half-cents); an exact 2c move is `abs(mid_hc_now - mid_hc_ref) >= 4`.
   - Float `abs(mid_now - mid_ref) >= 0.02` misses 15/80 (18.75%) of exact 2c mid-tick pairs and 2/9 (22.2%) of whole-cent grid pairs in this file; integer comparison misses 0.
2. **AUDIT-FIX-2 (mandatory):** never apply a player-only injury/news check to game lines. All 37,451 game-line rows have empty `player` (100% of B0 rows); it would block every legal game-line leg (V1-D1). Use own-player check for anchors and team-level check for game lines. **Team-level check needs a team join**: `team` is empty on 19,362/19,362 game_total rows and 13,599/18,089 game_team rows; 11,246/13,194 B0 rows (85.2%) have empty team. Parse team(s) from a canonical game/ticker mapping or fail closed; never infer injury status from an empty field.
3. **Shadow candidate S830-1 (NCAAB):** leg gate `B0 + spread <= 0.01`; 16-leg slip shadow `D_CAP2_TIGHT`. Train-selected; improves test/holdout leg hit and holdout slip EV; still negative holdout and t<1. Forward-only paper test before any promotion.
4. **Shadow candidate S830-2 (NCAAF):** leg gate `B0 + ask >= 0.93`, and slip shadow `D_CAP2_NO_YES` vs `D_CAP2`. Descriptive improvements in test and train; no holdout; forward-only paper test.
5. **Shadow diagnostics S830-3 (NBA/NHL/NFL):** NBA `F_TOTALS_ONLY` / `D_CAP2_NO_YES` as shadow only; NHL/NFL shadow B0 only. **No live adoption.** MLB no data.
6. **Ladder efficiency guard:** for Kalshi 100x/250x/500x/1000x ladders, compute `M_net = prod(1/(ask_i + fee_i))` and `P_hit = prod(p_hat_i)`; reject if `M_net * P_hit <= 1` or if `N > floor(ln(1/M)/ln(p_hat))`; cap same-game same-side stacking. Current fee efficiency is 0.915-0.946 over 16 legs; current calibration ratios are 0.656-1.012 out of sample, so `ask^16` overstates all-hit probability.
7. **Dabble 16 guard:** build only per-sport slips in this strict-isolation research; never pad a SHORT date; CAP3 stays shadow-only (adds supply, not quality); apply same-game caps and avoid same-game same-side pairs.

### 5.3 Prototype Python (implemented in `analyze.py`, stdlib only)

Core functions already executable and tested:

```python
def leg_class(r):
    # player_yes -> protected_star_floor_yes; player_no -> player_no_ceiling
    # game_total NO -> tail_total_no_booster; game_total YES -> total_floor_yes
    # game_team Spread NO/YES -> alt_spread_no_booster / spread_yes
    # game_team ML NO/YES -> moneyline_no_booster / moneyline_yes

def is_b0(r):
    return (r["leg_type"] in ("game_total", "game_team")
            and 0.90 <= r["ask"] <= 0.95
            and r["ask"] - r["bid"] <= 0.02
            and 10 <= r["quote_minutes_before_start"] <= 360)

def passes_train_gate(m):
    return (m["n_legs"] >= 200 and m["n_games"] >= 50 and m["n_dates"] >= 5
            and m["calibration_gap"] >= 0.010 and m["net_profit"] > 0
            and m["t_stat_profit"] >= 1.0)

def counterfactual_delta(fix_rows, b0_rows):
    # added/removed counts split into winners and losers, plus delta hit rate,
    # delta net profit, delta Brier; all computed on the same sport/split only.
    ...

def slip_from_candidates(cands, sport, date, split, variant, cap):
    # sort by (-mid, spread, ticker, side, row_id); take at most cap per game;
    # return None (SHORT) unless exactly 16 legs; never pad; compute
    # product_ask, net_multiplier=prod(1/(ask+fee)), fee_efficiency, all_hit.
```

Pre-bet/post-mortem audit sequence (pseudocode):

```
for each candidate leg:
  if sport not in CORE: reject REJECT_UNSUPPORTED_SPORT
  if date > 2026-12-26: reject REJECT_DATE_AFTER_CAP
  if not ticker_matches_sport(ticker, sport): reject REJECT_TICKER_SPORT_MISMATCH
  if side == YES player prop and tag != exact "*PROT": reject REJECT_INVALID_SIDE/MISSING_PROT_TAG
  if quote or team/player inputs missing and required for check: fail closed (BLOCK_NO_*)
  if mid/ask/bid crossed or missing: reject BLOCK_NO_TWO_SIDED_QUOTE
  solve pre-bet gate with integer half-cents (REPRICE if |k60_hc| >= 4; anchors:
      ask unchanged + |k|>=4 => WIDTH_CHANGE only; current ask decides R96)
  log pre-bet row (schema cla830.postmortem.v1), status PASS/REJECT/SHADOW_ONLY
  outcomes written only by separate settlement job; join on leg_id
postmortem:
  compute misses, winners, excess_misses_vs_ask, calibration gap, Brier by
  sport/split/class/exclusion_reason; then evaluate each fix as delta vs B0;
  never use outcome in features or train selection.
```

### 5.4 Shadow-output schema

`shadow_schema.json` (`cla830.postmortem.v1`) records per ticket/leg: identifiers (`ticket_id`, `leg_id`), product (`KALSHI_PROTECTED_COMBO`/`DABBLE_SLIP`/`SHADOW_LEG_RULE`), ladder tier if any, sport, date, game, player, team, stat_family, leg_type, leg_class, ticker, side, bid, ask, fee, spread, quote_minutes_before_start, stake_dollars, b0_included, exclusion_reason, prebet_status, p_hat (nullable), and `postmortem` (`outcome_hit`, `ticket_hit`, `settled_at_utc`, `failure_mode`, `counterfactual_fix_eligible`) written in a separate settlement pass. Pre-bet selection never reads the postmortem block.

## 6. Promotion criteria (pre-registered; forward paper only)

No rule is promoted from this historical review. Any forward evaluation must use new, unplayed games/graded legs only, with the frozen pass-3 definitions above, zero-stake shadow logging, and the following bars:

1. **Leg rule (per sport):** at least 400 forward legs, 80 games, 20 dates, two calendar months; all legs satisfy standing guards and have zero policy/cap violations; **cluster-robust t (larger of game and date SE) >= 3.0** on net profit; hit rate exceeds mean ask + fee and the one-sided 95% cluster lower bound on `hit_rate - ask` > 0; Brier stays at or improves on the market-ask benchmark; no confident subgroup (ask band/class/side) has t <= -1; month-by-month and leave-one-game/date-out remain positive.
2. **16-leg slip rule (per sport):** at least 100 forward full slips (exact 16 legs each, never padded), **slip-level cluster-robust t >= 3.0** (date-clustered if one per date); realized all-hit rate within 2pp of `prod(p_hat_i)` and not below its cluster lower bound; fee-adjusted net multiplier and all-hit calibration tracked; SHORT dates reported separately; CAP3 fills must pass on their own before replacing CAP2 live.
3. **Ladder rule:** Kalshi 100x/250x/500x/1000x ladder evaluation requires at least 30 forward paper combos per reached tier, net EV positive with **t >= 3.0**, and realized hit rate >= `1/M`/calibration match; if ladder needs more legs than the tier's break-even max at calibrated p_hat, reject.
4. **Audit gates (must be zero):** any live use of player_yes without exact `*PROT`; any auto cash-out; any non-dollar stake; any Dabble slip != 16 legs or padded; any capped-player tighter-rung fallback; any float 2c comparison; any player-only check on game lines; any outcome field read by pre-bet logic.
5. **Live conversion:** only after forward pass with Blaine's explicit approval; no production/live edits in this task.

## 7. Verified vs hypothesized, limitations, and measured progress

**Verified from the SHA-256 dataset and code:**

- 50,022 rows, 0 excluded, unique sport-ticker prefix mapping, date cap, fee/profit math, split counts, cluster SEs; every tested rule/slip logged (`variant_ledger.csv`: 414 rows; `failure_modes.csv`; `dabble_slips.csv`: 502 slips; `pair_independence.csv`; `combo_efficiency.csv`; `postmortem_audit.csv`).
- B0 loses after fee in every available test/holdout split except tiny NFL holdout (t=0.20); NCAAB and NCAAF train-selected fixes fail out of sample or lack holdout; no t>=3 result exists anywhere.
- NBA alt-spread NO and total-floor YES are repeated miss sources; tail-total NO is strongest in NBA/NCAAF but fails in NHL holdout; same-game same-side legs are positively correlated vs product-ask (e.g., NCAAF test +2.1pp NO/NO, +1.9pp YES/YES) while mixed sides are negative; 16-leg fee efficiency is 0.915-0.946; same-game pair count 36,019; audit defects verified (100% B0 missing player, 85.2% B0 missing team, 15/80 float misses, 0 *PROT tags).

**Measured progress toward winning parlay legs (plainly):**

- NCAAB tight-spread 16-leg holdout: 6/16 all-hit (37.5%, EV -$0.0245/$1) vs baseline 4/17 (23.5%, EV -$0.4691), leg hit 95.31% vs 91.54%; train/test 60%/53.8%. Still not promoted.
- NCAAF NO-only CAP2 test: 6/10 all-hit (60%, +$0.309/$1) vs 5/10 baseline +$0.090; train 2/4; no holdout, not promoted.
- NBA NO-YES CAP2 test: 6/15 all-hit (40%, EV -$0.119) vs 3/15 (20%, -$0.566); holdout still negative; not promoted.
- Protected star floors / right-tail breakouts / extreme boosters: no broad fix raises calibration; the fixes are class- and sport-specific, not universal.

**Hypothesized / limitations:**

- No ticket-level export or JSONL postmortem file exists here; actual settled-ticket missed-leg/passed-winner counts for the named handoff files could not be audited. Simulated slips use the graded-leg file's game lines only and are not actual Dabble/Kalshi tickets, quotes, or fills.
- The file has no `*PROT` markers and no 96c+ asks, so protected star floors/anchors and real Kalshi protected-combo quotes cannot be measured; their counterfactuals are proxies only.
- No-ask depth, line values, injury feeds, steam history, or combo quotes exist in the graded-leg file; pseudo-live k60/steam checks cannot be recomputed from one snapshot. The audit tests defects on quote-grid structure and field missingness only.
- NFL train/test population shift, NBA/NHL no train, NCAAF no holdout, MLB absent, and small slip counts limit generalization. All results are historical; a forward forward paper test with t>=3 is required before any live use.

## 8. Deliverables and reproduction

- `outputs/daexretry1_00-cla-830/analyze.py` — stdlib-only analysis; SHA-verified dataset; computes all metrics, counterfactual fixes, slips, independence, combo efficiency, audit.
- `outputs/daexretry1_00-cla-830/test_analyze.py` — deterministic tests covering parsing, fees, ticker/sport audit, B0, class taxonomy, clustered SE, train-only gate, slip builder caps/SHORT, counterfactual counts, pair independence, audit, generated artifacts, report first line. Run `unittest discover` after `analyze.py`.
- `outputs/daexretry1_00-cla-830/report.md` — this report.
- `outputs/daexretry1_00-cla-830/variant_ledger.csv` — all tested leg-rule and slip variants across all sports/splits (414 rows).
- `outputs/daexretry1_00-cla-830/failure_modes.csv` — failure and excluded-winner breakdowns.
- `outputs/daexretry1_00-cla-830/dabble_slips.csv` — every simulated 16-leg slip (502).
- `outputs/daexretry1_00-cla-830/pair_independence.csv`, `combo_efficiency.csv`, `postmortem_audit.csv`, `summary.json`.
- `outputs/daexretry1_00-cla-830/shadow_schema.json` — `cla830.postmortem.v1` pre-bet/post-mortem schema.

**Bottom line for Blaine:** the historical post-mortem kills broad booster/right-tail/untagged-prop inclusion as a way to raise ticket hit rates; it nominates only zero-stake forward shadow tests of NCAAB tight-spread legs/slips and NCAAF high-ask/NO-only, plus mandatory audit fixes (integer half-cents, no player-only checks on game lines, team join for team checks, exact `*PROT`). Nothing goes live without Blaine's approval.
