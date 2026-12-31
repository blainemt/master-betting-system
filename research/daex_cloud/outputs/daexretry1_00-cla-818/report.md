Historical results can only KILL an idea or NOMINATE it for a forward paper test. Nothing goes live without Blaine's approval.

# CLA-818 - Leg-selection rules for Kalshi protected combos and Dabble 16-leg slips (pass 3)

Research, specification and prototype only. No bets, orders, RFQs, database access, production edits, commits or pushes. Auto cash-out stays locked OFF. Stakes are plain dollars. All historical findings are sport-isolated; no real out-of-sample edge is claimed.

## 0. Bottom line

- **Data:** full public Kalshi 85-95 pregame export SHA-256 verified (`1c2ae1c77fc68815651d1cb57133ef42b8ee41e9ae0ece7c909fb7845d5dca28`); 50,022 raw rows, 50,022 kept, 0 excluded. No fallback. MLB has 0 rows. Public export has no `*PROT`, protected-picks, team-total-pair, start-time or exposure columns; those CLA-787 fields are specified and unit-tested, not reconstructed.
- **Training-only selections:** NBA FLOOR90 (fallback, 0 train rows), NFL FLOOR95, NHL FLOOR90 (fallback, 0 train rows), NCAAB FLOOR95, NCAAF FLOOR93, MLB FLOOR90 (fallback, 0 rows).
- **No promotion.** Every test/holdout cell with n>0 has negative mean profit after `0.07*P*(1-P)`; least-negative test/holdout `t_profit` is -0.53; no finite ledger `t_profit` reaches +3. Rules are NOMINATED for a forward paper shadow only.
- **CLA-787 rules carried into the gate:** R1 (`p_leg=mid`, no offset); R2 (`*PROT` YES only at ask>=0.96; dataset max 0.95 and 0 verifiable tags, so 0 anchors validated); R4 same-team negative-pair veto at `(1-m1)(1-m2)>=0.003`; R7 ceiling switch to a different same-tier player, never tighter; R9'' map policy and R9-WFS walk-forward ranker (15-date cold start); R13' MLB ceiling review; R14' pace units and soft MLB ceiling pair cap; R16 NFL floor review; S750-1 parked.
- **Dabble / ladders:** Dabble is exactly 16 same-sport legs, <=2/game, <=1/player, <=2/team, >=8 games, quote>=15m; worked holdout slips in §8; fewer than 16 returns SHORT, never pad. Under the 24-leg Kalshi cap, 100x/250x/500x/1000x are structurally RUNG_SHORT (max `(1/0.85)^24=49.5x`).
- **Progress toward 75%+ main-line / near-perfect alt lines:** selected high-ask per-leg hit is 90.6%-95.7% in-sample/holdout, above 75% per leg, but this is favorite calibration, not a 75%+ model main-line accuracy proof, and near-perfect alt lines are not demonstrated. Brier is 0.0416-0.0849 in selected cells with n>0; all test/holdout gaps are negative. Measured progress is reported plainly; no predictive edge is established.

## 1. Data audit and strict sport isolation

Every kept ticker begins with its sport prefix (NBA `KXNBA`, NFL `KXNFL`, NHL `KXNHL`, NCAAB `KXNCAAM`, NCAAF `KXNCAAF`, MLB `KXMLB`). Splits: train <=2026-09-30, test 2026-10-01..2026-11-30, holdout 2026-12-01..2026-12-26. No row overlaps a later split; no cross-sport fitting, calibration, ranking, pooling or backtest.

| Check | Result |
|---|---|
| Raw rows / kept | 50,022 / 50,022 |
| Non-core sport excluded | 0 |
| Date > 2026-12-26 excluded | 0 |
| Ticker/sport mismatch excluded | 0 |
| Ask outside 0.85-0.95 excluded | 0 |
| Row-level *PROT tags present | 0 (column absent; TAG_UNVERIFIED) |

| Sport | Rows | Train | Test | Holdout | Games | Dates | Leg-type mix by split |
|---|---|---|---|---|---|---|---|
| NBA | 13615 | 0 | 4657 | 8958 | 393 | 55 | train:- / test:game:4657 / holdout:game:2853, player_no:4057, player_yes:2048 |
| NFL | 5910 | 402 | 5005 | 503 | 111 | 41 | train:player_no:369, player_yes:33 / test:player_no:4467, player_yes:538 / holdout:game:503 |
| NHL | 2203 | 0 | 702 | 1501 | 373 | 51 | train:- / test:game:702 / holdout:game:442, player_no:1058, player_yes:1 |
| NCAAB | 17478 | 2004 | 9644 | 5830 | 3012 | 179 | train:game:2004 / test:game:9644 / holdout:game:5830 |
| NCAAF | 10816 | 523 | 10293 | 0 | 1306 | 58 | train:game:523 / test:game:10293 / holdout:- |
| MLB | 0 | 0 | 0 | 0 | 0 | 0 | train:- / test:- / holdout:- |

