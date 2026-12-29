# Exposed-sample look ledger

## Family cap (Codex Manager, 2026-12-04 5:35 AM PT)

The 3-look cap counts per **hypothesis family** = sport × target × feature idea, **across all sample windows**, not per window. A new season or date range does not reset the cap. See `research/codex_manager/look_ledger/RULES.md`.

The NBA game-winner family (`nba|game_winner|elo_form_rest_travel_oppadj`) is **EXHAUSTED**. R1462–R1479 already used 18 historical looks by hopping windows. One authorized remaining look scores the frozen R1464 candidate on 2026–27 games in `data/game_lines.db` (read-only, DK closes). After that look, the lane is closed: no further NBA game-winner historical replays or new windows.

2026-12-04 8:30 AM PT (America/Los_Angeles) benchmark audit (not a new look): frozen R1464 2026-27 predictions re-scored against Data Guardian's official three-tier close (`close_three_tier_nba_2026-27.csv`, d0b6ad36a; (a) recorder Pinnacle/FanDuel within 30 min of tip, else (b) ESPN post-tip close, else (c) close_select). No verdict flips; all FAIL; no promotion. Details: `research/codex_manager/builds/2026-12-04_r1464_tiered_close/RESULTS.md` and `research/codex_manager/look_ledger/NBA_R1464_202627_TIERED_CLOSE_AUDIT.jsonl`.

## Family counts (updated 2026-12-04 7:37 AM PT)

The 3-look cap is per hypothesis family across all windows (see `research/codex_manager/look_ledger/RULES.md`). Counts below are scored looks only; a freeze (look 0) does not count.

| family_id | scored looks | cap | status | notes |
|---|---:|---:|---|---|
| `nba|game_winner|elo_form_rest_travel_oppadj` | 19 | 3 | **EXHAUSTED / CLOSED** (over cap) | 18 historical window-hop looks in R1462–R1479 plus the authorized 2026–27 DK-close look (`NBA-R1464-2026-27-DK-CLOSE-HOME-WIN`). No further NBA game-winner historical replays or new windows. |
| `ncaab|game_winner|elo_margin_rest` | 2 | 3 | **2 of 3** (not closed; one scored look remains) | Copied 2026-12-04 from study `19e3862f8`. Do not rescore the copied samples. After one more scored look this family is CLOSED. |

Sample-level closures in the table below (`NBA-PTS-84`, `CBB-DEC1-SHADOW`, `NFL-REC-94`, `PROP-TAIL-NOV6-27`) are unchanged. `CBB-DEC1-SHADOW` is a different closed sample, not this family.

### Family `ncaab|game_winner|elo_margin_rest` — looks copied from `19e3862f8`

The NCAAB price-free walk-forward study lived only in `research/codex_manager/builds/2026-12-04_ncaab_wf/` (LOOK_REGISTRATION.md, PREREG_NOTE.md, REPORT.md). Feature idea: Elo with a capped square-root margin multiplier and rest (model_id `wf_elo_margin_rest_v1`). The build registered the market evaluation as one look; it also scored a second historical window. Both scored windows count under the family cap. Baseline-only comparisons (home-rate / plain Elo on 8,110 OOS games) and descriptive spread/calibration numbers are not separate looks. Seasonal splits of the retrospective sample are breakdowns, not additional looks. Shared-ledger copy is post-score and does not repair the lack of advance registration in this ledger.

