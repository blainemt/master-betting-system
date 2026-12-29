# Round 023 — PREREG: hybrid "lowest-ask-first" build vs CM at real (post-markup) 100x–1000x
Written Dec 16 2026 12:30 AM PT, before any round 023 ticket is built or scored. Paper only. No orders, no fetches, no messages.
Blaine's 50x/100x/250x/500x/1000x targets are an idea to test, not a rule. A miss is a selection problem to fix, not proof big parlays don't work.
The frozen held-out rules from round 022 are written separately in HELDOUT_FREEZE_R022.md (committed in the same commit as this file, before any Dec 15+ scoring).

## Data (on disk, read-only)
- round_017/rows_exposed.csv (Oct 9 – Dec 14 PT slates, 66 slates, EXPOSED). Filter: age_h <= 3, NO side (no_ask, y = NO wins).
- Markup: round 021 fit, log M(n) = 0.143 + 0.0097 n. No new fit.
- Dec 15+: NOT scored. There is no settled Dec 15 pool with placement asks on disk (round_017 quotes end Dec 14; daily/ ends 2026-12-14). Nothing is fetched.

## Leg classes (same as rounds 019–022)
A (high alt): NBA points k >= 20, NBA threes k >= 3, NHL points k >= 2. S: NHL assists (any k). L (low rungs, excluded everywhere): NBA points k <= 15, NBA threes 1+/2+, NHL points 1+. One rung per (series, player) per slate.

## Builds (NO side, 1–3 games, same random game set per draw for every build; 200 draws per slate; seed 23)
- **CM** (reference, = round 022 CM): A + S, ask [0.80, 0.97], rung closest to 0.88 (tie: higher k); legs added in random order.
- **HY** (hybrid, lowest-ask-first): A + S. For each (series, player): if it has any rung with ask in [0.80, 0.88], its rung is the one closest to 0.84 (tier 1); otherwise its rung is the one in (0.88, 0.97] closest to 0.88 (tier 2). Build: add tier-1 legs in random order first; only after all tier-1 legs of the game set are used, add tier-2 legs in random order. Stop at the same rule as CM.
- **HYA** (diagnostic): HY without S (A only). Reference **C** (A only, [0.80, 0.97], closest 0.88) also rebuilt for a HYA − C pair.
- Stop/valid rule (all builds, round 022): uncapped real multiple U = 1/(askprod × M(n)); stop when U >= band low; valid if U <= band high, else retry (30 tries). Real payout = min(U, 1000) (Kalshi $0.001 tick).
- Bands on U: 50x [40, 60] (reported, secondary), 100x [80, 125], 250x [200, 320], 500x [400, 640], 1000x [800, 1280].
- Feasible = pool max U (all legs) >= band low. Built = a valid ticket was produced.

## Metrics (per build × band)
hit rate; legs/ticket; share of tier-2 legs (HY); median ask product; feasibility and built share overall and by games (1/2/3); real implied = mean(1/payout); R_adj = hits / Σ(1/payout); $1 paper P&L = hit × payout − 1. 95% CIs: slate(date)-clustered bootstrap, 4,000 reps. Effective n = slates with a hit, reported. Halves (<= Nov 10 / after).

## Hypotheses (decided before scoring)
- **H1 (primary)**: on the same draws (both built), HY beats CM on $1 P&L at 100x, 250x, 500x, 1000x. Paired per-draw P&L difference, date-clustered CI. SUPPORTED if CI lower > 0; REFUTED if CI upper < 0; else INCONCLUSIVE. Four bands are tested, so a single SUPPORTED band is read with that in mind (no correction applied; reported).
- **H2 (reach)**: HY keeps CM's 1000x reach if HY's 1000x built share is >= CM's built share − 0.05 (overall and in 3-game sets).
- **H3 (fewer legs)**: HY uses fewer legs than CM at 1000x on paired draws; "meaningful" if the mean paired cut is >= 10 legs.
- **H4**: HY alone at real prices per band: EDGE (exposed) if R_adj CI lower > 1; DEAD if upper < 1; else INCONCLUSIVE.
- Diagnostic: HYA − C paired P&L; leave-one-slate-out minimum R_adj for any HY/CM cell whose CI lower > 1.

## Sensitivity (same tickets, payout recomputed; not used for verdicts)
(a) flat M = 1.266; (b) fees M × 1.063; (c) slope 0.0144 and (d) slope 0.0054, pivoted at 26 legs.

## Rules
No live ticket change from an exposed result. Commit this file (and HELDOUT_FREEZE_R022.md) with git commit --only before running run_r023.py. Never push.
