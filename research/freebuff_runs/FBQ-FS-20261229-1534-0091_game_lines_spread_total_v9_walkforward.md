# FBQ-FS-20261229-1534-0091 — game_lines_spread_total v9 refill (sport ALL, near-miss + inverse side)

**Status:** RESEARCH ONLY — no bets/orders, no trend-following/live APIs, no DB access,
no live code edits (`game_model.py`, `picks.py` untouched), no git commit/push.
**Study:** FBQ-FS-20261229-1534-0091 · **Family:** `game_lines_spread_total` · **Focus:** ALL sports.
**Data cap:** ET slate date **<= 2026-12-26** (panel max 2026-12-26).
**NO-OVERWRITE guard:** this report, its ledgers, and work dir did not exist and
were not git-tracked before this run (`git ls-files --error-unmatch` checked).

**Verdict: NO EDGE.** 0 of 45 new variants clear the promotion bar
(`roi > 0 AND cluster_t_date >= 3.0 AND global BH q < 0.05`).
No new variant is a candidate. Only one new variant with a usable sample
(n >= 30, dates >= 6) is positive: V248 (inverse NO of near & spread & team
back-to-back), +9.73% on n=74, 12 dates, t=1.28, global q=0.355 — statistically
indistinguishable from zero and a small slice. Two new variants are
**global-BH-significant and significantly negative**: V233 (near & spread &
main_spread/main_total ratio below train median, YES: −8.55%, t=−3.79,
q_global=0.026) and V247 (near & spread & team played previous ET date, YES:
−73.68%, t=−5.08, q_global=0.012; n=74). Nothing is promoted.
Cumulative study-series test count is now **263 variants (V01–V263)**.

---

## 1. Prior state and new angles (pre-declared before any ROI)

Family record as found (`hypothesis_families.jsonl`, left unmodified):
untested audit rows = 6; best variant so far = None; prior refills v1–v8 tested
V01–V218 on the same read-only entry panel; all 218 were NO EDGE. This refill
adds **45 new variants V219–V263**. Only row **counts** were inspected before
ROI (`fbq_fs_20261229_1534_0091_work/mask_counts_v9.json`).

New angles not covered by V01–V218:

1. **Calendar / slate structure (new):** near & weekend (ET Sat/Sun) YES/NO;
   near & large slate (games per ET slate date >= train-window median 41.5)
   YES/NO.
2. **Ladder symmetry on spread (new):** near & spread when both teams have a
   near rung vs when only one team has a near rung, YES/NO; near & spread
   rung whose line equals the game main spread line, YES/NO.
3. **Cross-market ratio (new):** game main_spread/main_total ratio >= vs <
   train median 0.05443, on near spread and near total, YES/NO. (v8 conditioned
   spread rungs on main total level and total rungs on main spread level, not
   the ratio.)
4. **Entry time-of-day ET (new):** near & day game (game start hour in
   America/New_York < 17), YES/NO. Start time is built from snapshot_ts_utc +
   minutes_to_tip then converted to America/New_York (no UTC slicing).
5. **Live-vs-historical model disagreement (new):** near & live_model_ok &
   (model_p_log − model_p_hist) >= +0.03 or <= −0.03, YES/NO. The served live
   model exists only for NCAAB in this panel.
6. **Tight-width YES side per market (new):** near & spread / near & total with
   width <= 1c, YES/NO (prior tight tests were NO-side or pooled).
7. **Team back-to-back (new):** near & spread & team also played on the
   previous ET slate date, YES/NO. Derived from panel game_key/team/date only.
Each static mask is evaluated on both the YES side and its inverse NO side.
Walk-forward (expanding prior-ROI gate) versions are added for these masks,
plus two rolling-5 prior ET-date walk-forward variants (V262–V263).

New threshold fits (feature-only, outcomes not used; ET dates < 2026-12-13):
median slate games/date = **41.5**; median main_spread/main_total ratio = **0.05443**.

## 2. Data and panel (inherited read-only derived panel; no DB opened)

