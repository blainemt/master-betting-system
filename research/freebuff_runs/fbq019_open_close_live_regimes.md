# FBQ-019: Market timing regimes — open vs morning vs afternoon vs close vs live pricing efficiency

Date: 2026-12-16. Research only. `data/odds_hist.db` opened read-only via `file:...?mode=ro`; no other database, no recorder, no production model, no live venue API, no trading API. All new artifacts are in `research/freebuff_runs/`.

**Verdict: NO EDGE** — no pricing window (open / morning / afternoon / close / live) produces a fee-adjusted positive ROI whose 95% CI excludes zero, and no early-vs-close ROI improvement is deployable. Entering early is *worse*, not better: earliest-vs-close fee-ROI delta -0.60 pp [-0.87, -0.34] (date-clustered, BH q=0.0001) on 7,355 paired fixed-line legs, driven by prices that are simultaneously less accurate (Brier +0.0011 [+0.0005, +0.0017], q=0.0065) and not cheaper enough in vig to compensate.

## 1. Question and pre-registered verdict criteria

Is there a time-of-day/lead-time regime in Kalshi-style player-prop pricing where entering earlier (or later, or live) beats entering near kickoff/tip?

Criteria fixed before looking at results:

- **EDGE**: any pregame bucket fee-ROI CI > 0 with BH q ≤ 0.05 (family F0), or an early-vs-close ROI improvement whose CI > 0 with early ROI > 0.
- **DEPLOYABLE FIX**: early-vs-close fee-ROI Δ CI > 0 (game- and date-clustered), q ≤ 0.05, same sign in ≥ 2 seasons, early ROI ≤ 0; **or** closing-line value (CLV) ≥ 0.5 pp with q ≤ 0.05.
- **NO EDGE**: otherwise.

## 2. Data inventory

| Item | Value |
|---|---|
| Source | `data/odds_hist.db` (read-only): `events` 7,275 · `prop_lines` 689,912 · `ledger` · `runs` (20) |
| `game_lines` table | absent (off-limits DBs not opened) |
| Quote rows kept (valid prices, line not null) | 689,912 → per-sport event counts NBA 3,632 / NHL 2,633 / NFL 1,010 |
| Lead time (hours before commence) | p50 0.156 h (9.4 min), p95 6.07, p99 24.01; max 24.07; min -0.89 (live) |
| Outcome legs joined 100% | NBA `sharp_legs.parquet` 73,943 (real `p_model`) · NFL `fbq006_nfl_props_dataset.parquet` 41,038 · NHL 12,922 (name-mapped by replicating `fbq013_nhl_legs.py` name→pid map from `data/raw/nhl_box/*.json`) → 127,903 legs total |
| RFQ fills | `rfq_fills.csv` 165 rows (135 main + 29 holdout on 2026-11-28/29), `fill_fair_a` = fair/all-in |
| Bootstrap | 2,000 reps, game-clustered and date-clustered, seed 20261216 |

Buckets (lead hours): **open** ≥ 18h · **morn** 6–18h · **aft** 1–6h · **close** 0–1h (reference) · **live** post-commence.

### 2.1 Coverage is heavily concentrated near kickoff, and early quotes are season-concentrated

Distinct snapshot timestamps by bucket: open 216, morn 264, aft 51, close 1,441, live 14. Early-window rows are listing-time polls, not continuous streams.

Fixed-line paired coverage (legs / games / dates):

| sport | open | morn | aft | close | live |
|---|---|---|---|---|---|
| NBA | 913 / 77 / 77 | 1,770 / 95 / 95 | 749 / 21 / 16 | 73,381 / 1,285 / 471 | 752 / 14 / 12 |
| NFL | 3,124 / 98 / 41 | 2,128 / 54 / 35 | 2,357 / 54 / 25 | 38,302 / 552 / 143 | 10 / 1 / 1 |
| NHL | 798 / 81 / 59 | 1,494 / 100 / 74 | 0 | 12,521 / 389 / 305 | 0 |

