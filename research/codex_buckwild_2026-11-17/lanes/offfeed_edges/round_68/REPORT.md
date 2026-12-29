# Head coach: the baseline repair was necessary, but a prettier forecast is not a market edge

Round 67 fixed an inflated NHL team-shot forecast, but had no executable prices or fresh validation. Its source audit also partly repeated a check already built into the collector. This round tested whether old rink effects improve the repaired forecast. They did not. The next drill is to verify player-level shot attribution and capture genuinely prequote predictions and real asks; do not keep retuning the same exposed seasons.

## NHL rink adjustment: NOT_GO

The [plan](PREREG.md) was committed as `ef4f534fa` before this test. It compares the recency-based visiting-team shot forecast with the same forecast adjusted by a shrunk rink residual from earlier seasons. The 2024–25 developmental and 2025–26 OOS seasons were both previously examined, so neither is a blind confirmation. No 2026–27 holdout outcomes were opened.

| Away-team 30+ shots | Games | Baseline / adjusted log loss | Baseline minus adjusted, 95% game interval | BY q |
|---|---:|---:|---:|---:|
| 2024–25 | 1,256 | 0.65590 / 0.66998 | −0.01407 [−0.02301, −0.00536] | 0.0132 |
| 2025–26 | 1,269 | 0.61461 / 0.62243 | −0.00782 [−0.01413, −0.00164] | 0.0715 |

Lower log loss is better; both differences mean the rink adjustment hurt. The 2025–26 baseline predicted **34.06%**, the adjusted version **31.95%**, and **34.20%** occurred. Brier worsened from **0.21320 to 0.21607**. The 2024–25 figures were **39.64%**, **37.92%**, and **37.34%**; Brier worsened from **0.23090 to 0.23514**. Date-clustered 95% intervals for the primary difference were [−0.02209, −0.00610] and [−0.01404, −0.00165], respectively.

All six planned two-sided tests ran, three thresholds in each year; BH and BY corrections cover those six only, not the much larger research program. Full results include 25+ and 35+ thresholds. The history file contained 6,418 paired eligible games; insufficient prior history excluded 353 in 2021 and 20 in 2024 from predictions. Venue is a home-team proxy, not an independently verified physical rink. Incomplete source coverage, repeated teams and uncertainty in the estimated rink factors limit the intervals. The earlier home-defense history may already contain rink effects, but this test cannot prove that is why the adjustment failed. A [cross-check](baseline_crosscheck.json) exactly matches round 67's baseline sample counts, probabilities and log losses; it does not independently verify the new adjustment or inference. [Code](test_rink.py) and [results](rink_results.json).

There are no independently custodied forecasts matched to Kalshi asks, displayed size and final settlement here. Model-versus-ask log loss, ROI, fees and +1¢ price stress are unavailable. **Economic verdict: NEEDS_FORWARD_DATA.** No feature or model was promoted.

## Frozen forward paper tests

At **8:18 PM PT Nov 28**, the read-only [ledger inventory](status_fast.json) showed zero stored grades. A [reconciliation](reconciliation.json) of the existing Nov 25–Nov 28 **5:24 PM PT** cohort reused 1,808 final receipts and queried 300 more, leaving **733 planned tickers unqueried**. It is an incomplete, selected subset, not evidence of actual fills. The restored status script was run with a read-only connection and wrote only in this round's directory; its displayed price moves are not verified CLV.

- **Wind W1 / W1e / W1a2:** matched NFL **2/2 / 2/2 / 1/1**, and CFB **1/2 / 1/1 / 1/2**, respectively. **W1m** matched NFL **27/32 rungs in two games** and CFB **18/36 in two games**. The fee-proxy ROI for W1m was +58.82% and +3.69%, or +55.85% and +1.52% with 1¢ worse price. Rungs from a game are dependent; each sport needs at least 40 windy games and all frozen conditions. **NEEDS_FORWARD_DATA.**
- **NBA S1L:** 1,967 matched rungs in 24 games; adjusted / midpoint log loss **0.447469 / 0.447403**, difference **+0.000066** [−0.001337, +0.001341] by game; model mean **40.60%**, observed **40.52%**. Midpoint is not an executable ask. Although 150 rungs were exceeded, missing outcomes and eligibility checks preclude a final verdict. **NEEDS_FORWARD_DATA.**
- **NBA S1P:** 7 wins in 17 matched picks across nine games; indicative fee-proxy ROI **−17.58%** [−45.34%, +21.93%], or **−19.26%** with 1¢ worse price. These are partial, selected records; displayed prices do not prove fills. **NEEDS_FORWARD_DATA.**
- **N1b injury-news CLV:** zero signals and zero verified 30-minute follow-ups versus the 100-signal gate. **NEEDS_FORWARD_DATA.**

The collector was running and was not edited. Fee proxies use `0.07 × P × (1 − P)`; actual fee rounding and execution are not established.

## Parlay readiness and next drill

This round built **0** paper 750x+ combinations, observed **0** maker quotes, and settled **0/0**. Whole-day ticket count, model joint chance and fill haircut are unknown. Gross 750x / 1000x break-even chances are **0.1333% / 0.1000%**, before costs; the model-to-break-even gap is unknown. No newly independently graded legs fell in either 75–<85% or 85–<95% bucket. The [local idea catalog and open claim](IDEAS_AND_CLAIM.md) specify five next investigations; shared catalog and model files were outside this round's write scope.

Firecrawl used **0 credits** this round; live remaining was **59,373 at 8:18 PM PT**, above the 15,000 reserve and subject to concurrent use. No pages were scraped. No bets, orders, RFQs or exchange tickets were placed.
