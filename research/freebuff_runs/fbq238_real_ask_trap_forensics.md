# FBQ-238 — Forensics of GH-013's -24.5% forward positive-edge real-ask trap

**Pillar:** environments_regimes · **Domain:** forward_real_ask_adverse_selection_forensics
**Parents:** GH-013, FBQ-185, FBQ-188, FBQ-191 · **Date:** 2026-12-22

## Verdict

**NO EDGE.** No anti-trap rule is certified. The -24.5% blow-up is reproduced exactly, and it is
**not** an extreme-edge / stale-quote phenomenon: it is a low-price NCAAB longshot selection whose
loss is fully accounted for by (i) realized hit rate below the executable ask (≈ −10.4pp), (ii) half the
bid-ask spread (≈ −6.5pp) and (iii) the Kalshi taker fee, which is 7–15% of the price down there
(≈ −7.5pp). The pre-registered edge-cap + spread-cap + freshness + agreement filter only improves ROI
by +2.9pp (−24.5% → −21.6%). The best mechanism rule (alt-line distance ≤ 7) improves by +19.3pp
(date CI [+1.2pp, +38.9pp]) but has BH q = 0.221, so it fails multiplicity. Tightest filters that keep
n ≥ 65 reach ROI ≈ 0 to +4.5% but with CIs spanning zero and BH q = 1.0.

## Hypothesis and pre-registered tests

Hypothesis: apparent positive edges on real Kalshi asks (`p_model − ask > 0.05`) are dominated by
stale-book / late-injury / wide-spread / thin-liquidity traps, and an inverse adverse-selection cap
(`edge ≤ cap`), spread cap and freshness filter eliminate the -24.5% blow-up while small genuine
edges (+1..4%) survive.

Pre-registered anti-trap filter (`R9_PREREG`): `edge ≤ 5pp` **and** `spread ≤ 2c` **and**
`quote lag ≤ 60 min` **and** second-source agreement (`f_p_model ≥ ask + fee`).

Fixed chronological splits (zero `gid` overlap, Nov 28-29 excluded everywhere):

| Fold | Train | Test | Test source |
|---|---|---|---|
| F1 | 2023-24 | 2024-25 | `fs_parlay_legs.parquet` (Kalshi ask proxy) |
| F2 | 2023-24 .. 2024-25 | 2025-26 | `fs_parlay_legs.parquet` (Kalshi ask proxy) |
| F3 | early forward ≤ 2026-11-20 | late forward > 2026-11-20 | `fs_parlay_forward_legs.parquet` (real ask) |

F3 is the real-ask panel; F1/F2 are stress panels because their `ask` is a historical proxy.
All three are strict walk-forward out-of-sample (OOS) evaluations with zero train/test `gid` overlap.
All inference uses per-$1-face-contract accounting with the exact taker fee
`ceil(0.07·p·(1−p)·100)/100` and `ROI = Σ(y − a − fee) / Σ(a + fee)`, date- and game-clustered
95% bootstrap CIs (B = 1000), and Benjamini-Hochberg + Holm correction over all 91 tests.

## Inputs

| Input | Rows used | Role |
|---|---|---|
| `fs_parlay_forward_legs.parquet` | 58,179 (2026-10-28..2026-12-16) | F3 real-ask panel |
| `fs_parlay_legs.parquet` | 949,971 (2023-24..2025-26) | F1/F2 panels + Platt fit |
| `ncaab_legs.parquet` | 51,799 NCAAB legs (Nov–Dec 2026) | derived Kalshi bid/ask spread and quote lag |
| `fbq024_dec_legs.parquet` | 7,160 | Dec-2026 NBA real-ask props, injury status |
| `fbq030_rows_dec2026.parquet` | 7,146 | Dec-2026 NBA real-ask rows |
| `threep_real_dec.parquet` | 322 | Dec-2026 real-ask threes props |

`data/real_kalshi_combos.jsonl` (1,543 fill records, of which ~270 are tagged real Kalshi and the
rest are paper/sim tags) was inspected read-only but has no leg-level quotes, so it cannot
contribute to leg forensics. **No SQLite database is opened by this study** (odds_hist is not needed).

## 1. Reproduction of GH-013

