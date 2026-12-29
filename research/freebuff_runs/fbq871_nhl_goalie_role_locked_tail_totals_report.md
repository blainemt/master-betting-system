**VERDICT: KILL — research only; these dates were used before, so results can only KILL or NOMINATE for a forward paper test.**

# FBQ-871: NHL 85–95c tail-total and team-total NO legs by confirmed-starter status

**Date:** 2026-12-27 PT. **Scope:** research only. No orders, RFQs, network calls, live edits, protected DB writes, or commits. All new files are in `research/freebuff_runs/`.

## 0. Bottom line

1. **KILL the hypothesis.** The exact tested rule — NHL `game_total` NO tail legs at 85–95c with both starters confirmed and both above prior-median save% — did **not** beat the ask in either available split:
   - **test (2026-10-01..2026-11-30):** n=37 legs / 29 games; hit **89.2%**, mean ask **91.62¢**, taker net **−2.96¢ ± 6.13¢**, ROI **−3.22%**.
   - **holdout (2026-12-01..2026-12-26):** n=23 legs / 17 games; hit **69.6%**, mean ask **91.17¢**, taker net **−22.16¢ ± 12.34¢**, ROI **−24.16%**.
   - Restricted to NO Over 9.5 (`suffix 10`): test n=29 net **−0.51¢**; holdout n=16 net **−25.29¢ ± 11.97¢** (t = −2.11).
2. **Strict pregame DailyFaceoff both-CONFIRMED status is also negative.** Holdout-only status extract (6 dates, n=19 NO tail legs): hit 84.2%, ask 92.05¢, taker net **−8.35¢ ± 8.84¢**. Both CONFIRMED **and** both above-median save%: n=4, hit 50.0%, net **−43.69¢** (far too small to be actionable, and the wrong sign).
3. **No goalie configuration produced a usable, robust positive edge after fees.** The all-NO-tail baseline was test **−0.47¢** and holdout **−3.92¢ ± 2.83¢**. Clean, one-backup, dual-backup, both-No.1, neither-No.1, weak-pair and strong-pair variants all fail to deliver a split-consistent edge on a nontrivial sample. Tiny all-hit cells (`strong_pair` NO n=16 over 13 games; dual-backup holdout n=6; YES-low dual-backup n=20) are post-hoc, small, and inconsistent; the strongest (16/16) has Wilson 95% lower bound 80.6%, below its 91.44¢ ask, and is one cell among 31 variants. Not nominated.
4. **The market already prices goalie quality.** In the matched December sharp-book totals sample, consensus total is **5.82** goals for the both-above-median-save pair vs **6.18** for the rest, and consensus total correlates **0.571** with starter `qsum` (worse save%, higher total). Kalshi NO asks are also higher for that configuration in the full sample (91.5¢ vs 91.2¢ for the rest of NO tail legs; 91.6¢ vs 91.2¢ in the test split), so the information is already in price.
5. **No train split exists.** The NHL 85–95c total export begins **2026-10-21**, so train (`<= 2026-09-30`) has **0 legs**. No rule could be selected on train; all configurations use fixed ex-ante CLA-060/CLA-110 definitions and prior-season (2024-25/2025-26) cutoffs only.
6. **No forward paper-test nomination.** Verdict: **KILL**.

## 1. Data verification and joins