**Split-composition finding:** NBA and NHL have 0 train rows; NFL train/test are player props while NFL holdout is game lines; NCAAF has 0 holdout; MLB has 0 rows. All analysis is per sport; NFL holdout tests a different leg-type mix.

## 2. Features, outcome math and map policy

- `ask`, `bid`, `mid=(bid+ask)/2`, `spread=ask-bid`; `leg_type` in game_total/game_team/player_no/player_yes; `is_game_line`, `is_player_yes`; `side` yes/no; `qb=quote_minutes_before_start` (Kalshi proxy >=2m; Dabble proxy >=15m).
- `fee = 0.07*ask*(1-ask)`; `profit = outcome_hit - ask - fee`; `gap = hit - ask`; `Brier(mid) = mean((hit-mid)^2)`; fees are never multiplied by 100.
- `prot_tag` must be exact `*PROT` on every `player_yes`; `protected_picks_enabled` must be True on every Kalshi ticket. Both are absent from the export, so `player_yes` is vetoed from the primary gate (`TAG_UNVERIFIED`); production anchor floor is ask>=0.96. `ceiling_tier` in TIER_1/2/3; a capped safer rung switches to a different player at the same tier, never tighter or same player.
- `is_booster`: game line, side NO, ask 0.85-0.89, spread<=0.03, quote>=15m. Game- and date-clustered SE: `sqrt((G/(G-1))*sum_g(S_g-n_g*m)^2/n^2)`; reported `SE_max` is the larger of game/date.
- **R9'' map policy (ranking/model numbers only, never `p_leg`):** MLB team floor `NB`; MLB team ceiling `E`; NCAAB `Normal`; NFL `E`; NCAAF/NBA `X_NFL_MAP` (provisional); NHL `Poisson`. **R1** sets `p_leg = last pre-tip mid`; no learned offset.

## 3. Training-only selection and variant ledger

Seventeen fixed variants: ALL_LEGAL, FLOOR88/90/92/93/95, F90_TIGHT02, F90_TIGHT03, F92_TIGHT02, F90_FRESH15, GAME90, GAME92, PLAYERNO90, NO_SIDE90 (selectable), plus non-selectable BOOSTER, PROT_PROXY_95 and R2_ANCHOR_96. 102 sport-variant rows are in `variant_ledger.csv`. Selection: training n>=max(30, ceil(5% of train rows)) and gap>=-0.03; choose min train Brier, tie-break higher hit then larger n; fallback FLOOR90 if none. R9-WFS uses the same chronological principle for map arms: choose the lowest cumulative-Brier arm per (sport,family) after 15 graded dates; until then use R9''. `R2_ANCHOR_96` has zero rows because the export caps ask at 0.95 and has no tags.

| Sport | Selected | Source | Ask floor | Max spread | Min quote | YES prop | Player NO | Booster | Train evidence |
|---|---|---|---|---|---|---|---|---|---|
| NBA | FLOOR90 | fallback | 0.90 | 0.04 | 2m | veto (TAG_UNVERIFIED) | ask>=0.90 | 0.85-0.89, max 2 | n=0 train rows |
| NFL | FLOOR95 | train-selected | 0.95 | 0.04 | 2m | veto (TAG_UNVERIFIED) | ask>=0.95 | 0.85-0.89, max 2 | n=69, hit=0.9565, gap=+0.0065, Brier=0.0422 |
| NHL | FLOOR90 | fallback | 0.90 | 0.04 | 2m | veto (TAG_UNVERIFIED) | ask>=0.90 | 0.85-0.89, max 2 | n=0 train rows |
| NCAAB | FLOOR95 | train-selected | 0.95 | 0.04 | 2m | veto (TAG_UNVERIFIED) | ask>=0.95 | 0.85-0.89, max 2 | n=162, hit=0.9568, gap=+0.0068, Brier=0.0416 |
| NCAAF | FLOOR93 | train-selected | 0.93 | 0.04 | 2m | veto (TAG_UNVERIFIED) | ask>=0.93 | 0.85-0.89, max 2 | n=116, hit=0.9569, gap=+0.0175, Brier=0.0425 |
| MLB | FLOOR90 | fallback | 0.90 | 0.04 | 2m | veto (TAG_UNVERIFIED) | ask>=0.90 | 0.85-0.89, max 2 | n=0 train rows |

All selected variants veto non-core sports, ticker mismatch, date>2026-12-26, ask outside 0.85-0.95, spread>0.04, quote<2m, unverified/missing *PROT player_yes, player_yes ask<0.96, Protected Picks disabled, invalid stake, cross-sport legs and cap violations. High-ask player_no ceilings are re-admitted only in the shadow core band (never anchor/booster, max 1 per player); the prior live trap ban stays.

