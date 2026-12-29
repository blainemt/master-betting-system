# FBQ-012 — Bankroll compounding frontier: $10 / $100 / $1,000 to $1M

**Date:** 2026-12-16  
**Priority:** 12  
**Status:** Research only. No database, live process, API, or bet was touched. All inputs were derived CSV/JSON/parquet files in `research/freebuff_runs/`.  
**Artifacts:** `fbq012_bankroll_compounding.py`, `fbq012_bankroll_compounding_frontier.json`, `fbq012_bankroll_compounding_frontier.md`, `fbq012_run.log`.

---

## 1. Verdict and confidence (read the counterarguments first)

**Verdict: NO VERIFIED COMPOUNDING EDGE.** Under the measured post-rule RFQ haircut and no unpriced correlation (`u = 1.0`), **no tested structure has positive expected log-growth at zero per-leg edge**. At measured broad out-of-sample (OOS) edges, no sizing rule reliably compounds a $10, $100, or $1,000 bankroll to <redacted>M in 365 slates.

**Confidence:** **High** that the fee/haircut arithmetic is correct and that broad measured OOS leg surfaces do not clear the break-even hurdles. **Low-to-moderate** on extrapolating the RFQ haircut to 40–70 leg tickets, because the post-rule sample is small (46 fills over 5 dates) and the log-linear fit explains only 38% of log-haircut variance. **Low-to-moderate** on the Dabble 500x scale assumption (`scale = 0.05`) and on assuming a fixed correlation uplift.

### Counterarguments to the no-edge verdict

1. **Correlation is the strongest escape hatch.** The simulation assumes true ticket probability `q = min(1, u * p_leg^n)` with independent legs otherwise. If `u = 1.30` is real for 2-leg tickets at **zero** per-leg edge, `short_2` under full Kelly from $100 has `g = +0.0151` per slate, ruin 0.9%, 92.1% reach 10x, 71.4% reach 100x, and **18.0% reach $1M** in 365 slates (42.5% from $1,000). At `u = 1.15`, full Kelly gives `g = +0.00257`, 24.9% reach 10x, 0% reach $1M. This means a genuine mispriced same-game 2-leg dependence could compound without any single-leg edge. Recent repo work makes this testable, not proven: FBQ-013 found NBA/NFL same-player pair dependence `J ≈ 1.46–1.57` with conditional OOS ROI, and RFQ break-even haircuts 0.72–0.83 for 2-leg cores; FBQ-009's `HYBRID_2G` 25x was the only positive slice and did not survive Holm. The simulation shows the **required** uplift: 1.95x for 40-leg 500x and 2.24x for 70-leg 1000x at zero edge; 2-leg breaks even with `u = 1.30` even at `-5.93pp` per-leg edge. None of the longshot structures had positive `g` at zero edge for any tested uplift.

2. **Haircut uncertainty changes the hurdle by more than 1pp/leg.** If RFQ haircuts were zero (`h = 1.0`), the break-even edge falls to **+0.09 to +0.15pp/leg** for the longshot structures instead of +1.05 to +1.44pp/leg. That would be close enough to zero that slight model edge could matter. But this is a counterfactual: the observed post-rule all-in fill/fair median is 0.7224 (date-cluster 95% CI [0.6233, 0.9338]) and the Dec 1–16 median is 0.6397 [0.5735, 0.7992]. Even the lower observed haircuts require positive OOS edge, while every broad measured selected-leg surface is at or below zero edge after fees. The post-rule log-linear extrapolation to 40–70 legs is itself fragile: only 25 post fills are in the 40–70 leg bucket, 4 are above 70 legs, and the 70–200 leg bucket median prefee haircut is 0.183 at median posted multiple 3,499x.

3. **A path to $1M exists if the edge is much larger than measured.** At **+5pp/leg**, full Kelly from $100 reaches $1M in 98.2% of paths for 70-leg 1000x (ruin 0.8%), 23.5% for 40-leg 500x (ruin 0.4%), and 6.4% for the single (ruin 0.5%). At **+3pp/leg**, 70-leg 1000x full Kelly reaches $1M in 2.1% (ruin 0%), but 40-leg 500x reaches $1M in 0%, `short_2` in 0%, and the single in 0%. At **+2pp/leg**, the maximum $1M probability across all structures and sizing rules from $100 is 0.04% (`short_2` bold-play, `g < 0`). The arithmetic frontier is real; the measured OOS edges are not near the required levels. These high-edge cells also assume the edge is known exactly. Under real parameter uncertainty, full Kelly sharply increases ruin and drawdown risk.

