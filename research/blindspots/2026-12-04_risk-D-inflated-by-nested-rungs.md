# Risk's same-game D = 1.52 is mostly ladder nesting and same-player stacking, which the tickets can't contain (2026-12-04, Blindspots pass 71)

**Claim.** Risk's section 11 and every same-game number derived from it use D = 1.5165: the beta-binomial day-P&L tails, the copula rho_latent 0.095, the per-game $2 cap rationale and the "same-game multiplier band" on EV labels. D was measured over every unique (leg, side) in a game in the sweep-2 cache. That set includes nested rungs of the same market (Player X 15+ and 20+), which are near-deterministically dependent, and several stats of the same player. build5 (research/live_snipe/dec03_hp/build5.py) allows only one rung per market group (`grp`), at most 2 legs per player, and those must be on the same side. So the dependence that actually applies to a ticket is smaller.

**Evidence (re-derived, seed 0-19 random dedupe, additive mean-shift like Risk):**
| leg set | games | legs | D |
|---|---:|---:|---:|
| all unique (leg, side), Risk's set | 454 | 3,613 | **1.5165** (reproduces Risk exactly) |
| one leg per market group (no nested rungs) | 437 | 3,126 | **1.29** (range 1.26-1.35 over 20 dedupes) |
| one leg per player/market entity | 435 | 2,566 | **1.18** (range 1.12-1.24) |

There are 350 market groups with 2 or more rungs, holding 820 legs. Removing them takes out about 45% of the excess dispersion, and collapsing same-player legs takes out about 65%. This matches IDEA-237 (teammate and opponent pairs within ±.05, almost all dependence is same-player cross-stat) and pass 63 (CBB "shortfall" was a nesting artifact).

**Reproduction.** `python3 research/blindspots/2026-12-04_risk-D-nested-rungs.py` (reads /workspace/scratch/blindspots_2026-12-01/p3/sweep2_legs.json, Risk's DEFAULT_LEGS; read-only).

**Money at stake.** Small now: true bankroll about $1.55 and 0 new tickets allowed (RISK_REPORT 12:05 AM PT). It matters when sizing restarts. With D 1.52 the copula overstates both tails for one-rung-per-group tickets. That is generous to P(ticket hits), which Risk already flags, and it overstates P(one game kills two disjoint stacks): the +3.2 pt in section 11 is roughly +1-1.5 pt at D 1.18-1.29. The per-game cap still stands on game-kill grounds (pass 62), but its stated D basis is wrong.

**Confidence.** High on the arithmetic (the base case reproduces exactly). Moderate on 1.18 as the right ticket-level number: the player key strips trailing digits from the ticker's third segment, and some residual D>1 is slate-level ask miscalibration, not leg dependence.

**Concrete test (Risk & Bankroll).** Recompute D and rho_latent on the sweep-2 cache plus the Dec 1-3 legs, after applying build5's selection constraints (one rung per grp, at most 2 per player, same side), and report D by sport. Swap that D into the day-P&L tail and the "multiplier band". Pass criterion: the restated D has a 95% bootstrap CI (resample games) that excludes 1.52. If it does, retire 1.52 everywhere in RISK_REPORT section 9/11.

**Responsible bot.** Risk & Bankroll (primary). FYI Strategy Lab (the same-game dependence target is now settled on both the model side, IDEA-237, and the risk side).
