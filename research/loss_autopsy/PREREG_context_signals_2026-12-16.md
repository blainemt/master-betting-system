# PREREG — Contextual signals for leg misses (LA-2), Wed Dec 16 2026, ~7:00 PM PT

Written and committed BEFORE any out-of-sample (OOS) evaluation of these signals. Code: research/loss_autopsy/context_signals.py (written after this file). Trigger: Blaine asked (Dec 16, 6:47–6:50 PM PT, relayed by Grok Bot) whether autopsies check matchup, blowout, back-to-back, usage and hot streaks, then "think of other things too / extrapolate", then player-vs-opponent history. This is a research test, not a rule.

## Data and unit
- Legs: research/loss_autopsy/legs_all.jsonl (slates Dec 1–15, 3,717 ticket-leg slots, 2,064 distinct legs) plus Dec 16 legs on tickets that have settled in data/real_kalshi_combos.jsonl (read-only). At registration only D16_NO3PT500 and D16_NO3PT1000 have settled. Dec 16 legs count only if their own Kalshi market has a final result (public GET api.elections.kalshi.com/trade-api/v2/markets/<ticker>; read-only).
- Unit of analysis: distinct leg = (slate date, leg ticker, side). Voids dropped. Leg ask = mean ask over its ticket slots. Ticket-leg slot counts and tickets_saved are reported as secondary.
- Pregame data only: every player/team feature uses games with game date strictly < the leg's slate date (ESPN NBA/CBB public site API, ESPN athlete game logs, api-web.nhle.com score / boxscore / player game logs). Pregame betting lines = ESPN summary pickcenter (DraftKings line shown pregame). Injury snapshots = research/availability/snapshots/<date>/ (ESPN injury JSON taken before the ticket's placement time only). Refs = research/context/<date>.json (NBA crew, built ~10:30 AM PT on game day) and research/context/ref_history/nhl_games_refs_asof.csv (as-of crew indices). No post-game DNP, minutes or box data from the leg's own game is used for any flag.
- Cache: research/loss_autopsy/cache/ (gitignored).

## Split (chronological)
- DISCOVERY: slates Dec 1–9. Used only to check direction. No thresholds are tuned; all thresholds below are fixed now.
- OOS: slates Dec 10–16 (includes every Dec 16 leg settled at run time).

## Scope
Dimensions 1–4, 6, 8, 10, 12 apply to NBA and NHL player props (pts, reb, ast, threes, stl, blk, NHL pts/goals/ast). 2 and 7 also apply to game totals (NBA/NHL/CBB). Spreads/moneylines are tagged where the backed team can be identified; otherwise excluded and counted as uncovered. NFL excluded (n tiny). YES = over (stat >= threshold), NO = under.

Baseline ("base") = player's mean over all current-season games before the slate date; requires >= 8 prior games (NBA counts games with MIN > 0). L3/L5 = last 3/5 prior games. thr = Kalshi threshold (e.g. 4+ -> 4).