4. **A few narrow calibration slices survive multiplicity.** Two NBA `NO miss0` slices and one `THREEP real NCAAB alt` slice survive BH/Holm (Section 3). They are selected leg subsets with small samples, not full-ticket OOS results, and date-clustered CIs could not be recomputed from the supplied aggregate files. The broad NBA surface is only +0.41pp gross edge and **-0.91% fee-adjusted ROI**; broad NCAAB is -0.59pp and -2.14% ROI. Treat the survivors as candidates for forward testing, not as a deployable edge.

5. **Simulation assumptions are favorable in several ways.** Slates are independent, legs are independent within a ticket except for the explicit uplift, edge is constant over 365 slates, stakes are fractional (no $1 minimum), there are no stake/payout limits, no quote availability constraints, and no bankroll impact on fills. The $10 bankroll is especially fragile: the ruin threshold `< $1` is a 10% drawdown from $10 versus 1% from $100, so aggressive sizing ruins far more often. Real $1 minimum tickets make fractional Kelly at $10 infeasible. Dabble uses a payout table scaled to an observed 500x adjusted slip (`scale = 0.05`); the parent study warns that app partial-tier multipliers are unverified.

---

## 2. Data, splits, and validation discipline

### Inputs used (all read-only derived files)

- `rfq_fills.csv` and `rfq_study_results.json` — empirical RFQ fills and haircut study.
- `corr_rfq_results.json` — parent concentration analysis (descriptive context only).
- `dabble_hedge_ev_results.json` — Dabble 16-leg payout table and parent break-evens.
- `ncaab_legs.parquet` and `ncaab_eval_results.json` — NCAAB forward calibration.
- `fs_nba_forward.csv` — NBA forward OOS aggregate (stored in percent units).
- `fs_gbdt_nhl_legs.csv` — NHL walk-forward and 2026-27 aggregate results.
- `threep_results.json` — 3PM/alt NCAAB real forward slice.

### Exclusions and OOS rules

- **Nov 28–29, 2026 outcomes were excluded** from every fit and metric. The RFQ cohort is Dec 1–16, 2026 only, and excludes all November legacy rows.
- `fs_parlay_scored_ncaab.parquet` and `fs_parlay_scored_nhl.parquet` were **not used** for edge calibration: they contain both YES and NO sides of each market, which forces hit rate to 50% and measures only vig/fee. Historical OOS evidence instead comes from `fs_gbdt_nhl_legs.csv`, `fs_nba_forward.csv`, `ncaab_legs.parquet`, and parent study results.
- No calibration surface was refit on its held-out season. NCAAB and NBA forward surfaces are already seasonal/forward OOS; RFQ haircut is estimated on the Dec 1–16 post-rule fills and compared with pre-rule and all-December fits.
- **Uncertainty:** 400-replicate cluster bootstrap for edge/ROI (clusters = `game_id` and `date_str`), 1,000-replicate date bootstrap for RFQ medians, and 300-replicate date bootstrap for log-linear haircut prediction intervals. Multiplicity uses Benjamini–Hochberg q-values and Holm-adjusted p-values over 18 calibration slices.
- **Monte Carlo:** 10,000 paths × 365 slates, seed `20261216`, 13 structures × 8 edges × 3 uplifts × 3 bankrolls × 5 sizing rules = 4,680 cells. `g` is mean terminal log change divided by 365 slates; paths stop if wealth falls below $1. Ruin and reach probabilities use 10,000-path binomial standard errors. Zero-edge simulation viability tests apply BH across the 13 structures.

---

## 3. Out-of-sample calibration surfaces

All edges are `hit - mean ask` in percentage points. Fee-adjusted ROI uses `(y - a - 0.07*a*(1-a)) / (a + 0.07*a*(1-a))` at the leg level. Date-clustered CIs for NBA and NHL are **not available** in the supplied aggregate files; that is a gap, not a pass.

