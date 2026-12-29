# NHL inputs for CoS-050 (physicality matchups) and CoS-051 (favored-team +1.5 cushions)

NHL Specialist, written Tue Dec 22 2026, about 9:45 PM PT. These are inputs only. Matchup Engineer owns the CoS-050 build and Strategy Lab owns the CoS-051 test.
Working files, scripts and raw pulls are in `research/nhl/cos050_cos051_2026-12-22/`. Nothing here touched a live DB, the app on :8787, or any tracked file outside `research/nhl/`. Kalshi and NHL calls were public GETs only.

---

## Part 1: CoS-050, NHL physicality matchup features (for Matchup Engineer)

### 1a. What our local files already hold
| File | Rows | Coverage | Physicality content |
|---|---|---|---|
| `research/nhl/goalie_features_cache/nhl_games.pkl` | 19,799 skater-games | 2026-09-29 to 2026-12-16 | None. Columns: gameId, date, playerId, name, team, positionCode, fwd, toi, ev, pp, pp_share, ev_rank, pts, g, a, sog, ppg. `ev`/`pp` are NaN for Dec 9–16 because of the stats-API bug. |
| `research/matchup_features/scratch_nhl_games.pkl` | 19,799 | same | Same 17 columns as above, with no physicality fields. |
| `research/nhl/goalie_features_cache/team_goalie_flags.pkl` | 6,348 team-games | 2024-10-04 to 2026-12-16 | Goalie and B2B flags only: team_b2b, g_b2b, backup, rest, and the opponent versions. These are the fatigue side of any interaction feature. |
| `research/nhl_factors/games_analysis.pkl` | 4,084 games | 2023-10-10 to 2026-10-20 | **Already built, PRIOR (lagged) team features:** `hits_h/a` (hits per game, EWMA), `pens_drawn_h/a`, `block_rate_h/a`, `pull_secs_h/a` (goalie-pull aggressiveness), `en_gf`/`en_ga` (empty-net goals), `b2b`, `three_in_four`, final scores `gf_h_fin`/`ga_h_fin`, `margin`, `ot`, `so_h`, and closing no-vig ML `close_p_ml`. The dictionary is in `research/nhl_factors/FEATURES.md`. |
| `research/matchup_features/p2_size.py` | n/a | NBA only | NBA height-vs-defender test. It found no signal, and IDEA-277 was skipped. No NHL size feature exists yet. |

**New pull for this brief (free, api-web):** all 600 completed 2026-27 regular-season games from 2026-09-29 to 2026-12-22, play-by-play plus boxscore, and all 32 club rosters. The result is a 1,200-row team-game table, `phys_team_game_2026.pkl`, and a skater-game table, `phys_skater_game_2026.pkl`.

### 1b. Verified free API fields (checked live Dec 22, 9:37 PM PT)
- **Boxscore** `https://api-web.nhle.com/v1/gamecenter/<gameId>/boxscore`: each skater in `playerByGameStats.{homeTeam,awayTeam}.{forwards,defense}` has `hits`, `blockedShots`, `pim`, `giveaways`, `takeaways`, `sog`, `toi`, `shifts`, `plusMinus`, `position`. There is **no** `penaltiesDrawn` in the boxscore.
- **Play-by-play** `.../gamecenter/<gameId>/play-by-play`:
  - `hit`: `details.eventOwnerTeamId` is the hitting team, `zoneCode` is O/D/N **from the hitting team's perspective**, and `hittingPlayerId`/`hitteePlayerId` are both present.
  - `penalty`: `committedByPlayerId`, `drawnByPlayerId`, `descKey`, `duration`, `zoneCode`. Penalties drawn come only from here.
  - `takeaway`/`giveaway`: `playerId`, `zoneCode`, `eventOwnerTeamId`.
  - `blocked-shot`: `blockingPlayerId`, `shootingPlayerId`.
  - Empty-net goal: `goalModifier` is **not** in the PBP. An empty-net goal is a `goal` with **no `goalieInNetId`**. All 215 such goals in 2026-27 came with the scoring team leading. The landing endpoint does carry `goalModifier`.
  - PBP `rosterSpots` gives playerId, teamId and positionCode, which identifies whether a giveaway came from a defenseman.