| item | value |
|---|---|
| source | `research/freebuff_runs/fbq_fs_20261228_1733_0019_work/entry_panel.parquet` |
| rows / games / ET dates | **31,015 · 958 · 20 (2026-12-03 → 2026-12-26)** |
| graded outcome rows | **30,408 / 31,015 (98.0%)** — y_source cbb 18,362 · box 11,068 · results 1,585 |
| price fields | **real Kalshi `yes_bid/yes_ask/no_bid/no_ask` only**; no `translated_main_fair`, no synthetic ask |
| entry rule | one snapshot per game, `minutes_to_tip ∈ (10,120]` closest to 60, side=yes, real ask, spread <= 5c |
| ET slate dates | derived from `game_start_utc → America/New_York` in the panel build (no UTC `[:10]` slicing) |
| coverage gate | 20 ET dates >= 15 ✓ · 30,408 graded >= 23,000 ✓ (full multi-date panel; prior build documented 966,608 in-window `quote_time_log` rows / 1,094 games and `results.jsonl` 14,701 game-line rows) |
| sigma fit | `sigma_hist` fit strictly before 2026-12-01 (disjoint from Dec test window) |
| live model | `live_model_ok` rows = 15,861 (`model_generated_utc <= snapshot_ts_utc` guard) |

## 3. Leakage and validation checks

| check | result |
|---|---|
| max ET slate date in panel | **2026-12-26** = holdout lock; nothing after 12-26 opened |
| min ET slate date | 2026-12-03 |
| synthetic ask | **none** (`translated_main_fair` absent from panel; width identity max abs diff = 0.0) |
| outcome coverage | 30,408 graded (98.0%); ungraded rows excluded from ROI |
| fitted thresholds | slate median and ratio median fit on ET dates < 2026-12-13 only; **feature-only**, no outcomes |
| ET conversion for start hour | `snapshot_ts_utc + minutes_to_tip → America/New_York` (no raw UTC slicing) |
| walk-forward | expanding prior ET dates only; min 6 prior dates / >=200 prior rows / >=30 prior selected legs / prior mean ROI > 0; rolling engine uses trailing 5 prior ET dates |
| late window | ET 2026-12-13 → 2026-12-26; `n_late` / `roi_late` reported per variant |
| DB access | read-only derived parquet only; no `master.db` / `pm.db` / `snapshots.db` opened |
| grading cross-checks (inherited panel metadata) | NCAAB settlement vs canonical results 11,482 / 11,482 = 100%; NBA/NHL/NFL totals vs `panel_games` 282 / 282 = 100%; unparsed `game_key`s = 0 |

**Metric conventions:** taker at the real Kalshi ask (YES = `yes_ask`, inverse
NO = `no_ask`); exact Kalshi ceil fee `fee(p)=ceil(0.07·p·(1−p)·100)/100`;
leg ROI = `(hit − ask − fee)/ask`; cluster-robust t by ET slate date
(primary) and by game; 1500× date-cluster bootstrap 95% CI.
No maker-priced ROI or EDGE claim is made; maker fill simulator was not needed.
Every one of the 45 new variants was also logged once through
`frozen_evaluator.py` into the append-only `experiment_log.jsonl` (status
discard, real ask taker, flat-$1 conventions), for auditability.

## 4. Calibration (full graded panel, rows with `model_p_hist`; n=28,707)

| predictor | Brier | log-loss |
|---|---:|---:|
| Kalshi mid `(bid+ask)/2` | **0.15240** | **0.46666** |
| Kalshi ask | 0.15252 | 0.46731 |
| leak-free ladder model `model_p_hist` | 0.15267 | 0.46744 |
| base rate (no skill) | 0.23991 | — |

- Model does **not** beat the Kalshi mid or ask on Brier or log-loss.
- Model decile ECE = 0.0062; mean model 0.3982 vs mean outcome 0.3996
  (mean mid 0.4008, mean ask 0.4092).
- Full market × bucket × side calibration cells are in
  `fbq_fs_20261229_1534_0091_work/diag_v9.json`.

## 5. Out-of-sample / walk-forward results (new variants)

Primary evaluation is the full 20-date Dec-2026 panel with real Kalshi asks;
walk-forward variants use only prior ET dates for the gate, and the late
window 2026-12-13..2026-12-26 is reported separately. Missing values are
shown as `-`.