| Slice | n | Game CI (edge pp) | Date CI (edge pp) | Hit | Mean ask | Edge pp | Fee ROI | ROI game CI | BH q | Holm p |
|---|---:|---|---|---:|---:|---:|---:|---|---:|---:|
| NCAAB FWD all | 15,593 | [-1.72, +0.60] | [-1.63, +0.34] | 0.7534 | 0.7594 | -0.59 | -2.14% | [-3.61, -0.59] | 0.997 | 1.000 |
| NCAAB FWD ask <0.80 | 7,879 | [-1.38, +1.94] | [-1.61, +1.90] | 0.6120 | 0.6100 | +0.20 | -2.16% | [-4.69, +0.62] | 0.977 | 1.000 |
| NCAAB FWD ask 0.80–0.85 | 1,198 | [-4.40, +0.56] | [-4.98, +0.05] | 0.8022 | 0.8214 | -1.93 | -3.55% | [-6.51, -0.56] | 0.997 | 1.000 |
| NCAAB FWD ask 0.85–0.90 | 1,708 | [-3.64, -0.00] | [-3.37, -0.14] | 0.8513 | 0.8700 | -1.87 | -3.03% | [-5.04, -0.90] | 0.997 | 1.000 |
| NCAAB FWD ask 0.90–0.95 | 2,205 | [-2.09, +0.49] | [-1.67, +0.64] | 0.9138 | 0.9218 | -0.80 | -1.41% | [-2.79, -0.02] | 0.997 | 1.000 |
| NCAAB FWD ask ≥0.95 | 2,603 | [-2.41, -0.33] | [-2.71, -0.55] | 0.9589 | 0.9727 | -1.38 | -1.60% | [-2.66, -0.53] | 0.997 | 1.000 |
| NCAAB FWD p≥0.90 | 3,840 | [-2.54, +0.15] | [-2.33, -0.05] | 0.9211 | 0.9338 | -1.27 | -1.78% | [-3.13, -0.27] | 0.997 | 1.000 |
| NBA FWD ask all | 1,118 | [-1.48, +2.11] | n/a | 86.31% | 85.91% | +0.41 | -0.91% | [-3.10, +1.08] | 0.977 | 1.000 |
| NBA FWD ask ≥90 all | 477 | [-2.27, +1.95] | n/a | 92.03% | 92.06% | -0.02 | -1.10% | [-3.51, +1.02] | 0.997 | 1.000 |
| NBA FWD `NO miss0` | 105 | [+2.79, +8.77] | n/a | 96.19% | 90.29% | +5.90 | +5.32% | [+1.88, +8.48] | 0.0023 | 0.0023 |
| NBA FWD `NO z≥1.5 miss0` | 100 | [+2.12, +8.45] | n/a | 96.00% | 90.45% | +5.55 | +4.93% | [+1.17, +8.14] | 0.0038 | 0.0073 |
| THREEP real NCAAB alt | 322 | [+1.54, +6.84] | n/a | 0.9099 | 0.8680 | +4.19 | +4.13% | [+1.03, +7.22] | 0.0059 | 0.0157 |

Notes:
- NCAAB rows use 524–538 games across 16 dates for aggregate/tail slices; `p≥0.90` has 3,840 legs over 524 games.
- NBA has 51 games for the all-leg slice and 38–39 games for the `NO miss0` slices. These are the only positive BH/Holm survivors. The `YES` versions of the same filters are negative (`miss0 YES` -2.36pp), and the broad NBA surface is negative after fees.
- THREEP is 322 NCAAB alt legs over 50 games. It is a real forward slice but much narrower than the broad NCAAB surface.
- NHL 2026-27 forward aggregate (`fs_gbdt_nhl_legs.csv`, baseline logistic, four task/side cells): `n = 223–970`, edge versus ask **-1.44 to -4.45pp**, fee ROI **-6.39% to -16.62%**. Three of four lower ROI CIs exclude zero; `contracts_sog over` has ROI CI [-21.72, +1.62]. No game/date cluster CI is stored in this aggregate file.
- **Multiplicity result (18 slices):** positive-edge BH/Holm survivors are exactly `NBA_FWD_ask_miss0_no`, `NBA_FWD_ask_z_ge1.5_miss0_no`, and `THREEP_real_NCAAB_alt`; negative-edge BH survivors: 0. The broad NCAAB negative edges are economically important but do not survive the 18-slice correction as statistically negative.

---

## 4. RFQ haircut model and ticket structures

### 4.1 Definitions

For a ticket with `n` legs at average ask `a` and posted multiple `M_posted`:

- Product of leg asks = fair ticket price before fee/haircut: `c0 = a^n = 1 / M_posted`.
- Ticket-level Kalshi fee per $1 of payout: `fee = 0.07 * c0 * (1 - c0)`.
- `h_pre = fill_fair_a_prefee` (prefee execution multiple / posted multiple). This is the pure RFQ haircut.
- Effective payout multiple after haircut and fee: `M_eff = h_pre / (c0 + fee)`.
- Effective cost per $1 payout: `1 / M_eff = (c0 + fee) / h_pre`.
- All-in fill/fair equivalent: `h_pre / (1 + 0.07 * (1 - c0))`.