Season availability of early snapshots (quote rows): NBA open/morn = 0 in 2023-24, 1,377/5,670 in 2024-25, 2,674/8,837 in 2025-26; NFL open/morn ≈ 0 in 2023-24, 241/227 in 2024-25, 12,367/7,569 in 2025-26; NHL 0 in 2023-24, then 505/1,583, 766/3,792, 327/2,812. **So "open" is effectively a 2024-25+ phenomenon** — walk-forward claims across early buckets rest on at most two seasons per sport and mostly one for NFL.

34,972 (event, market, player, line, book) pairs span more than one bucket; open→close no-vig deltas are mean +0.0008 with p10 -0.029 / p90 +0.031 — genuine two-way movement, no systematic drift that would bias the pairing.

## 3. Method

- **Two framings.** `fixed_line`: same proposition (same player/market/line) quoted in both buckets — the primary contrast. `as_listed`: modal line per bucket (sort `nb` desc, tie-break line asc), outcome recomputed at that line — sensitivity.
- **Prices.** American odds → unnormalized implied probability; per-book no-vig `nv = po/(po+pu)`; consensus = book mean; best price = min implied prob per side (highest payout).
- **Fee.** Kalshi-style `fee = ceil(0.07·p·(1-p))` cents → dollars; `ROI_fee = (hit - fee)/p - 1`, evaluated at the best available price.
- **Inference.** 2,000-replicate bootstrap clustered by game and by date (ET); p from CI sign; BH q and Holm within each family. Families: F0 absolute bucket ROI (26×2), F1 early-vs-close Brier (28), F2 early-vs-close fee ROI (28), F3 NBA model-vs-market Brier (3), F3b model chosen-side vig-free edge (3), F4 CLV (12), F5 RFQ timing (8), F6 model-side fee ROI (3).
- **Walk-forward.** Season-by-season, no fitting anywhere in this study (the only model used is the pre-existing frozen `p_model` column shipped inside `sharp_legs.parquet`; nothing is estimated on Nov 28–29 2026, which are excluded as holdout).

## 4. Results

### 4.1 Price structure does not favour early windows

Mean half-vig in probability points, `(po+pu)/2 - nv`, on the analysis panel:

| framing | sport | open | morn | aft | close | live |
|---|---|---:|---:|---:|---:|---:|
| fixed_line | NFL | 4.00 | 3.87 | 3.99 | 4.60 | 3.21 |
| fixed_line | NBA | 3.88 | 4.23 | 4.25 | 4.03 | 4.49 |
| fixed_line | NHL | 2.85 | 3.40 | – | 5.40 | – |

Mean best-under price minus consensus no-vig (the hurdle a buyer must clear), pp: NFL open 3.89 → close 5.33; NBA 3.74 → 3.22; NHL 1.88 → 6.55. Mean books per leg-bucket: NBA open 2.5 vs close 5.0; NHL open 1.8 vs close 4.0; NFL flat ~3. Early windows are thinner (fewer books), and for NFL/NHL the *vig-adjusted* hurdle is actually lower early — so any early-window loss cannot be blamed on price level alone; it must come from accuracy. That is what we find.

### 4.2 F0 — absolute bucket performance: every cell negative

Fixed-line fee ROI at best price, date-clustered 95% CI (BH q):

| sport | bucket | n | under fee ROI [CI] | over fee ROI [CI] |
|---|---|---:|---|---|
| NFL | open | 3,124 | -6.34% [-12.31, 0.24] (q=0.079) | -11.00% [-17.44, -5.36] (q=0.0004) |
| NFL | morn | 2,128 | -3.11% [-10.00, 3.68] | -14.61% [-21.79, -8.68] |
| NFL | aft | 2,357 | -7.91% [-13.50, -1.23] | -9.03% [-16.18, -3.48] |
| NFL | close | 38,302 | -7.40% [-9.33, -5.47] | -10.49% [-12.49, -8.65] |
| NBA | open | 913 | -5.29% [-12.31, 1.14] | -12.84% [-19.55, -6.75] |
| NBA | morn | 1,770 | -4.52% [-9.15, 0.34] | -11.50% [-16.09, -6.25] |
| NBA | aft | 749 | -5.74% [-10.49, 0.35] | -10.67% [-16.69, -5.10] |
| NBA | close | 73,381 | -4.48% [-5.22, -3.76] | -11.06% [-11.87, -10.28] |
| NHL | open | 798 | -6.58% [-12.27, -0.10] | -13.18% [-19.60, -6.91] |
| NHL | morn | 1,494 | -3.32% [-7.72, 0.35] | -12.13% [-17.06, -8.10] |
| NHL | close | 12,521 | -4.01% [-5.90, -1.81] | -13.18% [-15.29, -11.09] |