| Metric | This study | GH-013 |
|---|---:|---:|
| Forward panel n | 58,179 | 58,179 |
| Positive-edge n | 468 | 468 |
| Hit rate | 0.183761 | 0.183761 |
| Mean ask | 0.22502 | 0.22502 |
| Mean Platt p | 0.24574 | — |
| Mean apparent edge | +2.07pp | — |
| ROI post fee | **−24.5018%** | **−24.5018%** |
| Date-cluster 95% CI | [−38.17%, −7.29%] | [−38.08%, −6.56%] |
| Game-cluster 95% CI | [−41.58%, −7.06%] | [−41.25%, −5.61%] |

The selection is exactly GH-013's: a global Platt map fit on historical consensus `fair` applied to
the real Kalshi `ask`, keeping `p − a − fee > 0`. CI differences are bootstrap-seed noise.

## 2. Anatomy of the 468

Composition: **NCAAB 467, NHL 1**; spread 364, total 69, game/moneyline 34, goals 1;
**NO 310, YES 158**; 307 games on 41 dates.

### 2.1 By ask band (the dominant structure)

| Ask band | n | Hit rate | Mean ask | Mean fee | Fee/ask | ROI |
|---|---:|---:|---:|---:|---:|---:|
| ≤0.10 | 13 | 0.000 | 0.0669 | 1.0c | 14.9% | **−100%** |
| 0.10-0.15 | 24 | 0.000 | 0.1283 | 1.0c | 7.8% | **−100%** |
| 0.15-0.20 | 67 | 0.0896 | 0.1703 | 1.4c | 8.3% | −51.5% |
| 0.20-0.25 | 198 | 0.1667 | 0.2274 | 2.0c | 8.8% | −32.6% |
| 0.25-0.30 | 166 | 0.2831 | 0.2706 | 2.0c | 7.4% | −2.6% |

The catastrophic tail is the ask < 0.20 region (n = 104, ROI ≈ −65%); it is a longshot-pricing
failure amplified by the fee, not a large claimed edge.

### 2.2 By edge magnitude

| Platt edge | n | ROI |
|---|---:|---:|
| +0-2pp | 21 | −100% |
| +2-5pp | 447 | −23.2% |
| +5-10pp | 0 | — |
| >10pp | 0 | — |

**There is no extreme-edge bucket** in the GH-013 selection: the largest apparent edge is 2.16pp.
The hypothesis that ">8% apparent edge = stale book" cannot be the explanation of *this* blow-up.
(The production model `f_p_model` tells a different story, §4.)

### 2.2b Production-model edge on the same legs

`f_p_model − ask` on the 468: mean **+35.4pp**, 99.8% above `ask + fee`, and all 467 with a model
value fall in the >10pp bucket (ROI −24.5%). So by the production model these *are* extreme apparent
edges, and they are exactly the legs that lose. This is the classic "model thinks Kalshi is
massively cheap" trap.

### 2.3 Other structure

| Slice | n | Hit | Mean ask | ROI |
|---|---:|---:|---:|---:|
| NO side | 310 | 0.1645 | 0.2236 | −32.0% |
| YES side | 158 | 0.2215 | 0.2278 | −10.1% |
| spread | 364 | 0.1896 | 0.2233 | −21.5% |
| total | 69 | 0.1884 | 0.2478 | −29.5% |
| moneyline/game | 34 | 0.1176 | 0.2029 | −46.5% |

Alt-line distance (how far from the main line) is a strong illiquidity gradient:
0-3 → +6.8% (n = 72), 3-7 → −13.3% (n = 105), 7-12 → −26.7% (n = 197), 12-20 → **−81.5%** (n = 59),
>20 → −100% (n = 1). The NO side and moneyline legs are the worst.

## 3. Exact loss decomposition (467 legs joined to bid/ask)

The post-fee ROI decomposes exactly (`identity_check = −0.24469`):

| Term | Value |
|---|---:|
| Calibration: `mean(hit − mid)` / `mean(ask+fee)` | **−10.41pp** |
| Half-spread: `mean(mid − ask)` / `mean(ask+fee)` | **−6.52pp** |
| Fee: `−mean(fee)` / `mean(ask+fee)` | **−7.54pp** |
| **ROI post fee** | **−24.47pp** |

Supporting numbers: mean hit 0.1842, mean ask 0.2254, mean mid 0.2095, mean fee 1.84c, mean spread
3.18c. Gross ROI vs ask is −18.31%; ROI at mid with no fee is −12.11%.

So even a *zero-spread, zero-fee* entry at the ask loses 18.3%, and even at the true mid it loses
12.1%: the longshot is genuinely overpriced, and costs roughly double the loss. A maker-fee
sensitivity (hypothetical resting fills, `ceil(0.0175·p·(1−p)·100)/100`) only moves the baseline from
−24.50% to −21.81%: the fee is real but not the whole story.

