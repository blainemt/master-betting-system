# MR-63 PREREG: K=1 NHL points-NO rollover candidate (Track A) and favored-team positive alt-spread cushions (Track B1 NHL, B2 NBA)

Written Tue Dec 22 2026, about 10:05 PM PT, Model Researcher. Paper only. Follows CoS-052 (`29609ac65`) and Assistant Coach's
Dec 22 9:56 PM PT wave-1 follow-ups (`a8597655c`). Committed BEFORE any game with PT date >= 2026-12-23 has tipped.
Inputs are read-only: `research/forward_tracker/log.jsonl` + `results.jsonl`, `research/model_continuous/quote_time_log/log/*.parquet`,
and `data/game_lines.db` opened with `?mode=ro`. No live DB writes, no orders, no live config change.

## Why these may be noise (counterarguments, stated before scoring)
- **Track A** was the best of 82 sport x market x side x ask-band cells (n >= 30) in CoS-052. Only 2 of the 82 had both clustered CI
  lower bounds above 0, and the other one (`ncaab|moneyline|yes|0.95+`, 110/110) is degenerate. Expect regression to the mean.
- Track A is **not monotone in price**: the same market's neighbouring bands lost money in CoS-052 (0.70-0.80: ROI -1.95%, n=432;
  0.85-0.90: -1.88%, n=471), and all `nhl|player_points|no` legs together were -1.68% (n=2,082). A real effect should not appear in
  one 5-cent band only.
- Track A discovery edge is small in absolute terms: +5.29% ROI, game CI [+0.29%, +9.98%], date CI [+0.76%, +9.40%], both barely above 0.
- **B1** (NHL 55-60% fav +1.5): +0.0333/contract with ceil fee, but Exp 307 (`b3b5df399`) put the date CI on hit-ask at
  [-0.0038, +0.1028] and centicent P&L CI at [-0.0183, +0.0891]. Neither excludes 0. The band was picked after seeing 5 p_fav bands.
  The 2023-26 history does not single it out: fav +1.5 hit 0.747 at p_fav 0.55-0.60 (n=1,280) vs 0.802 at 0.60-0.65 (n=799).
- **B2** (NBA 10+ pt fav +3.5): the 93.0% YTD figure (53/57) sits above the multi-season 90.73% (783/863, 2023-24..2025-26).
  The underdog's 3.5 strike is often not listed (31 of 57 in the specialist rows). Where it was listed and quoted in the quote-time log
  on Dec 3-21, the NO ask was 0.85-0.94 (7 listed games), at or above the break-even asks below.
- All-in daily rollover has E[log] = -inf for any p < 1 (CoS-052). Even a PASS here supports only fractional staking on single-leg
  CLOB orders, never an all-in rollover and never an RFQ combo.

## Discovery numbers verified from files (not used as forward evidence)
- Track A, CoS-052 `results.json` `nhl|player_points|no|0.80-0.85`: n=356, 97 games, 14 dates, hit 0.8764, mean ask 0.82213,
  post-fee ROI +0.05286 (exact centicent fee), +0.04663 with cent-ceil fee. Re-derived from `forward_tracker/log.jsonl`: 363 unique
  last-pre-tip legs in the band, 356 graded. Band legs per PT tip date: Dec 3: 36, 4: 11, 5: 39, 6: 18, 7: 16, 8: 43, 9: 15, 10: 36,
  11: 15, 12: 48, 16: 18, 17: 38, 18: 19, 21: 11.
- B1, NHL Specialist `6673420e9`, `kalshi_nhl_spread_2026_study.csv` (435 games, Oct 23-Dec 22 2026, last 1-min candle at or before
  start - 60 s): p_fav 0.55-0.60 n=121, 48 dates, hit 0.8264, mean NO ask 0.7731, P&L/contract +0.0333 (ceil fee) / +0.0410 (continuous).
  All games: hit 0.8069, ask 0.7818, +0.0069 ceil. Favorite = higher pregame KXNHLGAME mid; p_fav = fav mid / (fav mid + dog mid).
  Fav +1.5 = NO on the underdog's "wins by over 1.5 goals" (`KXNHLSPREAD-<event>-<DOG>2`); NO ask = 1 - dog YES bid (435/435).
