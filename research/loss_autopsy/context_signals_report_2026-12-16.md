# Context signals report — LA-2 (Wed Dec 16 2026, ~7:20 PM PT)

Question (Blaine, Dec 16 6:47–6:51 PM PT via Grok Bot): do the loss autopsies check matchup, blowout, back-to-back, usage, hot streaks, and more (teammate outs, volatility, game environment, role, defensive funnel, home/away, refs/line movement, player-vs-opponent, late Q→Out and Q→cleared)?
Answer: they do now. All 14 dimensions are built from pregame data only and tested out of sample. **None passes.** Taken alone, none of them separates our missed legs from our hit legs better than the price already does.

Pre-registration: PREREG_context_signals_2026-12-16.md (commit 9da667ff2) + PREREG_context_signals_addendum_2026-12-16.md (commit 9ce0de199), both committed before any outcome-by-flag number was computed. Code: context_signals.py (build / eval). Data: legs_context.jsonl (one row per ticket-leg slot with flags and raw features), context_signals_oos.json (all numbers).

## Data
- 3,740 settled ticket-leg slots = 1,969 distinct legs (slate date × leg ticker × side, voids dropped). Slates Dec 1–16.
- Dec 16: of the 2 settled tickets (D16_NO3PT500, D16_NO3PT1000), 44 slots / 25 distinct legs had a final Kalshi result at run time (21 hit, 4 miss). The rest were still live. Rerun `python3 context_signals.py build && python3 context_signals.py eval` to add them.
- Split: DISCOVERY Dec 1–9 (789 distinct props, 144 misses; 256 totals). OOS Dec 10–16 (636 distinct props, 74 misses; 31 totals).
- Coverage (share of in-scope distinct legs with the feature computable, all dates):
  - NBA props (n 1,009): #1–4, 6–10 98–100%; #12 80%; #5 and #13 69% (NO side, Dec 8+ snapshots only); #14 44%; #11 31% (crew file only Dec 8–13, 16).
  - NHL props (n 416): #1–4, 6–10 92–100%; #12 88%; #5 47%; #11 **0%** (as-of NHL crew file stops at gid 2026020419, about Nov 30); #13/#14 not built for NHL.
  - CBB totals (n 267): #2 81%, #7 99%. NBA/NHL totals are tiny (5/15).
  - Spreads, moneylines and NFL are out of scope.
- Sources: ESPN public site API (scoreboards, summaries incl. pickcenter DraftKings lines, athlete game logs 2025-26), api-web.nhle.com (score, boxscore, player game logs 2025-26 and 2026-27), Kalshi public market GETs for Dec 16 leg results, archived ESPN injury snapshots in research/availability/snapshots (Dec 8–16, roughly every 20–60 min), research/context/<date>.json for NBA crews. Every feature uses games before the slate date. Injury flags use the last snapshot before the ticket was placed.

## OOS results (distinct legs, Dec 10–16)
Primary metric is market-relative: diff = hit − ask, and delta = flagged diff − unflagged diff. A negative delta means the flagged legs did worse against their price. BH q is computed across the 14 primary flags.