- **Roster** `https://api-web.nhle.com/v1/roster/<TEAM>/20262027`: `heightInInches`, `weightInPounds`, `positionCode`, `shootsCatches`, `birthDate`. Coverage is 96.5% of 2026-27 skater-games (756 of 21,600 are missing, mostly call-ups or players no longer on the roster). Fill the gaps from `https://api-web.nhle.com/v1/player/<id>/landing`. Size is effectively static, so it is safe pregame.
- **`club-stats/<TEAM>/20262027/2`** returns 200 but has no hits, blocks or takeaways.
- **Stats REST bug, re-checked today:** `api.nhle.com/stats/rest/en/skater/realtime`, `team/realtime` and `skater/bios` with season filters all return **HTTP 400** ("Unsupported request (SEASON)"). **Use api-web boxscores, PBP and rosters.**

Season-to-date 2026-27 per team-game: hits 21.9 (PBP hits match box hits, r=0.99999), **offensive-zone hits 10.35 (47% of hits)**, blocked shots 13.7, penalties drawn 3.79, O-zone takeaways 1.53, D-zone giveaways by defensemen 4.26. TOI-weighted dressed D-corps weight averages 205.1 lb (team range 191.4 MTL to 215.9 BOS). Dressed forwards average 198.5 lb.

### 1c. Persistence check (lagged value vs the same-game value, 2026-27)
This shows whether a lagged stat measures a stable team trait.

| Stat | corr(prior-10 mean, game) |
|---|---|
| D-corps weight (TOI-weighted) | 0.95 |
| Forward weight | 0.96 |
| Hits | 0.40 |
| O-zone hits | 0.40 |
| D-zone hits | 0.28 |
| Penalties taken | 0.12 |
| Blocked shots | 0.11 |
| D giveaways by D | 0.08 |
| Penalties drawn | 0.07 |
| O-zone takeaways | 0.04 |

Hits and size are stable traits. Penalty, takeaway and giveaway counts are mostly noise at the team-game level, so shrink them or use season-to-date.

### 1d. Feature specs (all lagged: only games with start < target game start; rolling windows are per team)
Notation: r10/r15 means the mean over the team's previous 10/15 games (minimum 5). STD means season-to-date prior games, with earlier seasons allowed for the first games.

1. **Forecheck intensity** `FC_oz_r10` = r10 of the count of PBP `hit` events where `eventOwnerTeamId`=team and `zoneCode`='O'. Source: PBP. Hypothesis: a high-FC team suppresses the opponent's rush and raises its own SOG slightly. Target: team and opponent SOG, team margin.
2. **Forecheck mismatch** `FC_diff` = `FC_oz_r10(team)` − `FC_oz_r10(opp)`. Target: margin and favorite +1.5. The raw probe gives corr +0.029 with margin (n=1,030 team-games).
3. **Forecheck pressure absorbed** `opp_FC` = `FC_oz_r10(opp)`. The raw probe gives corr −0.086 with team SOG. Target: **player SOG unders** for the opponent's defensemen and puck-moving forwards, and team SOG.
4. **Size mismatch, forwards vs D-corps** `SIZE_gap` = TOI-weighted mean `weightInPounds` of the team's dressed forwards minus TOI-weighted mean weight of the opponent's dressed D, using dressed players from each side's prior games (or the confirmed lineup once known). Also compute the height version with `heightInInches`. Size is near-static. Raw probe: corr −0.008 with team SOG, so expect little on its own.
5. **Heavy forecheck vs small D (interaction)** `FC_x_smallD` = z(`FC_oz_r10(opp)`) × z(−`D_wt_STD(team)`). Raw split, team +1.5 cover rate: small D vs high-FC opponent 0.734 (n=169), small D vs low-FC opponent 0.764 (n=174), non-small D 0.698–0.702. Target: team +1.5 / margin. These are descriptive only.
6. **Penalty-draw pressure** `PEN_diff_STD` = STD(penalties drawn per game, from PBP `drawnByPlayerId`) − STD(opponent penalties drawn), or the player-level version: player penalties drawn per 60 over the prior 15 games. Use STD because r10 persistence is 0.07. Target: player **points** (more PP time) and team SOG.
7. **Fatigue interaction** `FC_x_oppB2B` = `FC_diff` × `opp_team_b2b` (from `team_goalie_flags.pkl`), plus a version using `opp_three_in_four`. Raw split, team win rate when the opponent is on a B2B: 0.651 / 0.612 / 0.540 across low / mid / high FC_diff terciles (n=43–50 each). That is not monotone and the samples are tiny, so treat it as untested. A team on its own B2B wins 0.401 (n=142), against 0.516 otherwise.
8. Optional: **hits absorbed** by a player, from PBP `hitteePlayerId`, r10 per game. Target: player SOG/points. This is the player-level physicality angle.

