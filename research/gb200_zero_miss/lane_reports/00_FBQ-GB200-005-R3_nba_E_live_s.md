# 00_FBQ-GB200-005-R3 — GB-200 zero-miss (E_live_state, NBA) — Refill pass 3

**Lane:** 00_FBQ-GB200-005 (`E_live_state`, NBA only) · **Refill pass 3** · **Date:** 2026-12-30 · **Research only — no bets, no orders, no DB writes, no live changes, no git operations.**

This is a new file (`00_FBQ-GB200-005-R3_nba_E_live_s.md`); no prior lane report was overwritten or modified. Work files are in `research/freebuff_runs/gb200_005_refill3_work/`.

## Summary

- **Refill pass scope:** tested NEW NBA Q4 live-state variant families not covered by prior passes (prior cumulative 5,127 logged tests; prior parameterizations: v1 margin×time grid, refill1 sustained/dynamics/off-max/side/total, refill2 recent-scoring/history/lead-changes/required-rate): **required-rate extension** (`req_ext`, r≥3.0 and new low r), **safety margin** (`lead − 2*min_remaining`), **phase context** (halftime / end-Q3 / start-Q4 lead), **score/pace/recent-300s stats**, and **combo** rules (required rate gated by trailing-team scoring drought or leader run). Plus a red-team of prior frozen candidates and the collapse game.
- **Discovery universe:** **16,202** non-final non-tied NBA snapshots / **120 games** / **16 ET slate dates** (2026-12-10..2026-12-27) from `live_states_preholdout.jsonl`; event `401910133` dropped (no final); 0 ET date mismatches. Live quotes: **1,868** matched leader YES asks / 80 games / **9 dates**.
- **Holdout (scored once, after freeze):** **2,042** snapshots / **13 games** / **2 ET dates** (2026-12-28: 4 games; 2026-12-29: 9 games); **340** matched leader quotes / 13 games / 2 dates; 0 outcome mismatches.
- **Multiple testing:** **1,126 new rule parameterizations** × **2 one-sided hypotheses** (H97: leader-win ≤ 0.97; H80: leader-win ≤ 0.80) = **2,252 hypothesis tests**. Conservative cluster p = max(snapshot binomial, game-entry exact binomial, date-level one-sided t on game-entry rates). **H97: 0/1,126 pass BH q=0.10** (min p = 0.0874; 0 Bonferroni); at 120 discovery games a 100% rule cannot reach BH significance against 0.97 (0.97^75 ≈ 0.102). **H80: 893/1,126 pass global BH** (732 global Bonferroni), all families.
- **Pre-registered freeze (before holdout scoring):** 762 near-97 parameterizations met the discovery criteria → **15 unique masks** frozen; 3 band-80 parameterizations met the band criteria → **3 unique masks** frozen. Same freeze criteria and verdict rules as refill pass 2.
- **Holdout verdicts (new frozen rules):** **near97: 0 CONFIRMED, 15 NOT CONFIRMED, 0 INCONCLUSIVE**; **band80: 1 CONFIRMED, 0 NOT CONFIRMED, 2 INCONCLUSIVE.**
- **Red-team:** every new near-97 rule fails on the same holdout game, **`401910213` (LAC @ IND, IND won 120–118)**. LAC led by 16 at 6:42 Q4, 11 at 4:04, 7 at 2:23, and 7 at 1:07; the late-state rows include a score inconsistency (away score 121 at 1:07 → 118 at 0:43), noted as a data-quality caveat. In discovery, **79/79 games (100%)** with a Q4 entry state of lead≥8 & sec≤300 won — there is **no discovery loss analog** for this collapse, so no discovery-learned filter can reject it. Prior v1 R3/R5 remain CONFIRMED on the 13-game holdout (10/10 and 11/11 games, 100%); prior refill1 band80 rules RT031/RO112 remain CONFIRMED.
- **Live-price context (descriptive only, NO ROI/EDGE claim):** real paired Kalshi ML asks; in 80–95% asks discovery hit exceeded ask (+5.2 to +5.6pp across 0.80–0.95 buckets, 568 quotes / 9 dates) while holdout quotes in 0.90–0.99 were negative vs ask (−2.7 to −7.6pp, small n). Quote coverage is **9 discovery / 2 holdout dates**, below the 15-date F3 gate; 0 price variants are BH-certified; no synthetic fair rows used; no maker-priced ROI claim made.
- **Measured progress toward target:** 97%+ zero-miss states remain limited to tight late-clock + large-lead rules (Q4 ≤180s & lead ≥10; Q4 ≤300s & lead ≥12), both CONFIRMED on holdout. New required-rate, safety-margin, phase, pace/score, and combo families did not produce a new CONFIRMED near-97 rule; one new band-80 rule (`RST217`) is CONFIRMED on the small 13-game holdout, with two more INCONCLUSIVE at 9/9 games.

