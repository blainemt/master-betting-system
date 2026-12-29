# AFL-13 — Start-time forensics, multi-season NFL, paid data, and cross-batch registry

Research and paper trading only.

- Main batch: 8cd20021201142768ccdb0e42783286c; final successful shards: 36/36.
- Estimated total cost including staging and retries: USD 0.0174; remaining balance: USD 55.5264.
- Cleanup errors: []; AFL-13 sandboxes remaining: [].
- Maximum game date: 2026-12-26; rows on or after 2026-12-27: 0; protected databases staged: 0.
- Chronological folds: 289; game overlap: 0.
- Logged tests: 1202; BH passes: 0; Bonferroni passes: 0; **promoted: 0**.

## Track 1 — Start-time and ge3 forensic audit

Original AFL-12 result reproduced: 113 fills, 29 games, 6 dates, ROI +54.3%.

Canonical schedule covers 9223 games; 753 games have recorded start times differing by more than one minute. The canonical cutoff is the earliest plausible scheduled start across sources. No outcome or post-start information was used.

Of the 113 fills, **0** were posted or filled at or after canonical tipoff; **113** were confirmed pregame by an independent sportsbook or schedule source; **113** belonged to games with conflicting start times. Verdict: **genuine_pregame_timing**.

Median posting time was 78.3 minutes before canonical tipoff; median fill time was 22.5 minutes before it. Minimum fill lead was 16.1 minutes.

| Forensic subset | Result |
|---|---|
| canonical_pregame | +54.3% (n=113, 29 games, 6 dates; t=7.37/5.85; excl. top=+53.0%) |
| canonical_poststart | 0 bets |
| independent_confirmed_pregame | +54.3% (n=113, 29 games, 6 dates; t=7.37/5.85; excl. top=+53.0%) |
| no_independent_start | 0 bets |
| conflicting_start_times | +54.3% (n=113, 29 games, 6 dates; t=7.37/5.85; excl. top=+53.0%) |
| agreeing_start_times | 0 bets |
| fill_within_5m | 0 bets |
| fill_5_to_15m | 0 bets |
| fill_15_to_30m | +46.1% (n=61, 21 games, 6 dates; t=5.33/4.96; excl. top=+44.7%) |
| fill_over_30m | +66.3% (n=52, 20 games, 6 dates; t=5.34/4.84; excl. top=+63.1%) |
| first_fill_per_game | +24.3% (n=29, 29 games, 6 dates; t=2.06/1.93; excl. top=+20.9%) |
| first_fill_per_ticker | +54.3% (n=113, 29 games, 6 dates; t=7.37/5.85; excl. top=+53.0%) |

Breakdown by sport:

| Value | Fills | Games | ROI |
|---|---:|---:|---:|
| NBA | 94 | 16 | +60.6% |
| NHL | 19 | 13 | +18.6% |

Breakdown by game_date:

| Value | Fills | Games | ROI |
|---|---:|---:|---:|
| 2026-12-03 | 7 | 1 | +169.9% |
| 2026-12-04 | 9 | 4 | +66.3% |
| 2026-12-05 | 14 | 9 | -10.0% |
| 2026-12-06 | 51 | 8 | +58.7% |
| 2026-12-07 | 18 | 6 | +45.0% |
| 2026-12-08 | 14 | 1 | +71.1% |

Breakdown by post_src:

| Value | Fills | Games | ROI |
|---|---:|---:|---:|
| nightly_game_lines | 2 | 1 | +26.9% |
| quote_time_log | 111 | 28 | +55.0% |

Breakdown by fill_src:

| Value | Fills | Games | ROI |
|---|---:|---:|---:|
| nightly_game_lines | 111 | 28 | +55.0% |
| quote_time_log | 2 | 1 | +26.9% |

### Canonical rerun

