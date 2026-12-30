historical results can only KILL an idea or NOMINATE it for a forward paper test. Nothing goes live without Blaine's approval.

# CLA-816 pass-3 leg-selection rules for Kalshi protected combos and Dabble 16-leg slips

**Verdict: KILL the historical broad high-ask leg-selection premise; NO historical rule promotion.** The only nomination is a **zero-stake forward shadow/calibration collection run** using the pass-3 guards below. No sport clears the forward promotion bar (cluster-robust t >= 3); no leg is approved for real use; nothing goes live without Blaine's approval.

Key results from the SHA-256-verified historical file:

- All **50,022** rows verified and retained; **0** rows excluded (0 unsupported sport, 0 date-after-cap, 0 ticker/sport mismatch, 0 bad ask/outcome, 0 duplicate quote key). Every one of the 23 ticker prefixes maps to exactly one sport.
- Only **NCAAB** (2,004 train legs / 1,115 games / 132 dates) and **NCAAF** (523 / 362 / 15) have training samples above the predeclared support floor. **NFL** train has only 402 legs across 7 games and 2 dates; **NBA** and **NHL** have zero train rows; **MLB** has zero rows in any split.
- The two train-selected variants both fail out of sample: **NCAAB `TIGHT_SPREAD_ASK92`** goes from +0.0211/leg (train, n=526, t=1.81) to **-0.00034/leg** in test (n=464, t=-0.03) and **-0.0153/leg** in holdout (n=587, t=-1.27). **NCAAF `PASS3_STRUCTURAL`** goes from +0.0171/leg (train, n=217, t=1.02) to **-0.0146/leg** in test (n=2,912, t=-1.64); NCAAF has no holdout rows.
- Broad 0.85-0.95 legs lose after fee in every sport's latest available split: NBA holdout -0.0139/leg (t=-2.23), NFL holdout -0.0033 (t=-0.16), NHL holdout -0.0158 (t=-1.53), NCAAB holdout -0.0193 (t=-3.42), NCAAF test -0.0339 (t=-6.20). Realized hit rate is below the ask price in every one of those splits.
- No freezeable calibration model beats the market ask on Brier score out of sample: NCAAB frozen train lookup Brier skill **-0.0089 test / -0.0212 holdout**; NCAAF **-0.0036 test**. `PASS3_CAL_GATE_2PCT` loses in every available test/holdout cell.
- Same-game outcomes are materially clustered (game-cluster design effect 1.07-3.28; NCAAF within-game outcome correlation 0.260, NCAAB 0.165, NFL same-player 0.259). A 16-leg slip built from unconstrained rows compounds both miscalibration and dependence.

All supplied historical dates were previously researched; historical evidence here can only kill or nominate. Research only: no bets, RFQs, production edits, databases, credentials, commits, branches, or pushes.

## 1. Data source, SHA verification, and exclusions

- Path: `/home/node/Projects/daex-cloud-bundles/.daex/worktrees/lane2-combo-multiplier-5fb10a73/data/kalshi_legs/kalshi_legs_85_95_pregame_2025-11-03_2026-12-26.csv.gz`
- Full-file SHA-256: `1c2ae1c77fc68815651d1cb57133ef42b8ee41e9ae0ece7c909fb7845d5dca28` — matches required digest.
- Columns verified: `date, sport, game, player, team, stat_family, leg_type, kalshi_ticker, side, bid, ask, quote_minutes_before_start, outcome_hit`.
- Format checks: every ask is within `[0.85, 0.95]` (11 one-cent buckets); every outcome is `0` or `1`; no duplicate `(date, sport, game, kalshi_ticker, side)` quote keys; no rows dated after `2026-12-26` (max date is exactly `2026-12-26`).

### Ticker-to-sport audit

Every ticker belongs to its labeled sport; **excluded rows = 0**.

| Sport label | Verified prefixes | Rows | Mismatch rows |
|---|---|---:|---:|
| NBA | KXNBA3PT, KXNBAAST, KXNBAGAME, KXNBAPTS, KXNBAREB, KXNBASPREAD, KXNBATOTAL | 13,615 | 0 |
| NFL | KXNFLGAME, KXNFLPASSYDS, KXNFLREC, KXNFLRECYDS, KXNFLRSHYDS, KXNFLSPREAD, KXNFLTOTAL | 5,910 | 0 |
| NHL | KXNHLPTS, KXNHLSPREAD, KXNHLTOTAL | 2,203 | 0 |
| NCAAB | KXNCAAMBGAME, KXNCAAMBSPREAD, KXNCAAMBTOTAL | 17,478 | 0 |
| NCAAF | KXNCAAFGAME, KXNCAAFSPREAD, KXNCAAFTOTAL | 10,816 | 0 |
| MLB | none present | 0 | 0 |

- No soccer, tennis, or UFC rows are present; the parser would reject them as unsupported sport (`unsupported_sport_rows = 0`).
- No prefix appears under more than one sport (`ticker_prefix_conflicts = {}`).
- **Protected tags:** no historical row has an exact `*PROT` tag (`protected_tag_present_rows = 0`); the 10 substring matches of "PROT" are Washington Capitals player Alexei Protas (`...PROTAS...`), not a Protected Picks marker. Under the standing K1/K2 rules every YES player prop in this file therefore fails the exact `*PROT` requirement and is hard-vetoed for actual selection; player_yes rows are evaluated only descriptively.

### Splits and coverage (per sport, completely separate)

