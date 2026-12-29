# Prereg — Sweep 14: H19, out-of-sample replication of prop FLB at tip − 30 min (H19a) and spread width vs ROI (H19b)

**Frozen:** Monday, December 7, 2026, ~4:10 PM PT (America/Los_Angeles), before any settlement for the window below has been fetched or looked at. Only a schema check and a per-date market count were run on the new data copy.

## Data
- Read-only sqlite backup of `data/edge_watch/news_watch.db` taken Dec 7 ~4:05 PM PT to `/workspace/scratch/market_scout_2026-12-07/nw.db` (live file opened mode=ro; untouched). Quotes run to 2026-12-07T04:58Z.
- **Window (out of sample):** NBA/NHL prop events whose ticker game date is 26DEC03 through 26DEC06. Sweep 8/8b data ended Dec 2 UTC; no settlement in this window has been viewed by any market_scout sweep (H10b count checks viewed no settlements; H16 used Dec 2 legs).
- Series: KXNBAPTS, KXNBAREB, KXNBAAST, KXNBA3PT, KXNBAPRA, KXNHLGOAL, KXNHLPTS. Tip times from the public ESPN scoreboard. Settlement: public Kalshi GET /markets (no auth, no orders).

## Snapshot, fee, metric (identical to sweep 8b)
- Snapshot = last quote row with fetched_at in [tip − 6 h, tip − 30 min]. YES at yes_ask, NO at no_ask, each ask in (0.01, 0.99). Settled yes/no only; scalar (DNP) excluded and counted.
- fee = ceil_to_cent(0.07·C·P·(1−P)); ROI = (payout − ask − fee)/(ask + fee) at C = 1; C = 100 also reported.
- Buckets on side ask: L1 <.10, L2 .10–.25, M .25–.75, F2 .75–.90, F3 .90–.95, F4 ≥.95. 95% CI = game-clustered bootstrap, 2,000 reps, seed 20261207.

## H19a — replication (primary: one pooled test)
- **Primary:** pooled ROI after fee of all NO sides with ask ≥ 0.75 (F2 ∪ F3 ∪ F4, NBA + NHL). Sweep 8b in-sample: −1.4% to −2.8% per cell. **Prediction: ≤ 0.** Replicates if the point estimate is < 0. A positive edge is claimed only if CI lower > 0 (then medium if ≥ 25 games, high if ≥ 40 games, n ≥ 200 and both chronological halves > 0).
- Secondary (descriptive): every sport × side × bucket cell as in sweep 8b; NBA YES F4 (sweep 8b −7.9%, hit−ask −6.6 pp) is the one named secondary replication check.

## H19b — spread width (new hypothesis)
- Overround o = yes_ask + no_ask − 1 at the snapshot (both asks present). Narrow: o ≤ 0.02. Wide: o ≥ 0.04. Middle excluded from the contrast.
- **Primary:** among sides with ask in [0.25, 0.99) (M ∪ F2–F4, both sides, both sports), ROI(wide) − ROI(narrow), game-clustered bootstrap CI. Prediction: < 0 (a taker pays about half the overround, so wide markets cost more and are not systematically stale in the taker's favour).
- An exploitable structural edge exists only if ROI(wide) itself has CI lower > 0; the contrast alone is not an edge.
- Also reported: hit − ask by width, so "wide costs more" (fee + spread) can be split from "wide is mispriced" (hit − ask).

## Known limits
~17-min polls, rows only on change; asks only, no depth; one player's ladder is correlated (clustered by game); 4 slates only, so confidence will likely be capped at medium.

No changes after outcomes are viewed except as dated, post-hoc-labeled addenda.