Evaluation: walk-forward, game-clustered bootstrap, Brier/log-loss delta against the served model, the same protocol as NS-2. Raw probes above are **not** OOS tests.

---

## Part 2: CoS-051, NHL favored-team +1.5 on Kalshi (for Strategy Lab)

### 2a. Market structure (public API, checked Dec 22, 9:35–9:40 PM PT)
- Series: **`KXNHLGAME`** (NHL Game, fee_type `quadratic_with_maker_fees`) and **`KXNHLSPREAD`** (NHL Spread, fee_type `quadratic`, multiplier 1). Period spreads also exist: `KXNHL1PSPREAD`, `KXNHL2PSPREAD`, `KXNHL3PSPREAD`. There is **no** separate alt-spread or "+1.5" series.
- `KXNHLSPREAD` lists only **"`<Team>` wins by over k.5 goals"** for k = 1.5 to 7.5, on **both** teams. All strikes have `strike_type` = `greater`. Settled markets: 3,488 across 435 events, 2026-10-23 to 2026-12-22. Every event has the 1.5 strike for both teams.
- **There is no explicit "Favorite +1.5 YES" contract.** Favorite +1.5 = **buy NO on the underdog's "wins by over 1.5 goals"** market (`KXNHLSPREAD-<event>-<DOG>2`). NO ask = 1 − underdog-(-1.5) YES bid.
- Example wording, `KXNHLSPREAD-26DEC22BOSNYI-NYI2`:
  - yes_sub_title = no_sub_title = "New York I wins by over 1.5 goals"
  - rules_primary: "If New York I wins by over 1.5 goals in the Boston vs New York I NHL game originally scheduled for Dec 22, 2026, then the market resolves to Yes."
  - rules_secondary covers postponement only (within 48 hours it resolves on the result; otherwise fair price).
- **Listing timing:** spread markets open a median **72.9 h** before the scheduled start (range 11–75 h). As of 9:40 PM PT Dec 22 there are **0 open** KXNHLSPREAD markets. Dec 23–25 have no NHL games (holiday break). KXNHLGAME for Dec 26–29 is already open (72 markets). The Dec 26 spreads should list around Dec 23.
- **Dec 22 slate (11 games), pregame favorite +1.5 NO ask, one minute before start:** MIN 0.83 (lost 3–9 to LAK, miss), SJS 0.73 (won 5–2), VGK 0.72 (lost 1–3, miss), DET 0.80, DAL 0.85, BOS 0.72 (lost 2–5, miss), MTL 0.79 (lost 3–4 OT, hit), TBL 0.85 (lost 1–2 SO, hit), NSH 0.79 (lost 2–3 SO, hit), NJD 0.77 (lost 2–3, hit), BUF 0.73. Favorite +1.5 went 8–3. The three OT/SO losses by the favorite all hit, as the rules imply.

### 2b. Settlement: OT and shootout (verified from the contract terms)
Source: `https://assets.kalshi.com/contract_terms/NHLSPREADS.pdf`, saved as `cos050_cos051_2026-12-22/NHLSPREADS.pdf`.
- "Unless otherwise specified, the full duration of <NHL game> comprises regulation, any overtime period, and any shootout."
- "Where <time period> includes the shootout, the club that wins the shootout is credited with one (1) goal, consistent with the NHL's official final score (e.g., a game tied 2–2 after overtime and won in a shootout is recorded as 3–2, a differential of +1 ...)."
- The terms' own example: a shootout win resolves "wins by over 1.5" to **No**. Empty-net goals count (also an example in the terms).
- Checked in data: in all 47 shootouts of 2026-27, the official schedule score equals the PBP regulation+OT goals plus 1 for the shootout winner. All 99 Kalshi-covered OT/SO games ended with a 1-goal margin. Settlement of the underdog -1.5 YES matched "favorite lost by 2+" in **435/435** games.

**So every OT/SO game is a 1-goal final, and favorite +1.5 (and underdog +1.5) always wins when a game goes past regulation.**

