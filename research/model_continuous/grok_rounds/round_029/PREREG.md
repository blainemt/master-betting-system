# Round 029 PREREG — pregame signal of 9+ goal NHL blowups (recent GF/GA, weak-goalie-vs-strong-offense) as a game screen on random and round-028-selected 2-game NHL all-NO HY stacks (paper)
Written Dec 16 2026 ~1:05 AM PT, before any round-029 signal is compared with outcomes. Only a no-outcome coverage check ran first (sig029.py), plus the overall base rate of 9+ goal games (72 of 351, 20.5%), which doesn't split by any signal. Paper only: no fetches, quotes, previews, orders, sells or messages. Blaine's 250x/500x/1000x targets are ideas being tested, not rules. A miss is a selection problem. All exposed data; Dec 15 not scored.

## Data (read-only)
Same eligible NHL games and HY leg pool as rounds 026–028 (354 games, Oct 21 – Dec 14), via round_028/sig028.py. data/game_lines.db game_events + game_results (finals strictly BEFORE the game's date) and data/lineups.db dfo_lines (g1), mode=ro. No other DBs opened.

## Signals (sig029.py; pregame only)
- **BX (primary):** recent-5 expected-goals proxy = (home GF5 + away GA5)/2 + (away GF5 + home GA5)/2, each team's last 5 finals before the date (needs >= 5). Higher = louder.
- **MM (secondary):** worst-side mismatch = max over the two sides of [tonight's DFO g1's prior GA/game in games where he was that day's g1 (>= 3, else team prior GA/game) + the opposing team's GF over its last 10 finals]. Higher = louder.
- BXS (secondary): season-to-date version of BX.
- "Top" = top third of the signal across games with it present (cutoffs on signal values only). Coverage: BX/MM present for 296 games (Oct–Nov 196, Dec 100); first ~2 weeks lack 5 prior finals. BX/MM correlation 0.56.

## H1 — does the signal predict 9+ goal games (checked first)
For BX, MM, BXS: AUC for 9+ goals and 9+ rate top third vs rest; date-clustered bootstrap (2,000, seed 2929); overall, Oct–Nov, Dec 1–14. Also Spearman with total goals.
Call (BX, primary): SEPARATES if overall AUC CI lower > 0.5 AND AUC point > 0.5 in both periods; FAILS if overall AUC CI upper < 0.55 or the periods disagree (one point < 0.5); else INCONCLUSIVE.

## H2 — screen on tickets (run regardless of H1)
Screen = drop games with BX top-third (BX missing = kept). Arms on the same date and draw (round 026/028 build: tier-1-first random order, round-021 post-markup bands 250x [200,320], 500x [400,640], 1000x [800,1280], cap 1000, 30 attempts, 200 draws/date, main seed 29):
- NR: 2 random eligible games. **NRX:** 2 random games from the screened pool.
- SS: 2 games with round-028 SEL = 1. **SSX:** 2 SEL games from the screened pool.
- Secondary: NRM / SSM = same with the MM top-third screen.
Dates: >= 2 games available to every primary arm (NR, NRX, SS, SSX).
Co-primaries at 250x: NRX − NR and SSX − SS paired $1 P&L (both built); SUPPORTED if CI lower > 0, REFUTED if CI upper < 0, else INCONCLUSIVE. Secondary: 500x, 1000x, built-share diff, R_adj (hits / Σ 1/payout), concentration-markup sensitivity (round 025 fit), by period. Seeds 2901–2905: SIGN-STABLE if diff > 0 in >= 4 of 5 and pooled screened R_adj > unscreened; SIGN-STABLE-NEG if <= 1 of 5 and pooled lower; else UNSTABLE.

## Autopsy (preregistered)
For screened-arm misses at 250x/500x: median busts, near-miss share, single-leg killers named with role and game (goals, BX, MM); 9+ goal games that the screen kept (with their BX/MM) vs those it dropped; which pregame signal, if any, would have flagged them.

## Freeze (separate, no scoring here)
FREEZE_R028_SEL.md freezes the round-028 SEL rule and the SS/S1 builds for scoring later on slates after Dec 15 only. Not scored in this round.

## Not a promotion
Exposed only. No live ticket change regardless of result. Frozen held-out arms unchanged.