| Input | Verified content |
|---|---|
| `research/daex_cloud/exports/kalshi_legs_85_95_pregame_2025-11-03_2026-12-26.jsonl` | 50,022 rows; 2,203 NHL rows; 824 NHL `game_total` rows (51 dates, 2026-10-21..2026-12-26, 373 unique games). Sides: YES 402 / NO 422. Suffixes: 10 (371), 4 (365), 9 (51), 5 (37). **0 team_total rows** in the export. |
| `research/runpod_gpu/batch19_build/data/kalshi_pregame_snapshots.parquet` | 3,028,906 rows; schema verified (`snapshot_id, sport, series, ticker, game_start_utc, minutes_to_tip, pregame, side, bid, ask, market_status`). 94,248 `KXNHLTOTAL` rows covering game starts 2026-12-04..2026-12-27 UTC. Matched 281/824 legs (all legs from slate date 2026-12-03 onward); 272 exact ask matches, max difference 1¢. The 543 unmatched legs are earlier slate dates 2026-10-21..2026-12-02. The snapshot file's NHL series are only `KXNHLPTS`, `KXNHLTOTAL`, `KXNHLSPREAD` and `KXNHLGAME`; no team-total series exists. |
| `research/runpod_gpu/batch19_build/data/book_game_snapshots_dec.parquet` | 1,515,041 rows; 309,317 NHL rows; 33 books; NHL totals 82,940 rows; 171 NHL events with closing consensus totals. Used only for the market check in §4, not for leg edge. |
| `data/odds_hist.db` | Opened read-only via `file:...?mode=ro` + `PRAGMA query_only=ON`. Tables `events`, `prop_lines`, `ledger`, `runs`. NHL events 2,633, max `commence_time` 2026-10-21T02:40Z; no coverage in the Oct 21–Dec 26 window, so not used for prices. |
| CLA-110 config extract (`research/claude_architect/reports/CLA-110_scripts/gm.jsonl`) | 3,223 games (2024-10-04..2026-12-22); matched **802/824** legs. |
| CLA-060 extracts (`goalie_games.jsonl`, `games.jsonl`, `sc_sides.jsonl`, `dfo_pages.jsonl`) | `goalie_games.jsonl`: 6,804 rows, 2024-10-04..2026-12-22. `sc_sides`/`dfo_pages` used for strict pregame status; dates converted to America/New_York ET slate dates before joining. |

**Join and extension:** All 824 legs matched to `nhl_games.parquet` by ET slate date + two team codes (Kalshi `NJ/LA/TB/SJ` aliased to `NJD/LAK/TBL/SJS`). 802 matched to the CLA-110 `gm.jsonl` config. The 22 legs on 2026-12-26 were extended with the same pregame-state logic from CLA-060 `goalie_games.jsonl` through 2026-12-22 plus the Dec 26 raw box starters only; raw box files dated 2026-12-27 were never read. No leg was unjoined.

**Cutoffs (fixed from 2024-25 and 2025-26 only, no 2026 lookahead):**
- Starter quality `q = (GA_before + 600·league_rate)/(SA_before + 600)` from CLA-110 (`q` is goals per shot; lower is better). Prior-season median `q` = **0.0989914** (n=4,606 side-rows), i.e. **above-median save% = `q < 0.09899` (`1 − q > 0.9010`)**.
- Weak pair = `qsum >= 0.20554` (prior 80th percentile); strong pair = `qsum <= 0.18579` (prior 20th percentile).
- 2026-sample median `q` = 0.10165 was tested only as a sensitivity row, not used for the ex-ante rule.

**Confirmed-starter definitions:**
- **Primary (whole sample):** CLA-110's "Confirmed" arm = actual starting-goalie configuration table (as CLA-110 §3.5 defined it). Both starters above-median save% means both sides `q < 0.09899`.
- **Strict pregame status (holdout only):** DailyFaceoff status from `sc_sides.jsonl` / `dfo_pages.jsonl`, matched by ET slate date; only `CONFIRMED` counts. 48 NO tail legs across 2026-12-09, -17, -18, -21, -22, -26 have status; **19** had both sides CONFIRMED. Status is unavailable for the Oct–Nov test months.

**Split:** train `<= 2026-09-30`: **0 rows**; test `2026-10-01..2026-11-30`; holdout `2026-12-01..2026-12-26`. No results on or after 2026-12-27 were read.

**Fees / SE / guardrails:** taker `0.07·P·(1−P)` with `P=ask`; maker-stress `0.0175·P·(1−P)` is applied to the **same taker fills** as a fee sensitivity only — **no maker-priced ROI or fill claim is made** (no maker-fill simulator claim). Standard errors are the **larger** of game-clustered and date-clustered SE. All edge claims use real Kalshi asks; no synthetic-ask/zero-vig rows, no `fs_parlay_legs`, no NBA box timestamp slicing, and no F3 quote log/results join was needed for this Kalshi ask-vs-outcome test.

