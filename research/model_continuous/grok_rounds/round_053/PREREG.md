# Round 053 preregistration (paper only)
Written Dec 16 2026 ~4:40 AM PT, after the read-only inventory (steps 1–2) and before any round 053 scoring or ticket build. Ledger read first (as of 9807d0982). New NHL in-sample branches are parked (Blindspots 159); this round moves to NBA props. No messages, no live quote/preview/order, no capture or process started, nothing restarted. Exposed slates only: Oct 20 – Dec 14. Nothing on Dec 15 or later; no frozen rule scored.

## Candidate
NBA player points (KXNBAPTS) and NBA made threes (KXNB3... KXNBA3PT) NO legs. Exposed history: round_017/rows_exposed.csv, placement-time quotes mostly ~3 h before tip (win 3h), with settled results. Matches Blaine's winning tickets: OT736F (NBA points + NHL points), PKOKQD (NBA threes), OXWOEE (one NBA game, points/threes/assists/PRA).

## Pool
NO side of KXNBAPTS and KXNBA3PT, no_ask in [.80, .97], finalized. Exclude low rungs per round 019: NBA points k ≤ 15 and threes k ≤ 2 (high-alt NO). One leg per player per ticket (a player's ladder counts once; pick the rung randomly within the draw).

## Build
For each slate date with ≥ 4 games that have eligible legs, and each of 200 draws:
- pick a game set: G2 = 2 random games; GS = all games on the slate (spread);
- order eligible legs of the chosen games at random, keep one per player;
- add legs until the payout after markup reaches the band.
Markup: real-fill model from the 112 real combo fills with no NHL legs in round_033/fills_sides.csv: ln M = a + b·n (n = legs), fitted by OLS on ln M. Adverse: a + b + 1 se on each, i.e. markup at the upper end. Also report no-markup (product of asks) as reference.
Bands (net payout after markup), each a window: 10x [8, 13], 25x [20, 32], 50x [40, 64], 100x [80, 125], 250x [200, 320], 500x [400, 640], 1000x [800, 1000 cap]; if adding the next leg overshoots the window the draw fails for that band. Payout capped at 1000.
Seeds: 53 (main) + 5301–5305.

## Scoring
- R_raw = hits / Σ Π(leg no_ask); R_adj = hits / Σ (1/payout after markup). Date-clustered bootstrap 95% CI (2000 draws).
- Battery: pricing (fitted, adverse, none); leave-one-date-out and top-date share of hits; pass 158 (without top 2 dates, top-date share); small slates (< 4 games excluded already; also report ≥ 6 games); date-equal weighting; seeds; build rate; halves (split at median NBA date Nov 17: first ≤ Nov 17, second > Nov 17); looks count.
- Paired comparison G2 vs GS within each band (date-equal $1 P&L difference), descriptive.
- Leg-level check: eligible NO legs' hit vs ask by series and ask bucket.
Call: SUPPORTED only if R_adj > 1 with CI lower bound > 1 under fitted and adverse markup, passes pass 158, seeds, halves, build rate. Exposed history alone cannot validate; forward check needs the quote-time log or overconf_fwd NBA captures.