## Candidate filters (required table)

`price` = discovery mean real Kalshi ask among matched leader quotes inside the rule mask (n @ hit/ask); holdout price is the same on 2026-12-28/29 quotes. Fold stability = game-entry hit in F1 (Dec 10–15) / F2 (Dec 16–21) / F3 (Dec 22–27). Verdict per frozen rules: near97 CONFIRMED iff holdout games ≥10 and holdout snapshot hit ≥0.97 and game hit ≥0.97; band80 CONFIRMED iff holdout games ≥10 and snapshot/game hit ≥0.80 (INCONCLUSIVE if games <10).

| Sport | Rule | Discovery n / hit / game hit / price (n @ hit/ask) | Fold stability F1/F2/F3 game hit | Holdout n / hit / game hit / price (n @ hit/ask) | Verdict |
|---|---|---|---|---|---|
| NBA | `RSF106: Q4 sec<=600 & lead>=4 & (lead - 2*min_rem) >= 1` | 1786 / 0.9894 / 0.9700 / 187 @ 0.989/0.993 | 0.966 / 1.000 / 0.952 | 231 / 0.9481 / 0.9231 / 38 @ 0.974/0.995 | NOT CONFIRMED |
| NBA | `RX155: Q4 sec<=600 & lead>=4 & lead_per_min_rem >= 5.0` | 901 / 0.9856 / 0.9789 / 86 @ 0.988/0.997 | 0.964 / 1.000 / 0.974 | 110 / 0.9909 / 0.9231 / 18 @ 1.000/0.997 | NOT CONFIRMED |
| NBA | `RX005: Q4 sec<=120 & lead>=4 & lead_per_min_rem >= 5.0` | 565 / 0.9770 / 0.9783 / 49 @ 0.980/0.995 | 0.963 / 1.000 / 0.974 | 63 / 0.9841 / 0.9231 / 10 @ 1.000/0.994 | NOT CONFIRMED |
| NBA | `RSF108: Q4 sec<=600 & lead>=4 & (lead - 2*min_rem) >= 4` | 1423 / 0.9958 / 0.9889 / 147 @ 1.000/0.998 | 0.963 / 1.000 / 1.000 | 174 / 0.9943 / 0.9231 / 28 @ 1.000/1.000 | NOT CONFIRMED |
| NBA | `RSF113: Q4 sec<=600 & lead>=6 & (lead - 2*min_rem) >= 1` | 1658 / 0.9988 / 0.9888 / 173 @ 1.000/0.995 | 0.962 / 1.000 / 1.000 | 221 / 0.9457 / 0.9231 / 35 @ 0.971/0.996 | NOT CONFIRMED |
| NBA | `RSF003: Q4 sec<=180 & lead>=4 & (lead - 2*min_rem) >= 4` | 702 / 0.9915 / 0.9888 / 65 @ 1.000/0.997 | 0.963 / 1.000 / 1.000 | 89 / 0.9888 / 0.9231 / 13 @ 1.000/1.000 | NOT CONFIRMED |
| NBA | `RSF114: Q4 sec<=600 & lead>=6 & (lead - 2*min_rem) >= 2` | 1551 / 0.9987 / 0.9886 / 159 @ 1.000/0.998 | 0.960 / 1.000 / 1.000 | 204 / 0.9510 / 0.9231 / 31 @ 1.000/0.998 | NOT CONFIRMED |
| NBA | `RX186: Q4 sec<=720 & lead>=6 & lead_per_min_rem >= 3.0` | 1339 / 0.9985 / 0.9885 / 142 @ 1.000/0.998 | 0.960 / 1.000 / 1.000 | 167 / 0.9880 / 0.9231 / 26 @ 1.000/0.998 | NOT CONFIRMED |
| NBA | `RX187: Q4 sec<=720 & lead>=6 & lead_per_min_rem >= 3.5` | 1141 / 0.9982 / 0.9884 / 117 @ 1.000/0.998 | 0.960 / 1.000 / 1.000 | 137 / 0.9927 / 0.9167 / 21 @ 1.000/1.000 | NOT CONFIRMED |
| NBA | `RSF008: Q4 sec<=180 & lead>=6 & (lead - 2*min_rem) >= 1` | 716 / 0.9972 / 0.9884 / 69 @ 1.000/0.993 | 0.960 / 1.000 / 1.000 | 97 / 0.9691 / 0.9231 / 14 @ 1.000/0.993 | NOT CONFIRMED |
| NBA | `RSF115: Q4 sec<=600 & lead>=6 & (lead - 2*min_rem) >= 4` | 1384 / 0.9986 / 0.9882 / 145 @ 1.000/0.998 | 0.960 / 1.000 / 1.000 | 172 / 0.9942 / 0.9167 / 27 @ 1.000/1.000 | NOT CONFIRMED |
| NBA | `RX158: Q4 sec<=600 & lead>=6 & lead_per_min_rem >= 4.0` | 1006 / 0.9980 / 0.9882 / 101 @ 1.000/0.999 | 0.960 / 1.000 / 1.000 | 120 / 0.9917 / 0.9167 / 18 @ 1.000/1.000 | NOT CONFIRMED |
| NBA | `RX160: Q4 sec<=600 & lead>=6 & lead_per_min_rem >= 5.0` | 812 / 0.9975 / 0.9881 / 78 @ 1.000/0.999 | 0.960 / 1.000 / 1.000 | 103 / 0.9903 / 0.9167 / 15 @ 1.000/1.000 | NOT CONFIRMED |
| NBA | `RST007: Q4 sec<=180 & lead>=6 & pace_pts_min >= 4.0` | 685 / 0.9971 / 0.9881 / 67 @ 1.000/0.992 | 0.958 / 1.000 / 1.000 | 90 / 0.9667 / 0.9167 / 13 @ 1.000/0.992 | NOT CONFIRMED |
| NBA | `RST011: Q4 sec<=180 & lead>=6 & trailing_score >= 85.0` | 666 / 0.9970 / 0.9881 / 65 @ 1.000/0.992 | 0.958 / 1.000 / 1.000 | 85 / 0.9647 / 0.9167 / 13 @ 1.000/0.992 | NOT CONFIRMED |
| NBA | `RST217: Q4 sec<=600 & lead>=6 & total_points <= 190.0` | 761 / 0.9198 / 0.9206 / 87 @ 0.989/0.954 (36g/7d) | 0.800 / 0.944 / 1.000 | 129 / 0.9922 / 0.9091 / 19 @ 1.000/0.953 (9g/2d) | **CONFIRMED** |
| NBA | `RST225: Q4 sec<=600 & lead>=6 & trailing_score <= 85.0` | 691 / 0.9320 / 0.9231 / 79 @ 1.000/0.972 (31g/7d) | 0.765 / 1.000 / 1.000 | 101 / 1.0000 / 1.0000 / 17 @ 1.000/0.969 (8g/2d) | **INCONCLUSIVE** (holdout games 9 < 10) |
| NBA | `RST222: Q4 sec<=600 & lead>=6 & pace_pts_min <= 4.6` | 952 / 0.9380 / 0.9200 / 115 @ 1.000/0.968 (30g/9d) | 0.750 / 1.000 / 1.000 | 160 / 1.0000 / 1.0000 / 26 @ 1.000/0.975 (9g/2d) | **INCONCLUSIVE** (holdout games 9 < 10) |