| Test | Posted | Result |
|---|---:|---|
| canonical / 30m / up>=0.02 / bid / none / cross / buffer0m / all | 43091 | -4.3% (n=8969, 1039 games, 63 dates; t=-2.94/-3.31; excl. top=-4.3%) |
| canonical / 30m / up>=0.02 / bid / none / cross / buffer0m / ge3 | 9817 | -2.8% (n=2852, 185 games, 18 dates; t=-1.78/-1.79; excl. top=-2.9%) |
| canonical / 30m / up>=0.02 / bid / none / cross / buffer0m / independent_all | 19597 | -2.0% (n=4758, 369 games, 40 dates; t=-1.13/-1.18; excl. top=-2.1%) |
| canonical / 30m / up>=0.03 / bid / none / cross / buffer0m / all | 35142 | -4.1% (n=7160, 979 games, 63 dates; t=-2.50/-2.80; excl. top=-4.1%) |
| canonical / 30m / up>=0.03 / bid / none / cross / buffer0m / ge3 | 5969 | -1.6% (n=1708, 155 games, 18 dates; t=-0.74/-0.73; excl. top=-1.7%) |
| canonical / 30m / up>=0.03 / bid / none / cross / buffer0m / independent_all | 13813 | -1.3% (n=3351, 336 games, 40 dates; t=-0.59/-0.60; excl. top=-1.4%) |
| canonical / 30m / up>=0.05 / bid / none / cross / buffer0m / all | 26147 | -4.2% (n=5199, 877 games, 62 dates; t=-2.25/-2.98; excl. top=-4.3%) |
| canonical / 30m / up>=0.05 / bid / none / cross / buffer0m / ge3 | 2697 | +0.2% (n=768, 106 games, 17 dates; t=0.05/0.05; excl. top=-0.0%) |
| canonical / 30m / up>=0.05 / bid / none / cross / buffer0m / independent_all | 8189 | -2.1% (n=2018, 278 games, 39 dates; t=-0.69/-0.85; excl. top=-2.1%) |
| canonical / 60m / up>=0.02 / bid / none / cross / buffer0m / all | 41897 | -4.4% (n=8910, 1038 games, 63 dates; t=-2.97/-3.36; excl. top=-4.4%) |
| canonical / 60m / up>=0.02 / bid / none / cross / buffer0m / ge3 | 9817 | -2.8% (n=2852, 185 games, 18 dates; t=-1.78/-1.79; excl. top=-2.9%) |
| canonical / 60m / up>=0.02 / bid / none / cross / buffer0m / independent_all | 18852 | -2.2% (n=4699, 368 games, 40 dates; t=-1.19/-1.25; excl. top=-2.2%) |
| canonical / 60m / up>=0.03 / bid / none / cross / buffer0m / all | 34148 | -4.1% (n=7127, 979 games, 63 dates; t=-2.51/-2.80; excl. top=-4.2%) |
| canonical / 60m / up>=0.03 / bid / none / cross / buffer0m / ge3 | 5969 | -1.6% (n=1708, 155 games, 18 dates; t=-0.74/-0.73; excl. top=-1.7%) |
| canonical / 60m / up>=0.03 / bid / none / cross / buffer0m / independent_all | 13229 | -1.4% (n=3318, 336 games, 40 dates; t=-0.60/-0.61; excl. top=-1.4%) |
| canonical / 60m / up>=0.05 / bid / none / cross / buffer0m / all | 25507 | -4.1% (n=5172, 876 games, 62 dates; t=-2.17/-2.86; excl. top=-4.1%) |
| canonical / 60m / up>=0.05 / bid / none / cross / buffer0m / ge3 | 2697 | +0.2% (n=768, 106 games, 17 dates; t=0.05/0.05; excl. top=-0.0%) |
| canonical / 60m / up>=0.05 / bid / none / cross / buffer0m / independent_all | 7851 | -1.6% (n=1991, 277 games, 39 dates; t=-0.54/-0.66; excl. top=-1.7%) |
| canonical / 30m / up>=0.02 / bid / cancel2c / cross / buffer0m / all | 43091 | -3.8% (n=8289, 1028 games, 63 dates; t=-2.49/-2.79; excl. top=-3.9%) |
| canonical / 30m / up>=0.02 / bid / cancel2c / cross / buffer0m / ge3 | 9817 | -1.2% (n=2284, 184 games, 18 dates; t=-0.64/-0.59; excl. top=-1.2%) |
| canonical / 30m / up>=0.02 / bid / cancel2c / cross / buffer0m / independent_all | 19597 | -1.1% (n=4177, 368 games, 40 dates; t=-0.57/-0.59; excl. top=-1.2%) |
| canonical / 30m / up>=0.03 / bid / cancel2c / cross / buffer0m / all | 35142 | -3.9% (n=6716, 962 games, 63 dates; t=-2.27/-2.51; excl. top=-3.9%) |
| canonical / 30m / up>=0.03 / bid / cancel2c / cross / buffer0m / ge3 | 5969 | -1.0% (n=1373, 152 games, 18 dates; t=-0.36/-0.32; excl. top=-1.1%) |
| canonical / 30m / up>=0.03 / bid / cancel2c / cross / buffer0m / independent_all | 13813 | -1.1% (n=3003, 333 games, 40 dates; t=-0.44/-0.44; excl. top=-1.1%) |
| canonical / 30m / up>=0.05 / bid / cancel2c / cross / buffer0m / all | 26147 | -3.9% (n=4956, 858 games, 62 dates; t=-2.01/-2.67; excl. top=-3.9%) |
| canonical / 30m / up>=0.05 / bid / cancel2c / cross / buffer0m / ge3 | 2697 | +3.0% (n=618, 101 games, 17 dates; t=0.78/0.81; excl. top=+2.7%) |
| canonical / 30m / up>=0.05 / bid / cancel2c / cross / buffer0m / independent_all | 8189 | -1.5% (n=1860, 274 games, 39 dates; t=-0.47/-0.57; excl. top=-1.6%) |
| canonical / 60m / up>=0.02 / bid / cancel2c / cross / buffer0m / all | 41897 | -3.9% (n=8230, 1027 games, 63 dates; t=-2.54/-2.85; excl. top=-3.9%) |
| canonical / 60m / up>=0.02 / bid / cancel2c / cross / buffer0m / ge3 | 9817 | -1.2% (n=2284, 184 games, 18 dates; t=-0.64/-0.59; excl. top=-1.2%) |
| canonical / 60m / up>=0.02 / bid / cancel2c / cross / buffer0m / independent_all | 18852 | -1.3% (n=4118, 367 games, 40 dates; t=-0.64/-0.66; excl. top=-1.3%) |
| canonical / 60m / up>=0.03 / bid / cancel2c / cross / buffer0m / all | 34148 | -3.9% (n=6683, 962 games, 63 dates; t=-2.28/-2.52; excl. top=-3.9%) |
| canonical / 60m / up>=0.03 / bid / cancel2c / cross / buffer0m / ge3 | 5969 | -1.0% (n=1373, 152 games, 18 dates; t=-0.36/-0.32; excl. top=-1.1%) |
| canonical / 60m / up>=0.03 / bid / cancel2c / cross / buffer0m / independent_all | 13229 | -1.1% (n=2970, 333 games, 40 dates; t=-0.45/-0.45; excl. top=-1.2%) |
| canonical / 60m / up>=0.05 / bid / cancel2c / cross / buffer0m / all | 25507 | -3.7% (n=4929, 857 games, 62 dates; t=-1.92/-2.55; excl. top=-3.7%) |
| canonical / 60m / up>=0.05 / bid / cancel2c / cross / buffer0m / ge3 | 2697 | +3.0% (n=618, 101 games, 17 dates; t=0.78/0.81; excl. top=+2.7%) |
| canonical / 60m / up>=0.05 / bid / cancel2c / cross / buffer0m / independent_all | 7851 | -1.0% (n=1833, 273 games, 39 dates; t=-0.32/-0.38; excl. top=-1.1%) |
| canonical / 30m / up>=0.02 / bid+0.01 / none / cross / buffer0m / all | 28333 | -3.4% (n=8724, 1050 games, 63 dates; t=-3.09/-3.39; excl. top=-3.4%) |
| canonical / 30m / up>=0.02 / bid+0.01 / none / cross / buffer0m / ge3 | 7248 | -2.8% (n=3208, 189 games, 18 dates; t=-1.94/-2.06; excl. top=-2.8%) |
| canonical / 30m / up>=0.02 / bid+0.01 / none / cross / buffer0m / independent_all | 12678 | -2.5% (n=5081, 373 games, 40 dates; t=-1.77/-2.15; excl. top=-2.6%) |
| canonical / 60m / up>=0.02 / bid+0.01 / none / cross / buffer0m / all | 27848 | -3.5% (n=8659, 1049 games, 63 dates; t=-3.18/-3.49; excl. top=-3.5%) |
| canonical / 60m / up>=0.02 / bid+0.01 / none / cross / buffer0m / ge3 | 7248 | -2.8% (n=3208, 189 games, 18 dates; t=-1.94/-2.06; excl. top=-2.8%) |
| canonical / 60m / up>=0.02 / bid+0.01 / none / cross / buffer0m / independent_all | 12371 | -2.7% (n=5016, 372 games, 40 dates; t=-1.89/-2.27; excl. top=-2.8%) |
| canonical / 30m / up>=0.05 / bid / cancel3c / cross / buffer0m / all | 26147 | -4.0% (n=5088, 865 games, 62 dates; t=-2.12/-2.84; excl. top=-4.1%) |
| canonical / 30m / up>=0.05 / bid / cancel3c / cross / buffer0m / ge3 | 2697 | +1.8% (n=701, 105 games, 17 dates; t=0.48/0.51; excl. top=+1.6%) |
| canonical / 30m / up>=0.05 / bid / cancel3c / cross / buffer0m / independent_all | 8189 | -1.6% (n=1951, 277 games, 39 dates; t=-0.52/-0.65; excl. top=-1.7%) |
| canonical / 60m / up>=0.05 / bid / cancel3c / cross / buffer0m / all | 25507 | -3.9% (n=5061, 864 games, 62 dates; t=-2.03/-2.71; excl. top=-3.9%) |
| canonical / 60m / up>=0.05 / bid / cancel3c / cross / buffer0m / ge3 | 2697 | +1.8% (n=701, 105 games, 17 dates; t=0.48/0.51; excl. top=+1.6%) |
| canonical / 60m / up>=0.05 / bid / cancel3c / cross / buffer0m / independent_all | 7851 | -1.2% (n=1924, 276 games, 39 dates; t=-0.37/-0.45; excl. top=-1.2%) |
| canonical / 30m / up>=0.02 / bid / none / cross / buffer0m / delayed / all | 38857 | -3.0% (n=6973, 982 games, 62 dates; t=-1.90/-1.97; excl. top=-3.0%) |
| canonical / 30m / up>=0.02 / bid / none / cross / buffer0m / delayed / ge3 | 9473 | -3.5% (n=2541, 185 games, 18 dates; t=-1.97/-2.19; excl. top=-3.6%) |
| canonical / 30m / up>=0.02 / bid / none / cross / buffer0m / delayed / independent_all | 17131 | -1.4% (n=3919, 362 games, 40 dates; t=-0.75/-0.67; excl. top=-1.4%) |
| canonical / 60m / up>=0.02 / bid / none / cross / buffer0m / delayed / all | 37545 | -2.9% (n=6916, 982 games, 62 dates; t=-1.83/-1.93; excl. top=-2.9%) |
| canonical / 60m / up>=0.02 / bid / none / cross / buffer0m / delayed / ge3 | 9473 | -3.5% (n=2541, 185 games, 18 dates; t=-1.97/-2.19; excl. top=-3.6%) |
| canonical / 60m / up>=0.02 / bid / none / cross / buffer0m / delayed / independent_all | 16318 | -1.2% (n=3862, 362 games, 40 dates; t=-0.64/-0.59; excl. top=-1.2%) |
| canonical / 30m / up>=0.05 / bid / none / cross / buffer0m / delayed / all | 24423 | -2.7% (n=4020, 822 games, 61 dates; t=-1.31/-1.73; excl. top=-2.7%) |
| canonical / 30m / up>=0.05 / bid / none / cross / buffer0m / delayed / ge3 | 2599 | +1.1% (n=706, 101 games, 17 dates; t=0.27/0.27; excl. top=+0.8%) |
| canonical / 30m / up>=0.05 / bid / none / cross / buffer0m / delayed / independent_all | 7452 | +0.5% (n=1627, 267 games, 39 dates; t=0.17/0.22; excl. top=+0.4%) |
| canonical / 60m / up>=0.05 / bid / none / cross / buffer0m / delayed / all | 23861 | -2.5% (n=3988, 820 games, 61 dates; t=-1.24/-1.63; excl. top=-2.6%) |
| canonical / 60m / up>=0.05 / bid / none / cross / buffer0m / delayed / ge3 | 2599 | +1.1% (n=706, 101 games, 17 dates; t=0.27/0.27; excl. top=+0.8%) |
| canonical / 60m / up>=0.05 / bid / none / cross / buffer0m / delayed / independent_all | 7151 | +1.0% (n=1595, 265 games, 39 dates; t=0.31/0.42; excl. top=+0.9%) |
| canonical / afl11 / up>=0.02 / bid / none / cross / buffer0m / all | 36447 | +4.7% (n=1118, 144 games, 18 dates; t=1.57/1.10; excl. top=+4.6%) |
| canonical / afl11 / up>=0.02 / bid / none / cross / buffer0m / ge3 | 799 | +54.3% (n=113, 29 games, 6 dates; t=7.37/5.85; excl. top=+53.0%) |
| canonical / afl11 / up>=0.02 / bid / none / cross / buffer0m / independent_all | 14985 | +4.7% (n=1118, 144 games, 18 dates; t=1.57/1.10; excl. top=+4.6%) |
| canonical / afl11 / up>=0.03 / bid / none / cross / buffer0m / all | 30643 | +6.2% (n=733, 120 games, 17 dates; t=1.60/1.36; excl. top=+5.9%) |
| canonical / afl11 / up>=0.03 / bid / none / cross / buffer0m / ge3 | 547 | +60.4% (n=79, 20 games, 6 dates; t=7.39/8.37; excl. top=+59.1%) |
| canonical / afl11 / up>=0.03 / bid / none / cross / buffer0m / independent_all | 11038 | +6.2% (n=733, 120 games, 17 dates; t=1.60/1.36; excl. top=+5.9%) |
| canonical / afl11 / up>=0.05 / bid / none / cross / buffer0m / all | 23507 | +7.0% (n=369, 88 games, 17 dates; t=1.25/0.95; excl. top=+6.6%) |
| canonical / afl11 / up>=0.05 / bid / none / cross / buffer0m / ge3 | 291 | +62.3% (n=58, 11 games, 5 dates; t=8.23/8.19; excl. top=+60.8%) |
| canonical / afl11 / up>=0.05 / bid / none / cross / buffer0m / independent_all | 6900 | +7.0% (n=369, 88 games, 17 dates; t=1.25/0.95; excl. top=+6.6%) |
| canonical / 30m / up>=0.02 / bid / none / cross / buffer5m / all | 42472 | -4.3% (n=8947, 1039 games, 63 dates; t=-2.91/-3.28; excl. top=-4.3%) |
| canonical / 30m / up>=0.02 / bid / none / cross / buffer5m / ge3 | 9816 | -2.9% (n=2840, 185 games, 18 dates; t=-1.83/-1.81; excl. top=-3.0%) |
| canonical / 30m / up>=0.02 / bid / none / cross / buffer5m / independent_all | 19382 | -2.1% (n=4747, 369 games, 40 dates; t=-1.16/-1.21; excl. top=-2.1%) |
| canonical / 60m / up>=0.02 / bid / none / cross / buffer5m / all | 39903 | -4.3% (n=8888, 1038 games, 63 dates; t=-2.95/-3.33; excl. top=-4.4%) |
| canonical / 60m / up>=0.02 / bid / none / cross / buffer5m / ge3 | 9816 | -2.9% (n=2840, 185 games, 18 dates; t=-1.83/-1.81; excl. top=-3.0%) |
| canonical / 60m / up>=0.02 / bid / none / cross / buffer5m / independent_all | 18077 | -2.2% (n=4688, 368 games, 40 dates; t=-1.22/-1.28; excl. top=-2.3%) |
| canonical / afl11 / up>=0.02 / bid / none / cross / buffer5m / all | 36392 | +4.9% (n=1108, 144 games, 18 dates; t=1.60/1.12; excl. top=+4.7%) |
| canonical / afl11 / up>=0.02 / bid / none / cross / buffer5m / ge3 | 799 | +54.3% (n=113, 29 games, 6 dates; t=7.37/5.85; excl. top=+53.0%) |
| canonical / afl11 / up>=0.02 / bid / none / cross / buffer5m / independent_all | 14989 | +4.9% (n=1108, 144 games, 18 dates; t=1.60/1.12; excl. top=+4.7%) |
| canonical / 30m / unconditional / bid / none / cross / buffer0m / all | 127808 | -4.3% (n=7130, 205 games, 18 dates; t=-3.45/-3.55; excl. top=-4.4%) |
| canonical / 30m / unconditional / bid / none / cross / buffer0m / ge3 | 34416 | -4.3% (n=7054, 201 games, 18 dates; t=-3.37/-3.48; excl. top=-4.4%) |
| canonical / 30m / unconditional / bid / none / cross / buffer0m / independent_all | 74861 | -4.3% (n=7130, 205 games, 18 dates; t=-3.45/-3.55; excl. top=-4.4%) |