**Independent verification:** `fbqx871_verify.py` re-derives every ledger row from the raw inputs with a separately written join/stats path and compares against `fbqx871_nhl_goalie_role_locked_ledger.csv`: **85/85 rows matched, 0 mismatches** on n, games, hit%, ask, edge, taker net, SE, ROI and t (tolerance 0.05). Export counts (50,022 / 2,203 / 824 / 0 team_total), cutoffs, strict-status counts (48 with status, 19 both-CONFIRMED), snapshot provenance (281 matched, 272 exact, max 1¢), odds_hist metadata (2,633 NHL events, max 2026-10-21T02:40Z) and the CLA-060/110/120 citations were each re-checked against source files.

## 2. What the CLA extracts say about this rule

- **CLA-060** found the near-tip DailyFaceoff label is reliable (Confirmation 40/40 started at T-55) and that goalie quality matters more than the starter/backup label for skater legs. It did not find a goalie-confirmation edge over price.
- **CLA-110** found one backup goalie changes nothing in the total, dual-backup raises the tail only weakly and the effect is fading (2024-25 18.4% → 2026-27 4.8%), and a confirmed goalie-config table did not beat the base rate out of sample (Brier +0.00002 ± 0.00017). It also found only 15 settled Kalshi NO Over 9.5 legs joined to a configuration, so the price test here is new but small.
- **CLA-120** found goalie GSAx fails to filter tail totals (Over 9.5 bust rates 7.6% / 6.7% / 11.5% by tercile, best goalies worst) and xG/special teams fail on game-level totals. That prior is consistent with this KILL.

## 3. Key configuration results (NO tail `game_total`, taker net after fee)

| Configuration | Split | Legs / games | Hit% | Ask¢ | Edge¢ | Taker net¢ ± max-SE¢ | ROI% |
|---|---|---:|---:|---:|---:|---:|---:|
| All NO tail | test | 265 / 232 | 91.3 | 91.23 | +0.09 | **−0.47 ± 1.93** | −0.51 |
| All NO tail | holdout | 157 / 141 | 87.9 | 91.27 | −3.37 | **−3.92 ± 2.83** | −4.27 |
| **Both confirmed + both above-median save%** | test | 37 / 29 | 89.2 | 91.62 | −2.43 | **−2.96 ± 6.13** | −3.22 |
| **Both confirmed + both above-median save%** | holdout | 23 / 17 | 69.6 | 91.17 | −21.61 | **−22.16 ± 12.34** | −24.16 |
| Both confirmed + pair-avg above-median save% | test | 89 / 74 | 92.1 | 91.63 | +0.51 | **−0.03 ± 3.22** | −0.03 |
| Both confirmed + pair-avg above-median save% | holdout | 61 / 51 | 86.9 | 91.52 | −4.64 | **−5.18 ± 5.30** | −5.62 |
| NO Over 9.5 only, both above-median save% | test | 29 / 29 | 93.1 | 93.17 | −0.07 | **−0.51 ± 4.78** | −0.55 |
| NO Over 9.5 only, both above-median save% | holdout | 16 / 16 | 68.8 | 93.62 | −24.88 | **−25.29 ± 11.97** | −26.89 |
| Strict pregame both CONFIRMED | holdout | 19 / 17 | 84.2 | 92.05 | −7.84 | **−8.35 ± 8.84** | −9.02 |
| Strict pregame both CONFIRMED + both above-median save% | holdout | 4 / 4 | 50.0 | 93.25 | −43.25 | **−43.69 ± 28.73** | −46.63 |
| Clean (no builder backup) | test | 190 / 164 | 92.6 | 91.31 | +1.33 | **+0.78 ± 2.15** | +0.85 |
| Clean (no builder backup) | holdout | 115 / 104 | 87.8 | 91.20 | −3.37 | **−3.93 ± 3.26** | −4.28 |
| One backup | test / holdout | 64 / 36 | 89.1 / 86.1 | 91.28 / 91.19 | −2.22 / −5.08 | **−2.77 / −5.64** | −3.02 / −6.15 |
| Dual backup | test / holdout | 11 / 6 | 81.8 / 100.0 | 89.73 / 93.00 | −7.91 / +7.00 | **−8.55 / +6.54** | −9.46 / +7.00 |
| Both rolling No.1 | test / holdout | 85 / 51 | 85.9 / 84.3 | 91.29 / 91.35 | −5.41 / −7.04 | **−5.96 / −7.59** | −6.49 / −8.26 |
| Neither rolling No.1 | test / holdout | 56 / 35 | 94.6 / 85.7 | 90.79 / 91.43 | +3.86 / −5.71 | **+3.28 / −6.26** | +3.59 / −6.80 |
| Weak pair (`qsum>=0.20554`) | test / holdout | 92 / 57 | 92.4 / 87.7 | 91.07 / 90.72 | +1.33 / −3.00 | **+0.76 / −3.59** | +0.83 / −3.93 |
| Strong pair (`qsum<=0.18579`) | test / holdout | 9 / 7 | 100.0 / 100.0 | 92.11 / 90.57 | +7.89 / +9.43 | **+7.38 / +8.84** | +7.97 / +9.70 |