| Sport | train (<=2026-09-30) legs / games / dates | test (2026-10-01..11-30) | holdout (2026-12-01..12-26) | Notes |
|---|---|---|---|---|
| NBA | 0 / 0 / 0 | 4,657 / 248 / 33 | 8,958 / 145 / 22 | Starts 2026-10-21; player props appear only in holdout |
| NFL | 402 / 7 / 2 | 5,005 / 65 / 27 | 503 / 39 / 12 | Sep-Nov rows are player props; Dec holdout rows are game lines |
| NHL | 0 / 0 / 0 | 702 / 232 / 32 | 1,501 / 141 / 19 | Starts 2026-10-21 |
| NCAAB | 2,004 / 1,115 / 132 | 9,644 / 1,168 / 28 | 5,830 / 729 / 19 | Only game markets (ML/spread/total); train is 2025-26 season |
| NCAAF | 523 / 362 / 15 | 10,293 / 944 / 43 | 0 / 0 / 0 | No holdout rows |
| MLB | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | Absent from file |

## 2. Method and leakage controls

- Entry is ask; taker fee per contract is `0.07 * P * (1 - P)` dollars (P = ask in dollars, never multiplied by 100); net profit is `outcome_hit - ask - fee`. Example at ask 0.92: fee = `$0.005152`; hit profit = `+$0.074848`; miss profit = `-$0.925152` per $1-notional contract.
- Splits: train `<= 2026-09-30`, test `2026-10-01..2026-11-30`, historical holdout `2026-12-01..2026-12-26`; rows after `2026-12-26` discarded (none). Rules are selected on **train only**; test and holdout are reporting splits only.
- Standard errors are computed one-way clustered by game and by date separately; the larger available SE is used and `t = mean_profit / larger_SE`. Naive SEs and design effects are also reported as diagnostics.
- Every evaluated variant is logged in `variant_ledger.csv` (564 rows = every variant × 6 sports × 3 splits, including empty cells) with n, games, dates, hit rate, mean ask, fee, calibration gap, net profit, Brier, game/date/larger SEs, t, train eligibility, and selected flag. Calibration bands, market classes, timing, spread, and family cells are in `summary.json`.
- Selection rule (predeclared historical nomination gate, train only): `n >= 200`, `games >= 50`, `dates >= 5`, `calibration_gap = hit_rate - mean_ask >= +0.010`, `net_profit > 0`, and cluster-robust `t >= 1.0`; among qualifiers choose lowest training Brier. No test/holdout input enters selection.
- Calibration model: per-sport lookup over `leg_type | side | ask_bucket` (buckets 0.85-0.89, 0.90-0.92, 0.93-0.95), fitted from train only with shrinkage `p_hat = (train_hits + 20 * mean_train_ask_cell) / (train_n + 20)`; unseen cell falls back to `p_hat = ask`. Frozen for test/holdout; documented in `calibration_model_ledger.csv`.
- Walk-forward diagnostic: monthly chronological cells per sport/policy in `walk_forward_ledger.csv`, no refitting on future dates.
- All six sports are processed separately; no cross-sport features, models, calibration, or rankings are fitted or pooled. Cross-sport rules below are only shared hard guards / portfolio caps.

## 3. Per-sport historical results

### 3.1 Overall leg results by sport and split

| Sport | Split | Legs | Games | Dates | Hit rate | Mean ask | Gap (hit-ask) | Net $/leg | Brier | Larger SE | t |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA | test | 4,657 | 248 | 33 | 0.8873 | 0.9066 | -0.0193 | -0.0252 | 0.0997 | 0.0084 | -3.01 |
| NBA | holdout | 8,958 | 145 | 22 | 0.8942 | 0.9019 | -0.0078 | -0.0139 | 0.0939 | 0.0062 | -2.23 |
| NFL | train | 402 | 7 | 2 | 0.9104 | 0.9092 | +0.0012 | -0.0045 | 0.0806 | 0.0224 | -0.20 |
| NFL | test | 5,005 | 65 | 27 | 0.9031 | 0.9060 | -0.0029 | -0.0088 | 0.0868 | 0.0074 | -1.18 |
| NFL | holdout | 503 | 39 | 12 | 0.9066 | 0.9039 | +0.0027 | -0.0033 | 0.0836 | 0.0208 | -0.16 |
| NHL | test | 702 | 232 | 32 | 0.9017 | 0.8934 | +0.0083 | +0.0017 | 0.0879 | 0.0116 | +0.15 |
| NHL | holdout | 1,501 | 141 | 19 | 0.8881 | 0.8975 | -0.0095 | -0.0158 | 0.0994 | 0.0103 | -1.53 |
| NCAAB | train | 2,004 | 1,115 | 132 | 0.8797 | 0.8984 | -0.0186 | -0.0249 | 0.1041 | 0.0107 | -2.34 |
| NCAAB | test | 9,644 | 1,168 | 28 | 0.8837 | 0.9064 | -0.0227 | -0.0286 | 0.1023 | 0.0066 | -4.35 |
| NCAAB | holdout | 5,830 | 729 | 19 | 0.8925 | 0.9059 | -0.0134 | -0.0193 | 0.0954 | 0.0056 | -3.42 |
| NCAAF | train | 523 | 362 | 15 | 0.8987 | 0.9035 | -0.0049 | -0.0109 | 0.0900 | 0.0239 | -0.46 |
| NCAAF | test | 10,293 | 944 | 43 | 0.8728 | 0.9005 | -0.0276 | -0.0339 | 0.1108 | 0.0055 | -6.20 |
| MLB | all | 0 | 0 | 0 | NA | NA | NA | NA | NA | NA | NA |

