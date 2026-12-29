# FBQ-406: Cross-Sport & Multi-Day Sequential Singles Rollover Chains (Zero RFQ Cut)

**Verdict: NO EDGE**  (EDGE=False, DEPLOYABLE_FIX=False)

## Design
- Universe: NBA + NHL + NCAAB legs on `fs_parlay_legs.parquet`; calibrated band p_cal in [0.55, 0.92]; edge = p_cal - ask >= tau in [0.0, 0.01, 0.02, 0.03].
- Model: FBQ-335 m2 monotonic LightGBM residual on `logit(fair)` + Temperature calibration; per-sport walk-forward.
- Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26.
- Chain rule: leg_{k+1}.commence >= leg_k.commence + 180min and <= +72h; distinct gid; cross-sport allowed.
- NBA/NHL commence from `odds_hist.db?mode=ro` events.commence_time; NCAAB has no odds_hist events -> date-based (midnight ET) chaining.
- Liquidity: exact Kalshi bid/ask spread (YES/NO matching) is computed and disclosed; one best leg per gid (max edge); exact Kalshi taker fee `ceil(0.07*p*(1-p)*100)/100`. The strict `spread <= 0.05` filter removes >99.9% of NBA/NHL legs (median Kalshi YES/NO spread ~6.8c on this panel) and leaves zero chains, so it cannot support chain formation; the reported chains use the computable-two-sided-quote universe with spread disclosed, and the strict-spread result is reported as a sensitivity (no chains -> NO EDGE either way).
- Policies: R1=2-stage 100% rollover; R2=3-stage 100% rollover; R3=2-stage 75% carryover/25% lock; R4=3-stage fractional-Kelly carryover; B1=standalone singles; B2=direct RFQ combo at 1.0854x cut.
- Bootstrap: date- and chain-clustered 95% CI, B=2000; BH/Holm multiplicity correction.

## Data & guardrails
- Empirical RFQ haircut H=0.5885916595016649 (rfq_fills.csv median(allin_mult/posted_mult); n_fills=164).
- CoS-064 G1: no translated_main_fair zero-vig rows; real-vig ask + exact Kalshi ceil fees only.
- CoS-064 G2: ET slate_date joins; NCAAB date-based for lack of commence times.
- CoS-064 G3: maker fill-conditional simulation NOT executable — `shadow_quotes.db` main file absent (only -shm/-wal remnants). No maker-ROI claims made.

## Ticket / chain counts
| fold | sport | candidates | chains_2 | chains_3 |
|---|---|---|---|---|
| F1 | NBA | 147 | 327 | 714 |
| F1 | NHL | 0 | 0 | 0 |
| F2 | NBA | 53 | 40 | 41 |
| F2 | NHL | 0 | 0 | 0 |
| F2 | NCAAB | 0 | 0 | 0 |

