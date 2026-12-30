# FBQ-FS-20261228-1733-0019 refill — game_lines_spread_total: new walk-forward variants (V54-V59)

**Status:** RESEARCH ONLY — no bets placed, no orders, no DB writes, no changes to
`game_model.py` / `picks.py`, no git push, data capped at slate date **2026-12-26**.
**Family:** `game_lines_spread_total` (sport: ALL). This refill adds **6 new variants**
(V54–V59) to the 53-variant battery of
`FBQ-FS-20261228-1733-0019_game_lines_spread_total_nearmiss_inverse.md` and recomputes
BH/Holm across **all 59 variants**. That prior report is left untouched; this file is the
versioned refill report. The versioned ledger is
`research/freebuff_runs/FBQ-FS-20261228-1733-0019_variant_ledger_v2.csv`.

**Verdict: NO EDGE.** 0 of 59 variants clear the promotion bar
(cluster-robust t ≥ 3.0 by ET date **and** BH q < 0.05 **and** ROI > 0). 14 of 59 are
BH-significant — **all 14 significantly negative** (the vig is real and measurable).
3 variants are positive but none significant: V38 (+2.32%, t = 0.51, q = 0.66),
V54/V55 (+9.47% but n = 180 over 2 dates → INSUFFICIENT SAMPLE). Nothing here is
promoted.

Script: `research/freebuff_runs/fbq_fs_20261228-1733-0019_work/run_refill_variants.py`
(read-only input `entry_panel.parquet`; outputs under `.../refill/`). Local compute only —
31 k rows, < 1 s, well under the 512 MB local compute guard; no Agent37 offload needed.

---

## 1. Hypotheses under test (new variants)

The prior study (0019) found a single positive but non-significant cell: **V38** — buy NO
on spread/total rungs with `depth >= 1` and `sigma_kalshi / sigma_hist >= 1 + 0.25`
(+2.32% full window, t = 0.51, q = 0.66). Its weaknesses: (a) the τ threshold was chosen
from a nested, correlated τ ladder (0.05→0.25), (b) it was evaluated on the full window
in one shot, not walk-forward. This refill fixes (a) by **pre-registering τ = 0.25** and
fixes (b) with a **true date-by-date walk-forward** (prior-roi gate per date, `sigma_hist`
fixed from the pre-2026-12-01 fit, no refit). It also depth-stratifies the near-miss
inverse (NO) side, which the prior study only tested as a combined rank-2–5 bucket.

New variants:

| id | kind | side | rule |
|---|---|---|---|
| V54 | walk_forward | NO | `sigma_ratio >= 1.25` (τ pre-registered 0.25), `depth >= 1`, spread+total, date-by-date OOS, prior-roi gate per date |
| V55 | walk_forward | NO | V54 but spread only |
| V58 | walk_forward | NO | near & spread & `depth >= 1` & `sigma_ratio >= 1.10`, date-by-date OOS, prior-roi gate per date |
| V56 | static | NO | near & spread & `depth == 1` (adjacent rung), inverse side |
| V57 | static | NO | near & spread & `depth in 2..5`, inverse side |
| V59 | static | NO | near & total & `depth >= 1`, inverse side |

All prices are **real Kalshi yes/no bid/ask** (taker at ask); never `translated_main_fair`,
never a synthetic ask. No maker-priced ROI/EDGE claim is made (no
`maker_fill_simulator.py` run; CoS-064 gate not triggered).

---

## 2. Panel (unchanged from 0019; read-only)

| item | value |
|---|---|
| source | `research/model_continuous/quote_time_log/log/snap_*.parquet` (DuckDB, read-only) |
| entry rule | one snapshot per game: `minutes_to_tip ∈ (10,120]` closest to 60, game's fullest ticker set |
| price fields | real Kalshi `yes_bid/yes_ask/no_bid/no_ask` only |
| filters | pregame, ask_valid, bid>0, ask∈(0,1), spread ≤ 5c, side=yes |
| slate date | ET `America/New_York` date of `game_start_utc` (never UTC `[:10]`) |
| excluded | ET 2026-11-28, 2026-11-29; anything after 2026-12-26 |
| rows / games / ET dates | **31,015 rows · 958 games · 20 ET dates (2026-12-03 → 2026-12-26)** |
| by sport | NBA 7,475/117/18 · NCAAB 19,947/676/17 · NFL 1,680/36/10 · NHL 1,913/129/17 |
| buckets | main 3,621 · near 7,358 · far 20,036 |
| grading | NCAAB `data/cbb/games` (100% vs results.jsonl on 11,482) · NBA/NHL/NFL box scores + `panel_games` cross-check (100%) |
| graded | 30,408 / 31,015 (98.0%) |