## 4. Selected-rule backtest (per sport, chronological splits)

`SE_hit` and `SE_profit` are `game/date/max` clustered SE; `t_profit = mean_profit / SE_profit_max`. Profit is per $1 contract after fee; Brier is vs mid.

| Sport | Split | Variant | n | Games | Dates | Hit | Ask | Gap | Brier | Profit | SE_hit g/d/max | SE_profit g/d/max | t_profit |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NBA | train | FLOOR90 | 0 | - | - | - | - | - | - | - | - | - | - |
| NBA | test | FLOOR90 | 2944 | 248 | 33 | 0.9062 | 0.9271 | -0.0208 | 0.0849 | -0.0255 | 0.0082/0.0081/0.0082 | 0.0082/0.0081/0.0082 | -3.12 |
| NBA | holdout | FLOOR90 | 3899 | 145 | 22 | 0.9148 | 0.9266 | -0.0117 | 0.0777 | -0.0165 | 0.0057/0.0075/0.0075 | 0.0057/0.0075/0.0075 | -2.18 |
| NFL | train | FLOOR95 | 69 | 7 | 2 | 0.9565 | 0.9500 | +0.0065 | 0.0422 | +0.0032 | 0.0177/0.0151/0.0177 | 0.0177/0.0151/0.0177 | +0.18 |
| NFL | test | FLOOR95 | 609 | 64 | 27 | 0.9442 | 0.9500 | -0.0058 | 0.0527 | -0.0092 | 0.0098/0.0092/0.0098 | 0.0098/0.0092/0.0098 | -0.93 |
| NFL | holdout | FLOOR95 | 56 | 31 | 9 | 0.9286 | 0.9500 | -0.0214 | 0.0665 | -0.0248 | 0.0403/0.0427/0.0427 | 0.0403/0.0427/0.0427 | -0.58 |
| NHL | train | FLOOR90 | 0 | - | - | - | - | - | - | - | - | - | - |
| NHL | test | FLOOR90 | 319 | 231 | 32 | 0.9185 | 0.9216 | -0.0031 | 0.0747 | -0.0082 | 0.0155/0.0130/0.0155 | 0.0154/0.0133/0.0154 | -0.53 |
| NHL | holdout | FLOOR90 | 784 | 140 | 19 | 0.9069 | 0.9220 | -0.0151 | 0.0847 | -0.0202 | 0.0124/0.0091/0.0124 | 0.0124/0.0091/0.0124 | -1.63 |
| NCAAB | train | FLOOR95 | 162 | 122 | 70 | 0.9568 | 0.9500 | +0.0068 | 0.0416 | +0.0035 | 0.0183/0.0195/0.0195 | 0.0183/0.0195/0.0195 | +0.18 |
| NCAAB | test | FLOOR95 | 743 | 519 | 27 | 0.9341 | 0.9500 | -0.0159 | 0.0615 | -0.0193 | 0.0090/0.0095/0.0095 | 0.0090/0.0095/0.0095 | -2.03 |
| NCAAB | holdout | FLOOR95 | 537 | 388 | 18 | 0.9236 | 0.9500 | -0.0264 | 0.0707 | -0.0297 | 0.0116/0.0098/0.0116 | 0.0116/0.0098/0.0116 | -2.55 |
| NCAAF | train | FLOOR93 | 116 | 106 | 14 | 0.9569 | 0.9394 | +0.0175 | 0.0425 | +0.0135 | 0.0187/0.0134/0.0187 | 0.0187/0.0131/0.0187 | +0.72 |
| NCAAF | test | FLOOR93 | 1758 | 608 | 43 | 0.9369 | 0.9388 | -0.0019 | 0.0591 | -0.0060 | 0.0080/0.0070/0.0080 | 0.0080/0.0070/0.0080 | -0.74 |
| NCAAF | holdout | FLOOR93 | 0 | - | - | - | - | - | - | - | - | - | - |
| MLB | train | FLOOR90 | 0 | - | - | - | - | - | - | - | - | - | - |
| MLB | test | FLOOR90 | 0 | - | - | - | - | - | - | - | - | - | - |
| MLB | holdout | FLOOR90 | 0 | - | - | - | - | - | - | - | - | - | - |

Test/holdout n>0 cells: hit range **0.9062-0.9442**, Brier range **0.0527-0.0849**; every cell has negative mean profit after fee. Least-negative test/holdout `t_profit` is **-0.53** (NHL test, n=319); none approaches +3. Training-selected cells look positive in train and reverse in test/holdout; both are reported.

**R1 diagnostic (new on public data):** train-only mean shift `mean(hit-mid)` was applied to raw mid. It is a diagnostic, not a selectable variant; the raw mid rule (`p_leg=mid`) is the pre-registered R1 rule.