## 4. Extreme model edge hypothesis (f_p_model)

Full forward panel (58,179 minus missing model values):

| f_p_model edge | n | Hit | Mean ask | ROI |
|---|---:|---:|---:|---:|
| ≤0 | 33,449 | 0.8277 | 0.8454 | −3.65% |
| 0-2pp | 6,453 | 0.7978 | 0.8059 | −2.79% |
| 2-5pp | 4,999 | 0.7339 | 0.7401 | −2.95% |
| 5-10pp | 5,139 | 0.6447 | 0.6554 | −4.31% |
| 10-20pp | 5,102 | 0.5508 | 0.5542 | −4.04% |
| >20pp | 2,807 | 0.3983 | 0.4166 | **−8.71%** |

Extreme model edges are worse, but only modestly: >10pp vs ≤2pp ΔROI = −1.9pp, date CI
[−5.7pp, +2.3pp], p = 0.805 (BH q = 1.0). Spearman(`f_p_model edge`, spread) = **−0.325** and
Spearman(edge, lag) = −0.003: extreme model edges occur on *tighter* spreads and with normal lag, so
they are not stale/wide-quote artifacts either. They are model overconfidence at low prices.

## 5. Spread and quote freshness

Join coverage: 467/468 legs matched in `ncaab_legs.parquet` (ask agreement at machine precision),
spread available for 467, quote lag for 99 (Dec-2026 only; lag is not recorded for the November
panel, a data limitation).

### 5.1 Spread gradient inside the 468

| Spread | n | Hit | Mean ask | ROI |
|---|---:|---:|---:|---:|
| 1c | 205 | 0.2195 | 0.2393 | −15.1% |
| 2c | 91 | 0.1868 | 0.2292 | −24.6% |
| 3-4c | 97 | 0.1546 | 0.2113 | −32.5% |
| 5-6c | 25 | 0.0800 | 0.1828 | −59.4% |
| >6c | 49 | 0.1429 | 0.2100 | −37.3% |

Tight (≤2c) minus wide (>2c) ΔROI = **+19.4pp**, date CI [−6.0pp, +52.6pp], p = 0.062, BH q = 0.322.

### 5.2 Full NCAAB forward panel: hit-rate minus ask by spread

| Spread | ask ≤ 0.80 (n) | gap | ask > 0.80 (n) | gap |
|---|---:|---:|---:|---:|
| ≤2c | 22,707 | −0.44pp | 9,485 | −0.99pp |
| 3-4c | 2,410 | −1.65pp | 7,981 | −1.78pp |
| 5-6c | 393 | −3.23pp | 3,486 | −2.82pp |
| 7-10c | 199 | −6.07pp | 1,656 | −2.77pp |
| >10c | 252 | −7.82pp | 1,566 | −8.62pp |

Wider spread monotonically predicts a larger shortfall of realized hit rate below the ask. For the
high-price half the mean gap is −2.13pp (date CI [−2.97pp, −1.41pp], p ≤ 0.001, BH q = 0.0093):
real asks are systematically above realized outcomes, more so when the spread is wide.

### 5.3 Quote lag

| Lag (min) | n | ROI |
|---|---:|---:|
| ≤5 | 28 | −13.4% |
| 5-10 | 45 | −30.8% |
| 30-60 | 15 | −0.5% |
| 60-240 | 9 | −100% |
| >240 | 2 | +92.3% |

Non-monotone with tiny cells: **no evidence** that quote age drives the blow-up. Lag is unmeasurable
for 369 of the 468 legs (all November); among the 99 measured legs the ≤60 min gate keeps 88 and its
ROI (−20.0%) is not better than the 11 stale legs. The freshness component of the filter is
therefore inert.

## 6. Anti-trap filter

Forward rules on the 468 (ROI with date CI; Δ vs baseline with its own date CI and p):