Interpretation: the ge3 fills were genuinely pregame according to every recorded start time. AFL-12 already used the earliest recorded time for all 113 fills. For 111 of 113 fills, sportsbook commence times were 10 minutes later than the AFL-12/Kalshi and league-feature times; the other 2 agreed. This discrepancy therefore did not admit in-game quotes.
The anomaly is instead associated with retrospective quote-availability selection and concentrated correlated contracts. The 113 fills won 85.0% of the time at a median limit of 0.56, while the mean last pregame midpoint was 0.537. The other 1,008 fills from the same signal (fewer than 3 subsequent observations) returned -1.2%. Taking only the first fill per game reduced ROI to +24.3% (t=2.06/1.93).
Canonical filtering removed 662 quote events across the full quote stream.

Full fill-level and game-level evidence: ge3_forensic_fills.parquet and ge3_forensic_games.parquet. Canonical schedule: canonical_tipoff_utc.parquet.

## Track 2 — NFL expanding walk-forward, 2010–2026

Each season from 2010 through 2026 was predicted using only earlier seasons. One side per game was selected by predicted edge. Pushes return the stake. Recorded-vig tests use nflverse prices, with SBR closing totals as fallback, and use −110 only when recorded prices are unavailable.

Observed NFL temperature and wind and actual starting-quarterback fields may not have been known before kickoff. Separate models exclude observed weather; quarterback fields are excluded from all models.

