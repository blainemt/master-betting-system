# CBB regular-season p_cal rerun (2026-12-03, ~11:30 AM PT)

Blindspots pass 55: the 'all' cohort overstates regular-season spread/ML. Fix: bucket_obs uses n-weighted all minus early_min_games_lt5; build5 CBB cal_use = min(ask, p_cal_regular); floor still applies to cal_use.

## Pool (same 925-leg snapshot, recalibrated, no live refetch)

Ask in [0.50, 0.94]:

| floor | old p_cal_all | new p_cal | cal_use=min(ask,p_cal) | dropped by cal_use |
|---|---|---|---|---|
| 70% | 197 | 172 | 156 | 41 |
| 75% | 155 | 138 | 125 | 30 |
| 80% | 116 | 94 | 78 | 38 |
| 85% | 75 | 75 | 63 | 12 |

After build5 spread/bid/gap filters too: 70% 92→66 (drop 26), 75% 59→39 (20), 80% 33→20 (13), 85% 17→14 (3). Drops are mostly synthetic_alt_spread NO, then ML and a few totals. 201 TOTAL NO legs still have no 0-50% bucket (unchanged). p_cal < ask: 410 (all) → 460 (regular).

Of the 62 already-placed CBB legs (analysis only, not cancelled): 12 fail a 70% cal_use floor, 31 fail 75%, 42 fail 80%, 48 fail 85%.

## Dry-run build5 (ONLY=nhl,cbb, EXGAMES=UTAPOR, NMIN=8, MINPOSTED_FRAC=0.8, NHLMAXASK=0.895, used tickers excluded)

No rung is buildable. Posted multiples are under 80% of every target (and under 40%). Nothing was placed.

| floor | leftover legs (NHL+CBB) | posted now | posted before this fix |
|---|---|---|---|
| 80% | 21 (19+2) | 15.1x | 25.2x |
| 75% | 28 (20+8) | 29.7x | 32.9x |
| 70% | 29 (20+9) | 32.9x | 93.2x |

Remaining CBB selections are almost all high-ask spread NOs plus one 137.5 total YES; the cheaper spread/ML filler that previously padded 70% tickets is gone. NBA rungs still wait on a fresh forecast around 3:00 PM PT. Hard deadline 2:45 PM PT for any ticket with a 3:00 PM leg.


## 12:25 PM PT ask-refresh and 80%/750/1000 dry-run (no placement)

NBA forecast still `fetched_at` 2026-12-03T03:42:38Z (Dec 2, 7:42 PM PT). Not within 90 min of any Dec 3 tip (first NBA tip 4:30 PM PT, would need a forecast after 3:00 PM PT). No NBA legs added. Official injury report **12/03/26 03:15 PM ET** (12:15 PM PT) is out and includes UTA@POR (Robert Williams III Q, Chris Youngblood Q; Markkanen/JJJ/Green/Mykhailiuk/Lillard/Sharpe/Krejci/Yang Out). POR game-day filing is in, but UTA/POR legs still blocked by the forecast freshness rule. `bad_teams.txt` remains CLE (Mobley Out, Harden Q).

Live asks refetched for all 925 CBB and 263 NHL existing legs (0 missing, all still open). Regular-season `p_cal` unchanged.

Best honest 80%-floor leftover ticket: 29 legs (16 NHL + 13 CBB), 21 games, **posted 34.1x**. That is below 80% of a 50x target (need 40x) and well below 80x/200x for 100x/250x. 85% leftover posted only 3.2x. 75% leftover posted 170.5x, short of 600x/800x needed for 750x/1000x. Nothing placed; no near-even ticket.
