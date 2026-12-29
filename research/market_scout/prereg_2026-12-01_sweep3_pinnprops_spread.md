# Prereg — Market Scout Sweep 3: Kalshi props vs devigged Pinnacle props (H5) and wide-spread / thin markets (H6)

**Frozen:** Tuesday, December 1, 2026, 5:50 AM PT, before any H5/H6 outcome is viewed. Author: Kalshi Market Scout. Executor: Codex via Codex Manager (live `master.db` is off limits to Market Scout; Codex may read it only `mode=ro`, index-led, `nice 19`/`ionice -c3`, exactly as in `sweep1_codex_H1H2_2026-12-01.md`).
Builds on: sweep 1 fee formula (exact on 294 fills), Codex H1/H2/H4 (`sweep1_codex_H1H2_2026-12-01.md`: every pooled YES bucket negative after fees; 348k Pinnacle prop rows overlap Kalshi prop ladders), sweep 2 leg grading.

## Data
- Kalshi prop asks and settlements: same extraction, units, snapshot rule (last ask with fetched_at ≤ start − 120 s, latest-receipt guard) and settlement source as the Codex H1 run. Events Oct 20 – Nov 30, 2026 (and any later completed events present at run time, reported separately as an out-of-sample tail).
- Pinnacle props from `master.db` quotes (book = Pinnacle), same event, player, stat, line, both over and under present, `fetched_at` within 15 min of the Kalshi snapshot row. Kalshi "N+" = over (N − 0.5). Only exact line matches; no line interpolation.

## H5 — Kalshi prop vs devigged Pinnacle
- Devig: proportional (multiplicative) on the Pinnacle two-way pair; sensitivity: power method. Fair p = devigged Pinnacle prob of the side.
- Signal: gap = fair p − (Kalshi ask + fee), fee = `ceil_to_centicent(P + 0.07·P·(1−P)) − P` (C=1). Trade rule (fixed now): buy the Kalshi side (YES = over, NO = under) when gap ≥ 0.02; also report gap ≥ 0.04 and ≥ 0.00 as sensitivity. One trade per market-side.
- Metric: settled ROI after fee = Σ(settle − cost)/Σcost; 95% bootstrap CI, 2,000 event resamples, seed 20261201; chronological 50/50 split by event start. Report by sport (NBA, NHL, NFL), by stat, and by Kalshi ask bucket (prereg sweep 1 buckets L1, L2, mid, F1–F4).
- Labels: **high** = n ≥ 200 trades, ≥ 50 events, CI excludes 0, both halves same sign; **medium** = n ≥ 50, CI excludes 0; **low** otherwise. Positive edge is claimed only at medium or high. Also report the opposite side (gap ≤ −0.02, i.e. Kalshi cheaper than Pinnacle says is fair for the other side) and calibration of Pinnacle fair p vs outcomes (Brier, and hit − fair by bucket) as a sanity check that Pinnacle is sharp here.
- Quote-only gaps without settlement are reported as "price disagreement", never as edge.

## H6 — wide-spread / thin markets
- Spread width at snapshot = Kalshi yes_ask + no_ask − 1 for the same market (same receipt). Buckets: ≤1¢, 2–3¢, 4–6¢, 7–10¢, >10¢.
- Test A (cost): YES-at-ask ROI after fee by width bucket (all markets, game lines and props). Claim "wide markets cost more than the fee-adjusted ask implies" if ROI in >6¢ buckets is below ≤1¢ bucket with difference CI excluding 0.
- Test B (mid as fair): hit rate − mid (mid = (yes_ask + 1 − no_ask)/2) by width bucket; tests whether the mid is unbiased in thin markets (i.e. whether resting a maker bid at mid − k would have positive expectation before fill-probability adjustment). Reported as **hypothetical maker edge, not fill-verified**; no claim of tradable edge without real fills.
- Same CI, split and label rules as H5.

## Not allowed
No bets, no orders, no RFQs, no writes to any live DB or protected process. Results go to `research/market_scout/sweep3_codex_H5H6_<date>.md`, scripts in scratch; commit only those paths with `git commit --only`, no push.