Ask-band calibration (hit rate vs ask) confirms the shortfall is not isolated to one price:

| Sport/split | 0.85-0.89 | 0.90-0.92 | 0.93-0.95 | Calibration read |
|---|---|---|---|---|
| NBA test | hit .853 / ask .870 (-.017) | .897 / .910 (-.013) | .914 / .940 (-.026) | Negative in every band |
| NBA holdout | .868 / .871 (-.003) | .902 / .910 (-.008) | .925 / .940 (-.015) | Negative in every band |
| NFL train | .884 / .870 (+.014) | .882 / .910 (-.028) | .951 / .942 (+.009) | Mixed, only 2 dates |
| NFL test | .874 / .871 (+.003) | .905 / .911 (-.005) | .933 / .940 (-.007) | ~Calibrated pre-fee; fee turns negative |
| NFL holdout | .863 / .871 (-.008) | .924 / .911 (+.013) | .948 / .941 (+.007) | Mixed; n=503, no t support |
| NHL test | .888 / .870 (+.018) | .903 / .911 (-.009) | .940 / .936 (+.004) | Unstable vs holdout |
| NHL holdout | .866 / .869 (-.003) | .911 / .910 (+.001) | .903 / .938 (-.035) | 93-95 collapses |
| NCAAB train | .834 / .869 (-.035) | .913 / .910 (+.003) | .931 / .940 (-.009) | Low band badly miscalibrated |
| NCAAB test | .846 / .871 (-.024) | .890 / .910 (-.020) | .918 / .941 (-.023) | Negative in every band |
| NCAAB holdout | .865 / .871 (-.006) | .889 / .911 (-.022) | .925 / .940 (-.014) | Negative in every band |
| NCAAF train | .857 / .871 (-.014) | .901 / .911 (-.010) | .954 / .939 (+.016) | Only top band positive |
| NCAAF test | .843 / .871 (-.028) | .878 / .911 (-.032) | .917 / .940 (-.023) | Negative in every band |

### 3.2 NBA

- No training rows; no train-selected rule is possible. Test and holdout show realized hit rate below ask in every ask band (test gap -0.0193, t=-3.01; holdout -0.0078, t=-2.23) and negative net profit after fees.
- Market-class detail: holdout player_no (n=4,057) hit .893 vs gap -.007; player_yes (n=2,048) gap -.002; game_total no (n=773) gap +.009 but game_team no (n=1,300) gap -.024. Test game_total no hit .908 vs gap +.001; game_team no gap -.028; game_total yes gap -.028. None is stable across splits; no edge robust enough for inclusion.
- **Pass-3 status: NO_TRAIN_SELECTION / SHADOW_ONLY.** Provisional pass-3 thresholds are prior/risk guards, not fitted on test or holdout.

### 3.3 NFL

- Train has 402 legs but only 7 games on 2 dates (2026-09-27..28) and is 91.8% player props; test switches to 100% player props; holdout is game lines only. This is not a consistent train/test population and fails the 50-game/5-date support floor; no train-selected rule.
- Calibration is the closest to fair pre-fee (train +0.0012, test -0.0029, holdout +0.0027), but fees make all splits negative (train -0.0045, test -0.0088, holdout -0.0033; all |t| < 1.2). No cohort has a positive cluster-robust t.
- Test player_yes (n=538) showed gap +0.024, but all 0.85-0.95 YES player props lack `*PROT` in this file and are vetoed under K1/K2; it is also absent in holdout.
- **Pass-3 status: INSUFFICIENT_TRAIN_SUPPORT / SHADOW_ONLY.**

### 3.4 NHL

- No training rows. Test slight positive (+0.0083 gap, +0.0017/leg, t=0.15) flips to holdout -0.0095 gap, -0.0158/leg, t=-1.53. The 0.93-0.95 band is -0.035 gap in holdout; 0.90-0.92 is only +0.001 and still loses -0.005 after fee.
- Holdout is dominated by player_no (1,058 of 1,501, gap -0.009); game_team no is +0.026 (n=133) but game_total no/yes are negative. No stable market class.
- **Pass-3 status: NO_TRAIN_SELECTION / SHADOW_ONLY.**

### 3.5 NCAAB

- Train support is adequate (2,004 / 1,115 / 132), but it is a prior season (2025-11-03..2026-03-24) while test/holdout are 2026-11/12. Only game markets exist (ML/spread/total); no player props.
- Three variants passed the train gate; the lowest-Brier selected variant is **`TIGHT_SPREAD_ASK92`** (spread <= $0.01, ask >= 0.92): train n=526, hit .9601 vs ask .9347 (gap +.0253), net +$0.0211/leg, t=1.81; **test** n=464, hit .9397 vs ask .9358 (gap +.0039), net **-$0.00034/leg**, t=-0.03; **holdout** n=587, hit .9233 vs ask .9344 (gap -.0110), net **-$0.0153/leg**, t=-1.27. It fails both out-of-sample splits.
- The broader `PASS3_STRUCTURAL` rule also fails: train +.0089/leg (t=0.81), test -.0062 (t=-0.63), holdout -.0239 (t=-2.32). Train monthly drift is large (Nov-25 PASS3 -0.015, Jan-26 +0.016, Feb-26 +0.039, Mar-26 +0.032), then Nov-26 -0.006 and Dec-26 -0.024.
- Train class breakdown explains the veto of total markets: ML gap -.006 (n=1,698), Spread -.076 (n=212), Total -.121 (n=94); game_total YES train gap -.176 (n=40). Test and holdout total markets remain negative.
- **Pass-3 status: TRAIN-SELECTED RULE KILLED ON TEST AND HOLDOUT; SHADOW_ONLY.**