| Sport | Split | n | Train shift | Brier raw mid | Brier shifted | Delta shifted-raw |
|---|---|---|---|---|---|---|
| NBA | train | 0 | - | - | - | - |
| NBA | test | 2944 | +0.0000 | 0.0849 | 0.0849 | +0.0000 |
| NBA | holdout | 3899 | +0.0000 | 0.0777 | 0.0777 | +0.0000 |
| NFL | train | 69 | +0.0157 | 0.0422 | 0.0420 | -0.0002 |
| NFL | test | 609 | +0.0157 | 0.0527 | 0.0529 | +0.0002 |
| NFL | holdout | 56 | +0.0157 | 0.0665 | 0.0672 | +0.0007 |
| NHL | train | 0 | - | - | - | - |
| NHL | test | 319 | +0.0000 | 0.0747 | 0.0747 | +0.0000 |
| NHL | holdout | 784 | +0.0000 | 0.0847 | 0.0847 | +0.0000 |
| NCAAB | train | 162 | +0.0131 | 0.0416 | 0.0414 | -0.0002 |
| NCAAB | test | 743 | +0.0131 | 0.0615 | 0.0617 | +0.0002 |
| NCAAB | holdout | 537 | +0.0131 | 0.0707 | 0.0713 | +0.0006 |
| NCAAF | train | 116 | +0.0246 | 0.0425 | 0.0419 | -0.0006 |
| NCAAF | test | 1758 | +0.0246 | 0.0591 | 0.0594 | +0.0003 |
| NCAAF | holdout | 0 | - | - | - | - |
| MLB | train | 0 | - | - | - | - |
| MLB | test | 0 | - | - | - | - |
| MLB | holdout | 0 | - | - | - | - |

The train-only shift improves Brier only inside the training cells and worsens every test/holdout cell with a fitted shift (NFL, NCAAB, NCAAF); raw mid stays the probability source, matching CLA-787 R1. NBA/NHL/MLB have no train shift (fallback 0).

## 5. Protected floors, right-tail breakouts and R2

**R2 anchor rule:** `player_yes` requires exact `*PROT`, Protected Picks enabled, ask>=0.96, spread<=0.04, verified pregame clock>=2m. Re-verify at submit; if the safer rung is capped or an anchor flips below 0.96, switch to another player's same-tier >=0.96 rung; never tighter/same/sub-96. No alternative -> `NO_PROTECTED_ALT_SAME_TIER`, never pad. **Coverage:** 0/50,022 rows have a verifiable *PROT tag and max ask is 0.95 (<0.96 floor); 0 anchors are eligible. The 10 ticker `PROT` hits are player-name substrings (e.g. WSHAPROTAS21). Right-tail YES props below 0.96 and unprotected YES props are vetoed; `R2_ANCHOR_96` has zero rows and `PROT_PROXY_95` is research only.

| Sport | Split | n | Hit | Ask | Gap | Brier | Profit | t_profit |
|---|---|---|---|---|---|---|---|---|
| NBA | holdout | 110 | 0.9364 | 0.9500 | -0.0136 | 0.0596 | -0.0170 | -0.75 |
| NFL | test | 7 | 1.0000 | 0.9500 | +0.0500 | 0.0035 | +0.0467 | n/a |

`PROT_PROXY_95` assumes every `player_yes` at 0.95 is tagged, is sparse (NBA holdout n=110; NFL test n=7), has no train support and cannot verify `*PROT`; NOMINATED for a future tagged forward paper test only, not promoted.

## 6. Boosters, R4 negative pairs and R14 pace units

**R4 veto:** same-game same-team negative team-level pairs (`Spread`/`ML`/`Total`) are vetoed when `(1-m1)(1-m2) >= 0.003`; prior CLA-787 placed-ticket check had 0 joint misses in 45 distinct pairs (22 tickets). **R14' units:** same-game both-team same-side team totals count as one exposure unit in NBA/NCAAB/NFL; MLB both-team NO ceilings count as 1.35 correlated units, allowed as at most one pair per slip. Prior half ratios: NBA 2.47/2.55, NCAAB 3.12/3.78, NFL 1.94/2.88, MLB ceilings 1.23/1.46. The public export lacks both-team team-total families and start/team-pair fields, so R4/R14 are implemented as prototype checks and unit-tested on synthetic legs; they are not claimed as reconstructed from this export.

**Booster rule:** game_total/game_team, side NO, ask 0.85-0.89, spread<=0.03, quote>=15m, max **2 per ticket**, distinct games, counts toward one game line per game. Optional multiplier add-on only; never a core anchor.