## Red-team of prior candidates

| Sport | Rule / claim | Discovery | Fold stability | Holdout | Verdict |
|---|---|---|---|---|---|
| NBA | v1 `R3: Q4 sec<=300 & lead>=12` (re-check) | 65 games / 100% (prior) | all folds 1.000 (prior) | 106 snapshots / 1.000 / 10 games 100% / price 15 @ 1.000/1.000 | **CONFIRMED** |
| NBA | v1 `R5: Q4 sec<=180 & lead>=10` (re-check) | 64 games / 100% (prior) | all folds 1.000 (prior) | 84 snapshots / 1.000 / 11 games 100% / price 11 @ 1.000/1.000 | **CONFIRMED** |
| NBA | v1 `R1: Q4 sec<=300 & lead>=10` (re-check) | 75 states / 100% (prior) | all folds 100% (prior) | 129 snapshots / 0.9922 / 12 games 0.9167 / price 18 @ 1.000/0.997 | NOT CONFIRMED |
| NBA | refill1 band80 `RT031: Q4 sec<=600 & lead>=6 & total<=197` (re-check) | 1048 / 0.9380 / 77g 0.9221 | — | 164 / 0.9512 / 11g 0.9091 / price 26 @ 0.962/0.944 | **CONFIRMED** |
| NBA | refill1 band80 `RO112: Q4 sec<=600 & lead>=6 & lead_fallen>=6_from_peak` (re-check) | 976 / 0.9436 / 76g 0.9079 | — | 234 / 0.8205 / 12g 0.9167 / price 39 @ 0.846/0.944 | **CONFIRMED** |
| NBA | prior v2/opencode 53 frozen band80 masks (re-check) | 715-grid v2 | — | 41 CONFIRMED / 12 INCONCLUSIVE / 0 NOT CONFIRMED; 0 flips vs 12-game; only 29/53 pass corrected BH | 41 CONFIRMED with corrected-BH caveat |