### 3.6 NCAAF

- Train support is minimal-but-above-floor (523 / 362 / 15) from Aug-Sep 2026; test is Oct-Nov 2026; **no holdout rows exist**.
- Only **`PASS3_STRUCTURAL`** passed the train gate: train n=217, hit .9447 vs ask .9226 (gap +.0221), net +$0.0171/leg, t=1.02; **test** n=2,912, hit .9135 vs ask .9232 (gap -.0097), net **-$0.0146/leg**, t=-1.64; holdout empty. The rule is killed out of sample.
- Monthly walk-forward: Sep train PASS3 +0.025 (t=1.62) turns to Oct test -0.0156 (t=-1.36) and Nov test -0.0133 (t=-0.93). All three ask bands are negative in test (-.028, -.032, -.023 gap).
- **Pass-3 status: TRAIN-SELECTED RULE KILLED ON TEST; NO HOLDOUT; SHADOW_ONLY.**

### 3.7 MLB

- Zero rows in train, test, or holdout. No MLB calibration, thresholds, edge, or worked-example performance can be measured.
- **Pass-3 status: NO_DATA.** All MLB numbers are provisional prior guards; the worked example below is explicitly illustrative. MLB cannot be nominated until forward data exists.

## 4. Calibration model (frozen from train only)

Model: per-sport `leg_type|side|ask_bucket` lookup fitted on train with k=20 shrinkage toward the cell's train mean ask; unseen cell falls back to the market ask.

| Sport | Split | n | Hit rate | Mean p_hat | Mean ask | Gap (hit - p_hat) | Brier p_hat | Brier ask | Brier skill vs ask | Gate2 legs (p_hat >= ask+fee+0.02) | Gate2 t |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NCAAB | train | 2,004 | 0.8797 | 0.8837 | 0.8984 | -0.0039 | 0.1033 | 0.1041 | +0.0081 | 97 | +0.03 |
| NCAAB | test | 9,644 | 0.8837 | 0.8643 | 0.9064 | +0.0193 | 0.1032 | 0.1023 | -0.0089 | 187 | -0.59 |
| NCAAB | holdout | 5,830 | 0.8925 | 0.8644 | 0.9059 | +0.0281 | 0.0974 | 0.0954 | -0.0212 | 113 | -2.15 |
| NCAAF | train | 523 | 0.8987 | 0.8993 | 0.9035 | -0.0006 | 0.0892 | 0.0900 | +0.0092 | 29 | +0.33 |
| NCAAF | test | 10,293 | 0.8728 | 0.8947 | 0.9005 | -0.0218 | 0.1112 | 0.1108 | -0.0036 | 355 | -2.33 |

- No calibration model is approved for NBA, NFL, NHL, or MLB because they lack train support (0, 7 games/2 dates, 0, and 0 rows respectively).
- Even for NCAAB/NCAAF the frozen train model has **negative Brier skill out of sample** and the legs it would include under the pass-3 edge gate lose money. The market ask is already hard to beat; adding an uncalibrated p_hat does not improve leg hit probability or parlay calibration.
- Complete monthly walk-forward cells (frozen policies, no future refit) are in `walk_forward_ledger.csv`; all test/holdout policy cells after the season break are negative except tiny unstable single-month cells.

## 5. Pass-3 explicit leg-selection rules

These are the pass-3 operating rules to **freeze forward** (not historically validated; prior CLA-727/779 guards carried forward and tightened where this audit shows systematic failure). Because no calibration model passed, every sport is in **shadow/paper data-collection only** right now; no leg is approved for real-money use.

### 5.1 Standing guards (all core sports, both products)

1. **Sport guard:** only NBA, NFL, NHL, NCAAB, NCAAF, MLB. Reject soccer, tennis, UFC (`REJECT_UNSUPPORTED_SPORT`).
2. **Date guard:** historical/shadow rows with date after `2026-12-26` are rejected (`REJECT_DATE_AFTER_CAP`); no retroactive tuning on holdout or future dates.
3. **Ticker guard:** ticker prefix must map uniquely to the labeled sport (`REJECT_TICKER_SPORT_MISMATCH`).
4. **Product guards:** Kalshi protected combos require `protected_picks_enabled = true` (`REJECT_PROTECTED_PICKS_REQUIRED`). Dabble slips require **exactly 16 legs**, never 15 or 17+ (`REJECT_DABBLE_LEG_COUNT`).
5. **Side / `*PROT` guard:** every YES player prop must carry the exact tag `YES *PROT`; missing, lowercase, partial, mixed-case, spaced, or extra-character tags are `REJECT_INVALID_SIDE` / `REJECT_MISSING_PROT_TAG`. Plain NO is allowed and does not require the tag. Non-player markets do not require it.
6. **Stakes:** plain dollars only, finite positive non-bool `stake_dollars`. No cents-as-dollars scaling, no multiplier trickery. Shadow default is $1 notional per leg; configurable cap $10/leg and $100/slip.
7. **Auto cash-out:** locked **OFF** (`auto_cashout_enabled = false`) for every ticket; any auto-cash-out flag rejects.
8. **Capped safer ceiling:** if a requested player's safer ceiling rung is at cap, switch to a **different player at the same ladder tier** with an uncapped safer ceiling rung; never use that player's tighter rung or a tighter tier. If no same-tier alternative exists, reject (`REJECT_NO_SAME_TIER_ALTERNATIVE`).
9. **No live use:** research/shadow only unless Blaine gives explicit approval after forward promotion criteria below are met.

