# Round 058 preregistration (paper only)
Written Dec 16 2026 ~5:00 AM PT, after a read-only inventory (counts and columns only; no hit rates computed for team totals beyond the NCAAB leg count below) and before any round 058 build or scoring. No player-prop family is re-sliced. Nothing on Dec 15 or later scored.

## Inventory summary
- research/ncaab/capture/settled_last_pretip.parquet: KXNCAAMBTEAMTOTAL, last pre-tip quote, outcome from ESPN finals. 2,400 rows (1,200 contracts), Dec 1–13. Exposed.
- quant_eq_r2 capture joined/*.csv: team totals NBA/NCAAB/NFL/NHL and NHL spreads, decision row last snapshot >= 3 min before tip. Dec 12 and Dec 13 exposed; Dec 15 forward (not scored); Dec 14 lost. Its STATUS says nobody has viewed outcomes.
- Forward: quant_eq_r2 data/ Dec 15–16 and ongoing; not scored.

## T1 — high-alt team-total NO parlays
Primary pool: NCAAB team totals from settled_last_pretip.parquet, NO ask (na) .80–.97. High-alt = NO on "team over X" where X is at or above the team's main line is not identifiable without a main line, so the ask band is the proxy (as in earlier rounds).
One leg per team-game (eligible rung closest to .90). At most 2 legs per game (both teams).
Secondary pool (reported separately, descriptive because only 2 dates): NBA/NFL/NHL/NCAAB team-total NO legs from quant_eq_r2 joined Dec 12–13, NO ask .80–.97.
Slate = all games on one PT date. Slate-wide build: random leg order, add legs until payout after markup is in the band; overshoot fails the draw.
Bands: 10x [8,13], 20x [16,26], 50x [40,64], 100x [80,125], 250x [200,320], 500x [400,640], 1000x [800,1000].
Markup: non-NHL fill fit ln M = 0.2165 + 0.00515·legs; adverse +1 se; no-markup reference.
200 draws per date; seeds 58, 5801–5805.
Score R_raw, R_adj, date-clustered bootstrap CI. Battery: pricing, leave-one-date-out, top-date share, pass 158 (without top 2 dates, top share), seeds, halves, build rate. Who missed.
YES side not tested: Blaine's style is NO on high alt lines.