| variant | kind | side | rule | n | dates | ROI | date t | q_batt | q_global | verdict |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| V219 | static | yes | near & weekend (ET Sat/Sun) | 2821 | 5 | -9.54% | -2.01 | 0.216 | 0.236 | INSUFFICIENT SAMPLE |
| V220 | static | no | near & weekend (ET Sat/Sun) (inverse) | 2821 | 5 | -4.69% | -1.20 | 0.337 | 0.415 | INSUFFICIENT SAMPLE |
| V221 | static | yes | near & large slate (games/ET date >= train median) | 5355 | 10 | -7.47% | -2.57 | 0.127 | 0.125 | NO EDGE |
| V222 | static | no | near & large slate (games/ET date >= train median) (inverse) | 5355 | 10 | -5.21% | -2.47 | 0.127 | 0.138 | NO EDGE |
| V223 | static | yes | near & spread & both teams have a near rung | 1663 | 19 | -12.55% | -2.99 | 0.079 | 0.058 | NO EDGE |
| V224 | static | no | near & spread & both teams have a near rung (inverse) | 1663 | 19 | -2.87% | -1.70 | 0.215 | 0.229 | NO EDGE |
| V225 | static | yes | near & spread & single-team near rung | 1833 | 20 | -6.07% | -1.29 | 0.307 | 0.345 | NO EDGE |
| V226 | static | no | near & spread & single-team near rung (inverse) | 1833 | 20 | -6.71% | -1.44 | 0.279 | 0.307 | NO EDGE |
| V227 | static | yes | near & spread & rung line == game main spread | 221 | 19 | -18.45% | -1.74 | 0.212 | 0.222 | NO EDGE |
| V228 | static | no | near & spread & rung line == game main spread (inverse) | 221 | 19 | -4.19% | -1.08 | 0.337 | 0.415 | NO EDGE |
| V229 | static | yes | near & spread & spr/tot ratio >= train median | 1752 | 20 | -10.19% | -1.86 | 0.180 | 0.209 | NO EDGE |
| V230 | static | no | near & spread & spr/tot ratio >= train median (inverse) | 1752 | 20 | -5.65% | -1.24 | 0.307 | 0.355 | NO EDGE |
| V231 | static | yes | near & total & spr/tot ratio >= train median | 1837 | 20 | -6.81% | -1.86 | 0.180 | 0.209 | NO EDGE |
| V232 | static | no | near & total & spr/tot ratio >= train median (inverse) | 1837 | 20 | -4.94% | -1.39 | 0.279 | 0.318 | NO EDGE |
| V233 | static | yes | near & spread & spr/tot ratio < train median | 1731 | 19 | -8.55% | -3.79 | 0.021 | 0.026 | NO EDGE |
| V234 | static | no | near & spread & spr/tot ratio < train median (inverse) | 1731 | 19 | -3.82% | -1.91 | 0.180 | 0.209 | NO EDGE |
| V235 | static | yes | near & total & spr/tot ratio < train median | 1727 | 19 | -4.75% | -0.83 | 0.428 | 0.515 | NO EDGE |
| V236 | static | no | near & total & spr/tot ratio < train median (inverse) | 1727 | 19 | -6.67% | -1.19 | 0.308 | 0.370 | NO EDGE |
| V237 | static | yes | near & day game (start hour ET < 17) | 2199 | 15 | -3.32% | -0.63 | 0.540 | 0.620 | NO EDGE |
| V238 | static | no | near & day game (start hour ET < 17) (inverse) | 2199 | 15 | -8.35% | -2.16 | 0.155 | 0.167 | NO EDGE |
| V239 | static | yes | near & live-hist model >= +0.03 | 2078 | 17 | -3.90% | -0.97 | 0.378 | 0.461 | NO EDGE |
| V240 | static | no | near & live-hist model >= +0.03 (inverse) | 2078 | 17 | -8.97% | -2.64 | 0.095 | 0.099 | NO EDGE |
| V241 | static | yes | near & live-hist model <= -0.03 | 1156 | 17 | -6.32% | -1.42 | 0.279 | 0.313 | NO EDGE |
| V242 | static | no | near & live-hist model <= -0.03 (inverse) | 1156 | 17 | -5.89% | -1.39 | 0.279 | 0.318 | NO EDGE |
| V243 | static | yes | near & spread & width <= 1c | 2834 | 20 | -8.46% | -2.76 | 0.079 | 0.080 | NO EDGE |
| V244 | static | no | near & spread & width <= 1c (inverse) | 2834 | 20 | -5.60% | -2.32 | 0.127 | 0.125 | NO EDGE |
| V245 | static | yes | near & total & width <= 1c | 2600 | 20 | -4.40% | -1.19 | 0.308 | 0.370 | NO EDGE |
| V246 | static | no | near & total & width <= 1c (inverse) | 2600 | 20 | -6.87% | -1.96 | 0.180 | 0.206 | NO EDGE |
| V247 | static | yes | near & spread & team played previous ET date | 74 | 12 | -73.68% | -5.08 | 0.011 | 0.012 | NO EDGE |
| V248 | static | no | near & spread & team played previous ET date (inverse) | 74 | 12 | +9.73% | 1.28 | 0.307 | 0.355 | POSITIVE but not significant |
| V249 | walk_forward | no | WF: near & weekend | 0 | 0 | - | - | - | - | NO BETS |
| V250 | walk_forward | no | WF: near & large slate | 0 | 0 | - | - | - | - | NO BETS |
| V251 | walk_forward | no | WF: near & spread & both-team near rung | 0 | 0 | - | - | - | - | NO BETS |
| V252 | walk_forward | no | WF: near & spread & single-team near rung | 0 | 0 | - | - | - | - | NO BETS |
| V253 | walk_forward | no | WF: near & spread & line == main spread | 39 | 4 | -11.44% | -1.09 | 0.378 | 0.466 | INSUFFICIENT SAMPLE |
| V254 | walk_forward | no | WF: near & spread & spr/tot ratio high | 0 | 0 | - | - | - | - | NO BETS |
| V255 | walk_forward | no | WF: near & total & spr/tot ratio high | 85 | 1 | -10.02% | - | - | - | INSUFFICIENT SAMPLE |
| V256 | walk_forward | no | WF: near & day game (start hour ET < 17) | 0 | 0 | - | - | - | - | NO BETS |
| V257 | walk_forward | yes | WF: near & live-hist model >= +0.03 | 0 | 0 | - | - | - | - | NO BETS |
| V258 | walk_forward | no | WF: near & live-hist model <= -0.03 | 0 | 0 | - | - | - | - | NO BETS |
| V259 | walk_forward | no | WF: near & spread & width <= 1c | 0 | 0 | - | - | - | - | NO BETS |
| V260 | walk_forward | no | WF: near & total & width <= 1c | 0 | 0 | - | - | - | - | NO BETS |
| V261 | walk_forward | no | WF: near & spread & team back-to-back | 34 | 5 | +19.24% | 4.52 | 0.079 | 0.074 | INSUFFICIENT SAMPLE |
| V262 | walk_forward | no | WF rolling-5 prior dates: near & spread & both-team near rung | 0 | 0 | - | - | - | - | NO BETS |
| V263 | walk_forward | no | WF rolling-5 prior dates: near & total & spr/tot ratio high | 85 | 1 | -10.02% | - | - | - | INSUFFICIENT SAMPLE |