### 5.2 Per-sport pass-3 inclusion thresholds

All thresholds below are **pre-bet** fields only. The calibrated probability gate is the same formula in every sport but requires a sport-specific approved p_hat; until that exists, status is shadow-only. Per-sport differences reflect what exists and what each sport's own splits showed — no cross-sport fitting.

| Sport | Train support status | Ask band | Min calibrated edge over ask+fee | Max bid-ask spread | Quote window (min before start) | Allowed pass-3 markets in 0.85-0.95 | Hard-vetoed in 0.85-0.95 |
|---|---|---|---|---|---|---:|---|
| NBA | NO_TRAIN_ROWS | 0.90-0.95 | p_hat >= ask + fee + 0.020 | <= 0.02 (<=0.01 priority) | 10-360 | game_total NO; game_team YES/NO; player_no NO | player_yes; game_total YES |
| NFL | INSUFFICIENT (7 games/2 dates) | 0.90-0.95 | p_hat >= ask + fee + 0.020 | <= 0.02 (<=0.01 priority) | 10-360 | game_total NO; game_team YES/NO; player_no NO | player_yes; game_total YES |
| NHL | NO_TRAIN_ROWS | 0.90-0.95 | p_hat >= ask + fee + 0.020 | <= 0.02 (<=0.01 priority) | 10-360 | game_total NO; game_team YES/NO; player_no NO | player_yes; game_total YES |
| NCAAB | adequate train; variant failed test+holdout | 0.90-0.95 | p_hat >= ask + fee + 0.020 | <= 0.02 (<=0.01 priority) | 10-360 | game_total NO; game_team YES/NO | player_yes; game_total YES; no player markets exist in file |
| NCAAF | adequate train; variant failed test; no holdout | 0.90-0.95 | p_hat >= ask + fee + 0.020 | <= 0.02 (<=0.01 priority) | 10-360 | game_total NO; game_team YES/NO | player_yes; game_total YES; no player markets exist in file |
| MLB | NO_ROWS | 0.90-0.95 | p_hat >= ask + fee + 0.020 | <= 0.02 (<=0.01 priority) | 10-360 | game_total NO; game_team YES/NO; player_no NO | player_yes; game_total YES |

Additional explicit thresholds and definitions:

- **Ask eligibility:** `0.90 <= ask <= 0.95` for pass-3 selection (rows 0.85-0.89 are logged in shadow only and excluded from paper nomination; 0.95 inclusive). The required fee at any ask is `0.07 * ask * (1 - ask)`, so the gate at ask 0.92 requires `p_hat >= 0.92 + 0.005152 + 0.020 = 0.945152`.
- **Market-class guards:** `player_yes` is vetoed because no `*PROT` tag exists in the historical feed and because K2 requires YES player props only at ask >= 0.96 (outside this file); `game_total YES` is vetoed because its calibration was negative in every available holdout/test and in NCAAB train; `game_total NO`, `game_team YES/NO`, and `player_no` remain eligible only if every other gate passes.
- **p_hat support floor:** a sport's calibration lookup is valid only with at least **200 prior legs, 50 games, and 5 dates** in each active cell/dataset split; otherwise `p_hat = null` and the leg is `REJECT_NO_CALIBRATED_MODEL`. p_hat must be fitted on strictly earlier dates only and frozen before prediction.
- **Finite/interlock checks:** reject non-finite/NaN/inf values, asks outside file scope, negative/zero stake, missing required columns, or a side/leg_type mismatch (e.g., `player_no` with side YES).
- **If fewer than the required number of eligible independent legs exists, reject the ticket** (`REJECT_INSUFFICIENT_INDEPENDENT_LEGS`); never loosen a threshold or add a correlated/VETOed leg to fill a ladder or 16-leg slip.

### 5.3 Exposure caps and independence requirements

Empirical dependence is why caps are mandatory, not cosmetic: legs per game in the historical file average 34.6 (NBA), 53.2 (NFL), 5.8 (NCAAB), 8.3 (NCAAF), 5.9 (NHL); only 0-35% of games have <=2 legs. Game-cluster design effects are 1.07-3.28 (game SE / naive SE squared), and pairwise outcome correlation is 0.165 NCAAB / 0.260 NCAAF within a game, 0.259 NFL same-player within a game.

Hard caps per ticket (both products, all sports):

| Cap | Limit | Rule / rejection |
|---|---:|---|
| Legs per player | 1 | Any second leg for same player/date rejects `REJECT_PLAYER_EXPOSURE_CAP`; no same-player Points+Rebounds/AST stacks |
| Legs per game | 2 | Third leg rejects `REJECT_GAME_EXPOSURE_CAP`; if 2, must be different players and different `stat_family` (or one player prop + one game line, subject to the game-line cap) |
| Game-line legs per game | 1 | Two `game_total`/`game_team` legs in one game reject `REJECT_GAME_LINE_CORRELATION` (no ML+spread same team) |
| Legs per team | 2 | Third rejects `REJECT_TEAM_EXPOSURE_CAP` |
| Legs per sport in Dabble 16 | 6 | Seventh rejects `REJECT_SPORT_EXPOSURE_CAP`; therefore a 16-leg Dabble slip must span at least 3 sports (e.g., 6+5+5) |
| Product leg count | Kalshi ladder as specified; Dabble exactly 16 | Dabble non-16 rejects `REJECT_DABBLE_LEG_COUNT`; Kalshi ladders reject if tier cannot be filled under caps |
| Duplicate leg | 1 per ticker+side | Duplicate rejects `REJECT_DUPLICATE_LEG` |
| Stake | <= $10/leg, <= $100/slip (shadow/pilot config) | Plain dollars; rejected if over cap |
| Auto cash-out | OFF | Always `REJECT_AUTO_CASHOUT_NOT_OFF` if enabled |