- B2, NBA Specialist `cc3b7e6b0`, `/workspace/ns4_cos/hist_cushion_rows.csv` (325 games, Oct 23-Dec 21 2026, DK pickcenter spread):
  DK favorite spread >= 10: n=57, fav +3.5 hit 53/57 = 0.9298. Multi-season closing spreads
  (`research/freebuff_runs/fbq189_games_clean.csv`, 3,648 games): 0.9142 / 0.9179 / 0.8921 by season, pooled 783/863 = 0.9073.
  No historical pregame KXNBASPREAD asks exist, so B2 has NO real-ask discovery result.

## Quote and logging coverage (checked Dec 22 2026, about 10:00 PM PT)
- `research/forward_tracker/log.jsonl`: 195,485 lines, 3 corrupt (skipped). Series present: KXNCAAMBTOTAL, KXNCAAMBSPREAD,
  KXNCAAMBGAME, KXNBAPTS/REB/AST/3PT, KXNHLPTS. **No KXNHLSPREAD or KXNBASPREAD rows**, so the tracker cannot score B1 or B2.
  README "Known gaps": NBA/NHL game lines are not logged. The tracker also keeps a leg only when max(model_p, cal_p) >= 0.70, so
  Track A is conditional on an NHL model probability existing.
- Track A coverage risk: the tracker logged **0 KXNHLPTS rows for Dec 22** (11 NHL games). `data/predictions/nhl_2026-12-22.json`
  does not exist (near-tip sidecar `sources.predictions.exists=false`). The quote-time log did capture Dec 22 KXNHLPTS
  (38 NO tickers touched 0.80-0.85). NHL is on break Dec 23-25; games resume Dec 26.
- `data/snapshots.db` (read-only): `kalshi_ladder_snapshot`, `kalshi_offer_capture`, `kalshi_offer_page` have 0 rows each.
- **Spread quotes ARE being captured** by `research/model_continuous/quote_time_log/` (436 snapshots, Dec 3-22):
  KXNHLSPREAD 39,160 rows / 133 events (both 1.5 strikes), KXNHLGAME 19,580 rows; KXNBASPREAD 184,074 rows / 118 events
  (full ladder incl. 3.5), KXNBAGAME. 118/133 NHL spread events and 89/118 NBA spread events have a snapshot 1-240 min before tip
  (median last snapshot about 21 min before tip). Dec 23 KXNBASPREAD already has 15 events.
- Settlement for B1/B2: `data/game_lines.db` `game_results` (read-only). NHL margins matched the specialist's Kalshi-checked
  fav margin in 425/425 joined games; 10 of 435 specialist games had no row there. Tracker `results.jsonl` has 0 KXNHLSPREAD /
  KXNBASPREAD results.

## Common inference
- Per-contract P&L: `r_ceil = y - ask - ceil(7*ask*(1-ask))/100` (primary); `r_cont = y - ask - 0.07*ask*(1-ask)` (reported).
  ROI_ceil = sum(r_ceil) / sum(ask + fee_ceil), reported.
- 95% CIs: percentile bootstrap of mean r_ceil, B=2000, seed 20261223, resampling clusters by game and separately by PT date.
- Fee note: cent-ceil fee is $0.02 at asks 0.70-0.82 and $0.01 above about 0.827 (Exp 307 correction).

## Track A: K=1 straight single-leg, `nhl|player_points|no`, 0.80 <= ask < 0.85
- Universe identical to CoS-052: `forward_tracker/log.jsonl`, last snapshot per leg with logged_at < tip, sport=nhl,
  market=player_points, side=no, ticker series KXNHLPTS, 0 < ask < 1. Straight single leg at the logged ask (no RFQ combo).
- Result: tracker `results.jsonl`, result yes/no; y = 1 if result == no. Unsettled legs are excluded and counted.
- Date = PT date of `tip`. **Forward window: PT tip date >= 2026-12-23** (zero overlap with Dec 3-22 discovery).
- Minimum sample: n >= 100 legs AND >= 30 games AND >= 5 dates.
- PASS: minimum sample met AND game-clustered CI lower bound > 0 AND date-clustered CI lower bound > 0 (mean r_ceil).
- KILL: minimum sample met AND mean r_ceil <= 0; OR not PASS when n >= 250; OR not PASS at the first run on or after
  Feb 1 2027 00:00 PT (i.e., through Jan 31 2027).
- Otherwise CONTINUE (including n = 0: reported as WAITING_FOR_FORWARD_DATA).
- Multiplicity: 1 of 82 cells in CoS-052; the discovery CIs are unadjusted.
- If the tracker logs no KXNHLPTS rows on NHL game days from Dec 26 on, that is a logging gap to flag, not evidence.