| Sport | Split | n | Hit | Ask | Gap | Brier | Profit | t_profit |
|---|---|---|---|---|---|---|---|---|
| NBA | test | 1170 | 0.8564 | 0.8706 | -0.0142 | 0.1232 | -0.0220 | -1.58 |
| NBA | holdout | 715 | 0.8601 | 0.8711 | -0.0110 | 0.1200 | -0.0188 | -1.17 |
| NFL | holdout | 147 | 0.8571 | 0.8699 | -0.0127 | 0.1225 | -0.0206 | -0.57 |
| NHL | test | 194 | 0.9021 | 0.8669 | +0.0352 | 0.0890 | +0.0271 | +1.18 |
| NHL | holdout | 124 | 0.8790 | 0.8683 | +0.0107 | 0.1069 | +0.0027 | +0.09 |
| NCAAB | train | 380 | 0.8474 | 0.8697 | -0.0224 | 0.1291 | -0.0303 | -1.58 |
| NCAAB | test | 1633 | 0.8475 | 0.8709 | -0.0233 | 0.1294 | -0.0312 | -3.01 |
| NCAAB | holdout | 1084 | 0.8745 | 0.8713 | +0.0032 | 0.1094 | -0.0046 | -0.41 |
| NCAAF | train | 80 | 0.8375 | 0.8731 | -0.0356 | 0.1365 | -0.0434 | -0.86 |
| NCAAF | test | 2673 | 0.8593 | 0.8705 | -0.0112 | 0.1208 | -0.0191 | -1.92 |

Boosters lower leg hit probability (~0.84-0.90) and are mostly negative after fee; max 2/distinct-game independence is mandatory. No booster promotion.

## 7. R13', R16, S750-1 and map-selection notes

- **R13' MLB ceilings:** REVIEW_MLB_CEIL when `p_Normal - p_E >= 1.5 pp`; never price MLB team NO ceilings with Normal or NB. Prior forward evidence: 90%+ Normal hit 0.926 vs 0.947 (z -7.45, n=18,425); a logit shift did not fix it (-1.35 pp, z -5.0). Public export has 0 MLB rows, so this is a required forward gate, not re-estimated here.
- **R16 NFL floors:** REVIEW_NFL_FLOOR_CAL when `p_E < p_shift - 1 pp`; prior W1/W2 showed own map lagging recent seasons and SHIFT better calibrated at 90%+ but Brier gain not significant; keep as review flag only.
- **S750-1:** parked as a Kalshi flag. Prior placed NBA team-total YES: 126 legs, 0.841 hit vs 0.811 ask; flags map-ask>=2pp fired on 5 legs. The ask already sits above the close models, so no edge claim.
- **L787-1:** NHL player points NO at 80-93c was +3.5pp in two overlapping samples; player NO ceilings are barred live, so research note only.
- **R9-WFS:** choose the arm among {N, E, X, NB} with lowest cumulative Brier per (sport, family), re-chosen nightly; R9'' until 15 graded dates. Prior W4 (book-close synthetic 16-leg rungs) lifted slip win 0.247->0.413 and legs 0.914->0.942; that is prior book-close evidence, not re-run on this public export and not a live promotion.

## 8. Dabble 16-leg slips and worked example

**Rule:** exactly 16 legs, same sport, each passing that sport's selected variant, quote lead>=15m (production: verified start >= T_finalize+15m; NHL finalize ~2:30 PM PT), <=2 legs/game, <=1/player, <=2/team, >=8 distinct games, no unverified *PROT player_yes, R4 veto, R14' pace-unit caps (at most one same-game same-side team-total pair; at most one MLB NO-ceiling pair). Fewer than 16 -> SHORT, never pad. Stake $5.00/slip (cap $5.00).

| Sport | Example holdout date | Legs | Mean ask | Mean mid | Expected hits | P(16/16) | P(>=15) |
|---|---|---|---|---|---|---|---|
| NBA | 2026-12-23 | 16 | 0.9500 | 0.9450 | 15.120 | 0.4045 | 0.7812 |
| NFL | - | 0 | - | - | - | - | SHORT |
| NHL | 2026-12-03 | 16 | 0.9469 | 0.9381 | 15.010 | 0.3599 | 0.7397 |
| NCAAB | 2026-12-12 | 16 | 0.9500 | 0.9447 | 15.115 | 0.4024 | 0.7793 |
| NCAAF | - | 0 | - | - | - | - | SHORT |
| MLB | - | 0 | - | - | - | - | SHORT |

Probabilities treat each mid as the leg probability; historical calibration only, not a payout promise. Example selection: deterministic holdout date with most eligible capped legs (tie-break earliest date), ranked by mid. NFL/NCAAF/MLB have no eligible example (holdout breadth/rows absent).

**Worked slip detail - NBA 2026-12-23:**