| Dimension | OOS n flagged / eligible | misses removed / hits lost | flagged hit vs ask | unflagged hit vs ask | delta (95% CI) | perm p | BH q | tickets saved | discovery delta (n) | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 Matchup (opp pace / shots against) | 83 / 635 | 8 / 75 | 90.4 vs 89.9 | 88.0 vs 88.8 | 1.2 (-5.7, 7.6) | 0.7442 | 0.8422 | 1/35 | -8.1 (176) | FAIL |
| 2 B2B / rest | 30 / 635 | 1 / 29 | 96.7 vs 90.4 | 87.9 vs 88.9 | 7.2 (-0.4, 12.5) | 0.241 | 0.6905 | 1/35 | 6.7 (118) | FAIL |
| 3 Usage / volume L5 vs season | 111 / 621 | 13 / 98 | 88.3 vs 89.5 | 88.2 vs 88.8 | -0.6 (-7.5, 5.8) | 0.8523 | 0.8523 | 0/35 | -4.1 (116) | FAIL |
| 4 Hot streak (cleared line ≥3 of L5) | 2 / 631 | 0 / 2 | 100.0 vs 88.5 | 88.2 vs 88.9 | 12.2 (7.0, 17.3) | 0.4932 | 0.6905 | 0/35 | 13.0 (30) | INSUFFICIENT-N |
| 5 Teammate-out vacuum | 20 / 473 | 1 / 19 | 95.0 vs 90.0 | 88.3 vs 89.1 | 5.8 (-6.3, 13.4) | 0.4527 | 0.6905 | 0/35 | 20.0 (1) | FAIL |
| 6 Tail / ceiling (p80 ≥ line) | 31 / 621 | 3 / 28 | 90.3 vs 84.9 | 88.1 vs 89.1 | 6.5 (-5.4, 16.4) | 0.2506 | 0.6905 | 1/35 | 1.7 (204) | FAIL |
| 7 Game environment (spread / OT risk) | 196 / 665 | 29 / 167 | 85.2 vs 88.4 | 89.3 vs 89.3 | -3.3 (-9.0, 2.2) | 0.2289 | 0.6905 | 1/35 | -4.5 (257) | FAIL |
| 8 Role / minutes surge | 110 / 621 | 7 / 103 | 93.6 vs 89.3 | 87.1 vs 88.9 | 6.1 (0.2, 11.4) | 0.0688 | 0.5831 | 0/35 | 2.5 (110) | FAIL |
| 9 Defensive funnel (stat allowed) | 130 / 635 | 13 / 117 | 90.0 vs 89.1 | 87.9 vs 88.9 | 1.9 (-4.2, 7.6) | 0.5486 | 0.6982 | 2/35 | -7.8 (237) | FAIL |
| 10 Home/away split | 146 / 618 | 19 / 127 | 87.0 vs 89.3 | 88.6 vs 88.8 | -2.1 (-8.4, 3.9) | 0.4915 | 0.6905 | 3/35 | -4.4 (214) | FAIL |
| 11 Refs (NBA crew FTA z) | 101 / 287 | 16 / 85 | 84.2 vs 88.6 | 91.4 vs 89.2 | -6.6 (-15.1, 1.2) | 0.0833 | 0.5831 | 1/35 | 8.9 (15) | FAIL |
| 12 Player vs opponent | 33 / 532 | 3 / 30 | 90.9 vs 87.2 | 88.4 vs 89.0 | 4.4 (-6.2, 13.0) | 0.4341 | 0.6905 | 0/35 | 1.5 (104) | FAIL |
| 13 Opp position late out (Q→Out) | 29 / 381 | 2 / 27 | 93.1 vs 88.8 | 88.3 vs 88.9 | 4.8 (-6.3, 13.3) | 0.4323 | 0.6905 | 0/35 | -5.3 (19) | FAIL |
| 14 Teammate cleared off Q | 11 / 162 | 1 / 10 | 90.9 vs 88.3 | 87.4 vs 88.4 | 3.6 (-16.7, 17.0) | 0.782 | 0.8422 | 0/35 | – (0) | INSUFFICIENT-N |

Reference (hindsight, not a pregame filter): post-game blowout on props, OOS: flagged 203, 19 misses / 184 hits, flagged hit 90.6% vs ask 89.3%, delta +2.6 (−2.6, 7.5). Blowouts didn't separate misses from hits on these slates either, because our NO-heavy props benefit when starters sit.

