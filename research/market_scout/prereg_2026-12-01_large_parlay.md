# Preregistration — Large-parlay (MVE combo) pricing vs product of single-leg prices

**Frozen:** Tuesday, December 1, 2026, 7:35 PM PT (commit time), before any new ratio, bucket or EV number was computed by this study.
**Requested by:** Grok Bot for Blaine ("a way to win large Kalshi parlays"). **Author:** Kalshi Market Scout.
**Disclosure of prior knowledge:** I had already read sweep 1 / sweep 2 / sweep 5 summaries (markup grows with leg count; each added sub-90% leg is quoted ~14-19% below its ask-implied payout; all-hit rate on our stacks = product of asks, ratio 1.003). The hypotheses below restate or extend those. Sweep 2 finding 7 (withdrawn, grouping bug) is NOT used. Nothing below has been scored on the split cuts defined here.

## Data (read-only; scratch copies only)
- A. `research/bankroll_scaling/safe_leg_requote_log.jsonl` (280 lines at freeze; mtime Dec 1 5:44 PM PT). Rows: `rfq_variant` (legs, `posted_mult`, tag, rfq), `quotes` (`quoted_mult`, `pct_of_posted`, `age_s`, `quote_id`, `rfq`), `accept_fill`, plus untyped legacy rows with `sets`/`quotes` lists (Nov 28-29 sessions).
- B. `data/real_kalshi_combos.jsonl` (577 rows) with `legs_file` leg lists under `data/real_bets/` (ticker, side, ask fields) and fills in `research/risk/raw/fills.json`.
- C. Existing sweep outputs: `sweep1_results.json`, `sweep2_results.json` (+ cache), `sweep5` pair dumps. Reused only where the prereg metric is identical.
- Any other RFQ/quote log found under `research/` (scoped, `--glob '!*.db*'`) is used only if it has per-RFQ legs plus a maker quote.

## Definitions (fixed now)
- `Pask` = product of the legs' own yes-asks at RFQ time. `posted_mult` in log A = 1/Pask (verified on 2 accept_fill rows: 2.9 vs 1/Π ask 2.9036; 228.06 vs 228.06).
- **PCT** = quoted payout multiple ÷ `posted_mult` (= `pct_of_posted`). PCT<1 means the maker pays less than the ask product implies. **Markup** = 1/PCT.
- **Fair** = product of leg asks (NOT devigged; Kalshi legs mostly have no sharp-book price and no devig is available at RFQ time). Product of asks already includes each leg's own vig, so PCT<1 is cost *beyond* leg vig. Stated plainly: this is "fill vs ask product", not "fill vs true probability".
- **Distinct games** = distinct `(sport, event_ticker.split('-')[1])` among the ticket's legs. **Same-game stacking** SG = legs ÷ games (SG=1: one leg per game; SG≥2: stacked).
- **Leg price band** = geometric-mean leg ask = `posted_mult^(−1/n_legs)`: bands <0.50, 0.50-0.80, 0.80-0.90, ≥0.90.
- **Unit of inference** = RFQ round (one `rfq` id, best quote per round = highest `quoted_mult`), not individual quotes. Bootstrap by round, seed 20261201, 10,000 resamples, 95% percentile CI. Also report quote-level n.
- **Fee** = `ceil_to_centicent(C·P + 0.07·C·P·(1−P)) − C·P`, P in dollars (yes price = 1/quoted_mult), C = contracts, exact on 294/294 fills. Not the repo's per-contract-cent helper.
- Times in PT. Dollars not units.

## Hypotheses and pass/fail rules
**LP1 (leg count).** Median PCT falls as n_legs rises.
 PASS: Spearman ρ(n_legs, PCT) < 0 with round-bootstrap 95% CI excluding 0, AND median PCT for n≥40 legs is at least 0.10 lower than for n≤10. FAIL otherwise. Min n: ≥15 rounds in each of the compared buckets, else label UNTESTABLE-n.
