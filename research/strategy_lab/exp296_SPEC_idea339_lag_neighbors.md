# Exp 296 — IDEA-339 lagging neighbor rungs on NBA prop ladders (exploratory, hash-locked before running; no prereg)
Source: Ideas Bot run 128 (OUTBOX_2026-12-09_2358_run128.md), IDEA-339. PAPER only. Data read-only: recorder snapshots.db (mode=ro), table kalshi_ladder_snapshot, series KXNBAPTS/KXNBAREB/KXNBAAST/KXNBA3PT, id > 3300000 (same extraction as Exp 289). Game dates Nov 22-Dec 9 2026, Nov 28-29 barred (as Exp 289). Results: settle_status public cache + Kalshi public GETs (no cap; unsettled reported, never void).
## Ladders and snapshots
Ladder = (kalshi_event, player ticker prefix, series). Snapshot = slot (or fetched_at[:16]). Keep only snapshots fetched before tip (start_utc). Keep rungs with 0 < bid < ask < 1 and mid in [.02, .98]; a snapshot needs >= 5 such rungs. LOO fit = normal CDF least squares on the other rungs (Exp 289 fit(), sd0 5.0, 1.5 for 3PT).
## P0 cadence check (descriptive, 0 cells; Ideas asked for it first)
Gap in minutes between consecutive kept snapshots of the same ladder: median, share <= 15 min, <= 60 min. If median gap > 60 min, cadence is called NOT ADEQUATE in the write-up (results still reported).
## Trigger
Consecutive kept snapshots s0 -> s1 of the same ladder, gap <= 90 min. Rung j present in both. UP trigger: mid1 - fit1 >= +0.04 and mid0 - fit0 < +0.04 and mid1 - mid0 >= +0.04. DOWN trigger: mid1 - fit1 <= -0.04, mid0 - fit0 > -0.04, mid1 - mid0 <= -0.04. News side = yes for UP, no for DOWN.
## Neighbor legs (test arm)
Rungs immediately adjacent to j in strike order at s1 (j-1, j+1), present at s0 and s1, unmoved: |mid1 - mid0| <= 0.01. Leg = neighbor on the news side priced at s1: YES ask = yes_ask, NO ask = 1 - yes_bid. Keep ask in [.05, .95]. One leg per (ticker, side): the first trigger in time.
## Control legs
Every unmoved rung (|mid1 - mid0| <= 0.01, ask in [.05, .95]) in an s0 -> s1 window (gap <= 90 min) of a ladder with no trigger in that window, both sides; one leg per (ticker, side), first eligible window. Neighbor (ticker, side) pairs are removed from control.
## Metrics (e = y - ask - 0.07*ask*(1-ask), cents; 95% game-clustered bootstrap, Exp 276 mean_cell)
- P1: neighbor e at ask (all).
- P2 PRIMARY: neighbor e minus matched control mean e in the same stratum (series x side x ask decile); neighbors with no control in stratum are dropped and counted.
- P3/P4: P2 split UP vs DOWN.
Cells added to m: 4 (P1-P4). P0 is descriptive.
## Verdict rule (in-sample lead only, per Ideas): LEAD iff P2 CI lower > 0 AND n_days >= 10; NOT SUPPORTED if P2 point <= 0; else INCONCLUSIVE. A LEAD still needs the locked spec curve (V-308a) before any forward ledger. Strongest prior counterargument: Exp 275 found snapshot cadence inadequate for reaction-window tests, and Exp 292 showed rich rungs mostly win mechanically (the rich rung is usually right), so neighbors may simply be already priced.