| Rule | Definition | n | ROI | ΔROI vs base | Δ CI | Δ p | BH q(Δ) |
|---|---|---:|---:|---:|---|---:|---:|
| R0 | baseline | 468 | −24.50% | — | — | — | — |
| R1 | edge ≤ 5pp | 468 | −24.50% | 0.0pp | [0, 0] | 0.868 | 1.0 |
| R2 | spread ≤ 2c | 296 | −17.95% | +6.6pp | [−2.3, +14.1] | 0.073 | 0.345 |
| R3 | lag ≤ 60 min | 88 | −20.04% | +4.5pp | [−17.7, +38.9] | 0.364 | 1.0 |
| R4 | model agrees | 467 | −24.47% | +0.03pp | [0.0, +0.1] | 0.305 | 1.0 |
| R5 | ask ≥ 0.25 | 207 | −10.64% | +13.9pp | [−0.5, +27.9] | 0.032 | 0.208 |
| R6 | ask ≥ 0.25 & spread ≤ 2c | 159 | −9.87% | +14.6pp | [−3.7, +32.4] | 0.060 | 0.322 |
| R7 | R6 & YES | 71 | −6.68% | +17.8pp | [−16.6, +52.0] | 0.160 | 0.640 |
| R8 | alt_dist ≤ 7 | 177 | −5.17% | **+19.3pp** | **[+1.2, +38.9]** | **0.017** | **0.221** |
| R9 | pre-registered filter | 79 | −21.65% | +2.9pp | [−20.7, +32.8] | 0.409 | 1.0 |

Findings:
- The **edge cap binds nothing** (all 468 edges are below 5pp) and **agreement binds nothing**
  (the model agrees on 99.8%). The two components motivated by the extreme-edge hypothesis are inert.
- The **spread cap** and the **price floor** carry all of the improvement; neither alone, nor
  combined, certifies a positive ROI.
- The pre-registered 4-part filter reduces the loss by only 2.9pp.

The floor × spread sensitivity grid (35 cells, every cell counted in the multiplicity family) tops
out at floor 0.27 / cap 1c: n = 65, ROI **+4.49%**, date CI [−31.8%, +45.5%], BH q = 1.0;
floor 0.25 / cap 1c: n = 114, ROI +1.07%, CI [−25.4%, +33.2%], q = 1.0. These are the only positive
point estimates and they are not distinguishable from zero.

### 6.1 Historical stress panels F1/F2

| Fold | Baseline n / ROI | ask ≥ 0.25 | cross-book agree | 0.25 + xbook |
|---|---|---|---|---|
| F1 | 7,990 / −20.24% | 6,106 / −16.18% (Δ+4.07pp, CI [+2.79,+5.35], q=0.0093) | 1,290 / −6.83% (Δ+13.42pp, CI [+4.96,+21.24], q=0.0093) | 1,111 / −4.28% (Δ+15.97pp, CI [+7.18,+23.96], q=0.0093) |
| F2 | 2,923 / −29.78% | 1,070 / −17.26% (Δ+12.52pp, CI [+6.09,+18.23], q=0.0093) | 210 / −28.41% (Δ+1.37pp, q=1.0) | 103 / −17.40% (Δ+12.38pp, q=0.638) |

The same trap recurs in both historical folds (baseline −20.2% and −29.8%); the price floor is a
significant *improvement* in both, cross-book agreement helps significantly in F1 only, and **no
historical cell turns positive**. Model agreement does not help (F1 −20.8%, F2 −35.9%).

### 6.2 Chronological F3 check (early → late, zero gid overlap)

Early (≤ 2026-11-20, n = 334): ROI −27.1%. Late (> 2026-11-20, n = 134): −18.5%.
Fixing a price floor on early by ROI selects 0.27 (early ROI at 0.27 = −3.0%); applied unchanged to
late it gives n = 47, ROI **+7.9%**, date CI [−31.9%, +54.8%], Δ vs late baseline +26.4pp,
CI [−7.6pp, +65.2pp], p = 0.063, BH q = 0.321. Suggestive, not significant.

## 7. Multiplicity

91 tests total (all forward rules and deltas, the 35-cell grid, F1/F2 rules and deltas, F3 split,
NCAAB calibration gradients, model-edge gradients, secondary panels).
BH q ≤ 0.05: **6**; Holm p ≤ 0.05: **0**; min BH q = 0.0152; min Holm p = 0.0909.

The 6 BH-significant results are: NCAAB high-price overpricing (q = 0.0093); F1 and F2 price-floor
improvements (q = 0.0093); F1 cross-book agreement improvement (q = 0.0093); F1 price+xbook
improvement (q = 0.0093); and the secondary Dec-2026 threes panel positive ROI (q = 0.0093). None is
a certified positive-ROI anti-trap rule on the forward parlay panel. The harness-native
`frozen_evaluator.py multiplicity --study-id FBQ-238` over the 3 logged frozen variants agrees:
BH q = 0.996, no variant significant.