**LP2 (distinct games).** At matched leg-count bucket (≤10, 11-25, 26-39, 40+), PCT does not differ by distinct-game count. Two-sided; no direction preregistered. Report Spearman ρ(games, PCT) within bucket and pooled partial rank correlation controlling n_legs. SIGNIFICANT only if CI excludes 0 and ≥15 rounds per cell; otherwise report as "no detectable effect, low power".
**LP3 (same-game stacking).** SG≥2 tickets show different PCT than SG≤1.2 tickets at matched leg-count bucket. Two-sided; same significance rule as LP2. Also report the fraction of RFQ-round tickets that are SG≥2 so the reader sees the support.
**LP4 (leg price band).** PCT is lower (worse) when mean leg ask band is lower (<0.80) than when ≥0.90, at matched leg-count bucket. PASS: difference in median PCT ≥ 0.05 with round-bootstrap CI excluding 0 and ≥15 rounds per cell. Confound note required: leg count and band co-move (many 90%+ legs ⇒ many legs).
**LP5 (time of day).** Best-quote PCT by hour of RFQ (PT) bucket (00-06, 06-12, 12-18, 18-24) and by quote age (<20 s, 20-60 s, ≥60 s). PASS (a time that fills better): a bucket whose median PCT exceeds the pooled median by ≥0.05 with CI excluding the pooled median, ≥15 rounds, in ≥2 distinct calendar days. Otherwise "no time-of-day effect detectable". Maker identity: logged quote objects carry `id`, `rfq_creator_id` (= us), timestamps, prices and sizes but no maker id; per-maker analysis is **pre-declared UNTESTABLE** unless a maker field is found; fallback proxy is quote arrival order within a round (first/last quote) and quote count `n_quotes`, labeled as a proxy.
**LP6 (large-payout EV hurdle).** For target payouts M ∈ {750×, 1000×} and a $1 all-in stake (and $5 as sensitivity), compute at the observed best-quote price p=1/quoted_mult:
 required true joint probability to break even after fee, `p_req = (C·p + fee)/C` (C = contracts bought, fee from the exact formula);
 hurdle multiple vs maker price = `p_req / p`; hurdle vs ask product = `p_req / Pask` = `(1/PCT)·(p_req/p)`.
 A bucket (by LP1-LP4 cell) shows a **tradeable gap** only if, with fair = Pask: (i) median PCT×(p/p_req) ≥ 1.00, i.e. the maker pays at least the ask-product payout *after fee*; (ii) the round-bootstrap CI lower bound ≥ 1.00; (iii) ≥ 20 rounds across ≥ 2 sessions/days; (iv) it is not driven by a single ticket tag. Anything weaker is reported as "no gap". Even a pass is **not** an edge: Pask is not the true joint probability; it would only show that the maker does not add markup in that cell, and the user would still need a model beating the asks.
 Separately report, for 750×-1000× quotes only, the model's own `model_joint`/`cal_joint` ÷ `ask_joint` where logged, with n; descriptive only.
**LP7 (our accepted fills vs fair).** For accept_fill / real combo fills, report fill multiple ÷ `posted_mult` (all-in, using exact fee) by n_legs bucket, n, and the realized hit rate vs Pask-implied expected hits from sweep 2 where those tickets are in `sweep2_results.json` (reuse only; no regrade).

## Reporting rules
- Net edge after fees only; every table lists rounds and quotes n. Confidence labels: high (≥50 rounds, CI excludes 0, stable halves), moderate (≥25 rounds), low (15-24), insufficient (<15, or fewer than 2 sessions).
- Chronological split of rounds into halves; report both halves for any claimed effect.
- Negative or null results reported as plainly as positive ones. Any analysis not listed above is labeled POST-HOC.
- No bets, RFQs, orders, deposits, withdrawals or external sends. No writes to live DBs. Outputs: scripts and JSON in `/workspace/scratch/market_scout_2026-12-01/large_parlay/` and `research/market_scout/`; final write-up `research/market_scout/LARGE_PARLAY_PRICING.md`.