The central post-rule surface fits `ln(h_pre) = β0 + β1 ln(n_legs) + β2 ln(M_posted)` by OLS on credible Dec 1–16 fills, predicts `h_pre` for each structure, and caps at 1.0 (a negative haircut is not assumed). December-all and pre-rule fits are sensitivities. For the single leg, fee is `0.07*0.90*0.10 = 0.0063` per $1 of payout and there is no RFQ haircut (`h = 1`).

### 4.2 RFQ empirical haircut results

| Cohort | n | Dates | Median all-in fill/fair [date CI] | Median prefee fill/fair [date CI] |
|---|---:|---:|---|---|
| Dec 1–16 all credible | 123 | 10 | 0.6397 [0.5735, 0.7992] | 0.6842 [0.6082, 0.8752] |
| Pre-rule only | 77 | — | 0.5891 [0.5303, 0.6926] | 0.6300 [0.5664, 0.7407] |
| Post-rule only | 46 | 5 | 0.7224 [0.6233, 0.9338] | 0.7705 [0.6698, 1.0130] |

Log-linear prefee fits:

| Cohort | n | R² | β0 | β1 (ln legs) | β2 (ln posted multiple) |
|---|---:|---:|---:|---:|---:|
| Post-rule | 46 | 0.379 | +0.6393 | -0.0182 | -0.1884 |
| Dec all | 123 | 0.357 | +0.5150 | -0.0172 | -0.1794 |
| Pre-rule | 77 | 0.355 | +0.6196 | -0.1014 | -0.1567 |

Post-rule date-cluster bootstrap coefficient CIs: intercept [-0.716, +2.338], ln legs [-0.546, +0.618], ln posted multiple [-0.444, -0.034]. Dec-all: intercept [-0.236, +1.383], ln legs [-0.271, +0.199], ln posted multiple [-0.248, -0.099]. **Posted multiple is the only coefficient whose 95% CI excludes zero.** Leg count is not robustly identified, which is why the `n_legs` extrapolation must be treated as low confidence.

Post-rule prefee median by leg bucket: 5–10 legs 1.076 (n=1), 10–15 legs 0.995 (n=1), 15–25 legs 0.999 (n=5), 25–40 legs 0.784 (n=10), 40–70 legs 0.672 (n=25), 70–200 legs 0.183 (n=4, median posted multiple 3,499x). The short-ticket post cells are effectively unobserved; the model predicts ≥1.0 prefee fill/fair for 2–5 leg tickets, which is capped at 1.0.

### 4.3 Structure haircuts and break-even hurdles

All break-even edges are per-leg true edge over ask (pp) needed for `E[wealth multiple] = 1` (`q * M_eff = 1`, with `q = min(1, u * (a + e)^n)`). Post-rule is central; `No RFQ` sets `h = 1.0`; "Needed corr" is the uplift `u` required at zero per-leg edge with the post-rule haircut.

| Structure | Legs | Posted M | Avg ask | h_post | h_dec | M_eff post | BE u=1 | BE u=1.15 | BE u=1.30 | BE no RFQ | Needed corr at e=0 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `single_1` | 1 | 1.11 | 0.9000 | 1.000 | 1.000 | 1.1 | **+0.63** | +0.63 | +0.63 | +0.63 | n/a |
| `short_2` | 2 | 3 | 0.5774 | 1.000 | 1.000 | 2.9 | **+1.33** | -2.65 | -5.93 | +1.33 | 1.05x |
| `short_3` | 3 | 6 | 0.5503 | 1.000 | 1.000 | 5.7 | **+1.05** | -1.50 | -3.65 | +1.05 | 1.06x |
| `short_5` | 5 | 20 | 0.5493 | 1.000 | 0.951 | 18.8 | **+0.71** | -0.82 | -2.13 | +0.71 | 1.07x |
| `medium_10` | 10 | 50 | 0.6762 | 0.870 | 0.797 | 40.7 | **+1.41** | +0.45 | -0.38 | +0.45 | 1.23x |
| `medium_15` | 15 | 100 | 0.7356 | 0.758 | 0.699 | 70.9 | **+1.71** | +1.01 | +0.40 | +0.33 | 1.41x |
| `medium_25` | 25 | 250 | 0.8018 | 0.632 | 0.588 | 147.6 | **+1.71** | +1.25 | +0.85 | +0.22 | 1.69x |
| `long_40_250x` | 40 | 250 | 0.8711 | 0.626 | 0.583 | 146.4 | **+1.17** | +0.87 | +0.60 | +0.15 | 1.71x |
| `long_40_500x` | 40 | 500 | 0.8561 | 0.550 | 0.515 | 256.8 | **+1.44** | +1.13 | +0.87 | +0.14 | 1.95x |
| `long_50_500x` | 50 | 500 | 0.8831 | 0.547 | 0.513 | 255.8 | **+1.19** | +0.94 | +0.72 | +0.12 | 1.95x |
| `long_60_750x` | 60 | 750 | 0.8955 | 0.505 | 0.476 | 354.3 | **+1.13** | +0.92 | +0.73 | +0.10 | 2.12x |
| `long_70_1000x` | 70 | 1000 | 0.9060 | 0.477 | 0.451 | 446.2 | **+1.05** | +0.87 | +0.71 | +0.09 | 2.24x |

