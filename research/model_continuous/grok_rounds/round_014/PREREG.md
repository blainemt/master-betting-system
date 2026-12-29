# Round 014 PREREG — high-line NBA points NO legs ("cushion") vs the Kalshi ask
Written 2026-12-15 ~10:00 PM PT, before any cushion-vs-outcome number was computed. Paper only.

## Why
Blaine's OT736F idea (28 NO legs, mostly NBA points, lines well above usual scoring): can careful selection make a market-cheap parlay much likelier than priced? That only works if some leg family beats its ask. Ideas IDEA-356 proposes the family: NO legs whose line sits far above the player's season scoring average. If they beat the ask, ticket builders should prefer them; if not, they get no boost.

## Cohort (frozen)
- research/forward_tracker/log.jsonl, sport=nba, market=player_points, side=no.
- One row per leg = last snapshot with logged_at < tip; keep only lead (tip − logged_at) <= 4 h (lead printed).
- NO ask in [0.80, 0.97]. Kalshi public market result finalized yes/no; y = 1 if result == "no".
- Cushion: c = threshold − player's season-to-date mean points over 2026-27 regular-season games played (minutes > 0) strictly before the game's date, from ESPN public box scores. Require >= 5 prior games; unmatched names dropped (count printed). Secondary: z = (threshold − 0.5 − mean)/sd (sd over same games, floor 3).
- Splits by tip date (PT): DISCOVERY Dec 3–8; CONFIRM Dec 10–13 (no NBA legs Dec 9; Dec 14 had none in tracker). Both are EXPOSED: r007 and daily/ scored NBA props in aggregate on these nights. Cushion has not been looked at on them. Not OOS.
- Frozen forward held-out: Dec 15–21 tip dates, same code (run_r014.py --from 2026-12-15 --to 2026-12-21), scoreable once finalized. This is the only OOS read.

## Tests (game-clustered bootstrap, 4,000 reps, seed 14)
- H1 slope: OLS of (y − ask) on c within the cohort. Supported if slope > 0 with 95% CI above 0 in DISCOVERY and same sign in CONFIRM.
- H2 family: HIGH = c >= +5 points. Mean (y − ask) for HIGH. Supported if pooled CI entirely above 0 and both splits > 0.
- H2b: mean (y − ask) for HIGH minus LOW (c < 0), stratified by ask band (.80–.86, .86–.92, .92–.97) to remove the price effect.
- H3 safer rung: same player-game, NO at T and NO at T+5 both in cohort (ask filter waived for the upper rung up to .99). Paired mean of (y−ask)[T+5] − (y−ask)[T]. Descriptive.
- Also report y − mid for each (mid = (ask+bid)/2) to separate spread cost from mispricing.

## Verdict rule
- SUPPORTED (exposed) if H1 and H2 both pass. FALSIFIED if pooled HIGH y−ask CI is entirely below 0 or the H1 slope CI is entirely below 0. Otherwise INCONCLUSIVE. Any ticket change waits for the Dec 15–21 held-out.
