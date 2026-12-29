## FBQ-212 — Optimal live cash-out / early-exit threshold on staggered multi-leg tickets (2026-12-21)

### Objective / hypothesis
When a staggered multi-leg ticket has K-1 legs already hit and only leg K remains, does a Kelly-optimal partial hedge on leg K via a single Kalshi market order (maker fee) improve OOS log-wealth growth and Sharpe versus riding to expiry, as a function of payout/bankroll `x`?

### Data and fixed split
- Read-only NBA source: `research/freebuff_runs/fs_nba_base.parquet` (73,943 prop rows, 1,297 games, 2023-24..2025-26); game tip times from `data/odds_hist.db` (`events.commence_time`, opened with `?mode=ro`, 1,297/1,297 NBA event_id match).
- Staggered tickets: K=3..5 legs from distinct games; legs 1..K-1 tip at least 2.5h before leg K tips and are conditioned on having won (the live state when K-1 legs have hit). Leg K is an unresolved NBA prop side.
- Fixed chronological folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; zero `gid` overlap (test season disjoint from train seasons); Nov 28-29 excluded.
- Total simulated tickets: 9600 (train+test). Tickets by season/K: {('2023-24', 3): 2400, ('2023-24', 4): 400, ('2023-24', 5): 200, ('2024-25', 3): 2600, ('2025-26', 3): 3600, ('2025-26', 4): 400}.

### Method
- Ticket payout odds = product of no-vig book implied odds `1/q_i`; stake = 10 units on 100 initial bankroll (reference ride path); `x = payout / bankroll_after_stake`.
- Hedge leg K by buying the opposite side at the raw book opposite implied price `p_opp` plus exact fee: taker `ceil(0.07*p*(1-p)*100)/100`; maker `ceil(0.0175*p*(1-p)*100)/100`. Primary fee = maker (single-leg maker order); taker is the stress case.
- Kelly fraction on leg K: `s* = [(1-p)(1-c)(1+x) - p*c] / [x*c*(1-c)]`, clamped to `[0, min(1, 1/(x*c))]`; applied only when `x >= threshold`, else ride. `p` is the no-vig final-leg win probability, `c` the hedge cost per contract.
- Threshold grid: [0.0, 0.25, 0.5, 0.75, 1.0, 1.5, 2.0]. Train-selected threshold maximizes mean Δlogw on the train seasons; reported OOS on the next season. B=1,000 date-clustered AND game-clustered bootstrap CIs; BH + Holm over all 8 tests.

### Headline OOS results (primary maker fee, train-selected threshold)
| Fold | Fee | Train thr | Test n | Δlogw Kelly−Ride | Date CI | Game CI | ΔSharpe Kelly−Ride | Date CI | BH q (logw/sharpe) | Holm q (logw/sharpe) |
|---|---|---|---|---|---|---|---|---|---|---|
| F1 | maker | 0.00 | 2600 | +0.0000 | [-0.0000, +0.0001] | [-0.0000, +0.0001] | +2.3539 | [-0.0000, +3.3078] | +0.3947 / +0.3947 | +1.0000 / +1.0000 |
| F1 | taker | 0.00 | 2600 | +0.0000 | [-0.0000, +0.0001] | [-0.0000, +0.0001] | +1.9809 | [-0.0000, +2.7149] | +0.3947 / +0.3947 | +1.0000 / +1.0000 |
| F2 | maker | 0.00 | 4000 | -0.0000 | [-0.0002, +0.0000] | [-0.0001, +0.0000] | +1.8179 | [-0.0000, +2.4600] | +0.3947 / +0.5260 | +1.0000 / +1.0000 |
| F2 | taker | 0.00 | 4000 | -0.0000 | [-0.0001, +0.0000] | [-0.0001, +0.0000] | +1.5114 | [-0.0000, +2.0645] | +0.3947 / +0.5260 | +1.0000 / +1.0000 |