## Track B1: NHL favorite +1.5, 0.55 <= p_fav < 0.60
- Source: quote-time log snapshots. For each KXNHLSPREAD event, take the latest snapshot with 1 <= minutes_to_tip <= 240 that has
  both KXNHLGAME sides quoted. mid = (yes_bid + yes_ask)/2 per side; favorite = higher mid; p_fav = fav mid/(fav mid + dog mid).
- Leg: NO on the underdog's 1.5 strike; NO ask = 1 - dog YES bid, valid if 0 < NO ask < 1 and dog yes_bid > 0.
- Filter: 0.55 <= p_fav < 0.60. One leg per game.
- **Empty-net (ENG) filter: NOT DEFINED by `6673420e9`.** That file only proposes one (Part 3 idea 1: fade fav +1.5 when the
  underdog has high `pull_secs` and the favorite has high `en_ga`; 19 of 84 = 22.6% of fav +1.5 losses were ENG-only) and gives no
  threshold. No ENG filter is applied or scored here. Adding one needs its own prereg with a fixed threshold written before looking
  at forward outcomes.
- Settlement: game_lines.db final scores (OT/SO included; a shootout adds one goal, so every OT/SO game is a 1-goal margin).
  Hit = fav margin >= -1. Kalshi codes NJ/TB/LA/SJ map to NJD/TBL/LAK/SJS.
- Date = PT game date. Forward window: PT date >= 2026-12-23.
- Minimum sample: n >= 40 games AND >= 8 dates. Discovery rate was about 2 qualifying games per NHL date.
- PASS: minimum met AND both clustered CI lower bounds of mean r_ceil > 0.
- KILL: minimum met AND mean r_ceil <= 0; OR not PASS when n >= 80; OR not PASS at the first run on or after Feb 1 2027 00:00 PT.
- Otherwise CONTINUE / WAITING_FOR_FORWARD_DATA. If no quote-time snapshots exist at all: BLOCKED_NO_SPREAD_QUOTES.

## Track B2: NBA favorite +3.5, DK pregame spread favorite by >= 10
- Favorite and size: DraftKings spread in `data/game_lines.db` (sport NBA, market spread), the latest row fetched before the game's
  start_utc. `line` is the home spread (negative = home favored). S = |line|; favorite = home if line < 0 else away. Filter S >= 10.
  (Discovery used the ESPN pickcenter DK spread. Against this rule's `game_lines.db` last-fetched-before-start lines,
  10+ membership and favorite identity each agreed in 210 of 218 matched specialist games = 96.3%.)
- Leg: NO on the underdog's 3.5 strike (`KXNBASPREAD-<event>-<DOG>4`); NO ask = 1 - dog YES bid. If the strike is not listed in the
  chosen snapshot, the game is skipped and counted (ladder gaps).
- Quote: latest quote-time snapshot for the event with 1 <= minutes_to_tip <= 240.
- Settlement: game_lines.db final scores (OT included). Hit = fav margin >= -3.
- Date = PT game date. Forward window: PT date >= 2026-12-23. Dec 23 NBA games are forward (they tip after this commit).
- **Break-even NO ask ceiling (ask + fee <= historical hit):** multi-season hit 0.9073 -> max ask **0.89** with ceil fee
  (0.90 continuous). YTD hit 0.9298 -> max ask 0.91 ceil (0.92 continuous). Reported per leg; not a filter.
- Minimum sample: n >= 30 games AND >= 8 dates.
- PASS: minimum met AND both clustered CI lower bounds of mean r_ceil > 0.
- KILL: minimum met AND mean r_ceil <= 0; OR not PASS when n >= 60; OR not PASS at the first run on or after Feb 1 2027 00:00 PT.
- Otherwise CONTINUE / WAITING_FOR_FORWARD_DATA. If no quote-time snapshots exist at all: BLOCKED_NO_SPREAD_QUOTES.

## No substitution, no peeking
- Only these three tracks are scored from this forward window under MR-63. No band, threshold, strike or filter may be swapped if one
  fails. Interim runs are allowed; the definitions above are frozen at this commit. Any change is a new prereg written before looking
  at forward outcomes and voids the affected track.
- A PASS is evidence for that track only. It certifies nothing and changes no live config or staking.
