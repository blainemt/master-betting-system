# FBQ-028 — Survival & Hazard Equations for Live In-Game Remaining-Time Scoring & Cash-Out Policy

**Verdict: DEPLOYABLE FIX** (live fair-value/calibration engine) — **NO verified real-quote cash-out edge**.

The non-homogeneous Poisson hazard model (M2) and Weibull AFT survival model (M3) materially beat naive linear-pace extrapolation in strict chronological OOS NBA testing: Brier improvement +0.016 to +0.031, log-loss improvement 0.06-0.27 nats, and ECE reduction from ~0.08 to ~0.01. Because no systematic live in-game Kalshi player-prop quote panel exists, cash-out DP results are reported only as a counterfactual against a transparent synthetic naive-pace market proxy; they are not executable market edge.

## 1. Exact data availability (inspected read-only before modeling)

### NBA player-level timed play-by-play (usable)
- **1525 unique NBA games** (401,715 player-games rows landmarks 2025-26; 97,095 2026-27) across **208 dates**. Source: 1,235 `data/nba_factors/summary_slim/*.json` (2025-26) and 290 `data/raw/nba_v2/summary/*.json` (2026-27) with plays, plus 2026-27 boxes (`data/raw/nba_v2/box/*.json`).
- Audit on 2026-27 raw_v2 box scores: pts 6448/6450, threes 6450/6450, rebounds 6395/6450, assists 6415/6450; derived team scores 290/290.
- Audit against `fs_nba_base.parquet` actuals: pts 6373/6397, threes 5572/5581, rebounds 6184/6251, assists 5717/5746.
- Independent Q1 validation vs `data/nba_1q/player_q1.pkl`: points 28293/28305, rebounds 28305/28305, assists 28301/28305.
- Scoring-play score-path final-score match: 1487/1525 games (slim-source text scoring plays account for the residual 38 mismatches; raw_v2 derived team totals match 290/290).
- Pregame priors: `fs_nba_base.parquet` (73,943 rows, 2023-24..2025-26) dates before 2025-10-21 plus expanding within-season prior PBP history; prior-season team rating/pace covers all 30 teams for 2025-26 and 2026-27.

### NHL player-level timed play-by-play (gap, not fabricated)
- **Unavailable for `>= 1 goal` survival.** `data/raw/nhl_pbp` is archived to Drive; `research/nightly_deep_2026-12-04/nhl_pbp_cache` has 4,395 files with team-level events only (no player IDs/details); the clean NHL parquet lacks player IDs; only 9 full raw NHL PBP files exist (2026-11-03). No NHL player goal survival claim is made.

### Live Kalshi quotes (no systematic live quote panel)
- `data/leg_prob_sidecar.jsonl`: 174,015 snapshots with ask/bid/model_p; 135,015 have valid bid<=ask in [0,1]; median bid 0.810, median mid 0.845, median spread 0.030, median bid/mid 0.9794; effectively pregame (only 116 rows computed after tip, all 2026-12-04 backfills per inventory).
- `data/real_kalshi_combos.jsonl`: 1,371 fill records, 577 with leg lists; not an outcome/price panel.
- Live ticket tracker: 1,041 ticket snapshots with `hit_pct` only, no executable bid/ask panel.
- `fbq007_live_pricing_cashout.json`: 11 paired cash-out closes; too small and not player-leg live quotes.
- Consequence: the cash-out policy stage uses a transparent synthetic market proxy (shrunk linear-pace Poisson with 12-minute prior strength and OT extension) and all policy comparisons are labelled counterfactual.

