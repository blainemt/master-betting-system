# Exp 263 SPEC — Scout #255 round-ask cent clustering, back-OOS (exploratory, hash-locked before any outcome is read) — written 1:56 PM PT Dec 9 2026
Claim: owner routine-2026-12-09-1355 (claim_exp.py printed 263). Hypothesis scout-2026-12-09-255: near-tip asks whose cent ends in 1 or 6 (cent%5==1, "one above round") beat the ask by ~+1.2pp vs other cents; round asks fair.
Scout window: forward_tracker near-tip legs (lead<=3h), settle days ~Dec 2-9, mostly NCAAB. Four cent groups were looked at, the winner was picked post hoc.

## Slices (none seen by the scout)
- L (PRIMARY): Exp 239/240 ladder snapshots (exp239_data/neartip6h_nba.json, exp240_data/neartip6h_nhl.json), games Oct 21-Dec 2 2026, last snapshot per ticker with 0<lead<=3h; each side (yes/no) with 0<bid<ask<1 and .70<=ask<=.97 is a leg. Results: exp239 load_results() cache (public Kalshi finalized yes/no); unsettled/scalar legs excluded and counted (NOT treated as void).
- P (SECONDARY): our placed legs (exp256_data/tickets.json via exp256b side-case-lowercased loader), ask_src != candle (candle asks are not quoted cents), .70<=ask<=.97, unique (ticker,side) first placement.
## Measure
e = y - ask - 0.07*ask*(1-ask) (per contract, fee-adjusted). Tag = round(100*ask)%5==1. Contrast = tagged minus untagged, ask-band adjusted: within 5c ask bands (.70-.75,...,.95-.97), difference of means weighted by tagged count per band (bands lacking either group dropped). CI: 2000-draw game-clustered bootstrap (game = M.gk(ticker)), seed 263; date-clustered CI also reported.
## Cells (count all toward m)
L: pooled contrast; H1 (<=Nov 10) / H2; NBA / NHL; YES / NO; raw (unadjusted) contrast; group means for cent%5 = 0,1,4,{2,3} (4 cells); spec-curve rows. P: pooled contrast, raw contrast.
## Verdict rule (fixed now)
REPLICATED (lead -> spec curve) iff L pooled adjusted contrast > 0 with game CI lower > 0 AND H1 and H2 both > 0. KILLED iff L pooled adjusted point <= 0. Otherwise INCONCLUSIVE (no forward ledger).
## V-308a spec curve (only matters if REPLICATED): lead caps {1,2,3,6h} x ask band {.70-.97, .80-.97, .70-.90} x side {all,yes,no} = 36 specs on L; freeze only if >=75% share sign and >=25% CI>0.