Out-of-sample notes:
- 27 new variants are NO EDGE, 1 is POSITIVE but not significant (V248),
  6 are INSUFFICIENT SAMPLE and 11 are NO BETS (no legs after the prior gate).
- V248 is +9.73% on 74 legs over 12 dates (late window 2026-12-13..12-26:
  n_late=34, 5 dates, roi_late=+19.24%, t_late=4.52), but t=1.28 overall,
  global q=0.355 and small n — not a candidate.
- V261 (walk-forward version of the same back-to-back mask, inverse NO) has
  n=34 over only 5 dates, t=4.52, q_global=0.074; below the date/sample gate
  — INSUFFICIENT SAMPLE and not a candidate.
- V233 and V247 are **negative** global-BH-significant findings (both YES
  side): near spread rungs in games with below-median spread/total ratio and
  near spread rungs for teams on a back-to-back are strongly negative at the
  real ask after fee. No positive edge exists in these angles.
- 10 of 13 expanding walk-forward variants had n=0 (prior mean ROI gate never
  positive); the 3 with legs were negative or thin.

## 6. Multiple-testing ledger

- New variants added: **45 (V219–V263)**; one row per tested variant in
  `FBQ-FS-20261229-1534-0091_variant_ledger_v9.csv`.
- Full series ledger (`FBQ-FS-20261229-1534-0091_variant_ledger_v9_full.csv`):
  **263 unique variants** V01–V263, with p-values for **201** of them
  (prior 169 + new 32; 62 variants had no bets/insufficient sample and no p).
- Global Benjamini–Hochberg across all 263: **20 variants q_global < 0.05 —
  all 20 are negative or the fee-floor control (none positive)**. The two new
  global-significant results are V233 (−8.55%) and V247 (−73.68%).
- BH within this 45-variant battery: only V233 (q_batt=0.021) and V247
  (q_batt=0.011) are q_batt < 0.05, both negative.
- **Candidates meeting the promotion bar: 0.** No variant anywhere in the
  V01–V263 series is positive with cluster_t_date >= 3.0 and q_global < 0.05.