## 2. Models compared
- **M1 naive linear-pace Poisson:** current stat rate at clock t times remaining regulation time (48-t); no OT extension.
- **M2 non-homogeneous Poisson hazard (GLM):** remaining regulation count with offset log(48-t); features include k_cp, need, t_cp, in-game rate, prior mean, log terms, score margin (level, late, per remaining minute), close-game indicator, fouls at checkpoint, pregame pace/rating, fitted blowout probability, pace so far; final probability extends regulation to OT via truncated Poisson over OT intensity using fold-specific OT probability logistic model.
- **M3 Weibull AFT survival:** right-censored at 48 minutes from landmark checkpoint; conditional OT hit probability for finishers; fold-specific OT probability logistic model.
- **M4 cash-out DP:** fitted-Q dynamic programming with Ridge continuation values at t=24 and t=36 over state and quote features; trained only on earlier months per fold. Compared against hold-to-settlement, fixed 0.80 quote threshold, myopic model-vs-quote sell, and DP with M2 or M3. Charges Kalshi fee `ceil(0.07*q*(1-q))` per contract and tests quote haircuts h in {0.85, 0.90, 0.95, 0.988, 1.00}, primary h=0.95.

## 3. Evaluation design
- Strict chronological monthly expanding walk-forward OOS over test months 2025-12, 2026-01, 2026-02, 2026-03, 2026-04, 2026-10, 2026-11, 2026-12; all training data strictly earlier months. **2026-11-28 and 2026-11-29 excluded from fitting and OOS.**
- Checkpoints t=12, 24, 36 minutes; thresholds points>=20, points>=30, threes>=3, rebounds>=8, assists>=6.
- Landmark dataset: 498,810 rows (483,423 open states); OOS prediction rows used for calibration: 387,630.
- Cluster bootstrap 95% CIs use games (`gid`) and dates (`date_et`) as clusters (4,000 draws primary, 2,000 subgroup); BH and Holm multiplicity correction across all 160 calibration/subgroup tests and across primary cash-out policy tests.

## 4. OOS calibration and Brier results (final outcome target)

| Stat | K | n | Event rate | M1 Brier / ECE | M2 Brier / ECE | M3 Brier / ECE |
|---|---:|---:|---:|---:|---:|---:|
| assists | 6 | 77,426 | 0.089 | 0.0695 / 0.0591 | 0.0471 / 0.0120 | 0.0533 / 0.0147 |
| points | 20 | 77,626 | 0.128 | 0.0932 / 0.0818 | 0.0655 / 0.0407 | 0.0626 / 0.0111 |
| points | 30 | 79,769 | 0.030 | 0.0400 / 0.0418 | 0.0205 / 0.0132 | 0.0280 / 0.0039 |
| rebounds | 8 | 77,551 | 0.113 | 0.0877 / 0.0776 | 0.0604 / 0.0189 | 0.0609 / 0.0102 |
| threes | 3 | 75,258 | 0.121 | 0.1035 / 0.0893 | 0.0777 / 0.0176 | 0.0779 / 0.0098 |

Primary game-clustered Brier improvement vs M1 (selected rows; full table in JSON):

| Stat | K | Target | Model | Brier improvement | 95% game CI | p (bootstrap) | BH q | Holm p |
|---|---:|---|---|---:|---|---:|---:|---:|
| assists | 6 | final | M2 vs M1 | +0.0224 | [+0.0210, +0.0236] | 0.0004999 | 0.001038 | 0.08 |
| assists | 6 | final | M3 vs M1 | +0.0162 | [+0.0145, +0.0178] | 0.0004999 | 0.001038 | 0.08 |
| assists | 6 | final | M3 vs M2 | -0.0061 | [-0.0070, -0.0053] | 0.0004999 | 0.001038 | 0.08 |
| points | 20 | final | M2 vs M1 | +0.0277 | [+0.0261, +0.0294] | 0.0004999 | 0.001038 | 0.08 |
| points | 20 | final | M3 vs M1 | +0.0306 | [+0.0290, +0.0322] | 0.0004999 | 0.001038 | 0.08 |
| points | 20 | final | M3 vs M2 | +0.0029 | [+0.0024, +0.0034] | 0.0004999 | 0.001038 | 0.08 |
| points | 30 | final | M2 vs M1 | +0.0196 | [+0.0184, +0.0208] | 0.0004999 | 0.001038 | 0.08 |
| points | 30 | final | M3 vs M1 | +0.0120 | [+0.0101, +0.0139] | 0.0004999 | 0.001038 | 0.08 |
| points | 30 | final | M3 vs M2 | -0.0075 | [-0.0087, -0.0065] | 0.0004999 | 0.001038 | 0.08 |
| rebounds | 8 | final | M2 vs M1 | +0.0273 | [+0.0258, +0.0288] | 0.0004999 | 0.001038 | 0.08 |
| rebounds | 8 | final | M3 vs M1 | +0.0268 | [+0.0253, +0.0284] | 0.0004999 | 0.001038 | 0.08 |
| rebounds | 8 | final | M3 vs M2 | -0.0005 | [-0.0007, -0.0002] | 0.0004999 | 0.001038 | 0.08 |
| threes | 3 | final | M2 vs M1 | +0.0258 | [+0.0243, +0.0273] | 0.0004999 | 0.001038 | 0.08 |
| threes | 3 | final | M3 vs M1 | +0.0255 | [+0.0240, +0.0270] | 0.0004999 | 0.001038 | 0.08 |
| threes | 3 | final | M3 vs M2 | -0.0003 | [-0.0004, -0.0001] | 0.002499 | 0.002563 | 0.104 |