### 2c. Historical Kalshi asks
- **On disk (non-DB):** `research/line_movement/clv/clv_ledger.csv` has 215 rows / 104 unique KXNHLSPREAD legs. All are NO side, 128 have a pick_ask, dates Oct 29 to Dec 17. That is placed or tracked legs only, not full coverage. Strategy Lab's exp307 notes "No pregame KXNHLSPREAD asks on disk", and its 2026-27 NHL Kalshi outcome block came out at n_games=0.
- **Recovered here from the public API:** `GET /trade-api/v2/series/KXNHLSPREAD/markets/<ticker>/candlesticks?period_interval=1` returns 1-minute yes_bid/yes_ask history for settled markets. I pulled the 1.5-strike spread markets and the KXNHLGAME markets, and took the last quote at or before start − 60 s. **Coverage is 435/435 games (100%)**, Oct 23 to Dec 22 2026. Output: `cos050_cos051_2026-12-22/kalshi_nhl_spread_2026_study.csv`, one row per game, with favorite, pregame ML mid, both 1.5 quotes, the synthetic favorite +1.5 NO ask, final score, last period and hit. Candles are cached in `candles/`. Strategy Lab can reuse this file directly.
- Quote quality: the favorite +1.5 bid/ask width is 1¢ in 404 games, 2¢ in 30 and 3¢ in 1. Median volume is 11.2k contracts on the underdog -1.5 market and 37.6k on the favorite -1.5 market.

### 2d. Realized results, Kalshi 2026-27, 435 games, pregame quotes
Favorite = higher pregame KXNHLGAME mid. Fee = ceil(0.07·p·(1−p)) per contract, which is 1¢ at p = 0.70–0.92.

| Cell | n | Favorite +1.5 hit | Mean NO ask | Cost incl. fee | P&L per contract |
|---|---|---|---|---|---|
| All | 435 | **0.807** [0.770, 0.841] | 0.782 | 0.800 | +0.007 [−0.030, +0.042] |
| Ask 0.70–0.75 | 117 | 0.735 | 0.728 | 0.748 | −0.013 |
| Ask 0.75–0.80 | 169 | 0.805 | 0.771 | 0.791 | +0.014 |
| Ask 0.80–0.85 | 98 | 0.827 | 0.817 | 0.834 | −0.008 |
| Ask 0.85–0.88 | 31 | 0.968 | 0.859 | 0.869 | +0.098 |
| Ask 0.88–0.93 | 20 | 0.900 | 0.899 | 0.909 | −0.009 |
| p_fav 0.50–0.55 | 151 | 0.748 | 0.734 | 0.754 | −0.006 |
| p_fav 0.55–0.60 | 121 | 0.826 | 0.773 | 0.793 | +0.033 |
| p_fav 0.60–0.65 | 80 | 0.838 | 0.806 | 0.825 | +0.012 |
| p_fav 0.65–0.70 | 49 | 0.816 | 0.840 | 0.851 | −0.035 |
| p_fav ≥ 0.70 | 34 | 0.912 | 0.885 | 0.895 | +0.017 |
| p_fav ≥ 0.65 (the "~65% favorite +1.5" case) | 83 | 0.855 | 0.859 | 0.869 | −0.014 |
| October | 61 | 0.820 | 0.777 | 0.795 | +0.024 |
| November | 209 | 0.770 | 0.779 | 0.797 | −0.027 |
| December | 165 | 0.849 | 0.788 | 0.806 | +0.043 |

For comparison over the same 435 games: favorite ML hit 0.612 at mean ask 0.598 (P&L −0.007 per contract). Underdog +1.5 (NO on favorite -1.5) hit 0.623 at mean ask 0.631 (P&L −0.028).

The ask range for favorite +1.5 is 0.70–0.92, median 0.78. Asks of 0.85 or higher are only 11.7% of games.

**Longer history, book closing ML, `research/nhl_factors/games_analysis.pkl`, 4,084 games from 2023-10-10 to 2026-10-20:** favorite +1.5 hit 0.772 overall. By closing p_fav: 0.50–0.55: 0.714 (n=1,175); 0.55–0.60: 0.747 (n=1,280); 0.60–0.65: 0.802 (n=799); 0.65–0.70: 0.834 (n=458); 0.70–0.80: 0.890 (n=355); ≥0.80: 1.000 (n=17). By season: 2023-24 0.771, 2024-25 0.780, 2025-26 0.761, 2026-27 through Oct 20 0.804. Books price only the standard puck line, so there is no historical book price for favorite +1.5.