**Paired differences vs the rest of NO tail (taker net, max clustered SE):**
- both above-median save% minus rest: **−9.99¢ ± 6.52¢** (t = −1.53; n=60 vs 362)
- pair-avg above-median save% minus rest: **−0.57¢ ± 3.47¢** (t = −0.16)
- clean minus rest: **+2.72¢ ± 4.32¢** (t = +0.63)
- dual backup minus rest: **−1.53¢ ± 7.52¢** (t = −0.20)
- both No.1 minus rest: **−7.11¢ ± 3.87¢** (t = −1.84)
- none-No.1 minus rest: **+1.74¢ ± 3.72¢** (t = +0.47)
- weak pair minus rest: **+1.31¢ ± 3.20¢** (t = +0.41)
- strong pair minus rest: **+10.16¢ ± 3.15¢** (t = +3.22; n=16 vs 406)
- strict both-confirmed minus rest: **−6.91¢ ± 8.80¢** (t = −0.79; n=19 vs 403)

The strong-pair cell is the only nominally positive one with a noticeable t-stat, but it is **16 legs over 13 games** (dominated by MIN/TB/NJ games; 3 games contribute both rung 9 and rung 10 legs), fully post-hoc across ~31 variants, and its 100% hit rate has a Wilson 95% lower bound of 80.6%, below its 91.44¢ ask. Dual-backup holdout is 6/6 legs on 6 games; its test leg is 9/11 (net −8.55¢). Neither is a stable, pre-specified edge.

## 4. Market check (December sharp-book totals)

- Consensus closing total (mean point across 33 books, latest pregame snapshot per event) matched **117 unique games / 258 legs**.
- Correlation of consensus total with starter `qsum`: **+0.571** (higher `q` = worse team save%; higher expected total).
- Mean consensus total: both-above-median-save pair **5.82** (12 games) vs rest **6.18** (105 games); weak pair **6.38** (49) vs not-weak **5.97** (68); clean **6.15** (85) vs not-clean **6.12** (32).
- Reading: the market line already moves with goalie quality; there is no unexploited goalie-config edge visible in the Kalshi 85–95c asks.

## 5. Full variant ledger (every variant counted)

`edge¢ = 100·(hit − ask)` before fee; `taker net¢ = 100·(hit − ask − 0.07·ask·(1−ask))`; `maker-stress¢ = 100·(hit − ask − 0.0175·ask·(1−ask))` on the same fills only; `SE¢` = larger of game- and date-clustered SE on taker net; `ROI%` = mean taker net / mean (ask+fee).