| # | Ticker | Game | Type | Side | Ask | Mid | Quote lead |
|---|---|---|---|---|---|---|---|
| 1 | KXNBA3PT-26DEC23DETATL-ATLLDORT0-5 | NBA:26DEC23DETATL | player_no | no | 0.95 | 0.945 | 17m |
| 2 | KXNBA3PT-26DEC23OKCNOP-NOPJFEARS0-4 | NBA:26DEC23OKCNOP | player_no | no | 0.95 | 0.945 | 20m |
| 3 | KXNBA3PT-26DEC23OKCNOP-OKCSGILGEOUSALEXANDER2-5 | NBA:26DEC23OKCNOP | player_no | no | 0.95 | 0.945 | 20m |
| 4 | KXNBAAST-26DEC23DALSAC-SACZLAVINE8-6 | NBA:26DEC23DALSAC | player_no | no | 0.95 | 0.945 | 17m |
| 5 | KXNBAAST-26DEC23TORMEM-TORRBARRETT9-8 | NBA:26DEC23TORMEM | player_no | no | 0.95 | 0.945 | 20m |
| 6 | KXNBAAST-26DEC23UTANYK-NYKKTOWNS32-8 | NBA:26DEC23UTANYK | player_no | no | 0.95 | 0.945 | 26m |
| 7 | KXNBAPTS-26DEC23PORBOS-BOSBSCHEIERMAN55-15 | NBA:26DEC23PORBOS | player_no | no | 0.95 | 0.945 | 26m |
| 8 | KXNBAREB-26DEC23CLEWAS-WASTYOUNG3-6 | NBA:26DEC23CLEWAS | player_no | no | 0.95 | 0.945 | 17m |
| 9 | KXNBAREB-26DEC23DETATL-DETDROBINSON55-6 | NBA:26DEC23DETATL | player_no | no | 0.95 | 0.945 | 17m |
| 10 | KXNBASPREAD-26DEC23CHAORL-CHA20 | NBA:26DEC23CHAORL | game_team | no | 0.95 | 0.945 | 112m |
| 11 | KXNBASPREAD-26DEC23CLEWAS-CLE32 | NBA:26DEC23CLEWAS | game_team | no | 0.95 | 0.945 | 17m |
| 12 | KXNBASPREAD-26DEC23DALSAC-DAL30 | NBA:26DEC23DALSAC | game_team | no | 0.95 | 0.945 | 55m |
| 13 | KXNBASPREAD-26DEC23DENLAL-LAL25 | NBA:26DEC23DENLAL | game_team | no | 0.95 | 0.945 | 17m |
| 14 | KXNBASPREAD-26DEC23GSWLAC-LAC20 | NBA:26DEC23GSWLAC | game_team | no | 0.95 | 0.945 | 47m |
| 15 | KXNBASPREAD-26DEC23HOUPHI-HOU28 | NBA:26DEC23HOUPHI | game_team | no | 0.95 | 0.945 | 26m |
| 16 | KXNBASPREAD-26DEC23INDPHX-IND22 | NBA:26DEC23INDPHX | game_team | no | 0.95 | 0.945 | 80m |

Expected hits = 15.120; P(16/16) = 0.4045; P(>=15) = 0.7812; 12 distinct games; caps satisfied. This is one deterministic instance, not a cherry-picked edge.

**Worked rule examples:** R2 anchor at ask 0.96 with exact `*PROT` -> PASS; ask 0.95 -> `player_yes_below_96` VETO; missing tag -> `player_yes_missing_PROT`. R4 same-team pair mids 0.95/0.94 -> `(0.05*0.06)=0.003` -> VETO; 0.96/0.94 -> 0.0024 -> pass threshold. R14 NBA both-team totals same side -> 2 legs become 1.0 pace unit; MLB both-team NO ceilings -> 1.35 units and max one pair/slip. Ceiling cap: TIER_1 P1 at cap -> switch to TIER_1 P2 PASS; selecting TIER_2 -> `VETO_TIGHTER_RUNG`; no same-tier alternative -> `NO_PROTECTED_ALT_SAME_TIER`.

## 9. Kalshi ladders 100x/250x/500x/1000x and multiplier efficiency

**Rule:** same-sport allowed legs under §10 caps, protected picks enabled, exact *PROT on every player_yes, max 24 legs; `posted=prod(1/ask)`, `fair_mid=prod(1/mid)`, `p_all=prod(mid)`. Emit RUNG_OK only when posted>=target; otherwise RUNG_SHORT and never fill with vetoed/duplicate legs. Ladder exposure cap $20 ($5 x 4 rungs).

| Rung | ask 0.85 | ask 0.90 | ask 0.95 |
|---|---|---|---|
| 100x | 29 | 44 | 90 |
| 250x | 34 | 53 | 108 |
| 500x | 39 | 59 | 122 |
| 1000x | 43 | 66 | 135 |