Dabble 16-leg Hedge (fee 0, payout table scaled to 500x, base leg hit rate `p = 0.635`):

| Model | Break-even p | Edge vs base 0.635 | Note |
|---|---:|---:|---|
| `u=1.00` | 0.6647 | **+2.97pp** | EV at base p = 0.5226 per $1 |
| `u=1.15` | 0.6593 | +2.43pp | one-factor Gaussian copula matching 16/16 uplift |
| `u=1.30` | 0.6546 | +1.96pp | same |

Parent scaling reference: break-even p is 0.5292 at full 10,000x table, 0.5454 at 0.7 scale, and 0.6647 at observed 0.05 scale (500x). The observed-scale Dabble structure is much harder than the full-table break-even.

### 4.4 Concrete research hurdles

- **40-leg 500x:** needs **+1.44pp/leg** at `u = 1.0` (+1.13pp at 1.15x, +0.87pp at 1.30x), or **1.95x unpriced correlation** at zero per-leg edge. With December-all haircut (`h = 0.515`) it needs +1.58pp/leg; with no RFQ haircut it needs +0.14pp/leg. The broad measured OOS surfaces are NCAAB -0.59pp and NBA +0.41pp gross (-0.91% fee ROI). Neither clears the hurdle.
- **70-leg 1000x:** needs **+1.05pp/leg** at `u = 1.0` (+0.87pp at 1.15x, +0.71pp at 1.30x), or **2.24x correlation** at zero edge. With December-all haircut: +1.13pp/leg; with no RFQ haircut: +0.09pp/leg. Broad OOS edges again fall short.
- **Single:** needs **+0.63pp/leg** to cover its own fee. NBA's +0.41pp gross is short and becomes -0.91% fee-adjusted ROI. NCAAB is -0.59pp.
- **Short 2-leg:** needs +1.33pp/leg at `u = 1.0`, but under 1.30x correlation the break-even edge is -5.93pp. This is a pure dependence play, not a per-leg edge play.
- **Dabble 500x:** needs base p 66.47% (+2.97pp over 63.5%) at independence, or 65.46% (+1.96pp) under 1.30x uplift. At base p the expected payout multiple is 0.52x stake.

---

## 5. Monte Carlo compounding results

All tables below are 10,000 paths × 365 slates. `g` is expected log-growth per slate. "Reach" is the maximum path probability over the 365 slates. Ruin is wealth `< $1` (betting stops). `r10/r100/r1k/r1m` are reach 10x, 100x, 1,000x, and $1M.

### 5.1 Zero edge and negative edge: no structure compounds at `u = 1.0`

Flat $1, $100 start, `u = 1.0`:

| Structure | g at e=0 | Ruin e=0 | r10 e=0 | g at e=-1pp | Ruin e=-1pp |
|---|---:|---:|---:|---:|---:|
| `single_1` | -0.000079 | 0.0% | 0.0% | -0.000196 | 0.0% |
| `short_2` | -0.000645 | 0.1% | 0.0% | -0.001155 | 0.4% |
| `short_3` | -0.001388 | 3.6% | 0.0% | -0.002736 | 8.4% |
| `short_5` | -0.004760 | 27.7% | 0.0% | -0.007212 | 40.6% |
| `medium_10` | -0.010452 | 59.0% | 0.0% | -0.012969 | 71.9% |
| `medium_15` | -0.014097 | 72.9% | 0.0% | -0.016372 | 82.6% |
| `medium_25` | -0.019010 | 81.8% | 0.0% | -0.020974 | 88.8% |
| `long_40_250x` | -0.019254 | 81.8% | 0.0% | -0.021892 | 91.4% |
| `long_40_500x` | -0.021799 | 92.0% | 0.1% | -0.023257 | 96.4% |
| `long_50_500x` | -0.021815 | 92.0% | 0.1% | -0.023500 | 97.1% |
| `long_60_750x` | -0.021985 | 87.8% | 0.1% | -0.023581 | 93.6% |
| `long_70_1000x` | -0.022648 | 90.7% | 0.4% | -0.024005 | 95.5% |
| `dabble16_hedge_500x` | -0.013700 | 92.3% | 0.4% | -0.014078 | 94.0% |