| variant | split | n | games | hit% | ask¢ | edge¢ | taker net¢ | maker-stress¢ | SE¢ | ROI% | t |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NO_tail_all | test | 265 | 232 | 91.3 | 91.23 | +0.09 | -0.47 | -0.05 | 1.93 | -0.51 | -0.24 |
| NO_tail_all | holdout | 157 | 141 | 87.9 | 91.27 | -3.37 | -3.92 | -3.51 | 2.83 | -4.27 | -1.38 |
| NO_tail_all | all | 422 | 373 | 90.0 | 91.25 | -1.20 | -1.75 | -1.34 | 1.61 | -1.91 | -1.09 |
| NO_tail_suffix10 | test | 231 | 231 | 92.2 | 92.10 | +0.11 | -0.40 | -0.02 | 1.77 | -0.43 | -0.22 |
| NO_tail_suffix10 | holdout | 140 | 140 | 89.3 | 91.94 | -2.66 | -3.17 | -2.79 | 2.63 | -3.43 | -1.21 |
| NO_tail_suffix10 | all | 371 | 371 | 91.1 | 92.04 | -0.94 | -1.45 | -1.06 | 1.48 | -1.56 | -0.97 |
| NO_tail_suffix9 | test | 34 | 34 | 85.3 | 85.35 | -0.06 | -0.93 | -0.28 | 6.16 | -1.08 | -0.15 |
| NO_tail_suffix9 | holdout | 17 | 17 | 76.5 | 85.71 | -9.24 | -10.09 | -9.45 | 10.58 | -11.66 | -0.95 |
| NO_tail_suffix9 | all | 51 | 51 | 82.4 | 85.47 | -3.12 | -3.99 | -3.33 | 5.38 | -4.62 | -0.74 |
| NO_both_confirmed_above_med_save | test | 37 | 29 | 89.2 | 91.62 | -2.43 | -2.96 | -2.57 | 6.13 | -3.22 | -0.48 |
| NO_both_confirmed_above_med_save | holdout | 23 | 17 | 69.6 | 91.17 | -21.61 | -22.16 | -21.75 | 12.34 | -24.16 | -1.80 |
| NO_both_confirmed_above_med_save | all | 60 | 46 | 81.7 | 91.45 | -9.78 | -10.32 | -9.92 | 6.13 | -11.22 | -1.68 |
| NO_both_confirmed_avg_above_med_save | test | 89 | 74 | 92.1 | 91.63 | +0.51 | -0.03 | +0.37 | 3.22 | -0.03 | -0.01 |
| NO_both_confirmed_avg_above_med_save | holdout | 61 | 51 | 86.9 | 91.52 | -4.64 | -5.18 | -4.77 | 5.30 | -5.62 | -0.98 |
| NO_both_confirmed_avg_above_med_save | all | 150 | 125 | 90.0 | 91.59 | -1.59 | -2.12 | -1.72 | 2.88 | -2.30 | -0.74 |
| NO_suffix10_both_above_med_save | test | 29 | 29 | 93.1 | 93.17 | -0.07 | -0.51 | -0.18 | 4.78 | -0.55 | -0.11 |
| NO_suffix10_both_above_med_save | holdout | 16 | 16 | 68.8 | 93.62 | -24.88 | -25.29 | -24.98 | 11.97 | -26.89 | -2.11 |
| NO_suffix10_both_above_med_save | all | 45 | 45 | 84.4 | 93.33 | -8.89 | -9.32 | -9.00 | 5.47 | -9.94 | -1.70 |
| NO_suffix10_avg_above_med_save | test | 74 | 74 | 93.2 | 92.85 | +0.39 | -0.07 | +0.28 | 2.93 | -0.08 | -0.02 |
| NO_suffix10_avg_above_med_save | holdout | 50 | 50 | 88.0 | 92.82 | -4.82 | -5.29 | -4.94 | 4.68 | -5.67 | -1.13 |
| NO_suffix10_avg_above_med_save | all | 124 | 124 | 91.1 | 92.84 | -1.71 | -2.17 | -1.83 | 2.57 | -2.33 | -0.85 |
| NO_suffix10_strict_both_confirmed | holdout | 17 | 17 | 82.4 | 92.76 | -10.41 | -10.88 | -10.53 | 9.45 | -11.67 | -1.15 |
| NO_suffix10_strict_both_confirmed | all | 17 | 17 | 82.4 | 92.76 | -10.41 | -10.88 | -10.53 | 9.45 | -11.67 | -1.15 |
| NO_suffix10_strict_confirmed_above_med_save | holdout | 4 | 4 | 50.0 | 93.25 | -43.25 | -43.69 | -43.36 | 28.73 | -46.63 | -1.52 |
| NO_suffix10_strict_confirmed_above_med_save | all | 4 | 4 | 50.0 | 93.25 | -43.25 | -43.69 | -43.36 | 28.73 | -46.63 | -1.52 |
| NO_above_med_save_both_2026median | test | 79 | 62 | 93.7 | 91.39 | +2.28 | +1.74 | +2.14 | 3.22 | +1.89 | +0.54 |
| NO_above_med_save_both_2026median | holdout | 45 | 35 | 84.4 | 91.42 | -6.98 | -7.52 | -7.11 | 6.82 | -8.18 | -1.10 |
| NO_above_med_save_both_2026median | all | 124 | 97 | 90.3 | 91.40 | -1.08 | -1.62 | -1.22 | 3.23 | -1.77 | -0.50 |
| NO_clean_no_backup | test | 190 | 164 | 92.6 | 91.31 | +1.33 | +0.78 | +1.19 | 2.15 | +0.85 | +0.36 |
| NO_clean_no_backup | holdout | 115 | 104 | 87.8 | 91.20 | -3.37 | -3.93 | -3.51 | 3.26 | -4.28 | -1.20 |
| NO_clean_no_backup | all | 305 | 268 | 90.8 | 91.27 | -0.45 | -1.00 | -0.58 | 1.82 | -1.09 | -0.55 |
| NO_one_backup | test | 64 | 58 | 89.1 | 91.28 | -2.22 | -2.77 | -2.36 | 5.08 | -3.02 | -0.55 |
| NO_one_backup | holdout | 36 | 31 | 86.1 | 91.19 | -5.08 | -5.64 | -5.22 | 6.67 | -6.15 | -0.85 |
| NO_one_backup | all | 100 | 89 | 88.0 | 91.25 | -3.25 | -3.80 | -3.39 | 3.91 | -4.14 | -0.97 |
| NO_dual_backup | test | 11 | 10 | 81.8 | 89.73 | -7.91 | -8.55 | -8.07 | 11.02 | -9.46 | -0.78 |
| NO_dual_backup | holdout | 6 | 6 | 100.0 | 93.00 | +7.00 | +6.54 | +6.89 | 0.24 | +7.00 | +26.97 |
| NO_dual_backup | all | 17 | 16 | 88.2 | 90.88 | -2.65 | -3.22 | -2.79 | 7.40 | -3.52 | -0.44 |
| NO_both_rolling_n1 | test | 85 | 70 | 85.9 | 91.29 | -5.41 | -5.96 | -5.55 | 4.35 | -6.49 | -1.37 |
| NO_both_rolling_n1 | holdout | 51 | 45 | 84.3 | 91.35 | -7.04 | -7.59 | -7.18 | 5.64 | -8.26 | -1.34 |
| NO_both_rolling_n1 | all | 136 | 115 | 85.3 | 91.32 | -6.02 | -6.57 | -6.16 | 3.43 | -7.15 | -1.91 |
| NO_none_rolling_n1 | test | 56 | 49 | 94.6 | 90.79 | +3.86 | +3.28 | +3.71 | 2.98 | +3.59 | +1.10 |
| NO_none_rolling_n1 | holdout | 35 | 32 | 85.7 | 91.43 | -5.71 | -6.26 | -5.85 | 6.75 | -6.80 | -0.93 |
| NO_none_rolling_n1 | all | 91 | 81 | 91.2 | 91.03 | +0.18 | -0.39 | +0.03 | 3.24 | -0.43 | -0.12 |
| NO_weak_pair | test | 92 | 90 | 92.4 | 91.07 | +1.33 | +0.76 | +1.18 | 2.80 | +0.83 | +0.27 |
| NO_weak_pair | holdout | 57 | 57 | 87.7 | 90.72 | -3.00 | -3.59 | -3.15 | 4.82 | -3.93 | -0.74 |
| NO_weak_pair | all | 149 | 147 | 90.6 | 90.93 | -0.33 | -0.90 | -0.47 | 2.41 | -0.99 | -0.38 |
| NO_strong_pair | test | 9 | 8 | 100.0 | 92.11 | +7.89 | +7.38 | +7.76 | 0.42 | +7.97 | +17.74 |
| NO_strong_pair | holdout | 7 | 5 | 100.0 | 90.57 | +9.43 | +8.84 | +9.28 | 0.80 | +9.70 | +11.10 |
| NO_strong_pair | all | 16 | 13 | 100.0 | 91.44 | +8.56 | +8.02 | +8.43 | 0.46 | +8.72 | +17.62 |
| NO_clean_not_weak | test | 129 | 104 | 92.2 | 91.26 | +0.99 | +0.44 | +0.85 | 2.78 | +0.48 | +0.16 |
| NO_clean_not_weak | holdout | 70 | 59 | 88.6 | 91.57 | -3.00 | -3.53 | -3.13 | 4.26 | -3.84 | -0.83 |
| NO_clean_not_weak | all | 199 | 163 | 91.0 | 91.37 | -0.41 | -0.96 | -0.55 | 2.34 | -1.04 | -0.41 |
| NO_both_b2b2 | test | 18 | 16 | 94.4 | 91.22 | +3.22 | +2.67 | +3.08 | 5.80 | +2.91 | +0.46 |
| NO_both_b2b2 | holdout | 5 | 5 | 100.0 | 90.80 | +9.20 | +8.62 | +9.06 | 1.31 | +9.43 | +6.56 |
| NO_both_b2b2 | all | 23 | 21 | 95.7 | 91.13 | +4.52 | +3.96 | +4.38 | 4.53 | +4.32 | +0.87 |
| NO_strict_both_confirmed | holdout | 19 | 17 | 84.2 | 92.05 | -7.84 | -8.35 | -7.97 | 8.84 | -9.02 | -0.94 |
| NO_strict_both_confirmed | all | 19 | 17 | 84.2 | 92.05 | -7.84 | -8.35 | -7.97 | 8.84 | -9.02 | -0.94 |
| NO_strict_not_both_confirmed | holdout | 29 | 27 | 93.1 | 91.14 | +1.97 | +1.40 | +1.82 | 4.59 | +1.53 | +0.31 |
| NO_strict_not_both_confirmed | all | 29 | 27 | 93.1 | 91.14 | +1.97 | +1.40 | +1.82 | 4.59 | +1.53 | +0.31 |
| NO_strict_confirmed_above_med_save | holdout | 4 | 4 | 50.0 | 93.25 | -43.25 | -43.69 | -43.36 | 28.73 | -46.63 | -1.52 |
| NO_strict_confirmed_above_med_save | all | 4 | 4 | 50.0 | 93.25 | -43.25 | -43.69 | -43.36 | 28.73 | -46.63 | -1.52 |
| NO_strict_confirmed_avg_above_med_save | holdout | 8 | 7 | 75.0 | 92.00 | -17.00 | -17.51 | -17.13 | 17.52 | -18.93 | -1.00 |
| NO_strict_confirmed_avg_above_med_save | all | 8 | 7 | 75.0 | 92.00 | -17.00 | -17.51 | -17.13 | 17.52 | -18.93 | -1.00 |
| NO_strict_confirmed_clean | holdout | 12 | 11 | 83.3 | 92.67 | -9.33 | -9.81 | -9.45 | 11.58 | -10.53 | -0.85 |
| NO_strict_confirmed_clean | all | 12 | 11 | 83.3 | 92.67 | -9.33 | -9.81 | -9.45 | 11.58 | -10.53 | -0.85 |
| NO_strict_confirmed_weak_pair | holdout | 3 | 3 | 66.7 | 91.67 | -25.00 | -25.53 | -25.13 | 32.55 | -27.69 | -0.78 |
| NO_strict_confirmed_weak_pair | all | 3 | 3 | 66.7 | 91.67 | -25.00 | -25.53 | -25.13 | 32.55 | -27.69 | -0.78 |
| YES_low_all | test | 250 | 228 | 88.8 | 88.20 | +0.60 | -0.13 | +0.41 | 2.51 | -0.15 | -0.05 |
| YES_low_all | holdout | 152 | 137 | 86.2 | 88.11 | -1.93 | -2.66 | -2.11 | 3.05 | -2.99 | -0.87 |
| YES_low_all | all | 402 | 365 | 87.8 | 88.17 | -0.36 | -1.09 | -0.54 | 1.80 | -1.22 | -0.60 |
| YES_low_both_above_med_save | test | 27 | 27 | 85.2 | 87.19 | -2.00 | -2.78 | -2.20 | 7.14 | -3.16 | -0.39 |
| YES_low_both_above_med_save | holdout | 14 | 14 | 71.4 | 86.57 | -15.14 | -15.96 | -15.35 | 12.56 | -18.26 | -1.27 |
| YES_low_both_above_med_save | all | 41 | 41 | 80.5 | 86.98 | -6.49 | -7.28 | -6.69 | 6.27 | -8.29 | -1.16 |
| YES_low_dual_backup | test | 14 | 10 | 100.0 | 89.57 | +10.43 | +9.78 | +10.27 | 0.50 | +10.84 | +19.49 |
| YES_low_dual_backup | holdout | 6 | 6 | 100.0 | 87.33 | +12.67 | +11.89 | +12.47 | 0.40 | +13.50 | +29.77 |
| YES_low_dual_backup | all | 20 | 16 | 100.0 | 88.90 | +11.10 | +10.41 | +10.93 | 0.45 | +11.62 | +23.06 |
| ALL_legs | test | 515 | 232 | 90.1 | 89.76 | +0.33 | -0.30 | +0.17 | 1.36 | -0.34 | -0.22 |
| ALL_legs | holdout | 309 | 141 | 87.1 | 89.72 | -2.66 | -3.30 | -2.82 | 1.93 | -3.65 | -1.71 |
| ALL_legs | all | 824 | 373 | 89.0 | 89.75 | -0.79 | -1.43 | -0.95 | 1.12 | -1.58 | -1.28 |
| ALL_both_above_med_save | test | 64 | 29 | 87.5 | 89.75 | -2.25 | -2.89 | -2.41 | 4.26 | -3.19 | -0.68 |
| ALL_both_above_med_save | holdout | 37 | 17 | 70.3 | 89.43 | -19.16 | -19.81 | -19.32 | 7.05 | -21.99 | -2.81 |
| ALL_both_above_med_save | all | 101 | 46 | 81.2 | 89.63 | -8.45 | -9.09 | -8.61 | 3.91 | -10.07 | -2.32 |
| ALL_dual_backup | test | 25 | 10 | 92.0 | 89.64 | +2.36 | +1.72 | +2.20 | 5.32 | +1.90 | +0.32 |
| ALL_dual_backup | holdout | 12 | 6 | 100.0 | 90.17 | +9.83 | +9.22 | +9.68 | 0.10 | +10.15 | +91.79 |
| ALL_dual_backup | all | 37 | 16 | 94.6 | 89.81 | +4.78 | +4.15 | +4.63 | 3.62 | +4.59 | +1.15 |