**Cap consequence:** with 24 legs at ask 0.85, max `(1/0.85)^24 = 49.5x`; all four rungs are structurally RUNG_SHORT. A long-leg exception needs Blaine's approval; required leg counts are above.

**Worked ladder base - NBA 2026-12-23 16-leg set:** posted=2.2721x; fair mid=2.4722x; P(all)=0.4045; gross mid x posted=0.9190 before combo fees.

| Target | Posted | Status | Log gap |
|---|---|---|---|
| 100x | 2.2721x | RUNG_SHORT | +3.78 log-units |
| 250x | 2.2721x | RUNG_SHORT | +4.70 log-units |
| 500x | 2.2721x | RUNG_SHORT | +5.39 log-units |
| 1000x | 2.2721x | RUNG_SHORT | +6.09 log-units |

Illustrative; not promoted.

## 10. Exposure caps, independence and ceiling switch

| Cap / rule | Kalshi protected combo | Dabble 16-leg slip |
|---|---|---|
| Legs / ticket | <=24 | exactly 16; SHORT if fewer |
| Single sport | required | required |
| Legs / game | <=3 | <=2 |
| Game lines / game | <=1 (boosters count) | <=1 |
| Player legs / game | <=2 | <=2 |
| Same player | <=1 | <=1 |
| Same team | <=3 | <=2 |
| Boosters | <=2, distinct games | pass selected variant |
| Distinct games | per-game cap binds | >=8 |
| Protected Picks | enabled; *PROT on every player_yes | same |
| R4 / R14 | same-team negative pair veto; one same-game pace pair; max one MLB NO-ceiling pair per slip | same |
| Quote lead | >=2m; submit age<=120s in shadow | >=15m after finalize; verified start |
| Stake / caps | $5/ticket; game $10, player $5, sport-day $25, ladder $20 | $5/slip; cap $5 |
| Ceiling cap | switch player same tier; never tighter/same/sub-96 | same |

```text
select_leg(leg, floor): veto non-core/ticker mismatch/date>2026-12-26/ask outside 0.85-0.95/ask<floor/spread>0.04/quote<2m/invalid dollar stake;
  player_yes: veto unless exact *PROT, Protected Picks enabled, ask>=0.96, spread<=0.04;
  player_no: shadow core only at/above floor, never anchor/booster; booster: game line NO, ask 0.85-0.89, spread<=0.03, quote>=15m, max 2 distinct games
build_kalshi(legs, target): enforce single sport, <=24 legs, game/player/team caps, R4 negative-pair veto, R14 pace units; posted=prod(1/ask); posted<target -> RUNG_SHORT; else RUNG_OK
build_dabble(legs, t_finalize): exactly 16 same-sport legs, qb>=15m/start>=t_finalize+15m, >=8 games, <=2/game, <=1/player, <=2/team, R4/R14 caps; <16 -> SHORT
ceiling_switch(tier, capped_player, candidates): choose another player same tier under cap; none -> NO_PROTECTED_ALT_SAME_TIER; never same player/tighter tier
```

`analyze.py` implements `passes_variant`, `check_kalshi_ticket` (including `target_multiplier` rung status), `check_dabble_slip`, `check_ceiling_switch`, `map_policy`, `wfs_choose_arm`, `r4_negative_pair_veto`, `r14_pace_summary`, `r13_review_mlb_ceiling` and `r16_review_nfl_floor`; ticket-level checks are prototype functions because the export has no ticket IDs, start timestamps, exposure state or *PROT tag.

## 11. Pre-bet/post-mortem audit, shadow schema, promotion

**Pre-bet:** immutable build and submit snapshots with quote, source time, quote age, verified minutes, selected variant, `p_leg`, `map_policy`, `wfs_arm`, `p_rank`, R4 neg partners, R14 pace unit/weight, action/vetoes, tags, `prot_tag`, Protected Picks flag, ceiling tier/switch, exposure counters, posted multiplier, target/rung status, P(all), fair mid multiplier and dollar stake. Submit snapshot binds. **Post-mortem:** unique legs only (earliest per market/side), per sport, by binding action/variant: hit, ask, calibration gap, Brier(mid), mean profit after fee, n, game/date clustered SE and max SE; never pool sports or use post-prediction data. Attribute misses to binding action, map/arm, R2 anchor, R4 pair, R14 pace unit, R13/R16 review flag.

