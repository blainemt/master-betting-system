# Historical prop-line report

Credits: 79,561 spent; 20,439 remaining (last header 2026-10-21T13:10:07.551995Z).

| Sport | Market | Games | Book rows | Match rate | Market Brier | Model Brier | OOS paper ROI | OOS edge >=5pp ROI |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| nba | player_points | 1298 | 135660 | 99.2% | 0.2413 | 0.2517 | -3.3% | -3.7% |
| nba | player_rebounds | 1297 | 124261 | 99.1% | 0.2423 | 0.2486 | -3.3% | -1.4% |
| nba | player_assists | 1297 | 91091 | 99.2% | 0.2418 | 0.2500 | -3.8% | -0.8% |
| nba | player_threes | 1297 | 109140 | 99.0% | 0.2361 | 0.2426 | -4.7% | -2.9% |
| nfl | player_reception_yds | 561 | 49958 | 97.4% | 0.2466 | 0.2579 | 0.6% | 1.2% |
| nfl | player_receptions | 561 | 44367 | 97.5% | 0.2336 | 0.2413 | -1.8% | 0.2% |
| nfl | player_rush_yds | 560 | 23357 | 99.5% | 0.2443 | 0.2630 | -2.8% | -0.3% |
| nhl | player_points | 389 | 23032 | 97.4% | 0.2259 | 0.2265 | -6.8% | -3.2% |
| nhl | player_shots_on_goal | 389 | 32011 | 98.3% | 0.2443 | 0.2457 | -3.1% | 0.8% |

Global FDR: 0 of 277 tests passed q <= .05; 0 passed against the closing-market benchmark.

No model or tested clue beat its comparator after global FDR correction.

NBA: 1291 games; 452933 valid book rows; 7219 late rows excluded from 21 events (valid earlier repairs can retain those events); 116938 non-push matched contracts; 14 pushes; 991 unmatched contracts / 181 unique names. Books: barstool (1012 rows/17 games), betmgm (66561 rows/1252 games), betonlineag (60956 rows/1263 games), betrivers (40288 rows/1272 games), bovada (49704 rows/1258 games), draftkings (60999 rows/1276 games), fanatics (10217 rows/566 games), fanduel (51017 rows/1269 games), mybookieag (17552 rows/388 games), pointsbetus (18611 rows/421 games), unibet_us (11907 rows/416 games), williamhill_us (63370 rows/1269 games), wynnbet (739 rows/36 games).

NFL: 561 games; 117395 valid book rows; 287 late rows excluded from 2 events (valid earlier repairs can retain those events); 40957 non-push matched contracts; 0 pushes; 860 unmatched contracts / 184 unique names. Books: barstool (3180 rows/107 games), betmgm (14916 rows/543 games), betonlineag (15790 rows/559 games), betrivers (13497 rows/559 games), bovada (12841 rows/521 games), draftkings (15825 rows/560 games), fanatics (4075 rows/159 games), fanduel (14381 rows/557 games), pointsbetus (3082 rows/172 games), unibet_us (4543 rows/173 games), williamhill_us (15265 rows/555 games).

NHL: 389 games; 55043 valid book rows; 0 late rows excluded from 0 events (valid earlier repairs can retain those events); 14288 non-push matched contracts; 1 pushes; 318 unmatched contracts / 153 unique names. Books: barstool (130 rows/5 games), betmgm (11336 rows/383 games), betonlineag (12074 rows/381 games), betrivers (3917 rows/272 games), bovada (4769 rows/368 games), draftkings (12011 rows/387 games), fanatics (91 rows/5 games), fanduel (4946 rows/351 games), pointsbetus (1129 rows/44 games), unibet_us (2131 rows/92 games), williamhill_us (2433 rows/173 games), wynnbet (76 rows/4 games).

Snapshots requested five minutes before scheduled start; the API returns the nearest earlier snapshot. These are real pregame closing proxies, not guaranteed final executable closes. Market probabilities use the latest valid snapshot per book, devig each paired quote multiplicatively, then average only books at the same strike. Discrete model probabilities condition on no push; continuous yardage CDFs retain the production no-atom approximation. Pushes are excluded. Paper bets use the modal strike (coverage, then closest to 50%), one per player/game/market; side has model probability above market no-vig. Edge 5 means five probability percentage points. Actual-price ROI uses DraftKings if present, otherwise first alphabetical book; consensus ROI averages decimal quotes and is not executable. No best-price selection or staking optimization. Quotes later than five minutes before the start recorded in their own historical response are excluded; stale event-list start estimates can otherwise introduce in-play quotes. Wilson intervals treat bets as independent and are optimistic with correlated player/game outcomes; inferential tests cluster by date.

Models refit the current production family using prior dates only (NBA/NHL monthly, NFL prior season); no operational fitted pickle is used retrospectively. Frozen feature panels require asof < game date. Inputs lacking historical publication timestamps remain unverified. Model-family and clue specifications were previously selected using some of these seasons: 2023/2024 diagnostics are not untouched OOS; 2025 onward is the post-selection temporal diagnostic, also previously examined by the app. No fresh blind validation or profit claim. NBA earliest season has no pre-season training panel; cold starts and missing features are excluded. Player-name joins require a unique played outcome within 18 hours; DNPs/missing boxes and ambiguous names are reported, never scored as unders. All player-line contracts count in calibration; these are correlated observations, not independent trials.


See odds_hist_report.json for calibration bins, edge buckets, Wilson CIs, consensus and quoted-price ROI, all FDR tests, coverage and unmatched contracts.
