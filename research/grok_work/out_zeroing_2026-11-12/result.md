# Out-tagged player zeroing audit (2026-11-12 ~14:55 PT, Grok Bot, no Codex)
Pre-stated pass: every Out-tagged player's market pmf in production forecasts is a point mass at 0 and no frozen-panel row prices an Out player.
- data/predictions/nba_2026-11-12.json: 22 Out players, 110 market pmfs, 0 nonzero (all pmf=[1.0], mean 0).
- data/predictions/nba_2026-11-11.json: 49 Out players, 245 pmfs, 0 nonzero.
- Frozen panel 2026-11-12: 870 rows, 0 rows on Out players (injury tags: 814 Not listed, 56 Day-To-Day).
- research/engine/sources.py: Out -> play_probability 0 and rates mean 0, so stats are zero.
- PASS. projected_minutes(_adjusted) stays nonzero for Out players (22/22 Nov 12, e.g. Edwards 33.4, Barnes 32.6), but it's cosmetic for props.
- Caveat 1: research/engine/sports.py roster() sends Out minutes (opportunity*play_prob = 0 budget use) to the unnamed '__other__' residual, so named teammates get no vacated-minutes boost in engine sims. That matches the shelved null vacated-usage tests (Nov 5-7, Nov 10). Not a bug fix target without a positive test.
- Caveat 2: any builder that filters on projected_minutes_adjusted alone (e.g. dabble16 cands minutes_flag <25) would treat Out players as playing. cands_2026-11-12.py also checks injury_status, so it's safe there.