```text
cla818.leg.v1: schema, snapshot_utc, sport, game, ticker, side, leg_type, family, player, team, ask, bid, mid, spread, quote_utc, quote_age_s, verified_min_to_start, start_source, p_leg, map_policy, wfs_arm, p_rank, variant, action, vetoes[], tags[], prot_tag, protected_picks_enabled, ceiling_tier, rung_exposure_dollars, stake_dollars
cla818.kalshi_ticket.v1: schema, snapshot_utc, sport, variant, leg_ids[], leg_count, anchors, boosters, game_count, posted_multiplier, fair_mid_multiplier, p_all, target_multiplier, rung_status, log_gap, stake_dollars, exposure_game_dollars, exposure_player_dollars, exposure_sport_day_dollars, exposure_ladder_dollars, independence_ok, pace_unit_count, r4_vetoes, ceiling_switch_action, protected_picks_enabled, final_action
cla818.dabble_slip.v1: schema, snapshot_utc, sport, variant, t_finalize_utc, leg_ids[], leg_count, games, players, teams, min_start_after_finalize_min, expected_hits, p16, p15plus, pace_unit_count, r4_vetoes, r14_soft_pair, stake_dollars, final_action
```

Promotion criteria (forward paper shadow only; nothing live without Blaine):

| ID | Criterion | Pass / stop |
|---|---|---|
| P818-A | Process: exact *PROT on every YES player prop, Protected Picks enabled, same-tier player switch when capped, no cross-sport/post-cutoff | 10/10 tickets clean; any violation stops and returns VETO/NO_PROTECTED_ALT_SAME_TIER |
| P818-B | Accuracy: sport-isolated walk-forward net profit after fee, larger game/date clustered SE | t>=3, >=300 unique legs, >=10 dates, same sign both halves; else no live |
| P818-C | Dabble: exactly 16 legs, >=8 games, start after finalize+15m, no padding, R4/R14 caps | 10/10 slips clean; any short/early/duplicate slip re-audits builder |
| P818-D | R14' MLB ceilings: forward both-team NO pairs | >=1,000 forward pairs with joint-miss ratio >=1.2 and z>=3; else keep soft note |
| P818-E | R2 anchors / R9-WFS: tagged *PROT ask>=0.96 sample and real Dabble legs | forward t>=3 on pre-registered metric before any live promotion; 0 export tagged rows today |

Ledger: 17 variants x 6 sports = 102 rows; 167 finite split cells (zero-SE cells n/a). Largest finite ledger `t_profit` = **+1.18** (NHL BOOSTER, test, n=194), below +3. 0 promotions.

## 12. Risks and recommended next tests

**Risks:** (1) *PROT and 96c anchor floor are untestable on the 85-95 public export; a missing tag could admit a false anchor if the prod gate is bypassed. (2) R9-WFS cold start uses R9''; NHL/NBA/NCAAF arm evidence is thin and must stay review-flagged. (3) R4/R14 pair and pace structures are absent from the public export; prototype checks need real ticket joins before live use. (4) R14' MLB ceiling pair ratio is soft (1.23/1.46, below 1.5 hard threshold in one half); keep max-one-pair cap rather than hard veto. (5) Shift-learning and quote-EV shortcuts can look attractive on small cells; raw mid, calibration and larger clustered SE must dominate. (6) Split composition shifts by sport; no cross-sport pooling is allowed.

**Recommended next tests:** (T1) shadow-run `cla818.leg.v1`/ticket/slip schema for 30 forward dates, logging every accept/reject, p_leg, map_policy, wfs_arm, R4/R14 and binding action; no live placement. (T2) re-run WFS map selection per sport/family on real graded Dabble legs once each carries p_rank; require paired t>=3 on legs/slip over >=60 slips and exact 16 legs. (T3) collect >=300 tagged *PROT YES rows at ask>=0.96 and >=200 below 0.96 per sport; confirm R2 and anchor-switch hit rates. (T4) forward-test R14' MLB both-team NO ceilings for >=1,000 pairs; promote soft cap only if joint-miss ratio>=1.2 and z>=3. (T5) build R4/R14 pair audit from real placed tickets and test R4 negative-pair veto on fresh tickets; (T6) NHL map arm comparison with 15-date burn-in; freeze floors/ceilings at p_leg>=0.95 until resolved. (T7) post-mortem update of 30-date calibration/60-date pair tables with freeze trigger after two consecutive weeks >2pp residual.

## 13. Limitations

- Export lacks *PROT/protected-picks flags, ticket IDs, start timestamps, exposure state, team-total-pair fields, model/map arms, sharp/book updates and MLB rows; anchor/ticket/pair rules are specified and unit-tested, not historically validated on those fields. Max ask 0.95 prevents testing the 0.96 floor/sub-96 flip; the 10 ticker PROT matches are player names, not tags.
- Split mix differs by sport (NBA/NHL zero train; NFL train/test props vs holdout games; NCAAF no holdout; MLB absent). No cross-sport pooling hides this.
- Historical results can only KILL or NOMINATE. High-ask hit rates near 0.90-0.95 are favorite calibration, not an independently validated 75%+ main-line model or near-perfect alt-line system. No real out-of-sample edge; nothing goes live without Blaine's approval.