**Zero cells with CI lower bound > 0** (F0 edge candidates = 0). The under side is systematically less bad than the over side in every sport/bucket (consistent with a small over-pricing bias: calibration `hit - nv` is negative in all 13 cells, -0.27 to -3.03 pp), but after vig and fee even the under side loses 3–8%. As-listed framing is the same picture (NFL open under -6.78% [-11.95, -1.76]; all other cells negative).

### 4.3 F1/F2 — paired early vs close: early is less accurate *and* worse to trade

Fixed-line paired contrasts (early − close), date-clustered 95% CI:

| contrast | sport | n | ΔBrier [CI] | q(F1) | Δfee ROI under [CI] | q(F2) |
|---|---|---:|---|---:|---|---:|
| open vs close | NBA | 912 | +0.00228 [+0.00016, +0.00456] | 0.106 | -1.56 pp [-2.28, -0.94] | 0.0001 |
| morn vs close | NBA | 1,756 | +0.00235 [+0.00107, +0.00383] | 0.0065 | -0.61 pp [-1.04, -0.15] | 0.0185 |
| earliest vs close | NBA | 1,888 | +0.00246 [+0.00102, +0.00391] | 0.0065 | -1.06 pp [-1.51, -0.56] | 0.0001 |
| earliest vs close | NFL | 3,974 | +0.00066 [-0.00023, +0.00159] | 0.254 | -0.37 pp [-0.79, +0.02] | 0.127 |
| open vs close | NHL | 796 | +0.00015 [-0.00215, +0.00230] | 0.895 | -1.51 pp [-2.26, -0.88] | 0.0001 |
| earliest vs close | NHL | 1,493 | +0.00037 [-0.00068, +0.00136] | 0.535 | -0.62 pp [-1.17, -0.15] | 0.0376 |
| earliest vs close | **ALL** | 7,355 | **+0.00106 [+0.00046, +0.00172]** | **0.0065** | **-0.60 pp [-0.87, -0.34]** | **0.0001** |
| morn vs close | ALL | 5,093 | +0.00094 [+0.00040, +0.00150] | 0.0065 | -0.30 pp [-0.53, -0.08] | 0.0226 |
| aft vs close | ALL | 2,092 | +0.00070 [-0.00015, +0.00146] | 0.174 | +0.04 pp [-0.37, +0.35] | 0.843 |

Every early-vs-close ROI delta is ≤ 0 (the afternooon window is a wash). The sign pattern is the opposite of a "buy early" story: **the market is mildly less efficient 6+ hours out (Brier worse by ~0.1–0.25 pp), and the price you get for bearing that uncertainty is not compensating — you lose another 0.3–1.6 pp of fee-adjusted ROI.** As-listed framing reproduces it (ALL earliest ΔBrier +0.00105 [+0.00034, +0.00182] q=0.025; ΔROI -0.54 pp [-0.85, -0.27] q=0.0008).

Holm within F1/F2 keeps the NBA and pooled results (Holm ≤ 0.023 for the significant Brier rows; ≤ 0.0017 for pooled ROI).

### 4.4 Season walk-forward

Earliest-vs-close by season: ΔROI under is negative in 10 of 12 season×framing cells; the only two non-negative cells are NHL 2026-27 in both framings (+0.51 pp [-0.10, +1.13] fixed-line, +0.61 pp [-0.03, +1.29] as-listed, both n.s.). NBA ΔBrier: 2024-25 -0.0005 [-0.0021, +0.0011] (n.s.), 2025-26 **+0.00414 [+0.00222, +0.00611]** — the pooled NBA accuracy gap is real in the only season with substantial open/morn quotes and absent in the earlier one. NFL early quotes exist almost only in 2025-26 (ΔBrier +0.00065 n.s., ΔROI -0.37 pp [-0.79, -0.01]).

### 4.5 F3/F3b/F6 — the NBA model beats the *early* market on vig-free edge, but not after fees

NBA chosen-side tests (model picks over iff `p_model ≥ nv`; pays the best available price for that side):