Date-clustered companion CIs are narrower but consistent: all 10 final vs-M1 date-cluster tests are positive, minimum lower 95% bound +0.0100 (full date-cluster table in JSON).

**Notes on calibration:** M3 has the lowest ECE on points>=20 (0.0111), points>=30 (0.0039), rebounds>=8 (0.0102) and threes>=3 (0.0098); M2 has better Brier on points>=30 and assists>=6. M3 mean predicted probability is close to event rate (e.g., points 20: 0.125 vs 0.128; points 30: 0.032 vs 0.030; threes: 0.118 vs 0.121; rebounds: 0.109 vs 0.113), while M2 is slightly under-calibrated on points (0.109 vs 0.128). All three checkpoints show positive Brier gains except a small late-checkpoint exception where M3 loses to M1 on points>=30 at t=36 (-0.0024, CI [-0.0044, -0.0007]); see subgroup table in JSON.

Subgroup stability: all 20 season-specific final game-cluster tests have positive Brier improvement CIs above zero:

| Stat | K | Model | 2025-26 improvement [CI] | 2026-27 improvement [CI] |
|---|---:|---|---|---|
| points | 20 | M2 | +0.0283 [+0.0263, +0.0302] | +0.0259 [+0.0228, +0.0289] |
| points | 20 | M3 | +0.0312 [+0.0293, +0.0332] | +0.0286 [+0.0256, +0.0316] |
| points | 30 | M2 | +0.0204 [+0.0190, +0.0217] | +0.0171 [+0.0145, +0.0195] |
| points | 30 | M3 | +0.0128 [+0.0106, +0.0149] | +0.0096 [+0.0056, +0.0134] |
| threes | 3 | M2 | +0.0255 [+0.0238, +0.0272] | +0.0267 [+0.0239, +0.0295] |
| threes | 3 | M3 | +0.0252 [+0.0234, +0.0270] | +0.0266 [+0.0237, +0.0295] |
| rebounds | 8 | M2 | +0.0275 [+0.0257, +0.0292] | +0.0265 [+0.0237, +0.0294] |
| rebounds | 8 | M3 | +0.0270 [+0.0252, +0.0288] | +0.0261 [+0.0232, +0.0289] |
| assists | 6 | M2 | +0.0223 [+0.0209, +0.0237] | +0.0227 [+0.0203, +0.0250] |
| assists | 6 | M3 | +0.0142 [+0.0123, +0.0162] | +0.0225 [+0.0201, +0.0250] |

## 5. Cash-out policy evaluation (counterfactual synthetic market proxy)

**Status: counterfactual, not real Kalshi quotes.** Each path is a player-threshold path open at t=12; 132,906 OOS paths per model. Returns are fee-adjusted payout per $1 settlement face; **not full ROI on original purchase premium** (entry cost and live quote data are absent). Cash-out quote is `q = h * m_proxy`, fee `ceil(0.07*q*(1-q))`, where `m_proxy` is the synthetic naive-pace Poisson proxy; primary h=0.95.