## Headline post-fee ROI (taker, chain-clustered 95% CI; spread disclosed, not a hard filter)
| fold | sport | stages | tau | policy | n_chains | ROI | 95% CI | p(>0) | CI>0 | BH q |
|---|---|---|---|---|---|---|---|---|---|---|
| F1 | NBA | 2stage | 0.00 | R1 | 327 | -8.27% | [-22.87%, +6.92%] | 0.8556 | no | 1.0 |
| F1 | NBA | 2stage | 0.00 | R3 | 327 | -8.62% | [-21.02%, +4.19%] | 0.9035 | no | 1.0 |
| F1 | NBA | 3stage | 0.00 | R1 | 714 | -20.05% | [-29.18%, -10.66%] | 1.0000 | no | 1.0 |
| F1 | NBA | 3stage | 0.00 | R2 | 714 | -15.88% | [-29.61%, -2.05%] | 0.9910 | no | 1.0 |
| F1 | NBA | 3stage | 0.00 | R3 | 714 | -17.66% | [-25.40%, -9.32%] | 1.0000 | no | 1.0 |
| F1 | NBA | 3stage | 0.00 | R4 | 714 | -11.40% | [-17.63%, -5.49%] | 1.0000 | no | 1.0 |
| F1 | NBA | 2stage | 0.01 | R1 | 53 | -33.24% | [-65.78%, +0.90%] | 0.9635 | no | 1.0 |
| F1 | NBA | 2stage | 0.01 | R3 | 53 | -29.59% | [-57.08%, +0.22%] | 0.9745 | no | 1.0 |
| F1 | NBA | 3stage | 0.01 | R1 | 42 | -71.71% | [-92.97%, -43.33%] | 1.0000 | no | 1.0 |
| F1 | NBA | 3stage | 0.01 | R2 | 42 | -63.02% | [-100.00%, -13.96%] | 0.9975 | no | 1.0 |
| F1 | NBA | 3stage | 0.01 | R3 | 42 | -61.24% | [-82.27%, -36.86%] | 1.0000 | no | 1.0 |
| F1 | NBA | 3stage | 0.01 | R4 | 42 | -33.94% | [-57.47%, -9.83%] | 0.9960 | no | 1.0 |
| F2 | NBA | 2stage | 0.00 | R1 | 40 | -7.93% | [-48.46%, +36.31%] | 0.6592 | no | 1.0 |
| F2 | NBA | 2stage | 0.00 | R3 | 40 | -4.47% | [-37.49%, +33.65%] | 0.6012 | no | 1.0 |
| F2 | NBA | 3stage | 0.00 | R1 | 41 | +1.02% | [-36.46%, +42.91%] | 0.4873 | no | 1.0 |
| F2 | NBA | 3stage | 0.00 | R2 | 41 | -21.81% | [-68.54%, +35.37%] | 0.7851 | no | 1.0 |
| F2 | NBA | 3stage | 0.00 | R3 | 41 | +3.43% | [-30.71%, +39.47%] | 0.4068 | no | 1.0 |
| F2 | NBA | 3stage | 0.00 | R4 | 41 | +9.45% | [-14.35%, +33.07%] | 0.2129 | no | 0.8515742128935532 |
| F2 | NBA | 2stage | 0.01 | R1 | 5 | -100.00% | [-100.00%, -100.00%] | 1.0000 | no | 1.0 |
| F2 | NBA | 2stage | 0.01 | R3 | 5 | -75.20% | [-92.59%, -57.80%] | 1.0000 | no | 1.0 |
| F2 | NBA | 2stage | 0.02 | R1 | 2 | -100.00% | [-100.00%, -100.00%] | 1.0000 | no | 1.0 |
| F2 | NBA | 2stage | 0.02 | R3 | 2 | -100.00% | [-100.00%, -100.00%] | 1.0000 | no | 1.0 |

## Spread / liquidity disclosure
- Computable two-sided quotes: 166388 legs.
- Median Kalshi YES/NO spread: 0.06801009178161621 (=6.8c if available).
- Share of computable quotes with spread <= 0.05: 0.000649085270572397.
- Strict spread<=0.05 eliminates >99.9% of NBA/NHL legs -> zero chains; reported chains use the computable-quote universe.

## Multiplicity (BH/Holm, primary taker family)
- Primary taker tests: 132; min BH q=0.006596701649175413; tests with BH q<=0.05: 15.
- No rollover policy achieves date- and chain-clustered 95% CI > 0 with BH q <= 0.05 in both F1 and F2.

## Gates
- deployable_fix_gate: False
- edge_gate: False
- deploy_candidates: []
- edge_candidates: []
- verdict: NO EDGE

## F3 Dec-2026 zero-refit
- status: run
- forward rows=23049 dates=16 (2026-12-01 to 2026-12-16) sports={'NBA': 7230, 'NHL': 441, 'NCAAB': 15378}
- NBA: candidates=6 chains2=0 chains3=0
- NHL: candidates=0 chains2=0 chains3=0
- NCAAB: candidates=307 chains2=0 chains3=0

## Artifacts
- `fbq406_cross_sport_multiday_sequential_singles_rollover_chains_zero_rfq.py`, `fbq406_cross_sport_multiday_sequential_singles_rollover_chains_zero_rfq.json`, `fbq406_cross_sport_multiday_sequential_singles_rollover_chains_zero_rfq.md`; read-only inputs only; no bets/APIs/secrets/live processes; no git push.