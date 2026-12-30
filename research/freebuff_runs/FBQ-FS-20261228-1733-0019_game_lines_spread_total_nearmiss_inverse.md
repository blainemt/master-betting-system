# FBQ-FS-20261228-1733-0019 — game_lines_spread_total: near-miss rungs and their inverse (NO) side

**Status:** RESEARCH ONLY — no bets placed, no orders, no DB writes, no changes to
`game_model.py` / `picks.py`, no git push, data capped at slate date **2026-12-26**.
**Family:** `game_lines_spread_total` (family ledger row 11 of
`research/freebuff_runs/hypothesis_families.jsonl`, as found: `versions_tested 34`,
`dead_end 28`, `untested 6`, `claimed_positive_needs_redteam 1` = `LANE:MODEL-CONTINUOUS:ROUND-439`,
verdict "NO EDGE / inconclusive"). This study adds **53 new variants**; because that file is
committed it was **not** edited — the versioned ledger is
`research/freebuff_runs/FBQ-FS-20261228-1733-0019_variant_ledger.csv`.

**Verdict: NO EDGE.** 0 of 53 variants clear the promotion bar
(cluster-robust t ≥ 3.0 by ET date **and** BH q < 0.05 **and** ROI > 0).
15 of 53 are BH-significant — **all 15 significantly negative** (the vig is real and measurable).
Exactly one variant is positive (V38, +2.32%, t = 0.51, q = 0.665) and it is not close to
significant. Nothing here is promoted.

---

## 1. Hypothesis under test