Policy payout levels at primary h=0.95 (game-cluster 95% CI):

| Stat | K | Policy | Mean payout per contract | 95% CI | n rows |
|---|---:|---|---:|---|---:|
| assists | 6 | dp_m2 | 0.1649 | [0.1619, 0.1679] | 26,614 |
| assists | 6 | dp_m3 | 0.1644 | [0.1616, 0.1673] | 26,614 |
| assists | 6 | fixed80 | 0.1281 | [0.1258, 0.1303] | 53,228 |
| assists | 6 | hold | 0.1163 | [0.1140, 0.1185] | 53,228 |
| assists | 6 | myopic_m2 | 0.1624 | [0.1595, 0.1652] | 26,614 |
| assists | 6 | myopic_m3 | 0.1604 | [0.1578, 0.1630] | 26,614 |
| points | 20 | dp_m2 | 0.2070 | [0.2037, 0.2104] | 26,645 |
| points | 20 | dp_m3 | 0.2100 | [0.2066, 0.2133] | 26,645 |
| points | 20 | fixed80 | 0.1872 | [0.1846, 0.1898] | 53,290 |
| points | 20 | hold | 0.1530 | [0.1503, 0.1557] | 53,290 |
| points | 20 | myopic_m2 | 0.1976 | [0.1944, 0.2010] | 26,645 |
| points | 20 | myopic_m3 | 0.2080 | [0.2048, 0.2112] | 26,645 |
| points | 30 | dp_m2 | 0.0626 | [0.0607, 0.0646] | 26,662 |
| points | 30 | dp_m3 | 0.0630 | [0.0610, 0.0650] | 26,662 |
| points | 30 | fixed80 | 0.0480 | [0.0465, 0.0496] | 53,324 |
| points | 30 | hold | 0.0327 | [0.0314, 0.0342] | 53,324 |
| points | 30 | myopic_m2 | 0.0585 | [0.0566, 0.0603] | 26,662 |
| points | 30 | myopic_m3 | 0.0586 | [0.0568, 0.0605] | 26,662 |
| rebounds | 8 | dp_m2 | 0.1986 | [0.1953, 0.2016] | 26,649 |
| rebounds | 8 | dp_m3 | 0.1985 | [0.1954, 0.2017] | 26,649 |
| rebounds | 8 | fixed80 | 0.1575 | [0.1549, 0.1602] | 53,298 |
| rebounds | 8 | hold | 0.1396 | [0.1369, 0.1423] | 53,298 |
| rebounds | 8 | myopic_m2 | 0.1924 | [0.1892, 0.1954] | 26,649 |
| rebounds | 8 | myopic_m3 | 0.1988 | [0.1958, 0.2019] | 26,649 |
| threes | 3 | dp_m2 | 0.2267 | [0.2230, 0.2302] | 26,336 |
| threes | 3 | dp_m3 | 0.2260 | [0.2224, 0.2296] | 26,336 |
| threes | 3 | fixed80 | 0.1723 | [0.1694, 0.1753] | 52,672 |
| threes | 3 | hold | 0.1630 | [0.1601, 0.1660] | 52,672 |
| threes | 3 | myopic_m2 | 0.2272 | [0.2235, 0.2307] | 26,336 |
| threes | 3 | myopic_m3 | 0.2264 | [0.2227, 0.2299] | 26,336 |

Incremental payout vs hold-to-settlement at primary h=0.95 (per contract face; full diffs/CI in JSON):