| Model | OOS games | Brier improvement | Edge > 0.02 | Edge > 0.04 | Edge > 0.06 | 2020–2026, edge > 0.02 |
|---|---:|---:|---|---|---|---|
| NFL / Total / standard / ridge | 4591 | -0.00048 | +2.4% (n=1056, 1056 games, 498 dates; t=0.82/0.83; excl. top=+2.3%) | -1.0% (n=486, 486 games, 290 dates; t=-0.22/-0.24; excl. top=-1.1%) | +4.7% (n=208, 208 games, 157 dates; t=0.72/0.77; excl. top=+4.3%) | -0.6% (n=413, 413 games, 195 dates; t=-0.12/-0.13; excl. top=-0.8%) |
| NFL / Total / recorded / ridge | 4591 | -0.00048 | +2.6% (n=1489, 1489 games, 579 dates; t=1.02/1.00; excl. top=+2.5%) | +2.6% (n=686, 686 games, 368 dates; t=0.69/0.75; excl. top=+2.4%) | +5.4% (n=331, 331 games, 216 dates; t=1.02/1.06; excl. top=+5.1%) | +1.8% (n=496, 496 games, 217 dates; t=0.42/0.44; excl. top=+1.6%) |
| NFL / Spread / standard / ridge | 4591 | -0.00014 | -0.3% (n=1037, 1037 games, 457 dates; t=-0.10/-0.10; excl. top=-0.4%) | -1.4% (n=368, 368 games, 232 dates; t=-0.28/-0.26; excl. top=-1.6%) | +4.5% (n=106, 106 games, 88 dates; t=0.48/0.49; excl. top=+3.6%) | -2.7% (n=556, 556 games, 208 dates; t=-0.68/-0.68; excl. top=-2.9%) |
| NFL / Spread / recorded / ridge | 4591 | -0.00019 | +1.2% (n=1485, 1485 games, 543 dates; t=0.48/0.46; excl. top=+1.1%) | +0.8% (n=567, 567 games, 314 dates; t=0.19/0.18; excl. top=+0.6%) | +6.8% (n=176, 176 games, 129 dates; t=0.93/0.97; excl. top=+6.2%) | -1.9% (n=647, 647 games, 222 dates; t=-0.50/-0.49; excl. top=-2.0%) |
| NFL / Total / standard / no_observed_weather | 4591 | -0.00051 | -1.4% (n=491, 491 games, 312 dates; t=-0.32/-0.31; excl. top=-1.5%) | -2.1% (n=78, 78 games, 74 dates; t=-0.19/-0.19; excl. top=-3.3%) | +27.3% (n=12, 12 games, 12 dates; t=1.01/1.01; excl. top=+21.5%) | -5.5% (n=193, 193 games, 112 dates; t=-0.80/-0.77; excl. top=-6.0%) |
| NFL / Total / recorded / no_observed_weather | 4591 | -0.00051 | +1.8% (n=908, 908 games, 469 dates; t=0.55/0.53; excl. top=+1.6%) | -1.0% (n=226, 226 games, 180 dates; t=-0.16/-0.16; excl. top=-1.5%) | -9.3% (n=37, 37 games, 35 dates; t=-0.57/-0.54; excl. top=-12.4%) | -1.9% (n=290, 290 games, 150 dates; t=-0.34/-0.34; excl. top=-2.3%) |
| NFL / Spread / standard / no_observed_weather | 4591 | -0.00012 | -3.5% (n=585, 585 games, 300 dates; t=-0.89/-0.89; excl. top=-3.6%) | -2.1% (n=155, 155 games, 112 dates; t=-0.27/-0.26; excl. top=-2.7%) | +9.1% (n=35, 35 games, 28 dates; t=0.56/0.50; excl. top=+6.7%) | -2.4% (n=378, 378 games, 167 dates; t=-0.50/-0.51; excl. top=-2.7%) |
| NFL / Spread / recorded / no_observed_weather | 4591 | -0.00015 | -1.6% (n=991, 991 games, 420 dates; t=-0.51/-0.50; excl. top=-1.7%) | +3.7% (n=258, 258 games, 166 dates; t=0.61/0.58; excl. top=+3.3%) | +3.0% (n=53, 53 games, 41 dates; t=0.23/0.22; excl. top=+1.1%) | -2.7% (n=492, 492 games, 191 dates; t=-0.63/-0.67; excl. top=-2.9%) |
| NFL / Total / standard / trees | 4591 | 0.00020 | +2.1% (n=43, 43 games, 38 dates; t=0.14/0.14; excl. top=-0.0%) | -100.0% (n=1, 1 games, 1 dates; t=—/—; excl. top=—) | 0 bets | -41.3% (n=13, 13 games, 13 dates; t=-1.62/-1.62; excl. top=-52.3%) |
| NFL / Spread / standard / trees | 4591 | 0.00024 | +32.2% (n=13, 13 games, 13 dates; t=1.26/1.26; excl. top=+27.3%) | 0 bets | 0 bets | -4.5% (n=4, 4 games, 4 dates; t=-0.08/-0.08; excl. top=-36.4%) |
| NFL / Total / api_open / ridge | 20 | 0.00245 | +12.6% (n=5, 5 games, 3 dates; t=0.28/0.27; excl. top=-6.9%) | -100.0% (n=1, 1 games, 1 dates; t=—/—; excl. top=—) | 0 bets | +12.6% (n=5, 5 games, 3 dates; t=0.28/0.27; excl. top=-6.9%) |
| NFL / Total / api_close / ridge | 20 | 0.00214 | -13.5% (n=5, 5 games, 3 dates; t=-0.25/-0.30; excl. top=-49.0%) | -100.0% (n=1, 1 games, 1 dates; t=—/—; excl. top=—) | 0 bets | -13.5% (n=5, 5 games, 3 dates; t=-0.25/-0.30; excl. top=-49.0%) |
| NFL / Total / sbr_open / ridge | 2908 | 0.00124 | +9.3% (n=624, 624 games, 306 dates; t=2.48/2.62; excl. top=+9.2%) | +12.4% (n=295, 295 games, 188 dates; t=2.29/2.40; excl. top=+12.1%) | +28.4% (n=128, 128 games, 102 dates; t=3.64/3.63; excl. top=+27.9%) | +5.4% (n=126, 126 games, 60 dates; t=0.65/0.71; excl. top=+4.7%) |
| NFL / Spread / api_open / ridge | 20 | 0.00849 | +34.2% (n=4, 4 games, 3 dates; t=0.83/1.40; excl. top=+15.2%) | +38.5% (n=1, 1 games, 1 dates; t=—/—; excl. top=—) | 0 bets | +34.2% (n=4, 4 games, 3 dates; t=0.83/1.40; excl. top=+15.2%) |
| NFL / Spread / api_close / ridge | 20 | 0.00669 | -0.8% (n=3, 3 games, 3 dates; t=-0.02/-0.02; excl. top=-23.2%) | -100.0% (n=1, 1 games, 1 dates; t=—/—; excl. top=—) | 0 bets | -0.8% (n=3, 3 games, 3 dates; t=-0.02/-0.02; excl. top=-23.2%) |
| NFL / Total / sbr_open / no_observed_weather | 2908 | 0.00048 | +6.7% (n=368, 368 games, 237 dates; t=1.37/1.34; excl. top=+6.5%) | +13.5% (n=64, 64 games, 62 dates; t=1.16/1.20; excl. top=+12.3%) | +43.5% (n=14, 14 games, 14 dates; t=2.00/2.00; excl. top=+39.9%) | +1.5% (n=95, 95 games, 46 dates; t=0.16/0.16; excl. top=+0.6%) |