## 8. Secondary real-ask panels (Dec-2026)

| Panel | n | ROI | Notes |
|---|---:|---:|---|
| fbq030 NBA props | 7,146 | −3.20% | hit below ask in every band ≥ 0.7 |
| threep threes props | 322 | **+3.45%** | date CI [+1.51%, +6.07%], gid CI [−0.31%, +6.71%]; 8 dates, q = 0.0093 |
| threep model-positive-edge | 123 | +2.98% | date CI [−0.73%, +6.96%], p = 0.086 |
| fbq024 NBA props | 7,160 | −3.23% | model-positive-edge subset (n = 2,079) −1.48% |

The threes panel is the only positive real-ask cell, but it is a different market, 8 dates, and not
game-cluster robust. Injury-status cells in fbq024 are too small to test (Questionable n = 14,
Out n = 2), although both hit far below ask (0.43/0.50 vs 0.84/0.92).

## 9. Gate and verdict

| Gate | Requirement | Result |
|---|---|---|
| DEPLOYABLE FIX | pre-registered filter improves ROI >15pp, date CI > 0, BH q ≤ 0.05 | +2.9pp, CI [−20.7,+32.8], q = 1.0 → **fail** |
| EDGE | filtered real-ask ROI strictly positive (certified) | −21.65%; best grid cell +4.5% but CI spans 0 and q = 1.0 → **fail** |

**Verdict: NO EDGE.** The literal best point estimates can be pushed to ≈ 0 to +4.5% by combining a
price floor with a 1c spread cap, but no cell is statistically distinguishable from zero after
correcting for the 91 tests.

**Why it missed:** the hypothesized culprits (extreme edge, stale quotes, cross-book disagreement)
are absent or inert in the 468; the trap is a low-price NCAAB longshot band where the taker fee
(7-15% of price), the half-spread and a −4pp calibration shortfall together exceed a 2pp apparent
edge. The available panel cannot see bid/ask for November legs or any second book for the forward
window, so cross-book agreement cannot be measured exactly where it matters.

**Next hypothesis:** test a *relative* cost-aware edge (`p − ask > fee + half_spread + margin`) on
real asks with recorded bid/ask for the full window, and a NCAAB-specific calibration map; fade the
trap (buy the complementary side) on the sub-0.20 longshot tail where realized hit rate is 0-9%.

## 10. Limitations

- Forward `fair` equals `ask` for 99.1% of rows, so the forward panel has no independent consensus
  price; "cross-book agreement" is only measurable in the historical folds.
- Bid/ask spread comes from the derived `ncaab_legs.parquet` (same Kalshi tracker); quote lag is
  recorded only for Dec-2026 NCAAB legs (99 of 468).
- Historical `ask` is a Kalshi proxy price: F1/F2 can show mechanism but can never certify EDGE.
- The 468 is small (307 games, 41 dates); rule-level CIs are correspondingly wide.
- The threep panel is a different market and a short window; its positive ROI is not an anti-trap
  result.

## 11. Artifacts

- `research/freebuff_runs/fbq238_real_ask_trap_forensics.py` (deterministic, seed 20261222)
- `research/freebuff_runs/fbq238_real_ask_trap_forensics.json` (all tables, CIs, 91 tests with BH/Holm)
- `research/freebuff_runs/fbq238_work/eval/fbq238_V_BASE_POSEDGE_preds.csv` and `research/freebuff_runs/fbq238_work/eval/fbq238_V_BASE_POSEDGE_eval.json`
- `research/freebuff_runs/fbq238_work/eval/fbq238_V_PREREG_TRAP_FILTER_preds.csv` and `research/freebuff_runs/fbq238_work/eval/fbq238_V_PREREG_TRAP_FILTER_eval.json`
- `research/freebuff_runs/fbq238_work/eval/fbq238_V_PRICE25_SPREAD2_preds.csv` and `research/freebuff_runs/fbq238_work/eval/fbq238_V_PRICE25_SPREAD2_eval.json`
- `research/freebuff_runs/fbq238_work/eval/fbq238_claims.json`
- Frozen evaluator: 3 variants, all rc = 0. Blind recompute on the reproduced 468: **PROMOTE_OK** (rc = 0).
- No SQLite opened; no writes to any database; Nov 28-29 excluded; zero gid overlap in F1/F2/F3;
  no bets, RFQs or live endpoints; no secrets read or written; raw intermediate dumps kept small.