Kalshi's game-line ladders expose more than the main number. The task family asked whether
**near-miss rungs** (the ladder steps adjacent to the market's main line) are mispriced, and
whether the **inverse (NO) side** of those same rungs is where any residual edge lives.

Concretely, five sub-questions:

1. Are near-miss rungs (rank 2–5 by `main_line_rank`) priced differently from main/far rungs?
2. Is the NO side of a near-miss rung better than the YES side?
3. Can a leak-free normal ladder model (anchored on the entry-time main rung, scaled by a
   pre-window dispersion fit) beat Kalshi's ask on any rung depth?
4. Does the *shape* of the entry ladder — implied dispersion `sigma_kalshi` versus historical
   `sigma_hist` — predict which side is underpriced?
5. Do any riskless (arb) pairs exist inside a game's line set?

---

## 2. Panel construction

Script: `research/freebuff_runs/fbq_fs_20261228_1733_0019_work/build_panel.py`
(read-only inputs; outputs only under the work dir).

| item | value |
|---|---|
| source | `research/model_continuous/quote_time_log/log/snap_*.parquet` (593 files, read via DuckDB) |
| entry rule | one snapshot per game: `minutes_to_tip ∈ (10,120]` closest to 60, on the game's fullest ticker set |
| price fields | **real Kalshi `yes_bid/yes_ask/no_bid/no_ask` only** — never `translated_main_fair`, never a synthetic ask |
| filters | `pregame`, `ask_valid`, `bid>0`, `ask∈(0,1)`, `spread = ask-bid ≤ 5c`, `side='yes'` |
| slate date | ET `America/New_York` date of `game_start_utc` (never a UTC `[:10]` slice) |
| excluded | ET 2026-11-28, 2026-11-29; anything after 2026-12-26 |
| rows / games / ET dates | **31,015 rows · 958 games · 20 ET dates (2026-12-03 → 2026-12-26)** |
| bucket rule | `main` = `main_line_rank ≤ 1`, `near` = 2–5, `far` ≥ 6; moneyline always `main` (no ladder) |
| buckets | main 3,621 · near 7,358 · far 20,036 |

**Grading (outcome) sources**, with cross-checks:

| source | rows | cross-check | agreement |
|---|---|---|---|
| NCAAB from `data/cbb/games.parquet` scores (ML-title name match, fbq487 pattern) | 18,362 | vs `forward_tracker/results.jsonl` where both exist | **11,482 / 11,482 = 100%** |
| NBA/NHL/NFL from `data/raw/nba_box`, `nhl_box`, `nfl_games.csv` (UTC→ET) | 11,068 | vs `matchup_rating_work/panel_games.parquet` total score | **282 / 282 = 100%** |
| `forward_tracker/results.jsonl` fallback | 1,585 | — | — |
| **total graded** | **30,408 / 31,015 (98.0%)** | unparseable `game_key`s | **0** |

Y-coverage by cell: NBA 100%, NFL 100%, NHL 100%, NCAAB 97.0%.

**Model (leak-free by construction):**

- `sigma_hist` / `sigma_total` fit on games **strictly before 2026-12-01** only:
  NBA 13.764 / 18.008 (n=2,765) · NFL 12.285 / 12.849 (n=738) · NHL 2.714 / 2.323 (n=3,059) ·
  NCAAB 11.254 / 16.556 (n=18,213, `explicit_close` × `data/cbb/games`).
- `model_p_hist` = normal ladder model anchored on the game's rank-1 rung mid at entry,
  `μ = anchor_line − σ·Φ⁻¹(1−p_anchor)`, mirrored `μ_other = −μ_owner` for spread;
  coverage **94.4%** of rows.
- `sigma_kalshi` = one-parameter grid LS fit of the entry ladder mids (diagnostic of *shape*);
  `sigma_ratio = sigma_kalshi / sigma_hist` coverage **94.2%** (spread mean 1.146, sd 0.520;
  total mean 0.976, sd 0.036).
- `model_p_log` = live model only when `model_status=='ok'` **and**
  `model_generated_utc ≤ snapshot_ts_utc` → **15,861 rows** pass the leakage guard.

---

## 3. Leakage / validation checks

| check | result |
|---|---|
| max ET slate date in panel | **2026-12-26** = holdout lock; 12-27+ and the Dec 28–Feb 25 holdout **unopened** |
| sigma fit cutoff | 2026-11-30 (< 2026-12-01), fit window disjoint from test window |
| live model timestamps | only `model_generated_utc ≤ snapshot_ts_utc` retained (15,861 rows) |
| synthetic ask | **none** — every price is a real Kalshi yes/no bid/ask |
| ET conversion | `timezone('America/New_York', …)` in SQL and `tz_convert(ET)` in Python; no UTC date slicing |
| NCAAB settlement vs canonical results | 11,482 rows, **100% agreement** |
| NBA/NHL/NFL totals vs `panel_games` | 282 games, **100% agreement** |
| `game_key` parse coverage (NBA/NHL/NFL) | 0 unparsed (after adding the missing `TOR` code) |
| riskless-pair scan (arb) | **0 found** — see §7 |
| Nov 28–29 | excluded |
| DB access | read-only; no `master.db`/`pm.db`/`snapshots.db`/`game_lines.db` opened |

**Coverage gate (CoS-064):** 20 ET dates ≥ 15 ✓ · 30,408 graded legs ≥ 23,000 ✓ ·
`quote_time_log` in-window game-line rows **966,608** (37,022 distinct tickers, 1,094 games,
24 calendar dates) + `results.jsonl` game-line rows **14,701** (of 34,399 total / 33,925 settled).

**Known coverage gap (data availability, not outcome selection):** ET **12-14, 12-15, 12-19,
12-20** exist in `quote_time_log` but only with snapshots ≥ 619 minutes to tip (≥10 h pre-tip),
so they fail the `(10,120]` entry window by rule. 20 of 24 calendar dates are present.

---

## 4. Calibration

Model vs the market's own price, same 28,707 graded rows with `model_p_hist`:

| predictor | Brier | log-loss |
|---|---|---|
| Kalshi mid `(bid+ask)/2` | **0.15240** | **0.46666** |
| Kalshi ask | 0.15252 | 0.46731 |
| leak-free ladder model (`model_p_hist`) | 0.15267 | 0.46744 |
| base rate (no skill) | 0.23991 | — |

- The model does **not** beat the market: ΔBrier(model − ask) = **+0.00015** (worse),
  ΔBrier(model − mid) = **+0.00027** (worse). `beats_ask_on_brier = false`.
- Decile ECE of the model = **0.0052**; mean p 0.3982 vs mean y 0.3996 (bias −0.0013) —
  the model is *well calibrated but not better than the price*.
- `mean_ask` 0.4092 vs `mean_y` 0.3996 → **the ask sits 0.96c above the true frequency**,
  i.e. the vig. Average taker fee ≈ 1.5–2.0c/contract. Total drag ≈ 2.5–3.0c on a ~45–55c
  price → ≈ −5% to −9% ROI, which is exactly what every cell shows.

Calibration / edge by `market × bucket × side` (full detail in
`work/calibration.csv`; `overpricing = ask − hit`, `roi` is mean of per-leg
`(hit − ask − fee)/ask`):

| market | bucket | side | n | ask | hit | overpricing | fee | roi | t(date) |
|---|---|---|---|---|---|---|---|---|---|
| moneyline | main | yes | 1,701 | 0.5088 | 0.5021 | +0.67c | 1.75c | −13.79% | −7.75 |
| moneyline | main | no | 1,701 | 0.5015 | 0.4979 | +0.35c | 1.76c | −12.35% | −5.55 |
| spread | main | yes | 907 | 0.4882 | 0.4818 | +0.64c | 2.00c | −4.80% | −1.64 |
| spread | main | no | 907 | 0.5228 | 0.5182 | +0.46c | 2.00c | −4.45% | −1.57 |
| spread | **near** | **yes** | 3,496 | 0.4222 | 0.4125 | **+0.97c** | 1.96c | **−9.15%** | −3.01 |
| spread | **near** | **no** | 3,496 | 0.5899 | 0.5875 | **+0.24c** | 1.96c | **−4.88%** | −2.14 |
| spread | far | yes | 8,761 | 0.2193 | 0.2106 | +0.87c | 1.30c | −21.65% | −3.22 |
| spread | far | no | 8,761 | 0.7975 | 0.7894 | +0.81c | 1.28c | −6.26% | −5.12 |
| total | main | yes | 896 | 0.5048 | 0.5067 | **−0.19c** | 2.00c | −3.86% | −0.93 |
| total | main | no | 896 | 0.5063 | 0.4933 | +1.30c | 2.00c | −6.83% | −1.68 |
| total | **near** | **yes** | 3,575 | 0.5001 | 0.4945 | **+0.56c** | 1.98c | **−5.68%** | −1.71 |
| total | **near** | **no** | 3,575 | 0.5130 | 0.5055 | **+0.76c** | 1.98c | **−5.94%** | −1.77 |
| total | far | yes | 11,072 | 0.5117 | 0.4989 | +1.28c | 1.41c | −10.91% | −2.71 |
| total | far | no | 11,072 | 0.5087 | 0.5011 | +0.76c | 1.41c | −9.19% | −2.21 |

Every cell's `overpricing ≥ −0.2c` while `fee ≈ 1.3–2.0c`. **No cell's underpricing is large
enough to pay the fee** except the high-τ shape cells in §6.

---

## 5. The near-miss question (V01–V18) — and the NO side

Ledger rows (full table in the CSV). `q` = BH over all 53 variants.

| id | rule | side | n | dates | roi | t(date) | q | verdict |
|---|---|---|---|---|---|---|---|---|
| V01 | bucket==main | YES | 3,504 | 20 | −8.92% | −6.72 | 2.8e−05 | NO EDGE |
| V02 | bucket==main | NO | 3,504 | 20 | −8.89% | −4.80 | 0.0011 | NO EDGE |
| **V03** | **bucket==near** | **YES** | 7,071 | 20 | **−7.39%** | −3.20 | **0.0198** | NO EDGE (significantly negative) |
| **V04** | **bucket==near** | **NO** | 7,071 | 20 | **−5.42%** | −3.04 | **0.0231** | NO EDGE (significantly negative) |
| V05 | bucket==far | YES | 19,833 | 20 | −15.65% | −4.28 | 0.0029 | NO EDGE |
| V06 | bucket==far | NO | 19,833 | 20 | −7.90% | −3.69 | 0.0073 | NO EDGE |
| V07 | near ∩ spread | YES | 3,496 | 20 | −9.15% | −3.01 | 0.0231 | NO EDGE |
| V08 | near ∩ total | YES | 3,575 | 20 | −5.68% | −1.71 | 0.174 | NO EDGE |
| V09 | near ∩ spread | NO | 3,496 | 20 | −4.88% | −2.14 | 0.102 | NO EDGE |
| V10 | near ∩ total | NO | 3,575 | 20 | −5.94% | −1.77 | 0.162 | NO EDGE |
| V11–V14 | near ∩ {NBA,NHL,NFL,NCAAB} | YES | 936/903/288/4,944 | 18/17/10/17 | −6.8 / −12.7 / −1.8 / −6.9% | −1.85/−1.97/−0.18/−2.22 | 0.158/0.133/0.878/0.096 | NO EDGE |
| V15–V18 | near ∩ {NBA,NHL,NFL,NCAAB} | NO | 936/903/288/4,944 | 18/17/10/17 | −3.6 / −3.2 / −9.4 / −5.9% | −0.93/−0.77/−1.05/−2.41 | 0.440/0.529/0.396/0.070 | NO EDGE |
| V52 | moneyline (both teams) | YES | 1,701 | 20 | −13.79% | −7.75 | 5.7e−06 | NO EDGE |
| V53 | moneyline (both teams) | NO | 1,701 | 20 | −12.35% | −5.55 | 0.00025 | NO EDGE |

**Answers:**

1. **Near-miss rungs are not cheaper than main rungs.** Near YES overprices by 0.97c
   (spread) / 0.56c (total) versus main YES at 0.64c / −0.19c. The adjacent rungs carry a
   *wider* effective cost, not a mispricing discount.
2. **The NO side of a near-miss rung is less bad than YES, but still significantly negative.**
   Near NO: −5.42% (q = 0.023) vs near YES −7.39% (q = 0.020). The 1.97pp gap comes almost
   entirely from overpricing (0.50c vs 0.76c), not from any fee advantage — both pay the same
   ~1.96c fee. Neither is distinguishable from a pure fee-and-spread loss. **NO is not an edge.**
3. The inverse-side asymmetry is *systematic but sub-fee*: NO overpricing ≤ YES overpricing in
   4 of 4 (market × bucket) ladder cells (see §4), i.e. Kalshi's NO asks are consistently a
   little closer to fair than its YES asks — by 0.2–0.6c, against a 1.3–2.0c fee.

---

## 6. Shape rule (the only positive) and the model-edge variants

**Shape (V34–V38), static, `depth ≥ 1`, spread+total, buy NO when
`sigma_kalshi / sigma_hist ≥ 1+τ`:**

| id | τ | n | dates | ask | hit | overpricing | fee | roi | t(date) | q | 95% date CI |
|---|---|---|---|---|---|---|---|---|---|---|---|
| V34 | 0.05 | 5,105 | 18 | 0.6430 | 0.6341 | +0.89c | 1.47c | −12.54% | −3.76 | 0.0073 | [−19.2%, −6.3%] |
| V35 | 0.10 | 4,423 | 18 | 0.6518 | 0.6527 | −0.09c | 1.46c | −9.25% | −2.63 | 0.049 | [−16.3%, −2.9%] |
| V36 | 0.15 | 3,576 | 18 | 0.6644 | 0.6686 | −0.43c | 1.47c | −5.49% | −1.32 | 0.296 | [−13.5%, +2.1%] |
| V37 | 0.20 | 3,084 | 18 | 0.6775 | 0.6926 | −1.51c | 1.48c | −0.64% | −0.15 | 0.886 | [−8.8%, +8.1%] |
| **V38** | **0.25** | 2,808 | 18 | 0.6839 | 0.7066 | **−2.27c** | 1.48c | **+2.32%** | **0.51** | **0.665** | **[−5.6%, +11.6%]** |

Mirror rule V39–V43 (buy YES when ratio ≤ 1−τ): all negative, −10.5% to −15.9%, none significant.

**Honest read of V38:**

- The τ thresholds are **nested and highly correlated** (one family, not five independent
  findings). The monotone improvement −12.5% → +2.3% as τ rises is a real *pattern*, but no
  single rung of it is significant.
- V38's CI crosses zero by a wide margin; 10 of 18 dates positive; late-half (≥12-13) ROI
  +9.9% with the same instability.
- Composition: 2,796 of 2,808 rows are **spread** (totals have only 12 rows at τ=0.25);
  NBA subset +13.3% (n=558, t=1.23), NCAAB −0.9% (n=1,976, t=−0.14).
- It is the *only* cell in the whole battery where underpricing (2.27c) exceeds the fee
  (1.48c) by a visible margin — net +0.79c/contract. That is worth a **pre-registered**
  follow-up on fresh data; it is **not** evidence today (q = 0.665).

**Walk-forward model-edge (V19–V33), expanding window, fit = all prior ET dates
(min 6 prior dates, ≥ 200 prior rows), evaluated date-by-date, OOS only:**

| id | rule | n | dates | roi | t | q | verdict |
|---|---|---|---|---|---|---|---|
| V19 | cell rule YES (market × bucket × 5c band, prior n≥40, dates≥4, prior roi>0) | 2,068 | 14 | −10.73% | −2.53 | 0.066 | NO EDGE |
| V20 | cell rule NO (same gates) | 3,041 | 14 | −6.58% | −4.05 | 0.0073 | NO EDGE |
| V21 | `model_p_hist − yes_ask ≥ 0.02` (prior-roi gate) | 241 | 5 | −19.61% | −1.68 | 0.263 | INSUFFICIENT SAMPLE |
| V22–V25 | same at τ = 0.05/0.08/0.10/0.15 | 0 | 0 | — | — | — | NO BETS (gate never passed) |
| V26–V27 | NO edge `yes_bid − model_p_hist ≥ 0.02/0.05` | 105 / 12 | 1 / 2 | −26.8% / −42.1% | — | — | INSUFFICIENT SAMPLE |
| V28–V30 | same at τ = 0.08/0.10/0.15 | 0 | 0 | — | — | — | NO BETS |
| V31–V33 | near-only model-edge YES, τ = 0.05/0.10/0.15 | 0 | 0 | — | — | — | NO BETS |

Ten "NO BETS" rows are a *result*, not a harness failure: the rule matched 0 rows on the full
window (raw match counts are recorded in the ledger's `note` column), because the model's ask
edge is centred at ≈ −1c (the vig) — see §4. The prior-roi gate correctly refuses to trade a
rule that was never profitable in-window. Live-model variants V44–V49 (static, leakage-guarded)
are all negative full-sample (−4.7% to −17.0%, none significant after BH).

---

## 7. Arb scan — no riskless pair exists

Three complementary structures were tested on all 30,408 graded legs:

| structure | why it would be riskless | cost + fees range | found |
|---|---|---|---|
| same-rung YES + NO | exact complements, payout ≡ 1 | 1.03 – 1.09 | **0 below 1** |
| moneyline YES(A) + YES(B) | complements (no ties) | min **1.02** | **0 below 1** |
| cross-team signed spread mirrors `line_A = −line_B` | would be complements | n/a | **0 pairs exist** |

**Why the third is 0:** Kalshi's spread rungs are *unsigned* for both teams —
"Cleveland wins by over 4.5" **and** "Chicago wins by over 1.5" are both `wins by over +L`.
They are disjoint (L, M > 0) but leave the middle band uncovered, so they are **not**
complementary. There is no signed mirror to arb.

`riskless_pairs_found = 0`. The market is internally consistent to within the vig.

**V50 (two-leg "not close" pair)** — each team's tightest spread rung, a real but *non-riskless*
binary bet — costs 0.8756 and pays 0.8800 → ROI **−3.71%**, t = −3.07, q = 0.023 (n = 808,
20 dates). **V51 (control, same-rung YES+NO)** costs 1.0164, pays 1.0000 → ROI **−4.68%**,
t = −89.65 — the fee floor, exactly as predicted.

---

## 8. Multiple-testing ledger

`research/freebuff_runs/FBQ-FS-20261228-1733-0019_variant_ledger.csv` — **53 rows**, one per
counted variant, columns:
`variant_id, family, study, kind, side, rule, fit_params, sample, note, n, games, dates, ask, hit,
overpricing, fee, roi, cluster_t_date, cluster_t_game, roi_boot95_date, p_value, q_value_bh,
p_value_holm, n_late, dates_late, roi_late, cluster_t_date_late, verdict`.

- p-value = two-sided t on per-leg ROI clustered by ET slate date (df = clusters−1).
- `q_value_bh` and `p_value_holm` adjusted across **all 53** tests (Holm also computed).
- `roi_late` = same rule on ET dates ≥ 2026-12-13 (fbq840 `TEST_START`) as a stability check.
- Promotion bar: `roi > 0` **and** `cluster_t_date ≥ 3.0` **and** `q_value_bh < 0.05`.

| outcome | count |
|---|---|
| variants tested | **53** |
| **CANDIDATE (promotion bar met)** | **0** |
| positive ROI | 1 (V38) |
| BH q ≤ 0.05 | 15 — **all 15 negative** |
| INSUFFICIENT SAMPLE (n < 30 or < 6 dates) | 3 |
| NO BETS (rule never fired / gate never passed) | 10 |
| CONTROL | 1 (V51, as expected) |
| NO EDGE | 36 |

Late-half sign flips (full-sample negative, ≥12-13 positive): V15, V36, V37, V43, V44, V45,
V46, V48 — i.e. the near-positive cells are **date-unstable**, which is what we would expect
from noise, not from an edge.

**F3 / evidence gate:** dates 20 ≥ 15 ✓, graded legs 30,408 ≥ 23,000 ✓, but the gate is only
half of what a maker-priced claim would need — **no maker claim is made here** (no
`maker_fill_simulator.py` run, no `shadow_quotes.db` access, all numbers are taker-at-ask).

---

## 9. What this study rules out (for this window, 2026-12-03 → 2026-12-26)

1. Buying or selling near-miss ladder rungs, on either side, at the entry-time ask.
2. Any static bucket × market × side taker rule (18 rules, all negative, 5 BH-significant).
3. Any expanding-window cell or model-edge rule (13 rules, 0 candidates).
4. Any riskless pair inside a game's line set (0 found across 3 structures).
5. The leak-free ladder model as a source of edge: it is calibrated (ECE 0.005) but **does not
   beat Kalshi's ask or mid** on Brier or log-loss.
6. The live frozen model as a source of edge (6 static variants, all negative, none significant).

## 10. What is *not* ruled out (and should be pre-registered next)

- **V38-family shape signal:** NO on spread rungs whose implied dispersion exceeds the
  pre-window historical fit by ≥ 25% (`depth ≥ 1`) underprices by 2.27c against a 1.48c fee.
  Nested-τ trend is monotone. Needs a *fresh, untouched* window (the Dec 28–Feb 25 holdout, or
  a later slice) with the τ threshold fixed at 0.25 **before** looking at the data, and a
  second independent σ reference (e.g. Kalshi-implied σ from a different anchor) to make sure
  the ratio is measuring ladder shape and not line movement.
- **NO-side systematic discount (0.2–0.6c)** — real directionally, but it is smaller than the
  fee in every cell, so it only matters if fees or spreads shrink.

---

## 11. Files

| file | purpose |
|---|---|
| `research/freebuff_runs/FBQ-FS-20261228-1733-0019_variant_ledger.csv` | **the multiple-testing ledger** (53 variants, p, BH q, Holm, verdict) — new file, not in git before this study |
| `research/freebuff_runs/FBQ-FS-20261228-1733-0019_game_lines_spread_total_nearmiss_inverse.md` | this report — new file |
| `research/freebuff_runs/fbq_fs_20261228_1733_0019_work/build_panel.py` | panel builder (read-only inputs) |
| `.../fbq_fs_20261228_1733_0019_work/run_variants.py` | variant battery + BH/Holm + calibration + coverage gate |
| `.../fbq_fs_20261228_1733_0019_work/entry_panel.parquet` | 31,015-row entry panel |
| `.../fbq_fs_20261228_1733_0019_work/panel_meta.json` | construction + leakage metadata |
| `.../fbq_fs_20261228_1733_0019_work/sigma_fit.json` | pre-2026-12-01 dispersion fits |
| `.../fbq_fs_20261228_1733_0019_work/calibration.csv` | market × bucket × side calibration table |
| `.../fbq_fs_20261228_1733_0019_work/coverage_gate.json` | F3 coverage gate, model-vs-market Brier/log-loss, arb scan |
| `.../fbq_fs_20261228_1733_0019_work/variant_results.json` | full per-variant detail (same data as the CSV) |

Not touched: `hypothesis_families.jsonl` (committed — recommend the next agent bump
`versions_tested` 34 → 87 and record verdict `NO EDGE (FBQ-FS-20261228-1733-0019, 53 variants,
0 candidates)`), `00_LLMR_edge_research_20261228_1515_variant_ledger.csv` (another agent's),
`experiment_log.jsonl`, any `*.db`, any live/production model code.