| look | sample_id | window | date | metric | result |
|---|---|---|---|---|---|
| 0 (freeze, not scored) | `NCAAB-WF-20261204-FWD-DEC4-5` | 2026-12-04–2026-12-05 | 2026-12-04 | freeze only | 142 paper forecasts frozen (21 Dec 4 PT, 121 Dec 5 PT); not scored; does not count toward the cap |
| 1 (scored) | `CBB-WF-20261204-49-PRETIP` | 2026-12-01–2026-12-02 | 2026-12-04 | log loss and Brier vs de-vigged near-tip moneyline (Holm of 2) | Fail / no promotion. n=49 (<150). Model LL 0.55343 vs market 0.52875, ΔLL +0.02469, Holm p=1.00 (2 dates). Model worse. |
| 2 (scored) | `CBB-WF-20261204-6862-RETROSPECTIVE` | 2025-11-03–2026-12-03 | 2026-12-04 | log loss and Brier vs retrospectively labeled closes (Holm of 2) | Model worse. n=6,862. Model LL 0.57596 vs market 0.51916, ΔLL +0.05680, Holm p≈0.000020 (180 dates). Not a verified pre-tip close test; not a new discovery. Do not rescore. |

**Family look count: 2 scored of 3. Not at or over the cap.** One scored look remains. Do not rescore these samples or open a new historical window to reset the cap.

JSON copies: `research/codex_manager/look_ledger/FROZEN_LOOKS.jsonl`.

## Pending pre-registered looks (not scored)

| family_id | sample_id | look | status | window / unseal | primary | prereg |
|---|---|---:|---|---|---|---|
| `nfl\|player_prop_leg\|served_p_hit_minus_ask` | `NFL-SERVED-ASK-DEC6-7` | 1 of 3 (family scored looks so far: 0) | PENDING, frozen Dec 4 8:20 AM PT | NFL games Dec 6-7; do not read before Tue Dec 8 8:00 AM PT | YES side, pre-haircut p>=.80, mean(hit - Kalshi ask), game-clustered bootstrap; keep a rule only if CI excludes 0 on >=25 games (Dec 6-7 alone cannot reach 25, expected verdict INSUFFICIENT_GAMES; look 2 = cumulative Dec 6-14) | `research/codex_manager/nfl_served_haircut/PREREG_LOOK.md`; ledger row `research/codex_manager/look_ledger/NFL_SERVED_ASK_DEC6_7_LOOK.jsonl` |

## Exposed-sample look ledger (Dec 2 2026, ~8 AM PT). Rule: an exposed sample is CLOSED to new sensitivities after 3 looks; every exposed CI on it must be read Holm-adjusted across all looks.

| sample id | looks | status (rule: CLOSED after 3) | unadjusted CI excludes 0, MARKET comparators (vs ask/incumbent) | unadjusted CI excludes 0, ALL reported comparisons | survive Holm 5% (market / all) | rounds that looked |
|---|---:|---|---|---|---|---|
| `NBA-PTS-84 [rows-hash 89b68e32d5]` | 34 | **CLOSED**; closed at 210; 31 look(s) after closure | 0 of 190 (worse-than-market 0, better 0) | 11 of 322 | 0 / 0 | 208, 209, 210, 211, 212, 213, 216, 291, 292, 306, 307, 317, 318, 319, 320, 321, 322, 324, 325, 326, 327, 328, 329, 330, 331, 332, 333, 334, 336, 341, 342, 343, 344, 345 |
| `CBB-DEC1-SHADOW` | 9 | **CLOSED**; closed at 313; 6 look(s) after closure | 0 of 172 (worse-than-market 0, better 0) | 21 of 279 | 0 / 0 | 309, 312, 313, 314, 315, 337, 338, 339, 340 |
| `NFL-REC-94` | 13 | **CLOSED**; closed at 202; 10 look(s) after closure | 10 of 14 (worse-than-market 10, better 0) | 17 of 29 | 9 / 11 | 199, 201, 202, 203, 204, 217, 218, 219, 281, 283, 284, 285, 335 |
| `PROP-TAIL-NOV6-27 (p>0.9 player-prop tail; 731 sides/124 event-day proxies/9 dates)` | 10 | **CLOSED**; closed at nba_maker_164; 7 look(s) after closure | 93 of 122 (worse-than-market 93, better 0) | 122 of 215 | 33 / 31 | 1208, 1218, 1219, 1224, 1225, 1226, 1227, nba_maker_164, nba_micro_165, nfl_props_163 |

