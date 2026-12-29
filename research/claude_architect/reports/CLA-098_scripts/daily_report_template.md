# Post-mortem: {slate_date} (Pacific)

Generated {generated_at_pt}. Deterministic, no LLM calls, research only. Stakes and drag are in dollars.
Scope: NBA, NFL, NHL, NCAAB, NCAAF, MLB. Any other sport on a ticket is listed in section 9 and excluded from every table.

## 0. Completeness gate

| Check | Value | Pass |
|---|---|---|
| Kalshi tickets settled or cashed out | {k_tickets} | |
| Leg slots graded | {k_graded}/{k_slots} | all graded, else stop and retry |
| Dabble slips graded (16 of 16 legs each) | {d_graded}/{d_slips} | |
| Board coverage of placed distinct legs | {board_cov_pct}% | at least 80%, else sections 2 and 4 are marked partial |
| Decision ledger rows for this slate | {decision_rows} | more than 0, else section 3 is marked "reasons inferred" |
| Fills with maker id | {maker_cov}/{fills} | |

## 1. Result in one table

| Venue | Tickets | Stake $ | Returned $ | Of which cash-out $ | Tickets with 0 / 1 / 2 / 3+ misses | Leg hit rate | Mean ask | Hit minus ask (pp, SE) |
|---|---|---|---|---|---|---|---|---|
| Kalshi | | | | | | | | |
| Dabble (16 legs each) | | | | | | | | |

Cash-out tickets are graded on their legs and reported in their own column. They are never counted as wins.

## 2. Taken legs, both sides (every taken leg, hits and misses)

### 2.1 Rung counterfactual

| Leg type | Legs | Hit at placed rung | Hit one rung safer | Misses | Rescued by safer rung | Misses with no safer rung listed | Safer-rung ask (when quoted) | Payout cost per swap |
|---|---|---|---|---|---|---|---|---|

`Hits lost one rung tighter` is printed beside it, so the table shows what the rung we chose bought as well as what it cost.

### 2.2 Different-player counterfactual (same date, market, side, ask within 2c)

| Leg type | Taken | Taken hit | Matched passed hit | Difference (pp, SE by date) | Pool size |
|---|---|---|---|---|---|

### 2.3 Ticket view

| Ticket | Stake $ | Legs | Misses | Misses a safer rung rescues | Misses on the lowest rung | Ticket alive if all rescued | Payout multiple given up |
|---|---|---|---|---|---|---|---|

### 2.4 The missed legs

| Leg | Side | Ask paid | Close ask | Tickets | Kill share | Actual / line | Safer rung: ask, result | Matched other-player pool: n, hit | Label |
|---|---|---|---|---|---|---|---|---|---|

Label is one of `KEEP`, `SAFER_RUNG`, `SWITCH_PLAYER`, `SWITCH_PLAYER_OR_PASS`, computed from prices and pool hit rates only. A label is a description of the alternatives, not a claim that the alternative would have been chosen.

## 3. Passed legs, both sides

| Cohort | Legs | Winners | Losers | Hit | Mean ask | Hit minus ask (pp) | Pass reason source |
|---|---|---|---|---|---|---|---|

Winners and losers always appear together. `Pass reason source` is `recorded` or `inferred`.

## 4. Closing-line value per leg

| Group | Legs | Ask-to-ask CLV (pp) | Positive / zero / negative | Mid-minus-ask (pp, for reconciliation) | Hit minus ask (pp, SE) |
|---|---|---|---|---|---|
| Pre-game entries | | | | | |
| In-game entries (vs last pre-game ask) | | | | | |
| By hours to tip: under 1, 1 to 3, 3 to 6, 6 or more | | | | | |

Sharp-book CLV is printed only when coverage is at least 30 legs.

## 5. Execution and maker

| Ticket | Legs / games | Product of asks | Quote | Fill | Quote age s | ln maker | ln structure (expected) | ln residual | ln fee | Maker | Dollar drag $ (maker / fee) |
|---|---|---|---|---|---|---|---|---|---|---|---|

| Maker | Fills (30 days) | Median ln residual | Median per-leg haircut | Share of fills where it was the best quote | Stake $ |
|---|---|---|---|---|---|

Quote-to-fill slippage: {slip_n} fills, {slip_nonzero} with a fill price different from the accepted quote.

## 6. Calibration and leakage (walk-forward)

| Sport | Leg type | Price band | Legs (30 days) | Hit | Ask | Residual (pp, SE by game) | Brier ask | Brier walk-forward | Brier model | Status |
|---|---|---|---|---|---|---|---|---|---|---|

Status is `OK`, `WATCH` (flag raised on earlier slates, not yet confirmed) or `CONFIRMED` (flag raised earlier and the later legs also ran below price, section 7 of the report). Only `CONFIRMED` rows produce a proposal.

## 7. Pattern registry

| Pattern | Slates seen (30 days) | Legs today | Hit today | Residual since first seen (pp, SE) | Status |
|---|---|---|---|---|---|
| `LADDER_TIGHTER` tighter rung beside a safer rung, same player | | | | | |
| `LADDER_AFTER_CAP` tighter rung placed after the safer rung hit its cap | | | | | |
| `CORRIDOR` YES and NO on one player-stat | | | | | |
| `REUSE_8` leg on 8 or more tickets | | | | | |
| `NO_LOW_CUSHION` NO rung under one step above the last-10 mean | | | | | |
| `IN_GAME_ENTRY` | | | | | |
| `YES_FLOOR_MISS` YES miss on the lowest rung | | | | | |

## 8. Dabble slips

| Slip | Stake $ | Multiplier | Misses | Tier now | Tier with one fewer miss | Expected misses (model / market) | Half-point misses / half-point hits |
|---|---|---|---|---|---|---|---|

Every slip has exactly 16 legs. A slip with any other count is an error row, not a result.

## 9. Standing-rule check

| Rule | Violations |
|---|---|
| Six core sports only | |
| Protected Picks enabled on every Kalshi parlay | |
| `*PROT` on every YES player prop | |
| Dabble slip has exactly 16 legs | |
| Safer rung capped, tighter rung on the same player used instead | |

## 10. Data gaps today

List of legs or tickets dropped from any table, with the reason.