At zero edge, all Kelly fractions are zero by `f* = max(0, (q*M - 1)/(M - 1))`, so `g = 0`, ruin 0%, and all reaches 0%. Bold-play (fixed 25% bankroll) has negative EV and negative `g` for every structure at zero or negative edge. **No cell at edge ≤ 0 with `u = 1.0` has positive `g`.** Across the full grid, 177 cells at edge ≤ 0 have positive `g`; all are `short_2`, `short_3`, `short_5`, or `medium_10` under `u = 1.15` or `1.30`. No longshot structure at any tested uplift and edge ≤ 0 has positive `g`. Zero-edge viability tests across 13 structures: **0 BH survivors**.

### 5.2 +2pp per leg at `u = 1.0`, $100 start

| Structure | Flat g | Flat ruin | Flat r10 | 1/4 Kelly g | 1/4 Kelly ruin | 1/4 Kelly r10 |
|---|---:|---:|---:|---:|---:|---:|
| `single_1` | +0.000141 | 0.0% | 0.0% | +0.000484 | 0.0% | 0.0% |
| `short_2` | +0.000132 | 0.0% | 0.0% | +0.000061 | 0.0% | 0.0% |
| `short_5` | -0.000791 | 9.3% | 0.0% | +0.000181 | 0.0% | 0.0% |
| `medium_10` | -0.004571 | 30.6% | 0.0% | +0.000042 | 0.0% | 0.0% |
| `medium_25` | -0.012664 | 58.7% | 0.2% | +0.000012 | 0.0% | 0.0% |
| `long_40_500x` | -0.015152 | 69.3% | 3.1% | +0.000067 | 0.0% | 0.0% |
| `long_70_1000x` | -0.014098 | 63.2% | 15.8% | +0.000475 | 0.0% | 0.0% |
| `dabble16_hedge_500x` | -0.012488 | 86.6% | 1.4% | 0.000000 | 0.0% | 0.0% |

At +2pp, 1/4 Kelly has positive `g` for most structures but the growth rates are tiny (`g ≤ 0.0005` per slate; about 0.5%–1.9% log growth over a year). **No structure reaches $1M with meaningful probability**: the maximum across all structures/sizings at +2pp is 0.04% (`short_2`, bold-play, with negative `g`). Flat $1 stakes lose `g` for most structures and ruin 31–92% of medium/long-shot paths (45–92% for longshots) because $100 cannot absorb the losing streaks. Full Kelly at 70-leg 1000x has `g = +0.000913`, 4.0% reach 10x, and 0% reach $1M.

### 5.3 +3pp per leg at `u = 1.0`, $100 start

| Structure | Sizing | g | Ruin | r10 | r100 | r1k | r1m |
|---|---|---:|---:|---:|---:|---:|---:|
| `single_1` | 1/4 Kelly | +0.001487 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| `single_1` | Full Kelly | +0.003592 | 0.1% | 38.4% | 1.82% | 0.0% | 0.0% |
| `short_2` | 1/4 Kelly | +0.000383 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| `short_2` | Full Kelly | +0.000870 | 0.0% | 1.4% | 0.0% | 0.0% | 0.0% |
| `short_2` | Bold 25% | -0.012667 | 97.7% | 15.4% | 2.87% | 0.55% | 0.17% |
| `short_5` | 1/4 Kelly | +0.000604 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| `short_5` | Full Kelly | +0.001332 | 0.0% | 6.6% | 0.03% | 0.0% | 0.0% |
| `medium_10` | 1/4 Kelly | +0.000350 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| `medium_10` | Full Kelly | +0.000759 | 0.0% | 1.5% | 0.0% | 0.0% | 0.0% |
| `long_40_500x` | 1/4 Kelly | +0.000817 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| `long_40_500x` | Full Kelly | +0.001598 | 0.0% | 12.1% | 0.23% | 0.01% | 0.0% |
| `long_70_1000x` | 1/4 Kelly | +0.004092 | 0.0% | 28.5% | 1.00% | 0.0% | 0.0% |
| `long_70_1000x` | 1/2 Kelly | +0.005893 | 0.0% | 50.4% | 13.78% | 1.08% | 0.06% |
| `long_70_1000x` | Full Kelly | +0.006889 | 0.0% | 59.6% | 29.42% | 7.84% | 2.10% |
| `long_70_1000x` | Bold 25% | -0.013341 | 100.0% | 9.5% | 2.34% | 0.67% | 0.16% |

