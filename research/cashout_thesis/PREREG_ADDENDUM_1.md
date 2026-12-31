# GB-218 preregistration addendum 1 (Dec 30, 2026, ~8:30 PM PT)

Written before any backfill result was read.

Blaine 8:23 PM: when a ticket's cash-out gets close to its max payout, cash out; the little upside left isn't worth the risk.
Blaine 8:26 PM: starting band 80-85% of full payout (e.g. $47 of $55); keep our live thesis as a veto.
Blaine 8:27 PM: the 85% number is an initial idea to test, not a fixed rule. Extrapolate a general rule (cash-out ratio vs our live hit
probability, legs remaining, time left, payout size) and test several thresholds (75/80/85/90%, plus an EV-based rule) in shadow
and backfill; preregister them and recommend the best from the evidence.

## Candidate rules (family m = 8)
All use ratio = cash-out net / max payout, and our live ticket p from in-game state. No cash-out bid -> log and HOLD.
Thesis veto V: hold when our live ticket p >= ratio + 0.05 (our p clearly higher than the cash-out ratio).
Risk check R: (1 - our p) x cash-out > (max payout - cash-out).

- H1 ratio >= 0.75, unless V
- H2 ratio >= 0.80, unless V
- H3 ratio >= 0.85, unless V   (Blaine's starting hypothesis)
- H4 ratio >= 0.90, unless V
- H5 band: ratio >= 0.85 unless V; 0.80-0.85 only if R and not V
- H6 EV rule (original prereg): cash-out >= 1.10 x (our p x max payout) and cash-out > stake and our p < 0.85;
     or a thesis-dead leg (our leg p <= 0.35) and cash-out > stake; big-upside guardrail
- H7 general: cash out when ratio >= 0.75 and R, unless V (EV-consistent near-max)
- H8 general + context: as H7, but the floor drops to 0.70 when >= 3 legs remain or >= 20 min of game time remain
     across unsettled legs, and rises to 0.80 when only 1 leg remains with < 10 min left; payout size enters through R
     (dollars of upside vs dollars of downside).

## Evaluation
Backfill unit: each actual cash-out by Blaine (observed sell value) and, where a sell value can be observed, shadow decisions.
For each rule: delta = cash-out net - hold payout, summed over tickets where the rule says CASH_OUT at the observed moment;
tickets where the rule says HOLD contribute 0 (Blaine's action stands as the baseline). Also report agreement with Blaine's
near-max cash-outs.
Selection: highest total delta; tie -> fewer cash-outs of tickets that went on to win. Significance: one-sided bootstrap p,
Benjamini-Hochberg across the 8 rules at q = 0.10.
Go-live bar unchanged from PREREG.md (>= 30 graded recommended tickets, mean delta > 0, p < 0.05, total delta > 0, guardrail clean).
Live auto-cash-out stays OFF.
