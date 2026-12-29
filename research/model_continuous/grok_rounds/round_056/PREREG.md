# Round 056 preregistration (paper only)
Written Dec 16 2026 ~4:55 AM PT, after read-only data checks and before any round 056 build or scoring. Ledger read first (as of 00d3a6a6b). NHL in-sample branches stay parked. No messages, no live quote/preview/order, no process started or restarted. Nothing on Dec 15 or later scored; no frozen rule scored.

## T1 — L32 NFL yardage/receptions NO parlays
Data: research/model_continuous/nfl_alt_dispersion_2026-12-04/holdout_rungs.pkl (git-tracked research file, not a protected database). 18,622 rungs, 72 games, NFL weeks 8–12 (Oct 29 – Nov 30 PT). Latest pre-tip snapshot.
NO ask = 1 − YES bid. Eligible: NO ask .80–.97, one rung per player (the eligible rung closest to .94), at most 4 legs per game (Nov 22 shape). Markets: receptions, receiving yards, rushing yards (passing yards not in file).
Outcome: NO wins if actual < threshold. Players with no box row (asrc none, 85 rungs) dropped. dnp0 kept as recorded.
Units: one slate = all games on one PT date (17 dates). Slate-wide build, random leg order, at most 4 legs per game and one per player, add legs until payout after markup reaches the band; if the next leg overshoots the window, the draw fails.
Bands: 4x [3,5], 10x [8,13], 20x [16,26], 50x [40,64], 100x [80,125], 250x [200,320], 500x [400,640], 1000x [800,1000]. 3x–5x is the 4x band; 10x–50x; 100x+ where built.
Markup: round 053 non-NHL fill fit ln M = 0.2165 + 0.00515·legs; adverse +1 se on each; no-markup reference.
200 draws per date; seeds 56, 5601–5605.
Score R_raw and R_adj with date-clustered bootstrap CI (2000). Battery: pricing, leave-one-date-out, top-date share, pass 158 (without top 2 dates, top share), seeds, halves (first 8 dates vs rest), build rate, looks. Who missed: legs that killed the most losing tickets.

## T2 — L31 real fills by payout band
round_055/t3_fills.csv (built from data/real_kalshi_combos.jsonl), excluding combos with legs on Dec 15 or later.
Settlement-only outcome: a sold ticket counts by its later settlement if recorded, else excluded from settlement-only and reported separately. Bands by payout multiple: ≤5x, 5–10x, 10–50x, 50–100x, 100–1000x, >1000x. Report counts, settlement win rate, implied win rate from fill price (mean price), R = wins / Σ price, with Wilson/bootstrap intervals, and split by sold vs held.
If the ≤5x band's settlement win rate exceeds its mean fill price with the interval above 1 on R, test a pregame 3x–5x high-ask stack (legs NO ask ≥ .90 where available; otherwise say what is missing). If not, do not run the stack and say so.

## T3 — Blaine's 50x–1000x target bands in real fills
Descriptive: real fills before Dec 15 with payout multiple 50x–1000x (and >1000x separately): count, settled wins, sold for profit, sold at loss, total stake and P&L, leg mix (NO share, legs, games, league). Recorded Dec 15 tickets listed separately, not scored.