Independence requirements beyond caps:

- No leg may appear twice, and no two legs may share the same player/team/stat-family/game outcome in correlated fashion.
- Require at least two legs from different dates or games; a slip may not be filled with multiple lines of one game to reach a ladder or 16 legs.
- Forward correlation monitor: if a same-game pair's realized outcome correlation exceeds 0.20 with n >= 100 pairs, tighten that sport to max 1 leg per game and re-review. Until then the caps above apply.
- Reported SEs and promotion tests must always use the **larger** of game- and date-clustered SE; naive binomial SE is not acceptable for promotion decisions.

### 5.4 Kalshi protected combo ladders (100x / 250x / 500x / 1000x)

A Kalshi protected combo ladder is modeled as a gross payout multiplier target `M in {100, 250, 500, 1000}` requiring all `N` legs to hit. Rules:

- Every leg must independently pass the sport's structural + calibration gate; no leg from `player_yes` without exact `YES *PROT` (and ask >= 0.96 outside this file), no leg with missing/bad tag; `protected_picks_enabled = true`.
- For equal-probability illustration with calibrated leg probability `p_hat`, the breakeven all-hit probability is `1/M`: 1.00% for 100x, 0.40% for 250x, 0.20% for 500x, 0.10% for 1000x. For `N` independent equal-p legs, `P(all hit) = p_hat^N`; the tier is non-negative EV gross only while `N <= floor(ln(1/M) / ln(p_hat))`. The pass-3 gate uses a conservative safety margin (2 cents per leg) and adds fee/uncertainty checks; if the offered ladder needs more legs than the max, reject (`REJECT_LADDER_EV_NEGATIVE`).
- If a player's safer ceiling rung is at cap, substitute a different uncapped player's safer ceiling rung at the **same tier**; if none exists, reject (`REJECT_NO_SAME_TIER_ALTERNATIVE`). Never tighten the same player's rung and never add correlated legs.
- Ladder legs must satisfy per-player/per-game/per-team caps and independence checks; no auto cash-out; no live placement.

### 5.5 Dabble 16-leg slips

- **Exactly 16 legs**, all independently pass their sport's pass-3 gates, all distinct players/games as capped above, max 6 per sport (thus at least 3 sports), and no auto cash-out; stakes plain dollars.
- Slip level probability is `P_all = product(p_hat_i)` under independence; naive price-implied probability is `product(ask_i)`. Inclusion requires at least 16 eligible legs; if fewer, reject the slip rather than lowering thresholds.
- Price-implied payout is `1 / product(ask_i)` (before any platform fee); expected value per $1 at that payout is `product(p_hat_i / ask_i) - 1`. Because each leg has positive fee drag and realized hit rates are below ask, 16-leg multiplication magnifies the shortfall (see worked examples: -0.65% to -29.7% EV at price-implied payout in the illustrative table).
- Forward all-hit calibration is evaluated separately from leg-level hit rate; a sport can pass leg calibration while a 16-leg slip still fails if the product of calibrated probabilities is overstated.

## 6. Worked examples for all six sports

All examples use a real historical row where data exists (deterministic representative: pass-3 structural eligible, ask nearest 0.92, tightest spread, ticker tie-break) and the latest available split's pass-3 structural hit rate as the example `p_hat` (descriptive only). Fee at ask 0.92 is always `$0.005152`; hit net profit is `+$0.074848`, miss net profit is `-$0.925152` per $1-notional contract. The "ladder max legs" column is `floor(ln(1/M) / ln(p_hat))` for M = 100x / 250x / 500x / 1000x: the largest number of independent equal-p legs that still leaves gross `M * p_hat^N >= 1`. Fees and the 2-cent gate margin make the true practical limit stricter.

| Sport | Real example leg (date / game / ticker / side / type / family) | Bid -> Ask, qmin | p_hat (basis) | Edge vs ask+fee | Ladder max legs 100x / 250x / 500x / 1000x | Dabble 16: P_all (p_hat^16) vs ask-product; EV at ask-implied payout |
|---|---|---|---:|---:|---|---|
| NBA | 2026-12-04 SAS@DAL; `KXNBA3PT-26DEC04SASDAL-SASVWEMBANYAMA1-5`; NO; player_no; 3PM | 0.91 -> 0.92; 23.9m | 0.9128 (holdout pass-3 hit, n=2,522) | -0.0124 | 50 / 60 / 68 / 75 | 0.2321 vs 0.2909; **-20.20%** |
| NFL | 2026-12-06 MIA@DEN; `KXNFLGAME-26DEC06MIADEN-DEN`; YES; game_team; ML | 0.91 -> 0.92; 112.6m | 0.9249 (holdout pass-3 hit, n=213) | -0.0003 | 58 / 70 / 79 / 88 | 0.2867 vs 0.2885; **-0.65%** |
| NHL | 2026-12-03 CHI@NSH; `KXNHLPTS-26DEC03CHINSH-NSHROREILLY90-3`; NO; player_no; NHL Points | 0.91 -> 0.92; 20.1m | 0.9053 (holdout pass-3 hit, n=602) | -0.0198 | 46 / 55 / 62 / 69 | 0.2036 vs 0.2726; **-25.31%** |
| NCAAB | 2026-12-05 ILST@CHS; `KXNCAAMBGAME-26DEC05ILSTCHS-ILST`; YES; game_team; ML | 0.91 -> 0.92; 26.1m | 0.9074 (holdout pass-3 hit, n=1,523) | -0.0177 | 47 / 56 / 63 / 71 | 0.2113 vs 0.2953; **-28.43%** |
| NCAAF | 2026-11-05 SCST@HOW; `KXNCAAFGAME-26NOV05SCSTHOW-HOW`; NO; game_team; ML | 0.91 -> 0.92; 30.0m | 0.9135 (test pass-3 hit, n=2,912; no holdout) | -0.0117 | 50 / 61 / 68 / 76 | 0.2350 vs 0.2782; **-15.54%** |
| MLB | **NO DATA — illustrative only** (not a real row, not measured): ask 0.92, bid 0.91, qmin 30m | 0.91 -> 0.92; 30m | 0.9000 (illustrative assumption, unmeasured) | -0.0252 | 43 / 52 / 58 / 65 | 0.1853 vs 0.2634; **~-29.7%** |