Models using observed weather are diagnostic only and cannot be promoted. SBR opening totals have no recorded opening prices; they are evaluated at assumed −110 and are likewise ineligible for promotion. The direct event_odds NFL files contain mostly player props and alternate lines; only 20 games per market and phase yielded usable two-sided prices.

### Per-season ROI at edge > 0.02

| Season | Total / standard / ridge | Total / recorded / ridge | Spread / standard / ridge | Spread / recorded / ridge | Total / standard / no_observed_weather | Total / recorded / no_observed_weather | Spread / standard / no_observed_weather | Spread / recorded / no_observed_weather | Total / standard / trees | Spread / standard / trees |
|---|---|---|---|---|---|---|---|---|---|---|
| 2010 | -1.8% (71) | +5.7% (107) | +20.2% (54) | +14.4% (102) | -9.3% (39) | +9.2% (73) | +10.5% (38) | +6.8% (78) | -18.2% (7) | +90.9% (3) |
| 2011 | +2.8% (79) | -2.8% (112) | +4.0% (79) | +3.3% (124) | +0.0% (22) | -9.1% (55) | -2.1% (43) | +6.6% (79) | +43.2% (4) | — (0) |
| 2012 | +21.7% (62) | +2.4% (106) | +9.8% (54) | +7.3% (110) | +10.9% (31) | +19.5% (59) | -1.8% (36) | -11.2% (81) | +90.9% (1) | +90.9% (1) |
| 2013 | +6.3% (71) | +10.9% (94) | -35.7% (64) | -37.5% (95) | -1.2% (30) | +5.9% (70) | -19.2% (26) | -20.0% (67) | -4.5% (4) | -100.0% (1) |
| 2014 | +4.0% (57) | -9.6% (91) | +14.1% (36) | +13.7% (59) | +5.7% (38) | +5.1% (67) | -20.5% (12) | -13.8% (25) | +90.9% (2) | — (0) |
| 2015 | +10.2% (65) | +8.6% (110) | +29.0% (37) | +29.6% (66) | +13.1% (27) | +8.8% (63) | -4.5% (8) | +22.6% (28) | +27.3% (6) | — (0) |
| 2016 | -16.5% (80) | -11.3% (112) | -20.8% (41) | +0.4% (75) | -9.3% (40) | -17.6% (71) | -52.3% (12) | -15.1% (39) | +90.9% (1) | — (0) |
| 2017 | +15.3% (53) | +9.1% (86) | -4.3% (46) | -13.8% (77) | +31.2% (16) | +21.0% (42) | -18.2% (7) | +3.6% (33) | -36.4% (3) | -4.5% (2) |
| 2018 | +20.4% (50) | +10.7% (91) | +18.7% (37) | +17.9% (61) | +2.2% (29) | +0.4% (70) | +14.5% (10) | +21.4% (32) | — (0) | +90.9% (1) |
| 2019 | -9.8% (55) | +9.3% (84) | +9.9% (33) | +15.8% (69) | -11.9% (26) | -2.1% (48) | +1.8% (15) | +13.4% (37) | +90.9% (2) | +90.9% (1) |
| 2020 | -14.1% (60) | -3.8% (90) | -23.6% (45) | -13.9% (72) | -21.8% (33) | -6.8% (72) | -0.4% (23) | -14.1% (43) | -100.0% (2) | — (0) |
| 2021 | -1.5% (94) | +2.0% (121) | +0.6% (131) | +0.6% (164) | -9.2% (60) | -2.8% (96) | -5.4% (103) | +1.8% (144) | -100.0% (1) | -100.0% (1) |
| 2022 | +14.1% (36) | +12.2% (60) | +7.3% (90) | +2.8% (122) | +31.2% (16) | +12.0% (33) | +26.2% (50) | +8.5% (98) | — (0) | — (0) |
| 2023 | +10.1% (72) | +9.0% (71) | +4.9% (73) | +7.5% (73) | -8.1% (27) | -1.0% (27) | +6.1% (55) | +2.9% (54) | -100.0% (1) | — (0) |
| 2024 | -21.4% (62) | -21.3% (62) | -5.4% (105) | -6.1% (106) | -11.0% (44) | -14.7% (46) | -19.0% (79) | -14.6% (82) | -36.4% (6) | — (0) |
| 2025 | +20.6% (38) | +17.9% (39) | -4.5% (69) | -1.5% (69) | +52.7% (10) | +52.6% (10) | -9.1% (42) | -13.0% (44) | +27.3% (3) | — (0) |
| 2026 | +1.1% (51) | +4.8% (53) | -15.6% (43) | -11.1% (41) | -36.4% (3) | -3.2% (6) | -4.5% (26) | -7.2% (27) | — (0) | +27.3% (3) |