- **Single-game concentration:** all 15 refill3 near97 failures and 16/18 of all refill3 frozen-rule losses are the same holdout game `401910213`; refill2's 20/20 frozen losses are also that game. With 13 holdout games, one loss caps game-level hit at 12/13 = 92.3% (<97%), so near97 CONFIRMED effectively requires 13/13.
- **Collapse diagnostics:** discovery had **79/79 (100%)** game-entry wins for `Q4 lead>=8 & sec<=300`; zero discovery losses entered above that threshold. The holdout collapse is therefore not separable by any feature learned from discovery. `401910213` trajectory (LAC @ IND): lead 16 at 6:42 Q4, 13 at 5:37, 11 at 4:04, 9 at 3:39, 7 at 3:14, 7 at 2:23, 4–7 at 1:49, 4 at 1:31, 7 at 1:07 (score row inconsistency: away 121 at 1:07 → 118 at 0:43), 1 at 0:43, final IND 120–118. Treat the 1:07 score row as a capture data-quality caveat.
- **Discovery stability:** all 15 frozen near97 rules had F1/F2/F3 game hit ≥0.952 (F2 1.000), but discovery hit is not sufficient: the holdout loss is out-of-distribution.

## Live-price context (real paired Kalshi ML asks; descriptive, NO ROI/EDGE claim)

Ask-bucket leader YES hit vs ask:
- Discovery (1,868 quotes / 80 games / 9 dates): [0.80,0.85) n=202 hit 0.876 ask 0.820 (+5.65pp); [0.85,0.90) n=190 hit 0.921 ask 0.869 (+5.19pp); [0.90,0.95) n=153 hit 0.974 ask 0.921 (+5.24pp); [0.95,0.97) n=47 hit 1.000 ask 0.955; [0.97,0.99) n=74 hit 0.987 ask 0.974; [0.99,1] n=278 hit 1.000 ask 0.998.
- Holdout (340 quotes / 13 games / 2 dates): [0.80,0.85) n=31 hit 0.968 ask 0.821 (+14.68pp); [0.85,0.90) n=32 hit 1.000 ask 0.870 (+12.97pp); [0.90,0.95) n=46 hit 0.870 ask 0.921 (−5.11pp); [0.95,0.97) n=25 hit 0.880 ask 0.956 (−7.56pp); [0.97,0.99) n=19 hit 0.947 ask 0.975 (−2.74pp); [0.99,1] n=64 hit 1.000 ask 0.997.
- New band rule RST217 at live asks: discovery 87 quotes / 36 games / 7 dates hit 0.989 / ask 0.954; holdout 19 quotes / 9 games / 2 dates hit 1.000 / ask 0.953. RST225/RST222 discovery quotes hit 1.000 / ask 0.972–0.968; holdout 1.000 / ask 0.969–0.975.
- **Guardrail compliance:** no synthetic `translated_main_fair` rows; no taker/maker ROI or EDGE=True claim; quote coverage 9 discovery dates / 2 holdout dates is below the 15-date F3 gate; 0 price variants are BH-certified; no maker-fill simulation triggered.

## Multiple-testing ledger and variant count

- **This refill study:** **1,126 new rule parameterizations** (req_ext 234, safety 140, phase 208, stat 288, combo 256) × 2 hypotheses = **2,252 hypothesis tests**, logged in `ledger_discovery_refill3.csv` with conservative p-values, global/family BH q and Bonferroni flags. Frozen: 15 near97 + 3 band80 unique masks; holdout scored once (`holdout_results_refill3.csv`).
- **Lane cumulative:** prior reports 5,127 logged variant/hypothesis tests + this refill's 2,252 = **7,379 logged tests** (this refill adds 1,126 distinct parameterizations).
- **Files:** `research/freebuff_runs/gb200_005_refill3_work/` contains scripts (`prep3.py`, `discovery_refill3.py`, `holdout_score_refill3.py`, `redteam_refill3.py`, `redteam_diag_refill3.py`), compact JSON summaries, frozen rules JSON, ledgers/results CSV, and logs. No raw prediction dumps created; shared input parquets untouched.

## Conclusion (honest)

- No new CONFIRMED near-97 filter: all 15 frozen near97 rules are NOT CONFIRMED on the 13-game holdout because the single game `401910213` is an out-of-distribution collapse with no discovery analog.
- One new band-80 rule (`RST217: Q4 sec<=600 & lead>=6 & total_points<=190`) is CONFIRMED on the small holdout (11 games / 0.909 game hit; 0.992 snapshot), and two related rules (`RST225`, `RST222`) are INCONCLUSIVE at 9/9 games. All are 80–95% band candidates, not zero-miss rules.
- Prior v1 R3/R5 remain the only confirmed 97%+ live-state rules; prior refill1 band80 RT031/RO112 also hold. Prior v2 band CONFIRMED count still carries the corrected-BH caveat (29/53).
- Live-price coverage remains below the 15-date F3 gate; no price edge or ROI is certified.
