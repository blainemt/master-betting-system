# FBQ-864: Pinnacle de-vigged fair product vs actual RFQ price (game-line combos)

**Verdict: INCONCLUSIVE (low confidence).**

## Strongest counterargument first
Only 2 pure game-line Dec-2026 combos (both NCAAF bowl, 2026-12-26 slate, n=20 legs each) had both a real RFQ/fill price and mappable Pinnacle game-line markets; 35 other Dec combos were mixed (game-line + props) so combo RFQ price cannot be attributed to game-line legs alone. n=2 combos (1 ET date) is far below the >=50 bets / >=15 ET dates EDGE gate, and no realized outcomes exist for calibration. Pinnacle snapshot timing (nearest prior) can differ from quote time by minutes-hours; team-name mapping is heuristic.

## What was tested
- Loaded 67 Dec-2026 real combo leg files from `data/real_bets/2026-12-*.json` and `data/real_kalshi_combos.jsonl` metadata (read-only).
- Identified game-line legs (moneyline/spread/game total; excluded team totals from Pinnacle game-total mapping and excluded player props).
- Mapped each game-line leg to nearest-prior Pinnacle snapshot in `book_game_snapshots_dec.parquet` (49,802 Pinnacle rows, Dec 1-26 2026, h2h/spreads/totals).
- De-vigged two-way Pinnacle prices proportionally; computed per-leg tax = Kalshi side ask / Pinnacle de-vigged fair.
- For pure game-line combos only, computed combo tax = actual RFQ/fill price / product(Pinnacle fair) and ask-product / Pinnacle-fair-product.
- ET dates derived via America/New_York conversion (CoS-064 guardrail 2). No synthetic-ask ROI claims (CoS-064 guardrail 1).

## Data coverage
- Dec real combo leg files: 67; files with any game-line leg: 37; pure game-line: 2; mixed: 35
- Total game-line legs examined: 637; mapped to Pinnacle: 2; map failures: 635
- Map failure reasons: {'no_event': 201, 'team_total_not_in_pinnacle_game_markets': 151, 'h2h_outcome_unmapped(score=2)': 15, 'spread_no_match(score=4,point=None,yes_team=NO New York I)': 14, 'spread_no_match(score=2,point=10.5,yes_team=NO Dallas)': 10, 'spread_no_match(score=2,point=16.5,yes_team=NO Portland)': 10, 'spread_no_match(score=2,point=15.5,yes_team=NO Sacramento)': 9, 'spread_no_match(score=2,point=5.5,yes_team=NO Indiana)': 9, 'spread_no_match(score=2,point=13.5,yes_team=NO Atlanta)': 8, 'spread_no_match(score=2,point=8.5,yes_team=NO Milwaukee)': 8, 'spread_no_match(score=2,point=7.5,yes_team=NO Washington)': 6, 'spread_no_match(score=4,point=17.5,yes_team=NO Golden State)': 6, 'spread_no_match(score=4,point=9.5,yes_team=NO Kansas City)': 6, 'spread_no_match(score=4,point=4.5,yes_team=NO Los Angeles C)': 6, 'spread_no_match(score=2,point=11.5,yes_team=NO Sacramento)': 6, 'spread_no_match(score=2,point=9.5,yes_team=NO Atlanta)': 6, 'spread_no_match(score=2,point=7.5,yes_team=NO Dallas)': 6, 'spread_no_match(score=2,point=4.5,yes_team=NO Charlotte)': 6, 'spread_no_match(score=2,point=1.5,yes_team=NO Indiana)': 6, 'spread_no_match(score=2,point=9.5,yes_team=NO Tennessee)': 5, 'spread_no_match(score=2,point=13.5,yes_team=NO Memphis)': 5, 'spread_no_match(score=2,point=6.5,yes_team=NO Milwaukee)': 5, 'spread_no_match(score=4,point=15.5,yes_team=NO Golden State)': 5, 'spread_no_match(score=2,point=14.5,yes_team=NO Portland)': 5, 'spread_no_match(score=2,point=None,yes_team=NO Anaheim)': 5, 'spread_no_match(score=2,point=None,yes_team=NO Boston)': 5, 'spread_no_match(score=2,point=15.5,yes_team=NO Memphis)': 5, 'spread_no_match(score=4,point=13.5,yes_team=NO Kansas City)': 5, 'spread_no_match(score=2,point=13.5,yes_team=NO Tennessee)': 5, 'spread_no_match(score=2,point=8.5,yes_team=NO Charlotte)': 5, 'spread_no_match(score=4,point=8.5,yes_team=NO Los Angeles C)': 5, 'spread_no_match(score=2,point=None,yes_team=Vancouver)': 4, 'spread_no_match(score=2,point=27.5,yes_team=NO Miami)': 4, 'spread_no_match(score=2,point=25.5,yes_team=NO Philadelphia)': 4, 'spread_no_match(score=2,point=25.5,yes_team=NO Orlando)': 4, 'spread_no_match(score=2,point=20.5,yes_team=NO Utah)': 4, 'spread_no_match(score=2,point=28.5,yes_team=NO Cleveland)': 4, 'total_no_point_match(point=197.5,avail=[226.5])': 4, 'spread_no_match(score=5,point=3.5,yes_team=NO Washington)': 4, 'spread_no_match(score=0,point=None,yes_team=Calgary)': 3, 'spread_no_match(score=2,point=4.5,yes_team=Washington)': 3, 'spread_no_match(score=2,point=21.5,yes_team=Detroit)': 3, 'spread_no_match(score=2,point=28.5,yes_team=Memphis)': 3, 'spread_no_match(score=2,point=19.5,yes_team=NO Detroit)': 3, 'spread_no_match(score=4,point=19.5,yes_team=NO Golden State)': 3, 'spread_no_match(score=2,point=6.5,yes_team=NO Charlotte)': 3, 'spread_no_match(score=4,point=1.5,yes_team=NO Oklahoma City)': 3, 'h2h_outcome_unmapped(score=0)': 2, 'total_no_point_match(point=5.5,avail=[7.0])': 2, 'total_no_point_match(point=6.5,avail=[7.0])': 2, 'spread_no_match(score=2,point=17.5,yes_team=NO Memphis)': 2, 'spread_no_match(score=2,point=15.5,yes_team=NO Atlanta)': 2, 'spread_no_match(score=2,point=3.5,yes_team=Illinois)': 1, 'spread_no_match(score=2,point=3.5,yes_team=Pittsburgh)': 1, 'spread_no_match(score=4,point=7.5,yes_team=Central Michigan)': 1, 'spread_no_match(score=2,point=7.5,yes_team=Virginia)': 1, 'spread_no_match(score=2,point=9.5,yes_team=Army)': 1, 'spread_no_match(score=0,point=3.5,yes_team=Duke)': 1, 'spread_no_match(score=2,point=2.5,yes_team=South Carolina)': 1, 'spread_no_match(score=2,point=1.5,yes_team=Iowa)': 1, 'spread_no_match(score=2,point=8.5,yes_team=Milwaukee)': 1, 'spread_no_match(score=2,point=None,yes_team=Boston)': 1, 'spread_no_match(score=4,point=None,yes_team=New York I)': 1, 'spread_no_match(score=2,point=None,yes_team=Anaheim)': 1, 'spread_no_match(score=2,point=4.5,yes_team=Charlotte)': 1, 'spread_no_match(score=2,point=7.5,yes_team=Atlanta)': 1, 'spread_no_match(score=2,point=None,yes_team=Chicago)': 1, 'spread_no_match(score=4,point=None,yes_team=New York R)': 1, 'spread_no_match(score=4,point=13.5,yes_team=Golden State)': 1, 'spread_no_match(score=2,point=8.5,yes_team=Memphis)': 1, 'spread_no_match(score=2,point=None,yes_team=Utah)': 1, 'spread_no_match(score=2,point=20.5,yes_team=NO Minnesota)': 1}
- Pure combos with complete mapping + real fill price: 0