### Full OOS threshold grid (maker fee, F1/F2 test)
| Fold | thr | n | mean x | mean s* | Δlogw | date CI | ΔSharpe | date CI |
|---|---|---|---|---|---|---|---|---|
| F1 | 0.00 | 2600 | 0.008 | 0.002 | +0.0000 | [-0.0000, +0.0001] | +2.3539 | [-0.0000, +3.3078] |
| F1 | 0.25 | 10 | NA | NA | NA | NA | NA | NA |
| F1 | 0.50 | 5 | NA | NA | NA | NA | NA | NA |
| F1 | 0.75 | 2 | NA | NA | NA | NA | NA | NA |
| F1 | 1.00 | 0 | NA | NA | NA | NA | NA | NA |
| F1 | 1.50 | 0 | NA | NA | NA | NA | NA | NA |
| F1 | 2.00 | 0 | NA | NA | NA | NA | NA | NA |
| F2 | 0.00 | 4000 | 0.005 | 0.001 | -0.0000 | [-0.0002, +0.0000] | +1.8179 | [-0.0000, +2.4600] |
| F2 | 0.25 | 6 | NA | NA | NA | NA | NA | NA |
| F2 | 0.50 | 2 | NA | NA | NA | NA | NA | NA |
| F2 | 0.75 | 1 | NA | NA | NA | NA | NA | NA |
| F2 | 1.00 | 1 | NA | NA | NA | NA | NA | NA |
| F2 | 1.50 | 0 | NA | NA | NA | NA | NA | NA |
| F2 | 2.00 | 0 | NA | NA | NA | NA | NA | NA |

### Full-path OOS wealth / drawdown / ruin (train-selected threshold)
| Fold | Fee | Policy | n | log-wealth | Sharpe | max DD | MC ruin prob |
|---|---|---|---|---|---|---|---|
| F1 | maker | ride | 2600 | +6.6558 | +7.1343 | 0.1326 | 0.0017 |
| F1 | maker | full hedge | 2600 | +6.5173 | +12.3040 | 0.0011 | 0.0000 |
| F1 | maker | Kelly partial | 2600 | +6.7569 | +9.4882 | 0.0610 | 0.0000 |
| F1 | taker | ride | 2600 | +6.6558 | +7.1343 | 0.1326 | 0.0010 |
| F1 | taker | full hedge | 2600 | +6.3224 | +12.2924 | 0.0011 | 0.0000 |
| F1 | taker | Kelly partial | 2600 | +6.7256 | +9.1152 | 0.0991 | 0.0000 |
| F2 | maker | ride | 4000 | +7.1916 | +8.2287 | 0.1111 | 0.0017 |
| F2 | maker | full hedge | 4000 | +6.6567 | +14.5206 | 0.0000 | 0.0000 |
| F2 | maker | Kelly partial | 4000 | +7.0116 | +10.0466 | 0.1111 | 0.0000 |
| F2 | taker | ride | 4000 | +7.1916 | +8.2287 | 0.1111 | 0.0007 |
| F2 | taker | full hedge | 4000 | +6.4575 | +14.4999 | 0.0000 | 0.0000 |
| F2 | taker | Kelly partial | 4000 | +7.0530 | +9.7401 | 0.1111 | 0.0000 |

### Mechanism
- With a fair hedge (no fee), full/partial hedging locks the ticket value and removes leg-K variance; the value of hedging rises with `x` because the single-legged risk is large relative to bankroll.
- The exact fee (maker and taker) shifts the hedge cost above the fair opposite probability, so Kelly partial hedging is no longer full hedging and the sign of the log-wealth gain depends on `x` and the fee schedule.
- See the JSON for per-cell mean `x`, `s*`, mean hedge cost, leg-K win rate and mean K.

### Limitations
- Only NBA legs can be priced and settled with lines: `fs_nhl_dataset.parquet` has outcomes and start times but no prop lines, prices, or usable player names (~8.9% non-empty), so no priced NHL legs can be built.
- K=6 cannot be formed: no NBA date has 5 distinct earlier games finishing >=2.5h before leg K. Observed max K = 5.
- No 2026-27 YTD priced NBA data (fs_nba_base has no 2026-27; odds_hist NBA ends 2026-04-13). `rfq_fills.csv` covers 2026-11-25..2026-12-16 real combo fills but has no per-leg single-market hedge ask, so Dec 1-21 real-ask is not scored.

### Pass/Fail gate and verdict
- Primary maker gate: F1 pass=False, F2 pass=False; EDGE=False.
- Taker stress pass both folds=False ({'F1': False, 'F2': False}).
- Fee-drag (Kelly worse at all ratios): maker=False, taker=False.
- Multiplicity: 8 tests; BH q<=0.05 = 0; Holm q<=0.05 = 0; min BH q = +0.3947.
- **Verdict: NO EDGE** (EDGE=False, DEPLOYABLE FIX=False).

### Artifacts
- `research/freebuff_runs/fbq212_staggered_cashout_hedge_policy.py`, `.json`, `.md`; compact eval under `fbq212_work/`; raw per-ticket prediction dumps deleted after frozen evaluator / blind check.
