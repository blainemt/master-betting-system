# 2026-12-16 Bet Placer fills (NBA window, ~3:05 PM PT)

Placed: D16_250 (274.9x, $2.4576, pays $675.67) and D16_500 (491.9x, $2.4200, pays $1,190.47). See research/bankroll_scaling/LEDGER.md.

Empty Slate Planner grid cells, one reason each:
- 50x cells (all floors): no 50x ticket in today's plan (Grok Bot's 2:37 PM PT plan only has the 8-20x regular round plus the 250/500/750/1000 ladder).
- 100x cells (all floors): not in today's plan, same reason.
- 250x @ 70/75/85 floors: one 250x ticket only (D16_250, realized floor 0.8896, sits in the 85 cell); the 70/75 cells would need legs below the 80% rule.
- 500x @ 70/75/85 floors: one 500x ticket only (D16_500, realized floor 0.829, sits in the 80 cell); 85 floor could not reach 500x after D16_250 used the top legs.
- 750x (all floors): skipped; leftover qualifying legs reach ~7.7x posted after D16_250/D16_500 (no shared players).
- 1000x (all floors): skipped, same reason as 750x.
- Regular 8-20x round (not a grid cell): skipped; place_combo EV gate cannot pass (alt_ladder cal_p equals ask on every leg, so EV <= fill/posted <= 1.0 < 1.05), and too few leftover legs for a 14x ticket.

