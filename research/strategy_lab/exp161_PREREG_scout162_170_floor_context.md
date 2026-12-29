# Exp 161 prereg — scout-2026-12-02-162 (pregame blowout risk on floor legs) + scout-2026-12-02-170 (B2B lever), market-priced
Frozen Dec 3 2026 ~6:10 AM PT, BEFORE any outcome (y) was looked at for these splits. Paper/offline, read-only.
Complements (does not replace) the Codex queue item nba_floor_blowout_corr (2023-25 player_features + closing spreads); this
tests the same claims against Kalshi prices on 2026-27 legs.

Data: research/mass_search/data/k_legs.parquet (read-only). Universe: league nba, side yes, model_p >= 0.80 (Blaine's
Dec 2 10:01 PM 80% model-probability leg floor), y in {0,1}, all five families (PTS/REB/AST/3PT/PRA), all thresholds.
Pregame spread: data/game_lines.db (read-only), market 'spread', closing_status 'observed_pregame', last row with
fetched_at < start_utc (same rule as Exp 159 totals), joined on game_events.source_event_id = k_legs.event_id.
Line is the HOME spread. Player team from the ticker player-code prefix vs the away+home team string (Kalshi order AWAYHOME).
team_spread = line if home else -line. BIG_FAV: team_spread <= -8. BIG_DOG: team_spread >= +8. REST: |team_spread| < 8.
B2B: k_legs rest == 0 (days off = 0, verified Exp 155). NOT_B2B: rest >= 1. Legs without spread / rest dropped (counts reported).
Window: primary Nov 6-27; early Nov 6-16 / late Nov 17-27; Nov 28-29 barred (shown only).
Fee 0.07a(1-a); r = y - a - fee per contract ($). cal = y - model_p. Game-cluster bootstrap B=4000, seed 161.

Tests (m = 6):
T1 r(BIG_DOG) - r(REST)   predicted < 0 (scout: underdog floors drop in big spreads)
T2 r(BIG_FAV) - r(REST)   predicted ~ 0 (scout: no favorite haircut)
T3 r(B2B) - r(NOT_B2B)    predicted < 0 (scout: -1.8 pp)
T4-T6: same three contrasts on cal (model miscalibration by context; tells whether the 80% gate should use the context).
Pass (edge or gate) = primary CI excludes 0 in the predicted direction AND same sign early and late AND p < .05/6 within exp.
A gate pass means: skip those legs (cost cut), not a positive-EV bet. Anything else = lead or fail. Non-grid m 228 -> 234.
