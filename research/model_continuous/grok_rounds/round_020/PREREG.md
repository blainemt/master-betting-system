# Round 020 PREREG — bigger bands (50x, 100x, 250x, 500x, 1000x) for game-stacked high-alt NO tickets, plus 50x rollover chains
Written 2026-12-16 ~12:30 AM PT, before any ticket was built or scored. Paper only. Ideas from Blaine at 12:15 AM PT ("but I want to be hitting 100x, 250x, 500x 1000x"; "but also 50x and maybe roll that over"), treated as ideas to test, not rules.

## Data (frozen, on disk, no fetch)
round_017/rows_exposed.csv, Oct 9 – Dec 14 2026, all EXPOSED. Held-out Dec 15 onward not in the file, not scored.

## Legs and pools (identical to round 019)
NO ask .80–.97, age <= 3 h, one rung per player per market (closest to .88). A = NBA pts 20+, NBA threes 3+, NHL pts 2+. S = NHL assists NO. L = NBA pts <=15, threes 1–2, NHL pts 1.

## Builds and bands
Per slate, 200 game-set draws (1–3 games, same draw rule as round 019), seed 20. For each draw, build and band: add legs in random order until 1/prod(ask) >= band low, keep if <= band high; up to 30 attempts; first check feasibility (1/prod of the whole pool >= band low), else "infeasible".
- Bands: 50x [40, 60]; 100x [80, 125]; 250x [200, 320]; 500x [400, 640]; 1000x [800, 1280].
- Builds: SA (A only), SM1 (A ∪ S), SX (all eligible), SL2 (A with 25% forced L).

## Reported per build × band
Draws feasible %, tickets built % (by games in stack 1/2/3), legs/ticket, hit rate, mean implied, hit/implied with slate-clustered bootstrap CI (4,000 reps), $1 paper P&L at the ask product (no combo markup, no fees), first/second half.
- Primary per band (SA): paper-viable if hit/implied CI lower > 1; not viable if CI upper < 1; else INCONCLUSIVE. With very few hits at 500x/1000x, INCONCLUSIVE is the expected outcome and will be called that.
- Secondary: paired SA − SL2 and SA − SM1 hit difference per band, slate-clustered CI.

## Rollover (build SA; SM1 as a check)
Slates in date order. One ticket per slate per band, drawn at random from that slate's built tickets; 2,000 sims (seed 20) re-drawing tickets. Payout = stake / prod(ask).
- FLAT_b: $1 on band b every slate (b = 50, 100, 250, 500, 1000).
- ROLL50→b: every slate opens a new $1 50x chain; if it hits, the entire payout goes on the next slate's band-b ticket; the chain then ends (cash or $0). b = 50, 100, 250, 500, 1000.
- ROLL50-until-bust: $1 on 50x, roll the full payout into each next slate's 50x until a loss; report how many rolls chains survive.
Reported: out-of-pocket dollars, ending dollars, net, max drawdown in dollars (cumulative net, booked on the resolution slate), share of chains that survive each step; median and 2.5–97.5 percentiles over sims. These percentiles show ticket-choice spread only, not date-sampling uncertainty; with ~66 slates, a handful of hits drives everything. Also note payouts on large rolled stakes ignore Kalshi liquidity and limits.

No ticket change from an exposed result. Promotions: 0.
