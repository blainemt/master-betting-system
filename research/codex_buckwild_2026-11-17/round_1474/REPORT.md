# Round 1474 — NBA signed travel direction

## Head-coach review

R1473's older-era model did not demonstrate an improvement over Elo after adjustment, and had neither authenticated injury data nor matching winner closes. This round's direction feature also worsened both point estimates relative to that model. The earlier status-only loops, repeated use of closed samples and unpriced historical replications have not shown a tradable edge. The next drill is a genuinely prospective comparison with timestamped injuries and native asks; do not promote this feature.

## Exposed historical results

On **5,406** nonneutral games from January 5, 2009 through April 17, 2013, the date-walk-forward direction candidate / R1473 / Elo log losses were **0.593630 / 0.593126 / 0.595072** and Brier scores were **0.203591 / 0.203455 / 0.204567**. Lower is better.

| Candidate minus comparator | Log-loss difference [simultaneous 95% CI], Holm p | Brier difference [simultaneous 95% CI], Holm p |
|---|---|---|
| R1473 | +0.000503 [−0.001423, +0.002412], 1.000 | +0.000136 [−0.000627, +0.000942], 1.000 |
| Elo | −0.001442 [−0.007316, +0.004761], 1.000 | −0.000975 [−0.003351, +0.001374], 1.000 |

Holm covers all **10 prespecified tests across both looks**, including four unavailable market comparisons assigned p=1; R1473 versus Elo also has adjusted p=1.000 for each metric in the combined family. Intervals are Bonferroni simultaneous percentile intervals from 10,000 paired game bootstraps, not Holm-inverted intervals. Game resampling does not account for shared teams, dates or overlapping fit histories, and adjustment cannot undo the wider adaptive research history. This is exposed historical development, not a prospective holdout.

Both-side descriptive calibration: predictions in 70–80% averaged **74.90%**, with **932/1,294 (72.02%)** hits; 80–90% averaged **84.68%**, with **837/996 (84.04%)** hits. Neither is an independent test.

## Inputs, limitations and custody

The candidate adds the signed east/west longitude change of each team's last scheduled venue, and its interaction with back-to-back status, to R1473's earlier-date Elo, margin, opponent-adjusted form, rest, back-to-back and scheduled-city distance. Longitude is a direction proxy: it does not establish actual travel, time-zone crossings or arrival time. Unknown prior venues use zero direction and the existing missing indicators. Features update after each entire date, and fitting and scaling use earlier dates only; game IDs, dates, outcomes and Elo matched R1473 one-to-one. Historical venue and source custody were not independently audited.

`data/odds_hist.db` was opened read-only; its NBA prices cover player points, assists, rebounds and threes, with no verified game-moneyline closes. The de-vigged close comparison is **unavailable**. Authenticated historical pre-tip injury inputs were not established. No native Kalshi asks, fee, depth or actual fill were matched, so paper ROI, joint chance at fill and 750x/1000x EV are **unavailable**. New independent forward legs / 750x+ paper tickets / authenticated payouts / hits: **0 / 0 / 0 / 0**. No bets, orders, RFQs or promotion.

The preregistration and second-look entry were committed before scoring. The historical sample remains **OPEN with two looks**, with at most one more registered look and family-wide adjustment. Other closed samples and embargoed forward cohorts were not accessed. The scheduled NHL and CBB forward assessments have not met their gates, and Dec 3 forward looks remain sealed until noon PT. The requested periodic full regrading cannot override closed-sample and seal restrictions; no prospective cohort was opened here.

Verification: `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 python3 -m pytest -q -p no:cacheprovider research/codex_buckwild_2026-11-17/round_1474/test_direction.py` passed. The registered scorer ran with the same environment; [results](results.json), [preregistration](PREREG.md) and the manager ledger preserve the look. The synthetic test verifies direction and same-date isolation, not historical data provenance. Free disk was about 10 GiB, below 25 GB; this round's outputs are small and no raw or other party's files were compressed or deleted.