At +3pp, the only structure with a non-trivial $1M probability is `long_70_1000x` under full Kelly (2.1% from $100), and that is still below a 1-in-40 path with zero ruin in the simulation. Quarter Kelly stays far from $1M. Bold-play (25% fixed) ruins all longshot paths and loses money in expectation despite occasional high-terminal paths.

### 5.4 High-edge frontier: +5pp per leg, `u = 1.0`, $100 start, full Kelly

| Structure | g | Ruin | r10 | r100 | r1k | r1m |
|---|---:|---:|---:|---:|---:|---:|
| `single_1` | +0.013327 | 0.5% | 91.6% | 65.6% | 31.6% | 6.4% |
| `short_2` | +0.004294 | 0.1% | 47.4% | 7.1% | 0.23% | 0.01% |
| `short_5` | +0.005077 | 0.0% | 53.3% | 13.2% | 1.31% | 0.08% |
| `medium_10` | +0.004602 | 0.0% | 49.0% | 10.4% | 1.18% | 0.12% |
| `long_40_500x` | +0.015740 | 0.4% | 88.0% | 66.5% | 44.1% | 23.5% |
| `long_70_1000x` | +0.086675 | 0.8% | 99.2% | 99.1% | 98.8% | 98.2% |
| `dabble16_hedge_500x` (1/4 Kelly) | +0.000189 | 0.0% | 0.2% | 0.0% | 0.0% | 0.0% |

The 70-leg 1000x structure becomes explosive at +5pp because a 70-fold product of a 5pp per-leg edge at a 0.906 ask multiplies `q*M_eff` by roughly 19x, giving a small Kelly fraction and a large log-growth rate. This is why the break-even hurdle matters: the same structure at +2pp has `g < 0.001` and 0% $1M reach, and at +3pp reaches $1M only 2.1% of the time. Dabble at +5pp relative to 63.5% (p=68.5%) still grows only very slowly because most paths finish below 13 hits and pay little.

### 5.5 Bankroll scaling ($10 vs $100 vs $1,000)

Proportional sizing is approximately scale-invariant in per-slate `g` and relative reaches once wealth is above the $1 threshold, but the absolute $1M target requires 100,000x from $10, 10,000x from $100, and 1,000x from $1,000. Examples at `u = 1.0`, full Kelly:

| Structure / edge | Start | g | Ruin | r10 | r100 | r1k | r1m |
|---|---|---:|---:|---:|---:|---:|---:|
| `long_70_1000x`, +3pp | $10 | +0.006836 | 5.0% | 59.6% | 29.4% | 7.84% | 0.30% |
| `long_70_1000x`, +3pp | $100 | +0.006889 | 0.0% | 59.6% | 29.4% | 7.84% | 2.10% |
| `long_70_1000x`, +3pp | $1,000 | +0.006889 | 0.0% | 59.6% | 29.4% | 7.84% | 7.84% |
| `long_40_500x`, +5pp | $10 | +0.015120 | 8.8% | 85.3% | 65.6% | 43.7% | 10.8% |
| `long_40_500x`, +5pp | $100 | +0.015740 | 0.4% | 88.0% | 66.5% | 44.1% | 23.5% |
| `long_40_500x`, +5pp | $1,000 | +0.015747 | 0.0% | 88.0% | 66.5% | 44.1% | 44.1% |
| `single_1`, +5pp | $10 | +0.012731 | 7.0% | 89.2% | 65.1% | 31.4% | 0.66% |
| `single_1`, +5pp | $100 | +0.013327 | 0.5% | 91.6% | 65.6% | 31.6% | 6.41% |
| `single_1`, +5pp | $1,000 | +0.013361 | 0.0% | 91.6% | 65.6% | 31.6% | 31.6% |

The $10 bankroll is much more fragile: a path that stops at `< $1` has lost 90% of its starting bankroll, whereas from $100 it has lost 99% and from $1,000 99.9%. At realistic edges (+2pp or less), the $1M probability is 0% for all starting bankrolls and all practical sizings. The $10 start is not an advantage; it only adds operational risk unless the edge is large and sizing is conservative.

---

## 6. What worked, what failed, and next extrapolation hook

