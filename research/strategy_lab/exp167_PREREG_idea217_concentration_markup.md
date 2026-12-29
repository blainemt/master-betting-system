# Exp 167 PREREG — IDEA-217 (observational) same-game concentration markup on fills

Written Dec 3 2026 ~12:05 PM PT, before any Exp 167 outcome was computed. PAPER / read-only. No RFQs.

IDEA-217 as proposed is an active quote-only RFQ A/B. Strategy Lab may not touch RFQs, so the
active arm is NOT run here (section B freezes it for an RFQ-cleared agent). Section A is an
observational proxy on existing fills.

## A. Observational test (run now)
Data: (1) data/real_kalshi_combos.jsonl rows with a legs_file placed 2026-11-21+ (pre-Nov 21 NO asks ambiguous, as Exp 164);
(2) research/live_snipe/dec0{1,2,3}_hp/placed_*.json with placed true and fill_yes_price in (0,1).
Leg ask: receipts -> exp157 v2 ask_of; legs files -> Exp 164 leg_ask. Any leg ask missing -> drop ticket. n_legs >= 2.
y = log(fill_yes_price / prod(leg side asks)). Game key = ticker.split('-')[1].
Concentration per family F: m1_F = max legs of family F in one game. Families:
- H217 (primary, IDEA-217): NHL points NO (KXNHLPTS, side no). Treat = m1 >= 3, control = m1 in {1,2}; tickets with 0 NHL-NO legs excluded.
- V-217a: NBA YES (KXNBA*, side yes); V-217b: NBA NO (KXNBA*, side no); V-217d: NCAAB (KXNCAAMB*, any side). Same treat/control split.
- POOLED (secondary): M1 = max legs in one game, any family; treat M1 >= 3 vs M1 <= 2, all tickets.
Model: OLS y ~ 1 + treat + n_legs + log(prod asks). Coefficient b_treat (log markup).
CI: night-cluster bootstrap, 4,000 reps, seed 167 (95%). Ticket bootstrap also printed.
Chronological OOS: TRAIN = nights < 2026-12-02, TEST = nights >= 2026-12-02. Fit each separately.
Gates: a slice is TOO THIN if n_treat < 5 or n_control < 5 or n_nights < 3. 
Verdict per family: CHARGED if full-sample night CI > 0 AND train and test b agree in sign AND test CI (ticket) > 0;
NOT-CHARGED if full CI includes 0 with |b| < log(1.25); else INCONCLUSIVE / TOO THIN.
Correction: 5 tests added to non-grid m (254 -> 259). Bonferroni .05/259 reported as a z threshold.
This is a COST test (quote markup), not a return test: it can never produce a WINNER; at most a
construction note ("spread legs across games") for the builder owner to weigh. No builder change.

## B. Frozen active A/B for an RFQ-cleared agent (not run by Strategy Lab)
Pairs: same night, same n_legs (+-0), |log prod(side asks) A - B| <= 0.10. A: <= 2 NHL-NO legs per game. B: >= 3 in at least one game.
Quote-only RFQs, never accepted, sent within 120 s of each other, alternate order A/B first.
>= 10 pairs over >= 4 nights. Score d = log(qA/PI_A) - log(qB/PI_B) per pair; one look; pair bootstrap 4,000 (seed 217).
CHARGED if hi95(d) < 0 (B dearer). Pairs without both quotes are reported, not dropped silently.