| Stat | K | Policy | Diff vs hold | 95% game CI | p |
|---|---:|---|---:|---|---:|
| points | 20 | fixed80 | +0.0342 | [+0.0324, +0.0359] | 0.0004999 |
| points | 20 | myopic_m2 | +0.0447 | [+0.0419, +0.0476] | 0.0004999 |
| points | 20 | dp_m2 | +0.0541 | [+0.0512, +0.0572] | 0.0004999 |
| points | 20 | myopic_m3 | +0.0550 | [+0.0520, +0.0581] | 0.0004999 |
| points | 20 | dp_m3 | +0.0570 | [+0.0541, +0.0600] | 0.0004999 |
| points | 30 | fixed80 | +0.0152 | [+0.0141, +0.0163] | 0.0004999 |
| points | 30 | myopic_m2 | +0.0257 | [+0.0237, +0.0278] | 0.0004999 |
| points | 30 | dp_m2 | +0.0299 | [+0.0279, +0.0319] | 0.0004999 |
| points | 30 | myopic_m3 | +0.0259 | [+0.0238, +0.0280] | 0.0004999 |
| points | 30 | dp_m3 | +0.0302 | [+0.0282, +0.0323] | 0.0004999 |
| threes | 3 | fixed80 | +0.0093 | [+0.0083, +0.0102] | 0.0004999 |
| threes | 3 | myopic_m2 | +0.0641 | [+0.0606, +0.0676] | 0.0004999 |
| threes | 3 | dp_m2 | +0.0636 | [+0.0602, +0.0671] | 0.0004999 |
| threes | 3 | myopic_m3 | +0.0633 | [+0.0598, +0.0668] | 0.0004999 |
| threes | 3 | dp_m3 | +0.0630 | [+0.0595, +0.0664] | 0.0004999 |
| rebounds | 8 | fixed80 | +0.0179 | [+0.0166, +0.0193] | 0.0004999 |
| rebounds | 8 | myopic_m2 | +0.0528 | [+0.0496, +0.0559] | 0.0004999 |
| rebounds | 8 | dp_m2 | +0.0590 | [+0.0559, +0.0621] | 0.0004999 |
| rebounds | 8 | myopic_m3 | +0.0592 | [+0.0560, +0.0625] | 0.0004999 |
| rebounds | 8 | dp_m3 | +0.0589 | [+0.0559, +0.0620] | 0.0004999 |
| assists | 6 | fixed80 | +0.0118 | [+0.0107, +0.0130] | 0.0004999 |
| assists | 6 | myopic_m2 | +0.0461 | [+0.0435, +0.0486] | 0.0004999 |
| assists | 6 | dp_m2 | +0.0486 | [+0.0460, +0.0511] | 0.0004999 |
| assists | 6 | myopic_m3 | +0.0441 | [+0.0414, +0.0468] | 0.0004999 |
| assists | 6 | dp_m3 | +0.0481 | [+0.0455, +0.0506] | 0.0004999 |

DP vs fixed-0.80 incremental payout:

| Stat | K | Policy | Diff vs fixed80 | 95% game CI | p |
|---|---:|---|---:|---|---:|
| points | 20 | dp_m2 | +0.0199 | [+0.0176, +0.0221] | 0.0004999 |
| points | 20 | dp_m3 | +0.0228 | [+0.0208, +0.0249] | 0.0004999 |
| points | 30 | dp_m2 | +0.0147 | [+0.0132, +0.0162] | 0.0004999 |
| points | 30 | dp_m3 | +0.0150 | [+0.0135, +0.0165] | 0.0004999 |
| threes | 3 | dp_m2 | +0.0543 | [+0.0511, +0.0577] | 0.0004999 |
| threes | 3 | dp_m3 | +0.0537 | [+0.0504, +0.0569] | 0.0004999 |
| rebounds | 8 | dp_m2 | +0.0410 | [+0.0383, +0.0437] | 0.0004999 |
| rebounds | 8 | dp_m3 | +0.0410 | [+0.0384, +0.0437] | 0.0004999 |
| assists | 6 | dp_m2 | +0.0368 | [+0.0344, +0.0390] | 0.0004999 |
| assists | 6 | dp_m3 | +0.0363 | [+0.0340, +0.0386] | 0.0004999 |

Haircut sensitivity (DP M3 vs hold, incremental payout per contract; M2 in JSON):