## Per-leg marginal tax (Kalshi side ask / Pinnacle de-vigged fair)

- Overall: n=2 legs, n_combos=1, n_et_dates=1, mean tax=1.070485252149885, median=1.070485252149885, p10=1.051333484538504, p90=1.089637019761266, pct_tax>1=1.0
- Date-clustered bootstrap (ET date): mean=1.0705, 95% CI [1.0705, 1.0705] (n_legs=2, n_dates=1)

| Segment | n | mean tax | median | p10 | p90 | mean ask | mean Pinnacle fair | mean overround | mean staleness min |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| sport= | 2 | 1.070485252149885 | 1.070485252149885 | 1.051333484538504 | 1.089637019761266 | 0.725 | 0.6777063409441142 | 1.0330072305039981 | 1850.5666666666666 |
| market=h2h | 2 | 1.070485252149885 | 1.070485252149885 | 1.051333484538504 | 1.089637019761266 | 0.725 | 0.6777063409441142 | 1.0330072305039981 | 1850.5666666666666 |

## Pure combo-level (actual RFQ/fill price vs Pinnacle fair product)
- None fully mappable.

## Why this is not EDGE / not deployable
- Only 2 mapped legs total (1 pure combo partially mapped: 2/20 ML legs; 0/20 spread legs exact-matched). Fails >=50 bets and >=15 ET dates gate by orders of magnitude.
- No realized outcomes for these combos; cannot compute realized hit vs Pinnacle fair product calibration or ROI.
- No OOS model, no B1_market_close / Kalshi-mid Brier comparison.
- Mixed combos cannot be used for combo-level RFQ tax attribution (prop legs have no Pinnacle game-line fair).
- Mapping is strict (exact point + team token + title sanity). Staleness large (~1851 min for the two mapped NCAAF ML legs; ~36243 min for the NHL total snapshot used).
- The two mapped ML legs show small Kalshi-side-ask tax vs Pinnacle de-vig fair (1.047x, 1.094x) but this is n=2 on one slate with stale Pinnacle and no outcome — not evidence of edge or systematic tax.

## Recommendation
- INCONCLUSIVE. Use per-leg Pinnacle de-vig as a diagnostic only. To promote: collect >=50 pure game-line RFQ combos across >=15 ET dates with realized outcomes, exact quote timestamps, and Pinnacle snapshots within a tight pre-quote window; then rerun with date-clustered CI and fee-adjusted ROI.

## Artifacts
- `research/freebuff_runs/fbq864_corr_pinnacle_fair_product_vs_rfq_price_game_line_combos.json`
- `research/freebuff_runs/fbq864_corr_pinnacle_fair_product_vs_rfq_price_game_line_combos_preds.csv`
- `research/freebuff_runs/fbq864_corr_pinnacle_fair_product_vs_rfq_price_game_line_combos.md`
