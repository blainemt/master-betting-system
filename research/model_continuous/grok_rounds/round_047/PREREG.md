# Round 047 preregistration (paper only)
Written Dec 16 2026 ~4:00 AM PT before any round 047 build or scoring. Fifth round under EXPONENTIAL_LOOP.md; ledger read first (as of a1a0c98ee). No messages.
No live quote, preview, order or sell. No paid fetch. Exposed slates Oct 22 – Dec 14 only. No frozen rule scored.

## Common
Pool, draws (200/date), 30 build attempts, seeds 47 + 4701–4705, paired $1 date-equal diff with 2000-rep date bootstrap, R_adj with date bootstrap. Markups: ANCH10 (2.65 at the 4 real NHL fills; legs +0.0081, max legs/game +0.0281, refit on 38 fills with ≥10 legs in a game), ANCH10H (max legs/game slope + 1 se = +0.0378), FIT (smooth+kink, fitted pairs term), FLAT265 (flat 2.65), ZERO (smooth+kink, pairs term 0).
Battery (all for SUPPORTED): pricing per test, LOSO keeps sign, top date ≤ 50%, without top 2 dates keeps sign (CI reported; pass 158), 4+ game slates CI, 5 seeds keep sign, halves same sign, build ≥ 10% and ≥ 3 hit dates, looks count. Calls: SUPPORTED / CANDIDATE (relative, if both arms below implied) / FRAGILE (named) / REFUTED / INCONCLUSIVE / EMPTY.

## T1 — L06 pricing battery: 1-game vs 2-game at 5x (4–6.5x)
1-game tier-1-first (first game of the draw's 2-game set) − 2-game tier-1-first under ANCH10H, FIT and FLAT265 (ANCH10 rerun for reference). The CANDIDATE stands only if the paired diff CI > 0 under all three and the battery passes under each. Also report each arm's R_adj.
Higher bands: report 1-game build rates at 50x and 100x under ANCH10, FIT and FLAT265 (no comparison; Blaine's bands are 50x–1000x).

## T2 — L06 + L11: 1-game 5x pairs-first vs 1-game tier-1-first
Under ANCH10 with (a) no pairs charge and (b) a half-lift charge per same-player pair added to ln M when the pair completes: +0.063 if both legs ≤ .90, +0.031 otherwise (round 046 used-pair lifts +0.126 / +0.062). Co-primary (a) and (b); the lead stands only if both pass.

## T3 — L24: does early-season richness track outcomes?
Leg level. Game goals = settled total goals per game (sig028 GF.goals). Excess = bust − (1 − ask). Fit excess ~ a + b·H2 + c·goals (OLS); raw shift = H2 coefficient without goals; goals-adjusted shift = H2 coefficient with goals. Date-cluster bootstrap (1000). Also per-week mean goals vs mean excess, and the date-level Spearman of mean goals vs mean excess.
Call: TRACKS OUTCOMES if the adjusted CI includes 0 and |adjusted| ≤ 50% of |raw|; NOT OUTCOMES if the adjusted CI excludes 0 and keeps ≥ 50%; else MIXED. (Goals are an outcome, so this explains the shift; it is not a pregame signal. L09 stays parked.)

## T4 — L07/L08: ladder on big slates
Reuse round 046 ANCH10 tickets (no rebuild): 2-game tier-1-first R_adj at 100x and 150x on slates with ≥ 6 games, all dates and without the top 2 dates, seeds 46 + 4601–4605. The high-band climb is called a small-slate/few-date artifact if R_adj without the top 2 dates is < 1 at both bands on the main seed.

## T5 — L16 fair-maker pricing
2-game 50x pairs-first (all pairs) vs tier-1-first under smooth+kink with the pairs term replaced by the bucket half-lift charge (+0.063 / +0.031 per pair, as T2). ZERO rerun for reference. Expected negative; REFUTED if the CI < 0.

## Who missed
Most damaging busted legs across round 047 tickets, why (game goals included), and any pregame bucket that separates them; else "none found yet". Quiet-night pregame signals stay parked.