## 6. Verdict and caveats

- **KILL.** The pre-specified hypothesis (both starters confirmed + both above-median save%) loses to the ask in test and holdout, and stricter pregame DailyFaceoff both-CONFIRMED legs also lose. No configuration with adequate sample survives both splits after taker fees.
- **Caveats:** (a) train is empty, so this is a fixed ex-ante prior test, not a train-selected rule; (b) true pregame confirmation status is only available for 6 holdout dates (n=48 NO tail legs), so the full-window "confirmed" arm uses CLA-110's actual-starter Confirmed config; (c) sample sizes for held-out config cells are small (16–61 legs); (d) these dates were used before — only a kill or a forward-paper nomination was permissible, and the verdict is kill.
- **No live changes, no orders, no commits.**

## 7. Files written (all under `research/freebuff_runs/`)

- `fbqx871_nhl_goalie_role_locked_report.md` (this report; target was not git-tracked at start)
- `fbqx871_nhl_goalie_role_locked_analysis.py`
- `fbqx871_verify.py` (independent re-derivation; 85/85 ledger rows reproduced)
- `fbqx871_nhl_goalie_role_locked_ledger.csv` (85 rows: 31 variants × splits available)
- `fbqx871_nhl_goalie_role_locked_summary.json`
- `_fbqx871_run.log`
