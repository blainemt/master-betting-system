# Sweep 15 — Edge Scout E1 (NBA wide-spread, sub-0.80 model p) — findings, Dec 8 2026 3:05 PM PT
Prereg: `prereg_2026-12-08_sweep15_E1_wide_spread.md` (commit 6581d7d3f, frozen before any Dec 8+ game).
Script: `sweep15_E1_score.py`. Results: `sweep15_E1_results.json`. Paper only, read-only inputs.

## Data
`research/forward_tracker/log.jsonl` NBA player props (pts/reb/ast/3PM, YES+NO), last pre-tip snapshot per leg,
side-specific ask/bid from the logger (NO ask is the real NO ask). Settlement: forward_tracker results.jsonl (all in-sample legs settled; 0 API fetches needed).
Fee: exact Kalshi taker, ceil to $0.0001. ROI per 1 contract at the logged ask. CIs: game-clustered bootstrap, 5,000 draws.
No Edge Scout write-up exists for E1; their data is `research/edge_scout/work/ft_legs.pkl` = the same tracker, NBA tips Dec 3–7.

## In-sample (Dec 3–7 PT, 18 games, 2,455 legs) — Edge Scout already saw this
| slice | n | games | hit | mean model p | mean ask | hit−model | hit−ask | ROI after fee | 95% CI |
|---|---|---|---|---|---|---|---|---|---|
| **S\* = spread ≥4¢, model p <0.80 (primary)** | 135 | 17 | .682 | .588 | .786 | +.093 | −.105 | **−14.5%** | −35.4% to +4.8% |
| S\*, 4–9¢ only | 82 | 17 | .768 | .683 | .752 | +.086 | +.016 | +0.4% | −14.4% to +9.8% |
| S\*, ≥10¢ (one-sided/no-bid books) | 53 | 12 | .547 | .442 | .838 | +.105 | −.291 | −35.4% | −58.5% to +5.6% |
| S\* YES side | 46 | 14 | .739 | .653 | .756 | +.086 | −.017 | −3.9% | −16.5% to +6.4% |
| S\* NO side | 89 | 17 | .652 | .555 | .802 | +.097 | −.150 | −19.8% | −44.6% to +10.6% |
| spread 1¢ (all p) | 1,428 | 18 | .824 | .801 | .818 | +.023 | +.005 | −0.6% | −2.6% to +1.6% |
| spread 2¢ | 574 | 18 | .833 | .830 | .858 | +.003 | −.025 | −3.8% | −7.6% to −0.2% |
| spread 3¢ | 234 | 18 | .846 | .821 | .855 | +.025 | −.009 | −2.0% | −6.3% to +2.3% |
| spread 4–9¢ | 162 | 18 | .833 | .781 | .833 | +.052 | +.000 | −1.0% | −10.1% to +4.8% |
| spread ≥10¢ | 57 | 13 | .579 | .472 | .842 | +.107 | −.263 | −31.9% | −55.4% to +6.6% |
| all NBA tracker legs | 2,455 | 18 | .823 | .801 | .833 | +.022 | −.010 | −2.3% | −4.5% to −0.2% |
Full spread × model-p grid is in the JSON.

## Fresh OOS (Dec 8–21 PT)
n = 0. As of 3:03 PM PT Dec 8 no game in the window has settled (378 Dec 8 legs logged, unsettled). Interim look on/after Dec 15 PT, final on/after Dec 22 PT.

## Verdict (blunt)
1. The first half of the claim is true in-sample: wide-spread sub-0.80 legs hit ~9 pts above model p. But that just says **our model is under-confident there; the Kalshi ask is already higher than the hit rate** (ask .786 vs hit .682). Buying them at the ask lost 14.5% after fee.
2. The ≥10¢ part is mostly one-sided/no-bid books where the model says ~44% and the ask is ~84%. Those lost 35%. Do not buy into empty books.
3. The only slice near break-even is 4–9¢ spreads, sub-0.80 model p: +0.4% ROI, CI −14% to +10%, 17 games. That is noise, not an edge.
4. Primary verdict: **not shown** (in-sample can't pass by rule; OOS n = 0). Expected direction: no edge. Confidence that a sub-0.80 wide-spread slice is +EV after fee: **low (≈ no)**. Confidence that model p is under-confident on wide books: medium in-sample, needs OOS.
5. Caveat (prereg): a wide spread on the last pre-tip snapshot may be stale; asks weren't verified as fillable.
Implication for Model Researcher: if anything, wide-book legs are a calibration signal (model p too low), not a price edge. Kalshi's ask there beats our model.