## The 12 primary flags (one per dimension; each flag = "adverse to our side")
1. Matchup (opponent defense / pace). NBA: opp_pace_ratio = opponent's mean possessions/game (FGA - OREB + TOV + 0.44*FTA, averaged with its opponents') before the date / league mean before the date. NHL: opponent shots-against per game / league mean. Needs opponent >= 5 prior games. NO adverse if ratio >= 1.03; YES adverse if ratio <= 0.97.
2. Back-to-back / rest (from schedules before the date). Props: YES adverse if player's team on 0 days rest (B2B); NO adverse if opponent on 0 days rest. Totals: YES (over) adverse if either team on a B2B. Reported secondary: team B2B on NO, opp B2B on YES, 3-in-4.
3. Usage / volume trend. Volume = NBA FGA (3PA for threes props); NHL SOG. vol_ratio = L5 mean / base mean. NO adverse if vol_ratio >= 1.20; YES adverse if vol_ratio <= 0.80.
4. Hot streak. clear5 = number of L5 games with stat >= thr. NO adverse if clear5 >= 3; YES adverse if clear5 <= 2. Secondary: L3 mean >= 1.5x base (NO) / <= 0.67x (YES).
5. Teammate-out vacuum (NBA and NHL props, only slates with archived pregame snapshots, Dec 8+). High-usage teammate = teammate averaging >= 28 MIN (NBA) or >= 18:00 TOI (NHL) over his team's last 5 games before the date (from public box scores). NO adverse if >= 1 such teammate is listed "Out" in the last ESPN injury snapshot taken before the ticket placement time. YES: not flagged (no clean pregame signal for returning teammates). Slates without a snapshot: missing, not flagged.
6. Tail volatility / ceiling. From all prior current-season games (>= 8). NO adverse if the 80th percentile of the player's prior stat >= thr (his normal ceiling reaches the line); YES adverse if the 20th percentile < thr (his normal floor misses the line).
7. Game environment / OT risk (ESPN pickcenter spread and total). Props: NO adverse if |spread| <= 3.0 (close game -> full minutes / OT); YES adverse if |spread| >= 10.0 (blowout -> rest). Totals: NO (under) adverse if |spread| <= 3.0 (OT risk); YES (over) adverse if |spread| >= 12.0 (NBA/CBB) (garbage-time / pace drop). NHL totals: NO adverse if |moneyline-implied win-prob gap| <= 0.10 (OT risk).
8. Recent role / minutes surge. NBA: NO adverse if L3 mean MIN >= base MIN + 3.0, or the player started >= 2 of L3 after starting < 50% of earlier games; YES adverse if L3 MIN <= base MIN - 3.0. NHL: same with TOI +/- 2.0 minutes. (NHL PP-TOI is not in the free game log; PP points only as a secondary.)
9. Defensive scheme funnel (stat-specific). opp_allow_ratio = opponent's mean allowed per game of the matching team stat before the date / league mean. NBA pts->PTS, reb->REB, ast->AST, threes->3PM, stl->opponent's own TOV, blk->opponent's own FGA. NHL goals/pts/ast -> goals against. Needs opponent >= 5 prior games. NO adverse if ratio >= 1.05; YES adverse if ratio <= 0.95.
10. Home/away split and travel. split_ratio = player's prior mean in tonight's venue type (home or away, needs >= 3 such games) / base mean. NO adverse if split_ratio >= 1.10; YES adverse if split_ratio <= 0.90. Secondary: altitude venue (DEN, UTAH/UTA), road-trip game >= 3, 3-in-4.
11. Ref / whistle and line movement. NBA pts/threes props: crew fta_z from research/context/<date>.json (Dec 8+ only); NO adverse if fta_z >= +0.5; YES adverse if fta_z <= -0.5. NHL props: as-of crew_pp_opp from nhl_games_refs_asof.csv; NO adverse if crew_pp_opp >= +0.10; YES adverse if <= -0.10. Pregame line movement: no clean archived pre-placement price history for every leg without reading a live DB (shadow_quotes.db is live and off-limits), so line movement is registered as NEEDS FORWARD LOGGING and not tested.
12. Player vs opponent history. Prior games vs tonight's opponent, current season + 2025-26 regular season (needs >= 2 games). vs_reach = share of those games with stat >= thr. NO adverse if vs_reach >= 0.50; YES adverse if vs_reach < 0.50. Secondary: vs-archetype (opponent in top/bottom third of dimension-9 ratio) reach rate.

Reference benchmark (not a pregame filter): post-game blowout = final margin >= 15 (NBA/CBB) / >= 3 (NHL). Reported to show how much of the miss rate it explains in hindsight.

## Metrics (per flag, per split)
n_flagged, misses_removed, hits_lost, ratio = misses/hits, flagged hit rate vs flagged mean ask, flagged diff = mean(hit - ask) with 95% bootstrap CI (5,000 resamples, seed 16), kept (unflagged) hit rate vs mean ask, delta_vs_unflagged = flagged diff - unflagged diff with 95% bootstrap CI and two-sided permutation p (10,000 shuffles of the flag within the eligible set, seed 16), coverage (eligible legs with the feature computable / eligible legs), tickets_saved = settled losing tickets whose every missed leg is flagged.
Multiple testing: Benjamini-Hochberg q-values over the 12 primary OOS permutation p-values (secondaries are descriptive only and not BH-controlled).

## Pass bar (OOS)
PASS only if all hold: n_flagged >= 20; flagged diff <= -0.03; delta_vs_unflagged < 0 with 95% CI excluding 0 and permutation p < 0.05; BH q < 0.10; and delta_vs_unflagged < 0 in DISCOVERY too (direction consistent; discovery needs n_flagged >= 10 to count, else "direction unverified" and the verdict is at most FORWARD-TEST).
Verdicts: PASS; FAIL (n >= 20 and bar not met); INSUFFICIENT-N (OOS n_flagged < 20); NO-DATA (coverage < 20%).
A flag whose delta is significantly > 0 (flagged legs beat the price) is reported as REVERSED, never as a filter.
