# Exp 153 / IDEA-2026-12-02-185 — FROZEN forward spec: same-player same-direction pair packing (paper, quote-free)
Frozen Dec 2 2026 ~11:00 PM PT by Strategy Lab. Exploratory spec (not the formal prereg registry). Paper only: no RFQ, no order.
Do not edit; any change is a new spec with a new SHA-256.

## Window
Event nights from 2026-12-03 (PT) onward. ONE look after 14 graded NBA nights, on or after 2026-12-17 06:00 PT. Nov 28-29 never used.

## Data (public, unauthenticated GETs only, Exp 43 method)
NBA player props KXNBAPTS / KXNBAREB / KXNBAAST / KXNBA3PT, both sides. Snapshot = last hourly candle ending in [S-3h, S-2h]
(S = ESPN scheduled start). Side ask: YES = yes_ask; NO = 1 - yes_bid. Outcome y = settlement value of that side (scalar kept).

## Construction (fixed)
Player key = event segment + ticker segment 2. One rung per (night, player, family, side): ask closest to band centre (ties by ticker).
PRIMARY: NO side, ask .80-.90 (same band as Exp 153; .90-.99 reported separately, not scored). SECONDARY: YES side, ask .55-.75.
Pair = same player, same side, two different families (never YES+NO). All within-player pairs counted.
R_pair = sum(y1 y2)/sum(a1 a2); R_1 = sum(y)/sum(a) over the same legs; lift L = R_pair / R_1^2.
18-leg relative = L^9; 10-leg relative = L^5. Also report the pair breakdown with and without PTS+3PT.

## Inference
Game-clustered bootstrap, B = 2000, seed 185. IDEA-56 fields printed (date_min, date_max, n_days, n_games).

## Success (both required for PRIMARY)
1. 18-leg relative >= 1.10 with 95% lower bound > 1.00 (Exp 153 in-sample: 1.237 [1.145, 1.345]).
2. Pair-packed 18-leg ratio to the ask product (R_pair^9) times the after-fee fill share at its posted multiplier (Exp 153 piecewise book
   curve, frozen points ln_posted [2.278, 4.074, 5.195, 6.405, 7.384, 9.091] -> PCT [.8752, .8236, .7793, .6545, .3554, .0635]) has a
   point EV > 1. Criterion 2 alone is NOT a pass: whether the maker charges for same-player pairs is unknown (RFQ quotes, barred day:
   same-player share coefficient -0.436, day-boot CI [-0.844, +0.348]). A quote-only paired RFQ (packed vs same legs split one per player)
   by an RFQ-cleared agent is needed before any live use. Strategy Lab does not send RFQs.

## Counted in m
Exp 153 structural count; this look adds 4 cells (PRIMARY, SECONDARY, each 10/18-leg).