### 2e. Empty-net nuance (2026-27 PBP, the 435 Kalshi games)
- 33.3% of games have at least one empty-net goal. Favorites scored 101 empty-net goals and underdogs 60.
- Of the 29 games where the favorite lost by exactly 2, 18 (62%) included an empty-net goal by the underdog. Of the 49 where the underdog lost by exactly 2, 38 (78%) included an empty-net goal by the favorite.
- **Favorite +1.5 losses: 84. In 19 of them (22.6%) the favorite's margin without empty-net goals was −1 or better**, meaning an empty-net goal turned a 1-goal loss into a 2-goal loss. Favorite +1.5 hit 0.807 as played, and would have hit 0.851 without empty-net goals.
- Underdog +1.5 losses: 164, of which 45 (27.4%) were empty-net only. So empty-net goals hurt the underdog +1.5 more often, because a leading favorite gets the empty-net chance.
- Favorite losses in 2026-27: 50.3% by 1 (including OT/SO), 17.2% by 2, 32.5% by 3+. Regulation-only favorite losses: 31.2% by 1, 23.8% by 2. Longer history, 2023–26: favorite losses were 43.7% by 1, 19.9% by 2, 36.5% by 3+.
- Lagged team features for this already exist in `games_analysis.pkl`: `pull_secs` (how aggressively a team pulls its goalie) and `en_ga`.

### 2f. Fee math (repo convention: `engine/shadow_fixes.py` `kalshi_taker_fee_ceil` = ceil(7·p·(1−p))/100 per contract)
| NO ask | 1-contract fee | Gross return per $1 contract | Net | Fee share of gross | Break-even hit rate |
|---|---|---|---|---|---|
| 0.85 | $0.01 | 17.6¢ | 16.3¢ | 7.8% | 0.86 |
| 0.88 | $0.01 | 13.6¢ | 12.4¢ | 9.4% | 0.89 |
| 0.90 | $0.01 | 11.1¢ | 9.9¢ | 11.0% | 0.91 |
| 0.92 | $0.01 | 8.7¢ | 7.5¢ | 13.4% | 0.93 |

A $1 stake buys one contract at these prices, so the fee is $0.01 per $1 ticket. Break-even hit rate = ask + $0.01. Buying NO instead of YES makes no fee difference, because the fee depends on the price paid: fee(q) = fee(1−q). What does matter is which quote you cross: the NO ask is 1 − YES bid, so a wide YES market makes the NO side cost more.

---

## Part 3: Creative NHL bet-construction ideas (testable OOS)
1. **Synthetic favorite +1.5 as a parlay leg, filtered by empty-net risk.** Leg = NO on the underdog's `...-<DOG>2`. Add a pregame filter built from lagged features: fade favorite +1.5 when the underdog has high `pull_secs` and the favorite has high `en_ga`, since that is the profile that turns 1-goal favorite losses into 2-goal losses (22.6% of favorite +1.5 misses in 2026-27). Also flag confirmed backup goalies for the favorite. Test on the 435-game Kalshi file with real asks, walk-forward by date, and require the filtered subset to beat ask + fee.
2. **Mid-favorite band.** In 2026-27, favorites with p_fav 0.55–0.65 hit +1.5 at 0.826–0.838 against mean asks of 0.773–0.806, while p_fav 0.65–0.70 hit 0.816 against an ask of 0.840. The longer 2023–26 history does not show the same dip. Preregister the band p_fav ∈ [0.55, 0.65) and score it forward from Dec 26 on real asks.
3. **Forecheck mismatch plus opponent fatigue for SOG and +1.5.** Use `FC_diff` and `FC_x_oppB2B` (specs 2 and 7) to pick team SOG overs or unders and favorite +1.5. Hits are persistent (r≈0.40), so the signal is measurable. The raw splits are weak and non-monotone, so this needs an OOS test and should not be assumed to work. A related angle: opponent O-zone hits correlate −0.086 with team SOG, which could support skater SOG unders against heavy-forecheck teams.

## Files
- `research/nhl/cos050_cos051_2026-12-22/`: `kalshi_nhl_spread_2026_study.csv`, `kalshi_nhl_spread_2026_summary.json`, `kalshi_extra_summary.json`, `margins_hist_2023_2026.json`, `eng_study_2026.{json,csv}`, `phys_features_probe_2026.json`, `fee_table.json`, `NHLSPREADS.pdf`, and the scripts `pull_*.py`, `build_phys.py`, `kalshi_spread_study.py`, `summarize_kalshi.py`, `eng_study.py`, `phys_features_probe.py`, `margins_hist.py`.