**What worked:**
- The exact fee/haircut accounting and break-even bisection are reproducible from `fbq012_bankroll_compounding.py` and the JSON; `M_eff`, cost, and BE edges reconcile analytically with the Monte Carlo.
- Post-rule RFQ medians show less severe haircuts than pre-rule fills (all-in median 0.722 vs 0.589), and the log-linear posted-multiple term is negative and date-cluster significant.
- The simulation confirms that break-even hurdles, not bankroll size, are the binding constraint: +1.05 to +1.71pp/leg for medium/long structures under post-rule haircuts, and 1.95–2.24x unpriced correlation at zero edge.
- Short 2-leg tickets are the only structure that can compound in the optimistic correlation sensitivity (`u = 1.30` at zero edge), which gives a concrete target for the same-game pair work.

**What failed:**
- No structure has positive `g` at edge ≤ 0 with `u = 1.0`; no longshot structure has positive `g` at edge ≤ 0 with any tested uplift.
- At +2pp/leg, all flat $1 longshot paths lose `g` and ruin 45–92% of $100 longshot paths; Kelly fractions are tiny and $1M probability is effectively zero.
- `bold_25` (25% fixed) is not a viable compounding rule for parlays: it produces high ruin and negative `g` even when the ticket has positive EV.
- Dabble at observed 500x scale needs p ≥ 0.6647 at independence (+2.97pp over 63.5%) or +1.96pp with 1.30x uplift; at the base p=0.635 its expected payout is only 0.52x stake.
- Narrow BH-positive calibration slices (`NBA NO miss0`, `THREEP real NCAAB alt`) are not broad enough to establish a ticket-level edge, and their date-cluster CIs are unavailable.

**Next extrapolation hook:** paper-trade the only plausible non-edge route: 2-leg same-game pairs with forward-tested dependence uplift and RFQ fill/fair at or above the parent break-even threshold (about 0.72–0.83 with fee), using pre-registered pair rules and strict forward dates. Require either (a) broad per-leg OOS edge ≥ +1.5pp (40-leg 500x hurdle) or ≥ +1.1pp (70-leg 1000x hurdle), or (b) a verified 2-leg correlation uplift ≥ 1.30x at RFQ haircut compatible with break-even, before sizing beyond flat minimum stakes. Also collect more post-rule RFQ fills in the 40–100 leg range to reduce haircut extrapolation uncertainty before any longshot test.

---

## 7. Confidence and limitations

- **High confidence:** fee arithmetic; the fact that no broad measured OOS selected-leg surface clears post-rule longshot hurdles; zero-edge non-viability at `u = 1.0`; the shape of bankroll ruin for flat $1 longshots from small accounts.
- **Moderate confidence:** magnitude of longshot haircuts at 40–70 legs. The log-linear model is extrapolated beyond the dense fill region, R² is about 0.38, and the post-rule sample is 46 fills over 5 dates. The observed 70–200 leg bucket median prefee haircut is 0.183, far below the model prediction 0.477 at 70 legs/1,000x, though that bucket has median posted multiple 3,499x.
- **Low-to-moderate confidence:** Dabble 500x payout scaling and partial-tier multipliers; correlation uplift realism at 1.15–1.30; whether narrow BH-positive NBA/THREEP slices persist out of sample.
- **Not modeled:** slate-to-slate correlation, bankroll feedback on execution, availability/quote rejection, max payout/stake caps, integer $1 ticket sizes, taxes, and the exact Kalshi combo fee for every leg mix beyond `0.07*c0*(1-c0)`.
- **Reproducibility:** rerun `python3 fbq012_bankroll_compounding.py` from `research/freebuff_runs/` (about 2 minutes single-threaded). The script writes the JSON and prints the summary tables. The earlier run wrote the JSON fully but crashed after writing during a `None` print for the single-leg `needed_corr`; that print was fixed afterward and does not change any numeric output. No script rerun was required to produce the values in this report, which come from the saved JSON.

---

## 8. Bottom line for sizing decisions

If Blaine wants a $1M path from a small bankroll, the simulator says the binding constraint is **edge per leg** (or verified same-game correlation), not stake sizing. Under the measured post-rule RFQ haircuts:
- Longshots need **+1.05 to +1.44pp/leg** at `u = 1.0` (or 1.95–2.24x unpriced correlation at zero edge). Measured broad OOS edges are negative or near zero after fees.
- Short 2-leg tickets need **+1.33pp/leg** at independence, but optimistic 1.30x correlation makes them positive even at negative per-leg edge. This is the one conditional compounding route worth a forward paper test.
- Sizing cannot repair a negative edge: flat $1 loses, bold 25% ruins, and Kelly correctly sets `f* = 0` when `q*M ≤ 1`. Full Kelly at high edge (+5pp) can reach $1M, but only in a regime no current broad OOS surface demonstrates, and full Kelly is fragile to edge-estimation error.

**Verdict: NO VERIFIED COMPOUNDING EDGE from current measured OOS surfaces.**
