CORRECTION 9:07 AM PT: DraftKings Predictions bankroll is <redacted> (not $29.10). PrizePicks stays $24.84.

DK PREDICTIONS STRUCTURE (Blaine, 9:07 AM PT): propose TWO separate DK parlays, each up to 8 legs:
(1) ALT-LINE parlay: soft alt lines our Model rates as near-locks.
(2) REGULAR-LINE parlay: main lines where the line looks mispriced (biggest calibrated Model-score edge vs posted/no-vig price), ONLY from leg types whose edge held up out of sample (big model-vs-book gaps were mostly model error on Oct 29, e.g. NHL SOG 2.5 unders; 15+pt gaps hit ~50% vs 69% stated).
Each: legs, Model-score hit chance, odds/payout, suggested stake from $79.10.

STAKES (Blaine, 9:08 AM PT): do NOT use full bankrolls; model test. Total suggested stakes ~5-10% of each balance: DK ~$4-8 total (a few $ per parlay), PrizePicks ~$1.25-2.50 total (respect PrizePicks minimum entry, state it).

PRIZEPICKS PROMO (Blaine, 9:09 AM PT) — TOP PRIORITY DELIVERABLE: 'Flex Friday $25 Protected Play': ONE 6-pick FLEX lineup (player picks only, balance funds, max $25 entry, suggest ~$20-24 since net losses are refunded up to $25 in bonus lineups; expires 11:59 PM ET). Payouts: 6/6 = 25x, 5/6 = 2x, 4/6 = 0.4x (Power 6-pick 37.5x for comparison). Build from the 6 highest-Model-score, injury-gated More/Less picks on PrizePicks' posted lines, no same player twice, minimal same-game correlation (prefer 6 different games). Earliest games lock 4:30 PM PT. Lines seen in app: Trae Young 12.5 Reb+Ast, Tyrese Maxey 23.5 pts, Scottie/Harrison Barnes 21.5 pts (check which). Report each pick: player, game, line, More/Less, Model score; lineup P(6/6), P(5/6), P(4/6) (Poisson-binomial from calibrated legs), EV per $ at the promo. Write this FIRST as PRIZEPICKS_FLEX.md by 11:30 AM PT at the latest, then continue the rest.

GOBLINS (9:09 AM PT): PrizePicks Goblins = easier alt lines, More only, lower payout multiplier (odds_type 'goblin' in the projections API). For the Flex lineup, build TWO versions: (a) standard lines only, (b) with Goblin legs where they raise hit chance enough to justify the lower payout. Report P(6/6), P(5/6), P(4/6) and expected payout for both. Goblin payout reductions vary per pick — if the exact reduced multiplier isn't in public data, state assumption and that Blaine must confirm in-app. Flag: Goblins may not be allowed in the Protected Play; Blaine should confirm.

FINAL PLAN (Blaine, 9:13 AM PT; overrides stake notes above): (a) DK Predictions: exactly 2 parlays at $2.50 each (one ALT-LINE near-lock, one MISPRICED REGULAR-LINE), max 8 legs each. (b) Kalshi: 2 combos at $1.50 each (handled by operator; you may skip). (c) PrizePicks: 1 six-pick Flex for the Protected Play at ~$20-24. Nothing is placed by you.

(d) DABBLE (Blaine 9:13 AM PT): 2 slips x 16 legs he places himself; give 20 ranked picks per slip (current Dabble line via feeds/dabble_board.py, More/Less, Model score, injury-gated, pregame, no player repeated within a slip); top 16 = intended slip. Per-sport calibration standard; avoid NHL SOG 2.5 unders unless testing clears them.
