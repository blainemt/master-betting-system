# Sweep 18 findings: H21, Kalshi NCAAB alt spreads and totals vs the devigged DraftKings close (in-sample Dec 3–8)

**Written:** Wednesday, December 9, 2026, ~12:30 AM PT. Prereg: `prereg_2026-12-09_sweep18_H21_ncaab_book_gap.md` (committed before any book-implied p was computed). Script: `sweep18_H21_score.py`. Output: `sweep18_H21_results_2026-12-03_2026-12-08.json`. Paper only.
Implementation fix before reading results: the first run clustered by Kalshi event ticker, which splits one game into a spread cluster and a total cluster. I changed it to the game token, as the prereg requires. Point estimates were unchanged; only the CIs moved slightly.

## Setup
σ_total = 16.81 and σ_margin = 11.16, fit on 4,770 games from the 2025–26 seasons (DK close vs finals) with no Kalshi data. 4,583 Kalshi legs; 4,450 scored. Dropped: 107 legs in 8 events that didn't map to a game, 6 events with no DK line, 26 unparseable legs.

## Results
- **H21a (primary), book says Kalshi is ≥ 3¢ cheap after fee:** only **36 legs in 19 games**. ROI +8.8%, CI −13.8% to +24.1%. **Low** confidence. Big gaps are rare, so there is nothing to bet on yet.
- **H21b:** Brier(DK-implied) − Brier(Kalshi ask) = −0.00005, CI −0.0008 to +0.0007. **The devigged DK close is no more accurate than the Kalshi ask.** Kalshi NCAAB game lines are about as efficient as DK's closing line. Confidence: medium.
- **H21c (descriptive):** spreads sit within about 1¢ of the book on both sides. **Totals sit 2–3¢ above the book on both sides** (overs +1.4 to +3.0¢, unders +1.0 to +2.5¢ by bucket). That is a structural Kalshi overround on alt totals. It may also partly be my normal-σ choice, which the data can't separate.
- **Descriptive, not primary: legs where Kalshi is ≥ 3¢ *rich* vs the book.** 1,489 legs, 231 games, ROI **−3.9%** (CI −7.4% to −0.5%, halves −2.0% / −6.9%), vs about −1.9% for all ≥ 90¢ legs (sweep 17). Skipping legs priced above the book would cut the drag. It doesn't create an edge. It was not the primary test, so this is low–medium confidence until OOS.
- The sweep 17 overs result: overs are rich vs the book by about 2–3¢, and so are unders. The over-vs-under split in sweep 17 is therefore more likely the week's scoring than Kalshi pricing. That fits the sweep 17 caveat.

## Verdict (blunt)
No net edge after fees from Kalshi-vs-DK gaps on NCAAB game lines. The only actionable piece is a filter, not an edge: avoid legs whose Kalshi ask is ≥ 3¢ above the devigged book. Caveat: in-sample, the book was the close at tip, so a live filter has to use the current DK line. OOS: Dec 9–22, scored on or after Dec 23 PT.