Reading the examples:

- At the same 0.92 ask, realized pass-3 hit rates range 0.905-0.925, always below the 0.925 cost-plus-fee hurdle and the pass-3 gate 0.945. The example leg's own true edge is negative in every sport, so all six are `SHADOW_REJECTED` for real selection even before the 16-leg product.
- For a Kalshi 100x ladder, even a p_hat of 0.9249 supports at most 58 equal-probability legs before the gross payout is below fair; 1000x supports at most 88 in the best example (NFL). A ladder with more independent legs than the row's max is EV-negative at that p_hat; with correlated legs or uncalibrated p_hat it is worse. NBA's 2,522-leg holdout and NCAAB's 1,523-leg holdout do not make those legs safe: their p_hat is below cost.
- For Dabble 16, compounding turns small per-leg shortfalls into double-digit EV losses: NBA -20%, NHL -25%, NCAAB -28%, NCAAF -16%, MLB illustrative -30%. Even the best-calibrated NFL example loses slightly after fee drag. This is exactly why pass-3 prioritizes hit probability/calibration over quote EV and caps legs per sport.

## 7. Shadow output schema

`shadow_schema.json` defines the pre-bet log record (`schema_version = cla816.shadow.v1`) with a separate settlement section so outcomes never leak into selection:

- Required ticket fields: `logged_at_utc`, `ticket_id`, `product` (`KALSHI_PROTECTED_COMBO` or `DABBLE_SLIP`), optional `ladder_tier` (`100x`/`250x`/`500x`/`1000x` or null), `sport`, `date`, `game`, `protected_picks_enabled` (const true), `auto_cashout_enabled` (const false), `stake_dollars_total`, `status` (`SHADOW_ELIGIBLE`, `SHADOW_REJECTED`, `PAPER_NOMINATED`, `NO_TRADE`), `reasons`, and `legs`.
- Required leg fields: `leg_id`, `sport`, `date`, `game`, `player`, `team`, `stat_family`, `leg_type`, `kalshi_ticker`, `side` (only `YES *PROT` or `NO`), `bid`, `ask`, `fee`, `spread`, `quote_minutes_before_start`, `stake_dollars`, `p_hat` (number or null), `calibration_gap_edge`, and `exclusion_reasons`.
- Separate settlement: `outcomes` array (`leg_id`, `outcome_hit` 0/1, `settled_at_utc`) written later by a settlement job; selection uses only pre-bet fields. In `summary.json`/`variant_ledger.csv`, historical outcome is used only for evaluation after selection, never as an input.

Minimal illustrative record:

```json
{
  "schema_version": "cla816.shadow.v1",
  "logged_at_utc": "2026-12-26T17:00:00Z",
  "ticket_id": "shadow-0001",
  "product": "DABBLE_SLIP",
  "ladder_tier": null,
  "sport": "NCAAB",
  "date": "2026-12-26",
  "game": "NCAAB:EXAMPLE",
  "protected_picks_enabled": true,
  "auto_cashout_enabled": false,
  "stake_dollars_total": 16.0,
  "status": "SHADOW_REJECTED",
  "reasons": ["REJECT_NO_CALIBRATED_MODEL", "REJECT_INSUFFICIENT_INDEPENDENT_LEGS"],
  "legs": [
    {
      "leg_id": "shadow-0001-L01",
      "sport": "NCAAB",
      "date": "2026-12-26",
      "game": "NCAAB:EXAMPLE",
      "player": "",
      "team": "ILST",
      "stat_family": "ML",
      "leg_type": "game_team",
      "kalshi_ticker": "KXNCAAMBGAME-26DEC26ILSTCHS-ILST",
      "side": "NO",
      "bid": 0.91,
      "ask": 0.92,
      "fee": 0.005152,
      "spread": 0.01,
      "quote_minutes_before_start": 30.0,
      "stake_dollars": 1.0,
      "p_hat": null,
      "calibration_gap_edge": null,
      "exclusion_reasons": ["NO_TRAIN_APPROVED_CALIBRATION", "P_HAT_GATE_NOT_MET"]
    }
  ],
  "outcomes": []
}
```

## 8. Forward promotion criteria (pre-registered; t-stat >= 3)

Historical data cannot promote. Forward shadow/paper evaluation starts only after this specification is frozen and uses only new, unplayed games (no historical dates from this file).

**Per-sport leg-rule promotion gate (all must pass; otherwise no live use):**