## Track 3 — Paid-data audit

| Subscription | Files | Eligible inventory entries | Excluded entries |
|---|---:|---:|---:|
| pff | 21 | 0 | 21 |
| evolving_hockey | 7 | 0 | 7 |
| bball_index | 7 | 0 | 7 |
| cleaning_the_glass | 20 | 0 | 20 |
| kenpom | 16 | 0 | 16 |
| odds_api | 20919 | 39 | 0 |

PFF, Evolving-Hockey, Basketball Index, Cleaning the Glass, and KenPom have no eligible multi-date historical export on disk. Their discovered files are Dec 26 snapshots or undated season-to-date copies, so none were used for historical games. Only The Odds API had usable historical data.

| Sport / dataset / market | OOS rows | Brier improvement | t game / date | Edge > 0.02 | Edge > 0.04 |
|---|---:|---:|---|---|---|
| NBA / odds_api_close / Spread | 1662 | -0.00068 | -1.33 / -1.39 | -3.4% (n=72, 72 games, 54 dates; t=-0.30/-0.28; excl. top=-4.7%) | -20.4% (n=12, 12 games, 10 dates; t=-0.72/-0.73; excl. top=-30.5%) |
| NBA / odds_api_close / Total | 1662 | -0.00194 | -2.49 / -2.16 | -12.3% (n=208, 208 games, 118 dates; t=-1.86/-1.58; excl. top=-12.8%) | -23.7% (n=10, 10 games, 10 dates; t=-0.76/-0.76; excl. top=-36.5%) |
| NFL / odds_api_close / Spread | 514 | -0.00102 | -0.57 / -0.58 | +5.7% (n=123, 123 games, 59 dates; t=0.67/0.70; excl. top=+5.0%) | +12.7% (n=54, 54 games, 37 dates; t=1.00/1.12; excl. top=+11.1%) |
| NFL / odds_api_close / Total | 514 | -0.00085 | -0.35 / -0.34 | -0.2% (n=300, 300 games, 87 dates; t=-0.04/-0.05; excl. top=-0.5%) | -4.2% (n=142, 142 games, 64 dates; t=-0.53/-0.48; excl. top=-4.9%) |
| NHL / odds_api_close / Spread | 1878 | -0.00339 | -3.55 / -3.43 | -6.7% (n=414, 414 games, 184 dates; t=-1.26/-1.25; excl. top=-7.1%) | -7.8% (n=208, 208 games, 116 dates; t=-1.00/-0.95; excl. top=-8.7%) |
| NHL / odds_api_close / Total | 1878 | -0.00202 | -2.04 / -1.98 | -10.0% (n=410, 410 games, 157 dates; t=-2.01/-2.02; excl. top=-10.3%) | -6.0% (n=229, 229 games, 121 dates; t=-0.88/-0.85; excl. top=-6.5%) |
| NCAAF / ncaaf_draftkings_close / ML | 178 | -0.00227 | -0.39 / -0.61 | +3.7% (n=148, 148 games, 9 dates; t=0.48/0.71; excl. top=+2.3%) | +1.7% (n=114, 114 games, 9 dates; t=0.19/0.42; excl. top=-0.0%) |
| NCAAF / ncaaf_draftkings_close / Spread | 181 | -0.03216 | -3.66 / -3.73 | -25.1% (n=114, 114 games, 10 dates; t=-2.86/-3.18; excl. top=-26.1%) | -24.9% (n=96, 96 games, 8 dates; t=-2.61/-3.13; excl. top=-26.2%) |
| NCAAF / ncaaf_draftkings_close / Total | 181 | -0.01169 | -1.65 / -1.84 | -11.0% (n=112, 112 games, 10 dates; t=-1.21/-1.55; excl. top=-12.0%) | -7.4% (n=87, 87 games, 8 dates; t=-0.71/-0.77; excl. top=-8.6%) |
| NCAAF / ncaaf_draftkings_open / ML | 207 | -0.00380 | -0.64 / -1.33 | +3.7% (n=176, 176 games, 16 dates; t=0.54/0.76; excl. top=+2.6%) | +6.2% (n=132, 132 games, 15 dates; t=0.77/1.23; excl. top=+4.8%) |
| NCAAF / ncaaf_draftkings_open / Spread | 210 | -0.03449 | -3.57 / -2.69 | -24.3% (n=125, 125 games, 15 dates; t=-2.91/-2.14; excl. top=-25.3%) | -24.7% (n=109, 109 games, 13 dates; t=-2.74/-2.25; excl. top=-25.8%) |
| NCAAF / ncaaf_draftkings_open / Total | 210 | -0.01713 | -2.03 / -3.04 | -3.7% (n=171, 171 games, 17 dates; t=-0.51/-0.43; excl. top=-4.3%) | -8.9% (n=101, 101 games, 14 dates; t=-0.93/-0.66; excl. top=-10.0%) |
| MLB / mlb_sbr / Total | 4072 | -0.00022 | -0.70 / -0.68 | -3.6% (n=113, 113 games, 87 dates; t=-0.39/-0.38; excl. top=-4.6%) | +5.9% (n=26, 26 games, 18 dates; t=0.30/0.27; excl. top=+1.9%) |
| NBA / odds_api_kalshi / ML | 42 | -0.04154 | -1.70 / -1.09 | -15.3% (n=21, 21 games, 5 dates; t=-0.75/-0.69; excl. top=-22.0%) | -19.9% (n=17, 17 games, 4 dates; t=-0.94/-0.84; excl. top=-27.0%) |
| NBA / odds_api_kalshi / Spread | 155 | -0.02836 | -2.90 / -3.67 | -16.8% (n=114, 114 games, 28 dates; t=-1.91/-2.26; excl. top=-17.8%) | -22.1% (n=90, 90 games, 27 dates; t=-2.25/-2.42; excl. top=-23.4%) |
| NBA / odds_api_kalshi / Total | 149 | -0.00928 | -1.07 / -0.87 | +4.1% (n=97, 97 games, 28 dates; t=0.42/0.36; excl. top=+3.1%) | +2.8% (n=72, 72 games, 26 dates; t=0.24/0.23; excl. top=+1.4%) |
| NFL / odds_api_kalshi / ML | 0 | Insufficient chronological paid-data rows for walk-forward testing. | | | |
| NFL / odds_api_kalshi / Spread | 0 | Insufficient chronological paid-data rows for walk-forward testing. | | | |
| NFL / odds_api_kalshi / Total | 0 | Insufficient chronological paid-data rows for walk-forward testing. | | | |
| NHL / odds_api_kalshi / ML | 0 | Insufficient chronological paid-data rows for walk-forward testing. | | | |
| NHL / odds_api_kalshi / Spread | 86 | -0.02689 | -1.69 / -2.10 | -8.6% (n=72, 72 games, 17 dates; t=-0.85/-1.01; excl. top=-10.4%) | -10.7% (n=62, 62 games, 17 dates; t=-1.01/-1.05; excl. top=-12.8%) |
| NHL / odds_api_kalshi / Total | 86 | -0.01965 | -1.26 / -1.16 | -5.1% (n=64, 64 games, 15 dates; t=-0.43/-0.45; excl. top=-6.9%) | -9.2% (n=52, 52 games, 15 dates; t=-0.70/-0.55; excl. top=-11.4%) |
| NCAAB / odds_api_kalshi / ML | 34 | -0.04108 | -1.28 / -1.45 | +8.4% (n=23, 23 games, 3 dates; t=0.37/0.34; excl. top=-0.7%) | +11.8% (n=20, 20 games, 3 dates; t=0.48/0.69; excl. top=+1.6%) |
| NCAAB / odds_api_kalshi / Spread | 0 | Insufficient chronological paid-data rows for walk-forward testing. | | | |
| NCAAB / odds_api_kalshi / Total | 0 | Insufficient chronological paid-data rows for walk-forward testing. | | | |
| NBA / odds_api_open / Spread | 0 | Insufficient chronological paid-data rows for walk-forward testing. | | | |
| NBA / odds_api_open / Total | 0 | Insufficient chronological paid-data rows for walk-forward testing. | | | |
| NFL / odds_api_open / Spread | 0 | Insufficient chronological paid-data rows for walk-forward testing. | | | |
| NFL / odds_api_open / Total | 0 | Insufficient chronological paid-data rows for walk-forward testing. | | | |
| NHL / odds_api_open / Spread | 0 | Insufficient chronological paid-data rows for walk-forward testing. | | | |
| NHL / odds_api_open / Total | 0 | Insufficient chronological paid-data rows for walk-forward testing. | | | |

- NCAAB odds_api_close: no eligible rows.

- NCAAF odds_api_kalshi: no eligible rows.

Closing-line sportsbook tests use the closing price itself and are retrospective; Kalshi tests use only sportsbook observations available at or before the Kalshi quote. NCAAB remains shadow-only.

## Track 4 — AFL-1 through AFL-12 registry

12 batches, 432 completed logical shards, 522 launched shards including retries and staging, USD 0.3793 estimated spend, 29,685 unique hypotheses within batches, and 0 promoted strategies.
See master_afl1_to_12_registry.md and master_afl1_to_12_registry.json for dead ends, paper watchlists, and data gaps.

## Promotion

**0 candidate(s) cleared the full promotion bar.** No live changes were made. AFL-14 was not launched.

## Recommendation for AFL-14

AFL-14: run one preregistered paper test of NFL opening totals, the only persistent positive lead. Ingest timestamped historical opening totals with actual two-sided prices and pregame weather forecasts, then evaluate a frozen model on NFL seasons 2022–2026 without observed weather. Do not repeat post-steam maker or closing-line NFL sweeps.