| Stat | K | h=0.85 | h=0.90 | h=0.95 | h=0.988 | h=1.00 |
|---|---:|---:|---:|---:|---:|---:|
| points | 20 | +0.0390 | +0.0477 | +0.0570 | +0.0647 | +0.0671 |
| points | 30 | +0.0237 | +0.0269 | +0.0302 | +0.0328 | +0.0335 |
| threes | 3 | +0.0420 | +0.0524 | +0.0630 | +0.0712 | +0.0739 |
| rebounds | 8 | +0.0412 | +0.0497 | +0.0589 | +0.0664 | +0.0687 |
| assists | 6 | +0.0330 | +0.0404 | +0.0481 | +0.0543 | +0.0562 |

**Interpretation caution:** policy payout differences are large and positive only because the synthetic market proxy is a naive shrunk pace model that the better-calibrated M2/M3 models can exploit. These numbers deliberately answer "how much better is the survival model than a naive pace quote?" — not "can we beat real Kalshi live bids?" The latter is unmeasured.

## 6. Limitations
- **NHL `>=1 goal` live survival not evaluated:** no player-level timed PBP on disk; league/team caches lack player IDs. No fabricated numbers.
- **No live Kalshi player-prop quote panel:** sidecar is pregame; ticket tracker has `hit_pct`; only 11 paired closes in fbq007. DP edge is counterfactual vs synthetic proxy only.
- **No entry price / purchase premium:** policy levels are payout per $1 settlement face, not true trade ROI. Real live evaluation requires executable bid/ask and contract cost.
- **Dry-run box audit mismatches:** tiny residual text parsing mismatches on raw_v2 rebounds/assists (55/6450, 35/6450) and fs_nba_base matches; all match rates reported in extraction_audit.
- **NBA-only / no playoffs:** available windows are 2025-26 and 2026-27 YTD; no playoff rows.
- **Finite bootstrap resolution:** p-values at 0.0005 indicate zero of 4,000 bootstrap draws crossed zero; BH/Holm numbers are computed over all 160 tests (Holm p=0.080 at 160 tests due to this floor; BH q~0.001).

## 7. Verdict and deployment recommendation
- **Verdict: DEPLOYABLE FIX** for live in-game fair-probability scoring: replace naive linear-pace extrapolation with the non-homogeneous Poisson GLM / Weibull AFT survival layer (M2/M3) to compute live probabilities across thresholds and checkpoints. M3 is preferred for calibration (ECE ~0.01) and points>=20; M2 is preferred on Brier for points>=30 and assists>=6 and for late-checkpoint stability.
- **No verified EDGE for cash-out:** keep cash-out policy experimental/counterfactual until a live Kalshi player-prop bid/ask panel is collected and tested forward. Do not deploy an automated cash-out rule from these proxy results.

## 8. Artifacts and replication
All new files are under `research/freebuff_runs/`:
- `fbq028_survival_hazard_live.py`
- `fbq028_build_report.py`
- `fbq028_survival_hazard_live.md`
- `fbq028_survival_hazard_live.json`
- `fbq028_artifacts/nba_extract_audit.json`
- `fbq028_artifacts/nba_games.pkl`
- `fbq028_artifacts/nba_landmarks.parquet`
- `fbq028_artifacts/nba_landmarks_summary.json`
- `fbq028_artifacts/nba_oos_preds.parquet`
- `fbq028_artifacts/nba_fit_log.json`
- `fbq028_artifacts/nba_eval_metrics.json`
- `fbq028_artifacts/nba_dp_results.json`
- `fbq028_artifacts/nba_dp_paths_primary.parquet`

Replication commands (research-only; no live processes or databases touched):
```bash
cd /workspace/master-betting/research/freebuff_runs
python3 fbq028_survival_hazard_live.py --stage extract
python3 fbq028_survival_hazard_live.py --stage landmarks
python3 fbq028_survival_hazard_live.py --stage model
python3 fbq028_survival_hazard_live.py --stage eval
python3 fbq028_survival_hazard_live.py --stage dp
python3 fbq028_build_report.py
```