**Coverage gate (CoS-064):** ET dates 20 ≥ 15 ✓ · graded legs 30,408 ≥ 23,000 ✓.
All numbers are taker-at-ask; no synthetic-ask ROI claim.

---

## 3. Calibration (same panel as 0019)

The model is well calibrated but does **not** beat Kalshi's ask or mid on Brier/log-loss
(ΔBrier(model − ask) = +0.00015, worse). `mean_ask` 0.4092 vs `mean_y` 0.3996 → the ask
sits ~0.96c above the true frequency. Average taker fee ≈ 1.5–2.0c/contract; total drag
≈ 2.5–3.0c on a ~45–55c price → ≈ −5% to −9% ROI, which is exactly what every cell
shows. `overpricing = ask − hit` is ≥ −0.2c in every cell while `fee ≈ 1.3–2.0c`; no
cell's underpricing pays the fee.

---

## 4. New variant results (V54–V59)

| id | kind | side | n | dates | ask | hit | overpricing | fee | roi | t(date) | q (BH) | verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| V54 | walk_forward | NO | 180 | 2 | 0.6855 | 0.7611 | −0.0756c | 1.52c | **+9.47%** | 1.04 | 0.560 | INSUFFICIENT SAMPLE |
| V55 | walk_forward | NO | 180 | 2 | 0.6855 | 0.7611 | −0.0756c | 1.52c | **+9.47%** | 1.04 | 0.560 | INSUFFICIENT SAMPLE |
| V58 | walk_forward | NO | 0 | 0 | — | — | — | — | — | — | — | NO BETS |
| V56 | static | NO | 1,778 | 20 | 0.5754 | 0.5771 | −0.02c | 1.93c | −3.23% | −1.43 | 0.265 | NO EDGE |
| V57 | static | NO | 1,262 | 20 | 0.5754 | 0.5753 | +0.00c | 2.00c | −6.08% | −1.86 | 0.168 | NO EDGE |
| V59 | static | NO | 3,572 | 20 | 0.5130 | 0.5059 | +0.71c | 1.98c | −5.86% | −1.75 | 0.173 | NO EDGE |

**Read:**
- **V54/V55:** τ = 0.25 pre-registered, walk-forward. The prior-roi gate cleared only **2 of 18 dates** (180 legs, 8 games). ROI +9.47% but t = 1.04, CI [−7.0%, +15.8%] — INSUFFICIENT SAMPLE, not significant. **V38's full-window +2.32% does not survive a true walk-forward with the threshold fixed in advance**; the signal is date-unstable and not tradeable OOS. V54 = V55 because the shape rule is essentially all-spread anyway (totals ≈ 0 of 180).
- **V58:** never fired — the near + mild shape gate's prior-window ROI was never > 0 on any date, so no bets were placed (NO BETS), not a harness failure.
- **V56/V57 (inverse side, depth-stratified):** adjacent near-rung NO −3.23% (t = −1.43), further near rungs −6.08% (t = −1.86). **NO on near-miss lines is not an edge** — both depths are negative, the adjacent rung is *less* negative but still a fee-and-spread loss (−3.23% with fee 1.93c and ~zero underpricing).
- **V59 (near-total NO):** −5.86% (t = −1.75), NO EDGE.

---

## 5. Multiple-testing ledger (all 59 variants, BH/Holm recomputed across the full battery)

`research/freebuff_runs/FBQ-FS-20261228-1733-0019_variant_ledger_v2.csv` — 59 rows,
columns as in 0019 (`variant_id … verdict`, plus `roi_late` on ET dates ≥ 2026-12-13 as a
stability check). p-value = two-sided t on per-leg ROI clustered by ET slate date. q and
Holm adjusted across **all 59** tests.

