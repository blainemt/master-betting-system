# Prereg addendum — Sweep 2 L3 game-level grouping correction

**Frozen:** Tuesday, December 1, 2026, 4:27 AM PT (America/Los_Angeles), AFTER verifying event_ticker formats in the cached legs file and BEFORE recomputing L3 or D.
**Author:** Kalshi Market Scout.
**Trigger:** Blindspots Bot (2026-12-01_same-game-clustering-real-tickets.md) claimed sweep 2 finding 7 used the wrong grouping: `L['event']` is a Kalshi event_ticker (one stat series in one game), not the whole game. Proposed key: `(sport, event_ticker.split('-')[1])`. Their D numbers are treated as a hypothesis to re-derive, not as results.

This addendum does not reopen L1/L2/L4 hypotheses. It only locks the grouping and statistics for a correction of L3 / finding 7 / handoff (c), plus a L1 CI robustness check (same cells, game-clustered bootstrap instead of event-clustered).

## Format check (done; no outcomes used)

Source: `/workspace/scratch/market_scout_2026-12-01/sweep2_legs.json` (same cache as sweep 2). 1,748 unique `event` values, every one exactly two hyphen-separated parts: `{SERIES}-{YYMONDD}{TEAMS}` (e.g. `KXNBAPTS-26NOV02MIALAL`). Months seen: SEP, OCT, NOV, DEC. Zero events failed this pattern.

- `event.split('-')[1]` is always the date+teams segment. The same segment is in `leg.split('-')[1]` (0 mismatches on 6,813 ticket-legs).
- Zero team-order flips in this cache (same sport, same date, same team letters in reverse order).
- Zero date+teams keys appear in more than one sport in this cache. Sport is still part of the key as a safeguard.
- Period markets (1H, 1Q, 1HTOTAL, etc.) share the date+teams segment with the full game. They are grouped as the **same game** (that is the dependence we care about).
- Women's college (`KXNCAAWBGAME`, 4 events) is tagged `NCAAW`, not `soccer/other`. The original `sport()` helper would have miscclassified them; they do not collide with any other sport's keys here.

**Locked game key:** `(sport(series), event.split('-')[1])`, with `sport()` as in sweep2_analyze.py plus an earlier `KXNCAAWB → NCAAW` rule so it is not swallowed by a later prefix.

## Groupings to report (side by side)

- **Event-level (original, buggy for "same game"):** group by `event` (Kalshi event_ticker).
- **Game-level (correction):** group by the locked game key above.

## Statistics (locked)

### A. Original L3 count (fair correction of finding 7)
Universe: the 33 forty-plus-leg tickets, per-ticket legs (not deduped across tickets), priced and graded only, as in the original L3 loop.
For each grouping, keep groups with ≥2 such legs.
- Observed: number of those groups with ≥2 misses.
- Expected: sum over groups of the Poisson-binomial P(≥2 misses) using each leg's own ask-implied miss probability `1 − ask` (no mean-shift). Same 5,000 independent Bernoulli simulations, seed 20261201, as the original script.
- Ratio = obs / exp. p = share of sims with count ≥ observed.
- Clustering on this statistic (same rule as prereg L3): confirmed only if ratio ≥ 1.5 and p < 0.05.

### B. Dispersion D (the SL / MR / Blindspots statistic; new for this addendum)
`D = Σ_g (M_g − E_g)² / Σ_g V_g`, where `M_g` is the miss count in group g, `q_i` is the mean-shifted miss probability, `E_g = Σ q_i`, `V_g = Σ q_i(1−q_i)`.
- Sample: unique `(leg, side)` with a binary settlement and a candle ask in (0, 1).
- Mean-shift, computed inside each cut: `q_i = clip((1−ask_i) + (mean(miss) − mean(1−ask)), 1e-4, 1−1e-4)`.
- Groups with fewer than 2 unique priced graded legs are dropped (singles cannot show clustering; they would only pull D toward 1).
- Null: 1,000 independent Bernoulli sims given the shifted `q_i`, seed 20261201. Report the 2.5–97.5 percentile band as "null 95%", and p = share of sims with D ≥ observed D.
- Clustering on D: confirmed if observed D exceeds the null 95% upper bound and p < 0.05.

Cuts (each run at event-level and game-level where it is meaningful):

1. All 264 combo tickets, all sports.
2. All tickets, per sport (NBA, NFL, NCAAF, NHL, and any other sport with ≥20 multi-leg groups). Game-level is the primary cut; event-level is a comparison only.
3. The 33 forty-plus-leg tickets only (unique legs that appear on those tickets). This is the cut that finding 7 was about.

## What this does and does not decide about the maker markup

Finding 7 / handoff (c) said legs are "roughly independent" and the 2–6× fill-over-product at 40+ legs is "pure maker premium." After this run:

- If game-level D (and/or L3 ratio) confirms clustering, that independence claim is withdrawn. Part of a maker's markup *can* be a price for real same-game dependence; it cannot be called "pure premium because legs are independent."
- Clustering of *misses* is not the same thing as a higher P(all legs in a game hit). This addendum will also report, for unique same-game legsets on a ticket with ≥2 priced graded legs, observed all-hit count vs the product of asks (no mean-shift). If all-hit ≈ product, the fair joint for P(ticket wins) is still close to the product, and the 2–6× fill still is not explained by a higher fair P(win) on the legs we booked — even if D > 1. If all-hit is materially above the product (ratio ≥ 1.10, or 95% CI excluding 1, reported as a descriptive interval only), then part of the markup can be attributed to a higher fair joint.
- D and all-hit will not be used to change sizing in this pass. They only correct the wording of finding 7 and handoff (c).

## L1 robustness (not a new claim set)

Recompute the existing L1 cell CIs with a game-clustered bootstrap (same seed 20261201, same 2,000 resamples, cluster key = game key instead of event). Report any cell that was "confirmed" (CI excluding 0, n ≥ 50) and that flips under game clustering. Point estimates and fee ROIs do not change.

## Data and writes

Read-only: the existing sweep 2 cache and `sweep1_results.json`. No live DBs, no orders, no external sends. Writes only under `research/market_scout/` (`sweep2_analyze.py`, `sweep2_results.json`, findings file).