## 7. Untested audit rows (6) — status

| audit row | angle | status in this refill |
|---|---|---|
| 01-NFL-04 | NFL spreads/totals NO-side favorite cushions | prior report `nfl-04_game_lines_spreads_totals_fav_cushion_walkforward.md`: NO EDGE; v8 tested near NFL spread/total; v9 adds none (no new NFL signal; new b2b mask is spread ALL with only 74 rows) |
| FBQ-423 | nightly full-board hit/miss causal attribution + continuous-learning DundDB ML pipeline | infrastructure/ML pipeline, not a single game-line price variant; not tested here |
| FBQ-785 | CFB bowl roster shocks vs bowl spreads/totals | data gap: panel sports are NBA/NFL/NHL/NCAAB (no CFB); not testable on this panel |
| FBQ-847 | Pinnacle/Circa game-line moves → stale Kalshi asks | separate report `fbq847_env_pinnacle_circa_to_kalshi_lead_lag_game_lines.md`: INCONCLUSIVE (EDGE=False); needs book/quote-log join not in entry panel; not re-run here |
| LANE:ROUND-27815 | NFL game total and QB passing joint | needs QB passing data absent from panel; data gap |
| LANE:ROUND-439 | newly graded NBA game totals | v7 V172–V175 static NO EDGE; v8 V216 WF NBA near total NO: NO BETS; v9 adds none (no new NBA total angle); still NO EDGE |

## 8. Files and disk hygiene

New files only (nothing overwritten; prior reports/ledgers untouched):

- `research/freebuff_runs/FBQ-FS-20261229-1534-0091_game_lines_spread_total_v9_walkforward.md` (this report)
- `research/freebuff_runs/FBQ-FS-20261229-1534-0091_variant_ledger_v9.csv` (45 new variants)
- `research/freebuff_runs/FBQ-FS-20261229-1534-0091_variant_ledger_v9_full.csv` (all 263 variants)
- `research/freebuff_runs/fbq_fs_20261229_1534_0091_work/run_v9_variants.py` (battery)
- `research/freebuff_runs/fbq_fs_20261229_1534_0091_work/counts_final_v9.py` (pre-declared count-only pass)
- `research/freebuff_runs/fbq_fs_20261229_1534_0091_work/mask_counts_v9.json`
- `research/freebuff_runs/fbq_fs_20261229_1534_0091_work/variant_results_v9.json`
- `research/freebuff_runs/fbq_fs_20261229_1534_0091_work/diag_v9.json`
- `research/freebuff_runs/fbq_fs_20261229_1534_0091_work/summary_v9.json`
- `research/freebuff_runs/fbq_fs_20261229_1534_0091_work/frozen_logging_v9.json`
- `research/freebuff_runs/fbq_fs_20261229_1534_0091_work/v9_run.out`
- `research/freebuff_runs/fbq_fs_20261229_1534_0091_work/evals/eval_V*.json` (45 compact frozen-evaluator logs)
- `research/freebuff_runs/experiment_log.jsonl` (45 append-only rows written by frozen_evaluator.py)

Disk hygiene: temporary raw prediction CSVs were written one variant at a time
for frozen_evaluator logging and deleted immediately; `_tmp_preds` directory
removed. No raw prediction dumps remain; no shared input parquet was modified
or deleted. No `frozen_evaluator.py` edits. No blind recompute was needed
(0 promotion candidates). No `master.db`, `pm.db`, `snapshots.db` or `-wal/-shm`
was opened; all output is inside `research/freebuff_runs/`.

## 9. Limitations

- The entire V01–V263 series uses the same 20-ET-date Dec-2026 panel
  (31,015 rows, 958 games), so variants are correlated and the effective
  number of independent tests is smaller than 263; global BH is conservative
  but multi-look selection across refills remains.
- The panel has one entry snapshot per game (closest to 60 min pre-tip), so
  no intra-window line movement, queue position, or real maker fills exist in
  it; no maker claim is made.
- The served live model (`model_p_log`) exists only for NCAAB in this panel,
  so the model-disagreement masks are NCAAB-only despite the ALL-sport label.
- Small slices (weekend 5 dates; line==main 221 rows; back-to-back 74 rows;
  several walk-forward masks with 0 or 1-5 dates) are underpowered; they are
  reported for completeness and counted in the ledger.
- The 6 audit rows remain untested for the same structural data gaps noted in
  prior refills; no new panel data was introduced in this refill.