## Reading the table honestly
- **No PASS, none close after FDR.** The smallest OOS q is 0.58.
- **Matchup (#1) and defensive funnel (#9) are the clearest overfitting warning.** In discovery (Dec 1–9) both looked strong: delta −8.1 pts (p 0.011) and −7.8 pts (p 0.005). OOS they went to +1.2 and +1.9. If we had promoted them off December's first week, we would have filtered out hit legs.
- **Game environment (#7) is the only flag with the same sign in both windows.** Props: NO legs in games with |spread| ≤ 3 (close games, full minutes, OT) and YES legs with |spread| ≥ 10. Totals: unders in close games. Delta was −4.5 in discovery and −3.3 OOS, with flagged legs at −3.2 pts vs ask OOS (CI −8.3 to +1.4). Not significant. **Keep in forward test.**
- **NBA refs (#11): OOS −6.6 pts (p 0.083), but discovery had the opposite sign (n 15).** Forward test only.
- **Several flags ran backwards, so don't use them as filters:**
  - Opponent B2B for NO legs (#2): flagged legs hit 96.7% vs 90.4% ask.
  - Minutes surge (#8): 93.6% vs 89.3%, bootstrap CI excludes 0 on the positive side, perm p 0.069.
  - Teammate-out (#5) and opponent late out (#13): both beat their price.
  - The market (and our model) already price these situations, and possibly over-price them.
- **Hot streak (#4) almost never fires on what we bet** (2 OOS legs). Our NO legs are on lines the player rarely clears. YES legs on cold players were also rare.
- **Not enough data yet:** teammate cleared off Q (#14) has n 11 OOS and none in discovery.

## Dec 16 settled misses: what each signal read pregame
All four are NBA 3PT NO legs, and all four missed by landing exactly on the line.

| Leg (ask) | Result | Flags that fired (adverse) | Key pregame readings |
|---|---|---|---|
| Kelly Oubre Jr. 4+ threes NO (0.91) | made 7 | #3 usage (3PA L5 = 1.28× season), #8 role (L3 MIN +5.9 vs season), #13 opp late out (Stephen Curry, GS) | L3 threes 1.8× season, clear5 1 of 5, p80 2, home, spread 7.5, crew FTA z −0.98, vs-GS n=1 |
| Sam Merrill 4+ threes NO (0.86) | made 4 | #7 env (spread 2.5) | team on B2B, 3PA L5 0.90×, clear5 1, p80 2, vs-ORL 0 of 3 |
| Obi Toppin 3+ threes NO (0.85) | made 3 | #13 opp late out (Curry) | 3PA L5 0.89×, clear5 0, p80 2, home split 0.81× |
| Evan Mobley 3+ threes NO (0.905) | made 3 | #6 tail (p80 = 3 reaches the line), #7 env (spread 2.5) | 3PA L5 0.60×, L3 0.58× season, vs-ORL 0 of 4 |

Oubre is the clearest case: three adverse flags stacked (volume spike, minutes surge, opponent guard out). No single one of those flags passes OOS, though. A **stacked-flag count (≥ 2 adverse flags)** is a reasonable new hypothesis. It is NOT tested here and needs its own pre-registration before anyone relies on it.

### MIL@HOU / Jabari Smith Jr. (Blaine's example, not settled at run time)
- Our Jabari legs: 25+ pts NO and 5+ threes NO, on D16_500, D16_NO3PT1000, D16_NBA90_LATE and D16_NBANCAAB_1000. No Jabari rebound leg was on our tickets. Both markets were still active at 7:15 PM PT. ESPN live box in Q3: 10 pts, 0-1 3PT, 10 reb in 19 min.
- Archived ESPN injury snapshots (PT): Kyle Kuzma (MIL, F) was Day-To-Day in every snapshot through 4:21 PM and Out in the 4:59 PM snapshot. Alperen Sengun (HOU) was Day-To-Day through 4:21 PM and off the list at 4:59 PM (cleared). Tip was 5:30 PM PT.
- D16_500 (3:04 PM), its top-up (3:34 PM) and D16_NO3PT1000 (3:42/3:47 PM) were placed **before** either change, so #13 and #14 read clean at placement. D16_NBA90_LATE (5:17 PM) and D16_NBANCAAB_1000 (5:27 PM) were placed **after** the 4:59 PM snapshot.
  - #13 would have flagged Jabari's pts NO on those two tickets (pts uses any position).
  - #13 would not have flagged the threes NO (Kuzma is F, and threes only counts the guard/wing group).
  - Sengun clearing is a #14 signal only for HOU YES legs. We had none.
- Takeaway: the Q→Out / Q→cleared transitions **are archived** (Dec 8+). The practical gap is cadence. Most tickets go in 1–2 h before tip, and many late changes come after that.

## What needs forward logging (not cleanly archived)
- **Pregame line movement** (Kalshi leg price and book prop/total moves before placement). The only full history is the live shadow_quotes.db, which is off limits. Needed: at placement, log per leg the open quote, quote 60 min earlier, and book line/odds at the same times (fields: ticker, side, ts_pt, ask, bid, ask_t-60, book_line, book_odds, book_line_t-60).
- **NHL crews for 2026-27** after Nov 30: extend nhl_games_refs_asof.csv (owner: Matchup Engineer).
- **NHL PP1 / PP-TOI**: not in the free game log. Needs the NHL shift/TOI feed or the existing matchup_features TOI fetcher.
- **Injury transitions at tip**: the snapshots are 20–60 min apart. Needed per placed ticket: status of every same-game rotation player at placement and at tip −10 min (fields: ts_pt, team, athlete_id, name, pos, status, source: espn|official_pdf).
- **NBA crews before Dec 8**: research/context files start Dec 8.

## Recommendation
- **Promote: none.** No dimension clears the pre-registered bar after FDR.
- **Forward test (log the flags on every ticket, don't filter):**
  - #7 game environment (consistent sign both windows)
  - #11 NBA crew FTA z
  - #13 opponent position late out, plus a near-tip recheck of #13/#14 for any ticket placed more than 30 min before tip
  - #14 teammate cleared
  - a new stacked-flag count (≥ 2 adverse), which needs its own prereg
- **Reject as filters on current data:**
  - #1 matchup and #9 funnel (discovery-only effect, gone OOS)
  - #2 opponent B2B, #5 teammate-out and #8 minutes surge (flagged legs beat the price)
  - #3, #6, #10, #12 (no effect)
  - #4 (almost never fires)
- None of this changes the existing loss-autopsy picture: the biggest cost is still correlated legs and leg reuse across tickets (MISS_PATTERNS #1). Single-leg context flags are not where the misses come from.