1. Forward-only sample: at least **400 paper legs, 80 distinct games, and 20 distinct dates** in that sport, across at least two calendar months; every leg passes the pass-3 guards with zero policy/cap violations.
2. Profit test: mean net profit per leg computed with ask + fee, with the **larger** of game- and date-clustered SE, must satisfy **t_stat_profit >= 3.0** (standing forward bar). Point estimate must be positive; no single game/date may explain the result (leave-one-game-out and leave-one-date-out must remain positive).
3. Calibration test: realized hit rate must exceed the mean ask plus fee, and the one-sided 95% cluster-robust lower confidence bound on `hit_rate - ask` must be > 0; Brier score must be strictly better than the market-ask benchmark on the same forward legs (or at minimum no worse with calibration slope in [0.9, 1.1]); reliability by ask band must not show a negative gap in any band with n >= 100.
4. Robustness: no subgroup (side, leg_type, stat_family, ask band, quote-time bucket, spread bucket) may have cluster-robust t <= -1.0; every cell used for p_hat has n >= 200, games >= 50, dates >= 5; results must hold in each month/rolling-origin period, not only pooled.
5. Review: only then may a rule be labeled `PAPER_NOMINATED`; live conversion still requires explicit Blaine approval. Any live approval must re-check Kalshi Protected Picks enabled, exact `*PROT` on YES player props, stakes plain dollars, auto cash-out locked off, and capped-player same-tier substitution.

**Slip/ladder promotion gate:**

- Kalshi: at least **100 forward paper combos**, including at least **30 per ladder tier** (100x/250x/500x/1000x) that reaches evaluation; slip-level net profit cluster-robust **t >= 3.0**; realized all-hit rate must be within 2 percentage points of predicted `product(p_hat_i)` (and not below its cluster lower bound); no tier may have negative EV across its paper sample.
- Dabble 16: at least **100 forward 16-leg slips** (exactly 16 legs each) with **slip-level cluster-robust t >= 3.0** on net profit, realized all-hit frequency within 2 points of `product(p_hat_i)` and of `product(ask_i)` adjusted for calibration, and Brier/calibration checks at slip level; independent caps verified on every slip.
- No auto cash-out, no live orders, no production deployment without Blaine's approval.

## 9. Limitations, verified vs hypothesized

**Verified from the SHA-verified historical file:**

- Full-file SHA matches; 50,022 rows, columns, date cap, ask range, outcomes; every ticker prefix maps uniquely to its labeled sport; 0 excluded rows; no MLB rows; no exact `*PROT` tags in the historical file.
- Split counts/date ranges, fee/profit arithmetic, game/date clustered SEs, calibration gaps, Brier scores, all 564 ledger rows, 14/14 unit tests pass.
- Only NCAAB and NCAAF have train samples above the support floor; NFL train is 7 games/2 dates; NBA/NHL have zero train rows; MLB absent.
- The two train-selected variants and all broad pass-3 structural candidates lose out of sample; no historical rule meets the forward t>=3 bar; frozen calibration lookup has negative out-of-sample Brier skill.
- Same-game clustering and high legs-per-game counts justify clustering and exposure caps.

**Hypothesized / provisional (not validated by history):**

- The exact pass-3 thresholds (ask 0.90-0.95, spread <= 0.02, quote 10-360 min, 2-cent calibrated edge margin, 200/50/5 support floor) are risk-based prior guards, not fitted winners; historical data kills the broad idea and cannot prove these guards will be profitable.
- Exposure caps, same-game pair threshold 0.20, ladder max-leg formula treating 100x/250x/500x/1000x as gross payout multipliers, fee/slippage buffer, and shadow stake caps are proposed operating rules to test forward.
- The historical file has no order-book depth, fill simulation, line values, protect-tag flags, actual Kalshi combo quotes, or Dabble slip settlement; it contains one pregame quote snapshot per contract and binary outcomes only. No claim of real fills, real parlay prices, real cash-out behavior, or live edge is made.
- NFL's train/holdout market composition differs (player props vs game lines); NCAAB train is a prior season; NCAAF lacks holdout; no sport has enough data to validate all market classes; MLB is completely unavailable.
- Cross-sport portfolio caps are risk limits only; no cross-sport features, calibration, or rankings were used.

## 10. Deliverables and reproduction

- `outputs/daexretry1_00-cla-816/analyze.py` — stdlib-only analysis; reads verified local dataset; writes ledgers/schema/summary.
- `outputs/daexretry1_00-cla-816/test_analyze.py` — 14 deterministic tests, **14/14 passed**.
- `outputs/daexretry1_00-cla-816/report.md` — this report.
- `outputs/daexretry1_00-cla-816/variant_ledger.csv` — 564 rows: all tested variants × 6 sports × 3 splits.
- `outputs/daexretry1_00-cla-816/calibration_model_ledger.csv` — frozen train-only calibration models and gate results.
- `outputs/daexretry1_00-cla-816/walk_forward_ledger.csv` — 63 month/sport/policy rows, chronological no-refit walk-forward.
- `outputs/daexretry1_00-cla-816/shadow_schema.json` — pass-3 shadow pre-bet/outcome schema.
- `outputs/daexretry1_00-cla-816/summary.json` — machine-readable QA, split metrics, calibration bands, independence diagnostics, worked examples.

**Recommended next step / preregistration:** freeze `PASS3_PARAMS`, exposure caps, and the calibration gate before the next unplayed slate; run zero-stake shadow logging with separate settlement writes; treat all historical results here as KILL decisions for the broad selection premise and as the baseline for a strictly forward, t>=3 paper evaluation. Any live use requires Blaine's approval.
