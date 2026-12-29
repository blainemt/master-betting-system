# Round 022 — PREREG: "fewer, lower-ask legs" vs the current many-leg build at real (post-markup) 50x–1000x
Written Dec 16 2026 12:26 AM PT, before any round 022 ticket is built or scored. Paper only. No orders, no fetches, no messages.
Blaine's 50x/100x/250x/500x/1000x targets are an idea to test, not a rule. A miss is treated as a selection problem.

## Data (on disk, read-only)
- round_017/rows_exposed.csv (Oct 9 – Dec 14 PT slates, 66 slates, EXPOSED). Filter: age_h <= 3 (last quote within 3 h of tip), NO side.
- Markup: round 021 leg-count fit, log M(n) = 0.143 + 0.0097 n (n = legs). No new markup fit.
- Dec 15+: not scored (round 021 found no settled Dec 15 pool with placement asks on disk; round_017 quotes end Dec 14).

## Leg classes (same as rounds 019–021)
- A (high alt): NBA points k >= 20, NBA threes k >= 3, NHL points k >= 2.
- S: NHL assists (any k). L (low rungs, excluded from every build): NBA points k <= 15, NBA threes 1+–2+, NHL points 1+.
- One rung per (series, player) per slate, chosen by each build's rule below.

## Builds (all NO side, 1–3 games per ticket, games drawn at random; 200 draws per slate; legs added in random order)
- **F** (fewer, lower-ask): A legs with NO ask in [0.80, 0.88]; rung closest to 0.84 (tie: higher k).
- **FM**: F plus NHL assists NO with ask in [0.80, 0.88] (same rung rule).
- **C** (current many-leg = round 020 SA): A legs with ask in [0.80, 0.97]; rung closest to 0.88 (tie: higher k).
- **CM** (= round 020 SM1): A + S legs, ask [0.80, 0.97], closest to 0.88.
- **H** (diagnostic, deliberately high-ask many-leg): A legs, ask [0.90, 0.97], rung closest to 0.94.

## Real payout and bands
- Real price p = askprod × M(n), floored at $0.001; real payout = 1/p, so capped at 1000x.
- While adding legs, uncapped real multiple U = 1/(askprod × M(n)). Stop when U >= band low; ticket valid if U <= band high, else retry (30 tries).
- Bands on U: 50x [40, 60], 100x [80, 125], 250x [200, 320], 500x [400, 640], 1000x [800, 1280] (payout min(U, 1000)). So a 1000x ticket needs askprod near M(n) × 1000 (about 1,800–2,000x).
- Feasible = pool's max U (all legs) >= band low.

## Metrics (per build × band)
hit rate; legs/ticket; feasibility and built share by games (1/2/3); real implied = mean(1/payout); R_adj = sum(hits) / sum(1/payout); $1 paper P&L = hit × payout − 1. 95% CIs: slate(date)-clustered bootstrap, 4,000 reps. Effective n = slates with a hit, reported.

## Hypotheses (decided before scoring)
- **H1 (primary)**: on the same draws (both built), F beats C on $1 P&L. Paired per-draw P&L difference, date-clustered CI. SUPPORTED if CI lower > 0 at a band; REFUTED if upper < 0; else INCONCLUSIVE. Same for FM vs CM (H1b) and F vs H (H1c).
- **H2**: F alone at real prices: EDGE (exposed) if R_adj CI lower > 1; DEAD if upper < 1; else INCONCLUSIVE.
- **H3**: F uses fewer legs than C at the same band (mechanism check; expected ~40–50% fewer).
- Split halves (<= Nov 10 / after) reported for stability.

## Sensitivity (same tickets, payout recomputed; not used for verdicts)
(a) flat M = 1.266 (round 021's 3-or-fewer-games group); (b) all-in with fees, M × 1.063; (c) slope 0.0144 and (d) slope 0.0054, both pivoted through the fit at 26 legs.

## Rules
No live ticket change from an exposed result. Seed 22. Commit this file with git commit --only before running run_r022.py.