| outcome | count |
|---|---|
| variants tested (total) | **59** (53 from 0019 + 6 new) |
| **CANDIDATE (promotion bar met)** | **0** |
| positive ROI | 3 (V38, V54, V55) — none significant |
| BH q ≤ 0.05 | 14 — **all 14 negative** |
| NO BETS | 11 |
| INSUFFICIENT SAMPLE | 5 (incl. V54, V55) |
| CONTROL | 1 (V51, expected negative) |
| NO EDGE | 41 |

Promotion bar: `roi > 0` **and** `cluster_t_date ≥ 3.0` **and** `q_value_bh < 0.05`. Met by
none.

Late-half (≥ 2026-12-13) sign flips noted in 0019 (V15, V36, V37, V43, V44, V45, V46, V48)
remain date-unstable noise; no new late-half candidate emerges from V54–V59.

---

## 6. Leakage / validation checks

| check | result |
|---|---|
| max ET slate date in panel | **2026-12-26** = holdout lock; 12-27+ and the Dec 28–Feb 25 holdout **unopened** |
| sigma_hist fit cutoff | strictly before 2026-12-01; fit window disjoint from test window (also for V54–V58: no refit per date) |
| live model timestamps | `model_generated_utc ≤ snapshot_ts_utc` only (15,861 rows) |
| synthetic ask | **none** — every price is a real Kalshi yes/no bid/ask; taker-at-ask only |
| ET conversion | `timezone('America/New_York', …)` in SQL; no UTC date slicing |
| settlement cross-checks | NCAAB 11,482 rows 100% agreement; NBA/NHL/NFL totals 282 games 100% agreement |
| `game_key` parse coverage | 0 unparsed |
| riskless-pair scan (arb) | 0 found (carried from 0019) |
| Nov 28–29 | excluded |
| DB access | read-only; no `master.db`/`pm.db`/`snapshots.db` opened |

---

## 7. What this refill rules out (window 2026-12-03 → 2026-12-26, sport ALL)

1. V38's shape signal (`sigma_ratio >= 1.25`, τ pre-registered) as a walk-forward OOS edge:
   trades only 180 legs over 2 dates, t = 1.04, INSUFFICIENT SAMPLE.
2. The inverse (NO) side of near-miss ladder rungs, depth-stratified (depth 1 and 2–5),
   spread and total — all negative, none significant, all below the fee.
3. Near + mild shape gate (σ_ratio ≥ 1.10) — never clears the prior-roi gate (NO BETS).

Combined with 0019: every static bucket × market × side rule, every expanding-window cell
and model-edge rule, every shape τ (0.05–0.25 both directions), every live-model edge
variant, and the riskless-pair scan — **0 of 59 variants is a candidate**.

---

## 8. Files

| file | purpose |
|---|---|
| `research/freebuff_runs/FBQ-FS-20261228-1733-0019_variant_ledger_v2.csv` | multiple-testing ledger, all 59 variants (BH/Holm across the full battery) |
| `research/freebuff_runs/fbq_fs_20261228-1733-0019_work/refill/variant_results_v2.json` | per-variant detail |
| `research/freebuff_runs/fbq_fs_20261228-1733-0019_work/run_refill_variants.py` | refill variant script (read-only inputs) |
| `research/freebuff_runs/FBQ-FS-20261228-1733-0019_game_lines_spread_total_nearmiss_inverse.md` | prior 53-variant report (left untouched) |
| `research/freebuff_runs/FBQ-FS-20261228-1733-0019_variant_ledger.csv` | prior 53-variant ledger (left untouched) |

Not touched: `hypothesis_families.jsonl`, `00_LLMR_edge_research_*_variant_ledger.csv` (another agent's), any `*.db`, any live/production model code (`game_model.py`, `picks.py`).

**Bottom line:** `game_lines_spread_total` is a **dead end for this window** — near-miss rungs
and their inverse (NO) side show no edge at the real Kalshi ask once the fee is priced in,
and V38's shape signal does not replicate under a pre-registered, walk-forward test.
No variant is promoted; nothing is paper-tested or bet.
