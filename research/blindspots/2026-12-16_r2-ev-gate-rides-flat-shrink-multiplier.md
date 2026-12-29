# R2 (Dec 16) passed the EV gate on a pooled shrink multiplier; per-bin evidence puts its EV anywhere from 0.87 to 1.16

Pass 171, Dec 16 2026, 4:25 PM PT. Blindspots.

## Claim
BP-39 R2 (19 legs, $2.4973 all-in, 8.48x filled, pays $21.18) was placed as "EV 1.305 >= 1.05". That number is prod(p_cal) x filled multiple, where p_cal = model_p x one pooled ">=0.80" multiplier per family (scripts/slate_planner.py:491 CAL_MULT, taken from research/model_continuous/reliability_075_095_2026-12-02). The per-leg edge over the ask is only about +1.3 to +2.5 pp. That is smaller than the CI on every calibration cell (+/-3 to 9 pp), and the same report's fine bins move in opposite directions by sport. At the ask, the ticket is EV 0.986. The gate pass is not distinguishable from no edge.

## Evidence (re-derived from data/real_bets/dec16_R2_receipt.json + results.csv, main window Nov 6-27)
- prod(side_ask) x 8.4812 = **0.986**. The fill cleared at the ask product (8.48x vs 8.60x posted), so all of the claimed edge is the model's.
- prod(p_cal) x 8.4812 = **1.305**. This reproduces the receipt.
- The same data with the report's **bin-level** multipliers (hit/mean_p per family x side x 0.85-0.90 / 0.90-0.95 bin) gives **1.163**.
  - The 4 NBA legs in 0.90-0.95 sit in bins the report itself calls the least trustworthy. Aldama REB: hit-ask -6.5 pts, n=77. Porter and Irving PTS: -4.6, n=100. Rollins AST: -1.3, n=67. The NBA legs' joint is x0.82 vs the ask.
  - The 9 NHL legs in 0.90-0.95 (hit-ask +4.7 [+1.6, +7.6], n=256, exposed in-sample) carry the whole ticket. The NHL joint is x1.44 vs the ask.
  - The 3 NHL legs in 0.85-0.90 (Dvorak, Karlsson, Tarasenko) are -2.2 vs the ask.
- min(p_cal, bin-adjusted) per leg gives **0.871**.
- Forward real-ticket legs (jsonl placements joined to the latest leg_grades, NO side, distinct ticker+side) contradict the Nov bins in both directions:

| series | bin | n | games | hit | mean_p | mean_ask | hit-ask |
|---|---|---:|---:|---:|---:|---:|---:|
| NHL PTS | 0.90-0.95 | 62 | 21 | 0.887 | 0.922 | 0.876 | +1.1 |
| NHL PTS | 0.85-0.90 | 91 | 26 | 0.890 | 0.878 | 0.847 | +4.3 |
| NBA PTS | 0.90-0.95 | 46 | 22 | 0.978 | 0.920 | 0.922 | +5.7 |
| NBA REB | 0.90-0.95 | 40 | 22 | 0.975 | 0.921 | 0.918 | +5.7 |

  These samples are small, selected and game-clustered. The calibration of a 0.90-0.95 NO leg is not known to better than several points in either sport. A 19-leg product amplifies a 1 pp per-leg bias into about 20% of EV.
- The gate source was switched at 3:07 PM PT from alt_ladder.cal_prob (EV 0.974, a fail) to family_table_shrink (EV 1.305, a pass). Pass 170 showed that alt_ladder is circular (cal_p == ask), so the switch is defensible. It still means the only calibrator that can pass a ticket is a single scalar that is flat across bins.

## Reproduction
Prod over R2 legs of model_p x mult(league, family, 'no', bin(model_p)) from results.csv (kind=served, window 2026-11-06_2026-11-27), times payout/allin = 8.4812. Forward table: latest leg_grades outcome per (market_ticker, side), joined to placement-row legs carrying model_p and side_ask.

## Money at stake
$2.50 on R2 today. The bigger exposure is the rule: every regular ticket the EV gate passes is passed on this same flat multiplier. Confidence: **high** on the arithmetic, **moderate** that the gate's 1.05 margin is inside calibration noise, **unknown** on the true sign of the edge.

## Concrete test
1. Gate on a conservative joint. For each leg, use the lower of the pooled and bin-level multiplier, or the lower 80% CI of the bin's mult. Require EV >= 1.05 under that and log both numbers per ticket. R2 would have been skipped (0.87).
2. Refit CAL_MULT by bin (0.85-0.90, 0.90-0.95) per family and side on Nov 6-27 plus the Dec real-ticket legs pooled, with game-clustered CIs. Publish whether NBA 0.90-0.95 NO is overconfident or not. The two samples disagree.
3. After settlement, grade R2's 19 legs by bin and add them to the forward table.

## Responsible
Strategy Lab + Risk & Bankroll (gate definition), Model Researcher (bin-level refit), Bet Placer (log the conservative EV per ticket).
