# NHL model: Elias Pettersson (#40, forward) priced off the defenseman's history (name collision)

Date: 2026-12-16, pass 166 (11:25 AM PT). Responsible: Bugs (pipeline defect: name-keyed player join). Owners informed: Codex Manager (NHL model), Bet Placer (exclude leg now).

## Claim
data/predictions/nhl_2026-12-16.json keys players by lowercase name. Vancouver has two skaters named Elias Pettersson: forward #40 (NHL id 8480012) and defenseman #25 (8483678). The file has one entry, "elias pettersson", stamped athlete_id 8480012 (the forward), but its points distribution matches the defenseman's scoring rate. The slate planner then put KXNHLPTS-26DEC16VANANA-VANEPETTERSSON40-1 NO in the calibrated pool at model_p 0.8552 / cal 0.8435 vs ask 0.48, and the plan names it the best single NHL leg (about 2.1x).

## Evidence (verified this pass)
- Model player_points for "elias pettersson": mean 0.156, pmf[0] = 0.855 (P(0 points)). model_incumbent mean 0.042. SOG mean 0.851.
- NHL API (api-web.nhle.com, read 11:3x AM PT Dec 16): forward #40 8480012 has 25 points in 26 GP (0.96/game) and 34 shots. Defenseman #25 8483678 has 5 points in 35 GP (0.143/game). The model mean of 0.156 is the defenseman's rate.
- Over all 172 players in today's file with NHL-API season stats (GP >= 5), model points mean / actual points per game: median 0.871 for players at >= 0.3 ppg. Exactly one player is below 50% of actual (actual >= 0.4 ppg): Elias Pettersson, at 16%. So this is a single identity bug, not a generic shrink.
- It is not new: the same entry (athlete_id 8480012) has points mean 0.113 on Dec 10, 0.110 on the Dec 10 rerun, and 0.108 on Dec 12.
- No placed ticket has used it yet: 0 EPETTERSSON lines in data/real_kalshi_combos.jsonl (1,324 lines).

## Reproduction
python3: load data/predictions/nhl_2026-12-16.json, print players['elias pettersson']['markets']['player_points']['mean'] and athlete_id. Then fetch https://api-web.nhle.com/v1/club-stats/VAN/now and compare points/gamesPlayed for playerId 8480012 vs 8483678.

## Money at stake
For a 0.96 ppg forward, a Poisson-type P(0 points) is about 0.38-0.45. Kalshi's 0.48 ask is roughly fair. The model's 0.84 is off by about 40 points. Any ticket with this leg has roughly half the hit rate the planner thinks it has. At current $1-$5 stakes that's direct loss per ticket. Worse, as the top "8+ points above ask" flag, it is exactly the leg an edge-ranked builder picks first, and it has been in the files since at least Dec 10.

## Confidence
High that the leg is mispriced. High that it's a name collision: the rate matches #25 and the single-key schema can't hold both players. The exact join line in the generator was not located (generator not found under scripts/).

## Concrete test
1. Bugs: key NHL players by athlete_id end to end (features, outputs, planner join on the Kalshi ticker jersey suffix). Then assert: no two rostered skaters share a key, and the stamped athlete_id's season points/GP is within 3x of the model mean. Run it on Dec 10-17 files. Expect exactly one fail today (Pettersson) and zero after the fix.
2. Bet Placer now: exclude VANEPETTERSSON40 points legs (and any VAN Pettersson SOG/points leg) until (1) lands.
3. League-wide: run the same duplicate-name check over full NHL rosters, not just today's slate. Other known pairs exist, and Sebastian Aho (CAR F / NYI D) is one example worth checking when those teams play.