| bucket | n / games | Brier model − market [date CI] | q(F3) | vig-free side edge [date CI] | q(F3b) | fee ROI (best price) [date CI] | q(F6) |
|---|---|---|---:|---|---:|---|---:|
| open | 908 / 77 | **-0.00261 [-0.00531, -0.00060]** | 0.030 | **+4.16 pp [+0.77, +7.34]** | 0.013 | -0.98% [-7.52, +5.04] | 0.772 |
| morn | 1,756 / 95 | **-0.00282 [-0.00459, -0.00077]** | 0.0058 | **+4.48 pp [+1.93, +7.10]** | 0.0010 | +0.73% [-4.29, +5.64] | 0.772 |
| close | 69,515 / 1,237 | -0.00038 [-0.00054, -0.00021] | <1e-4 | +1.80 pp [+1.40, +2.20] | <1e-4 | -4.25% [-5.03, -3.56] | <1e-4 |

Reading: the frozen model is relatively *more* informative against thin early books (it beats the no-vig consensus by ~4.2–4.5 pp of vig-free edge, significant after BH), while at close it is only +1.8 pp — but the early windows carry ~3.9 pp of half-vig and a best-price hurdle of ~3.7 pp, so that edge nets out to a fee ROI statistically indistinguishable from zero (and the consensus-price version is worse: open -2.17%, morn -1.66%). By season, the vig-free edge is positive in both available seasons (open: 2024-25 +1.51 pp n.s., 2025-26 +5.69 pp [1.19, 9.62]; morn: +3.07 n.s. / +5.40 [2.43, 8.55]) but the **fee ROI CI includes zero in every bucket and both seasons**, so this does not meet the EDGE criterion. It is the one genuinely interesting signal here: *model-vs-early-market* disagreement exists; *monetizable* disagreement does not, at these book counts and vig levels.

### 4.6 F4 — CLV: prices barely move from open to close

