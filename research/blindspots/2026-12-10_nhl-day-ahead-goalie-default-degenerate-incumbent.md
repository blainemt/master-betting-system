# NHL prop predictions: day-ahead, unconfirmed goalie, frozen training, degenerate incumbent field (2026-12-10, pass 119)

**Claim.** NHL player-prop p used near tip is a day-ahead artifact. It is built before goalie confirmation and lineups, on a model whose training cutoff is 7 weeks old. Separately, its stored `model_incumbent` field is degenerate. Scout #286 (69dc5d453) found the age effect on tracker legs. This file checks the source files independently.

## Evidence (read-only, data/predictions, 5:2x AM PT Dec 10)
- nhl_2026-12-10.json was generated 2026-12-10T01:11:57Z, which is **Dec 9 5:11 PM PT**. It has 504 players and 1,008 markets. All 1,008 have features_asof 2026-12-08, training_cutoff **2026-10-19**, and uncertainty_validated **False**. There is no Dec 10 refresh as of 5:20 AM PT. The prior file, nhl_2026-12-10_rerun.json, is from Dec 9 10:45 AM PT.
- The file's own note says: "Season roster candidates, not confirmed active lineup; probabilities conditional on positive TOI ... v3 goalie prior defaults to .900 without a cached pregame confirmation." So any p read before a re-run carries a league-average goalie and possibly scratched skaters.
- Dec 5 and Dec 9 have the same pattern: training_cutoff 2026-10-19 on every market, and uncertainty_validated False on every market.
- **model_incumbent is degenerate.** The stored incumbent mean is 0.13 shots on goal vs v3 1.38 (n 504), and 0.05 points vs v3 0.40, on Dec 10. The ratio is about 10x and the same on Dec 5 and Dec 9. Example: Colton Dach SOG v3 mean 1.55, incumbent 0.069 (pmf[0] .933). In dec09_hp the build5 / leg_diag_log "model_incumbent" is a different value (daily_plan p_floor), labelled logging only, so I found no consumer that selects or prices on this file field. Any analysis that compares "v3 vs incumbent" from the predictions JSON is comparing against a broken baseline.

## Corroboration
Scout #286 says 483 of 531 near-tip NHL legs scored from models 12-48h old. Legs on models older than 24h hit -4.5pp vs cal (n 76, se 4.3). That is not significant, but the direction matches the mechanism above.

## Reproduction
python3: load data/predictions/nhl_2026-12-10.json. Count markets[*].features_asof, training_cutoff and uncertainty_validated, then compare markets[*].mean with markets[*].model_incumbent.mean per market.

## Money at stake
Low today. Tickets are $1, the bankroll is about $9, and the latest placed tickets (DEC09A) were all CBB. NHL props are eligible for the >= .80 pool, though, and a .900 default goalie on a night with a backup in net biases every opposing skater's SOG and points p. This grows with stakes.

## Confidence
High on the file facts. Moderate that it costs hit rate (scout #286 n 76 is underpowered). Unknown on whether model_incumbent is read anywhere outside the dirs I searched (scripts/, dec09_hp, codex_manager, MR, SL, issues_bot).

## Concrete tests
1. **Issues / Codex Manager:** add an NHL predict re-run after goalie confirmations (about 3 hours before first puck). Write predictions/*_HHMM.json the way NBA already does (nba_2026-12-10_1045 / _1712), and stamp goalie_confirmed per game.
2. **Strategy Lab (forward, shadow):** score NHL legs at >= .80 by model age (< 6h vs > 12h) and by goalie confirmed vs default. Kill if the gap is within 1.5pp after 400 legs per bucket (scout #286's rule).
3. **Bugs:** find the writer of markets[*].model_incumbent in the NHL predict path, then fix it or drop it. Assert incumbent mean / v3 mean is in [0.5, 2] across the file.

Responsible: Issues (refresh cadence), Codex Manager (NHL model/training cutoff), Bugs (incumbent field), Strategy Lab (forward test).

