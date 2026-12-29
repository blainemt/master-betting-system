# PREREG_kelly.md

Paper shadow only. Written 2026-11-30 PT, before any outcome scoring in this folder. No sizing change anywhere. No bets, no RFQs.

## Question

On a replay of historical real Kalshi tickets with a fixed paper budget, does a fractional-Kelly stake that uses a correlated joint probability change realized wealth, drawdown, or ROI relative to (a) independent-product Kelly and (b) the current flat-stake practice, after $1 rounding?

## Current rule (declared, not fitted)

Live practice in this repo has been to RFQ/place small cash stakes near $1 (sometimes $1.50 when Blaine named a stake), not a live Kelly fraction. `engine/parlay.py` implements 1/4 Kelly with a 1% bankroll cap under independence, but that is not treated as the live current rule here.

Current-rule replay: each eligible ticket gets `stake = min(1.00, bankroll)` if `bankroll >= 1.00`, else skip (stake 0). Payout odds are the ticket's actual filled all-in multiplier when recorded; if only a posted multiplier exists, label those tickets separately and do not mix them into the primary path.

## Equations

Decimal odds `o` = filled all-in multiplier (includes stake back). If a ticket records cost/fees and max_payout, `o = max_payout / (cost+fees)` when that is finite and `o > 1`.

Independent joint: `p_I = prod_i q_i` with `q_i = R_prod(model_p_i, ask_i)` when both exist, else `ask_i` if present, else the ticket's stored joint if and only if it is explicitly an independent product (document the field). If fewer than 80% of legs have a usable q, skip the ticket (do not impute).

Correlated joint: `p_C` from the LOCKED Model-1 copula (C1 rho fitted on the joint-copula train window, applied within same-game groups, groups independent). If Model 1 is blocked-no-data or failed to produce a locked rho, use the production alt_ladder pairwise formula with frozen file rho, never crediting negative rho (same as `engine/alt_ladder.py`), and label this a fallback, not a Model-1 success.

Full Kelly fraction for a single ticket, wealth W:

```
f* = (p*o - 1) / (o - 1)     if p*o > 1, else 0
```

Fractional, capped, rounded:

```
f = min(max(0, 0.25 * f*), 0.01)
raw = f * W
stake = 0                  if raw < 1 or W < 1
stake = min(W, max(1.00, round(raw, 2)))   otherwise
```

The $1 minimum applies only when raw >= 1. We do not bump a sub-$1 Kelly stake up to $1 (that would over-bet). Independent and correlated use the same rule with `p_I` or `p_C`.

Wealth update, ticket result y in {0,1}:

```
W <- W - stake + y * stake * o
```

If the ticket is a loss, y=0, W decreases by stake. Ruin: W < 1 stops further betting.

## Parameters

Nothing is fitted in this file. Kelly fraction 0.25 and cap 0.01 are frozen (match `engine/parlay.py`). Rho is imported from the locked joint prereg (train only). Starting wealth W0 = 100 paper dollars. One path (historical order by placement timestamp; ties by record id).

No search over fractions, caps, or W0. Those would be extra looks and are forbidden in this prereg.

## Windows

Eligible tickets: real tickets in `data/real_kalshi_combos.jsonl` (and their on-disk `legs_file`s under `data/real_bets/`) with a parseable placement date on or after 2026-10-21 and before 2026-11-28, and a recorded settlement that is not a Nov 28-29 settlement. Nov 29 live ticket settlements are not opened. Paper-trial tickets may be used as a SECOND, labelled paper path (not mixed with real tickets), using grades from days other than Nov 28-29.

If the primary real-ticket eval set is defined as placements in 2026-11-22..2026-11-27 only, earlier legal tickets (Oct 21-Nov 21) may be used as a burn-in path reported separately, but the confirmatory numbers are the Nov 22-27 placements. If n in that eval window is <10 settled tickets, the whole Kelly test is labelled non-evidence / underpowered. Still write the path if n>=1.

## Sample (to be finalized in the results file without using barred settlements)

`SAMPLE_INVENTORY.md`: 193 combo records, 116 with a parseable date, 44 dated Nov 28-29 (excluded), 3 dated Nov 30 (not in the declared eval window; do not use them to choose). 69 records dated Oct 21-Nov 27. 77 have a result/won/leg_hits/pnl field present (value not inspected at prereg time). 96 have a legs_file, all those files exist. Exact n with both a legal date, a usable fill multiplier, usable leg probabilities, and a pre-barred settlement will be counted in the results file.

## Metrics

On the confirmatory real-ticket path (and separately on paper-trial if run):

- Ending wealth, ROI = (W_end - W0) / W0, max drawdown from peak wealth, n tickets placed, n skipped, n ruined (yes/no).
- Game-clustered (or ticket-clustered if a ticket spans games) bootstrap of ending wealth and ROI: resample tickets by the primary game on the ticket, B=2000, seed 20261134, 95% CI, only if n>=10.
- Head-to-head: difference in ending wealth, correlated minus independent, and each minus current-rule, same bootstrap.

Survive (exploratory only): correlated Kelly's eval ROI CI is entirely above both independent Kelly and current-rule, n>=10, and the copula rho was locked without using eval or barred data. Promotion of any sizing rule is forbidden by this prereg regardless of the result.

Kill: otherwise, or if n<10 (non-evidence), or if p_C could not be formed.

## Hard rules

No change to Bet Placer, `engine/parlay.py`, bankroll daemons, or live stakes. Paper units only. Do not open Nov 28-29 paper-trial grades or Nov 29 live settlements.