Same proposition, same book, close price − early price (pp, positive = you'd rather have bought early):

| contrast | metric | n pairs | mean [date CI] | q |
|---|---|---:|---|---:|
| open vs close | over | 11,782 | +0.022 [-0.108, +0.148] | 0.803 |
| open vs close | under | 11,782 | -0.153 [-0.277, -0.021] | 0.056 |
| open vs close | no-vig | 11,782 | +0.081 [-0.040, +0.198] | 0.316 |
| morn vs close | over / under / nv | 20,840 | -0.001 / -0.042 / +0.019 (all n.s.) | ≥0.47 |
| aft vs close | over / under / nv | 6,360 | -0.087 / +0.076 / -0.077 (all n.s.) | ≥0.32 |
| live vs close | over / under / nv | 4,484 | +0.055 / -0.054 / +0.051, q=0.0455 | 0.0455 |

No CLV contrast reaches the 0.5 pp materiality gate; the live rows are nominally significant but ±0.05 pp — recorded as `clv_below_materiality` subthreshold notes, not candidates. **There is essentially no systematic price drift to harvest between open and close on these props** (median absolute move ≈ 1–3 pp on a 50 pp base, symmetric).

### 4.7 Live window

Live quotes (post-commence) cover only 14 games / 752 NBA legs + 10 NFL legs. Live Brier 0.2422 vs close 0.2429 (Δ -0.0007 [-0.0024, +0.0001], n.s.); live under fee ROI -3.96% vs close -3.80% (Δ -0.16 pp [-0.60, +0.15]). Nothing here is estimable at a useful precision — and no live-betting claim is made.

### 4.8 F5 — RFQ timing: no effect

135 main fills across 14 slate dates. Median `fill_fair_a` 0.629 (all), by time-to-takeoff: <30m 0.669 (n=56), 30-60m 0.690 (n=20), 60-180m 0.640 (n=17), >180m 0.596 (n=34); all bucket-vs-rest differences n.s. after BH (q ≥ 0.55). Spearman(fill_fair_a, minutes-to-takeoff) = -0.123 (p=0.15); vs clock hour -0.011 (p=0.90). The 2026-11-28/29 holdout has median 0.441 (n=29) vs 0.629 main — consistent with FBQ-005's finding that those two slates behave differently; they are excluded from every main estimate. Realized PnL across graded fills: -$163.23 (136 fills, 1 win) — execution cost, not a timing edge.

### 4.9 Multiplicity summary

| family | tests | significant after BH (date) | direction |
|---|---:|---:|---|
| F0 absolute fee ROI | 52 | many (all negative) | loss |
| F1 early-vs-close Brier | 28 | 8 (fixed-line NBA morn/earliest + pooled morn/earliest; as-listed NBA open/earliest + pooled morn/earliest) | early worse |
| F2 early-vs-close fee ROI | 28 | 13 (every one Δ ≤ 0) | early worse |
| F3 model-vs-market Brier | 3 | 3 | model better early, ~tie at close |
| F3b model vig-free side edge | 3 | 3 (+1.8 to +4.5 pp) | positive but under-priced by vig |
| F4 CLV | 12 | 1 (live, ±0.05 pp, below materiality) | ~zero |
| F5 RFQ timing | 8 | 0 | none |
| F6 model-side fee ROI | 3 | 1 (close, -4.25%) | loss |

## 5. Interpretation

1. **The efficiency gradient runs the wrong way for "buy early".** Six-plus hours out the market is mildly less accurate (pooled Brier +0.0011, q=0.0065) and the paired fee ROI is 0.6–1.6 pp worse (q ≤ 0.0001 for NBA/pooled). The afternooon window is indistinguishable from close on both axes — so if you must trade before the final hour, 1–6h is not costly, but 6h+ is.
2. **Vig, not price drift, is the binding constraint.** Half-vig is 2.8–5.4 pp and the best-price hurdle is 3.2–6.6 pp in every window; CLV between open and close is statistically zero. No timing rule can beat a hurdle that does not move while accuracy degrades.
3. **The model's early-market edge is real but not monetizable here.** +4.2 to +4.5 pp of vig-free chosen-side edge at open/morn (q ≤ 0.013) against only +1.8 pp at close shows the early books are softer — yet the same books' ~3.9 pp half-vig plus fee consume it, leaving fee ROI at -0.98% / +0.73% with CIs spanning ±5 pp. With 2.5 books/leg at NBA open (vs 5.0 at close), the sample needed to certify a 1 pp edge is simply not present.
4. **Honest limitations.** Early quotes are 216–264 distinct listing-time snapshots, season-concentrated (2024-25+), and by construction stale — this measures *listing-time pricing*, not an executable streaming early market. NFL early coverage is effectively one season. Live coverage is 14 games. `p_model` is a pre-existing frozen model whose own provenance/training window was not re-audited here; nothing was fit in this study. Fee model is Kalshi's `ceil(0.07·p·(1-p))` cents applied at the best price, not a venue-specific fill simulator.

## 6. Verdict

**NO EDGE.**

- F0 edge candidates: 0 (no bucket has fee-ROI CI > 0).
- F2 fix candidates: 0 (all early-vs-close ROI deltas are ≤ 0; the criterion requires improvement).
- F4 CLV candidates: 0 (largest |mean| 0.15 pp ≪ 0.5 pp gate; live rows are 0.05 pp).
- Three subthreshold notes: live-vs-close CLV ±0.05 pp, q=0.0455 (below materiality).

Actionable takeaway for the desk: **do not add an early-entry timing layer**; continue to price/enter at the close window (0–1h), where accuracy is highest and the under-side loss (-4.0 to -7.4% fee ROI) is the smallest observed. The only follow-up worth funding is a *book-count/thinness* study of the model-vs-early-market disagreement in §4.5, which needs more early-window seasons before it can be called either way.

## 7. Artifacts

- `fbq019_open_close_live_regimes.md` (this report), `fbq019_open_close_live_regimes.json` (all metrics, CIs, q-values, verdict)
- `fbq019_open_close_live.py` (single reproducible script, seed 20261216, 2,000 bootstrap reps, ~60 s)
- `fbq019_panel_summary.csv` (bucket metrics), `fbq019_contrasts.csv` (paired contrasts), `fbq019_season_metrics.csv`, `fbq019_clv.csv`, `fbq019_rfq_timing.csv`, `fbq019_build.log`
- Intermediate join tables written to `/tmp/opencode/` only; no file >200 MB created; only `data/odds_hist.db` opened, read-only.