Reading it. (1) Looks = rounds that re-scored the same fixed sides; the 84-side NBA points sample has **34 looks** (23 on the identical 84 ticket-sides, hash 89b68e32d5; the rest are subsets/overlaps of it), not the 12 counted at 4 AM. Everything past look 3 is post-closure, and the rule applies from now on: no new sensitivity on a CLOSED sample. (2) p-values are normal approximations from each reported 95% CI (percentile-bootstrap CIs are skewed, so treat p as approximate); family = every distinct (comparison, point estimate) reported; identical repeats count as looks but one hypothesis. (3) 84-side NBA points: **zero** model-vs-ask CIs excluded 0 even unadjusted; the 11 that did (rounds 317, 330, 344, 345) are perturbed-arm-vs-arbitrary-control contrasts, and **none survive Holm** (smallest Holm-adjusted p = 1.00). Dec 1 CBB shadow: 0 market CIs excluded 0; 21 control/perturbation CIs did, none survive (smallest Holm p 0.28). (4) The Holm survivors are on NFL receiving/rushing props (94 sides) and the player-prop p>0.9 tail family, and in BOTH the direction is **the model/candidate is WORSE than the ask** (market-family: NFL 10 of 10, tail 93 of 93). Nothing to promote; it is evidence the market beats the model there. The tail-family set is hierarchical (overlapping bands/sports/dates), so its Holm count is conservative-but-not-independent. (5) Saturated rows: rerun excluding raw p>=0.999 / <=0.001 is in `saturation_filter_rerun_2026-12-02/` (see its README: the tail family's "beats raw" CIs weaken sharply once saturated rows are dropped). Confidence: high on counts, moderate on the approximate p-values.

5-6 AM hour (Dec 2): 15 exposed rounds, by sample: NBA-PTS-84: [327, 328, 329, 330, 331, 332, 333, 334, 336, 341], NFL-REC-94: [335], CBB-DEC1-SHADOW: [337, 338, 339, 340] (round 339 is not on this scoreboard; mapped to the Dec 1 CBB shadow by its source sides).

Study rows with NO CHANGE (added Dec 2; none is a pregame-vs-ask OOS score on a reused sample):
- **NBA alt-game-line factors (`alt_factors_2026-11-30`)**: only the schedule-fatigue family ran an OOS test: joint Gaussian log-score gain -0.00484 per game vs B0, 95% CI [-0.01318, +0.00377], 242 holdout games, Bonferroni-adjusted p 0.258; other three families blocked-no-data. Promote nothing. Looks on its holdout: 1 (primary). NO CHANGE.
- **Form / matchup (`form_matchup_2026-11-30`)**: 90% game-clustered CIs, BH-FDR 0.10 per pool; 23 coefficient-pool cells labelled real-and-priced-in, 30 not real, none labelled real-and-unpriced; several pace/definition cells are non-evidence (definition mismatch found after freeze). Confidence low. No production change. Looks: 1 ("Look 1"). NO CHANGE.
- **Large-parlay joint model (`large_parlay_joint_2026-12-01`)**: single TEST look (Nov 21-27, 7 days); no arm beats the ask-product with CI excluding 0; model p is WORSE than ask at leg level (Brier +0.0073 [+0.0007, +0.0150]); 8 fully-priced real tickets, 0 wins. Saturation filter now keyed on `model_p_raw` (`saturated_mask` in lpj.py); on the frozen Dec 1 table the mask and every p2 are identical to before (275 saturated More/Less legs), so the published numbers do not change. Looks: 1 (TEST) + barred descriptive. NO CHANGE.


Source data: `ledger.json`, `holm_backtest.csv`; builder `build_ledger.py`. Looks reuse fixed sides, so the looks are positively correlated; Holm is valid under arbitrary dependence but conservative.
