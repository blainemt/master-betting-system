# CLA-887 scripts: live/sharp layer on the CLA-795 in-play follow-through

Dec 30, 2026, about 2:37–3:25 AM PT. Research, spec and prototype only. Support files for `../cla-887_live_and_sharp_market_integration_follow_through_on_report_c.md`.

**Tools.** `python3` needed approval in this runner, so every number comes from inline `jq`, run from `/workspace/master-betting` with absolute paths. `cla887_live_sharp_inplay.py` and `test_cla887.py` are a desk-written port and have **not been executed**.

**Data rules.**
- No SQLite database, `-wal`/`-shm` file or parquet was opened.
- Outcomes come from slates up to Dec 26 only. `p0` drops ESPN events dated `2026-12-27T12` UTC or later and reads only the header and pregame lines. The shadow file has 0 rows dated after Dec 26 (`s1_summary`: `sealed: 0`).
- NBA only. No bets, no RFQs, no production code, no git.

Below, `R` = `research/claude_architect/reports` and `S` = `R/CLA-887_scripts`. Write the paths out in full when re-running; the runner refuses shell variables. Each `.jq` file holds one program body on one line: paste it inline between single quotes (`jq -f` is refused).

## Files

| File | Rows | What |
|---|---|---|
| `steam_raw.jsonl` | 643 | One row per ESPN NBA file (summary and grading copies): event id, date, home and away codes, DraftKings `pickcenter` open and close for the home spread and the total |
| `f887.jsonl` | 65,122 | In-band grid rows (ask 0.85–0.99, games with a play file) from `R/CLA-837_scripts/gj.jsonl`, plus the previous 5-minute grid point (`pask`, `pmid`, `pcush`, `hasp`), the tip mid (`tipmid`), window and the E9 flag |
| `g887.jsonl` | 111 | One row per grid game: open/close lines, `dsp` and `dtot` (close minus open), injury Out events seen in the final 6 h and 24 h before the grid tip (`n6`, `f6` = forecast minutes, `tm6`), events not yet seen at tip (`nun`). 108 games have lines |
| `shadow_cla887_dec11_26.jsonl` | 13,408 | Shadow rows `cla887.live_sharp_inplay.v1`: first observation per ticker, side and window |
| `fixtures.jsonl` | 15 | Real rows for the port tests: `q` (f887 row), `g` (game fields), `exp` (executed jq stage output); one per action × steam bucket × market |
| `a1`–`a9_*.json` | — | Analysis outputs (see below) |
| `c1_momentum_halfcent_check.json`, `c2_stale_halfcent_check.json`, `c3_stale_by_cushion.json` | — | Desk-check re-runs (defects D2, D3, D4) |
| `multiple_testing_ledger.jsonl` | 11 | 10 primary looks plus a summary row |
| `cla887_live_sharp_inplay.py`, `test_cla887.py` | — | Unexecuted port of `s1_shadow.jq` with live freshness checks, and its tests |

## Programs and how each was run

| Program | Invocation | Output |
|---|---|---|
| `p0_steam_raw.jq` | `cat data/raw/nba_v2/summary/4019*.json data/raw/grading/espn_nba_4019*.json \| jq -c '…'` (background, about 2 minutes) | `S/steam_raw.jsonl` |
| `p1_f887.jq` | `jq -s -c '…' R/CLA-837_scripts/gj.jsonl` | `S/f887.jsonl` |
| `p2_g887.jq` | `cat R/CLA-837_scripts/t0.jsonl S/steam_raw.jsonl R/CLA-689_scripts/ev689c.jsonl \| jq -n -c '…'` (dispatch: `t0` = tip row, `dt` = steam row, otherwise injury event) | `S/g887.jsonl` |
| `a1_steam_window.jq` | `cat S/g887.jsonl S/f887.jsonl \| jq -n -c '…'` | `a1_steam_window.json` |
| `a2_news_window.jq` | same two files, `jq -n -c` | `a2_news_window.json` |
| `a3_inplay_momentum.jq` | `jq -s -c '…' S/f887.jsonl` | `a3_inplay_momentum.json` |
| `a4_stale_vs_score.jq` | `jq -s -c '…' S/f887.jsonl` | `a4_stale_vs_score.json` |
| `a5_steam_contrast.jq` | `cat S/g887.jsonl S/f887.jsonl \| jq -n -c '…'` | `a5_steam_contrast.json` |
| `a6_game_shock_flags.jq` | same two files, `jq -n -c` | `a6_game_shock_flags.json` |
| `a7_placed_steam.jq` | `cat S/g887.jsonl R/CLA-837_scripts/pl.jsonl \| jq -n -c '…'` | `a7_placed_steam.json` |
| `a8_steam_vs_modelgap.jq` | `cat S/g887.jsonl R/CLA-837_scripts/mpred2.json \| jq -n -c '…'` (objects = games, the one array = model rows) | `a8_steam_vs_modelgap.json` |
| `a9_steam_walkforward.jq` | `cat S/g887.jsonl S/f887.jsonl \| jq -n -c '…'` | `a9_steam_walkforward.json` |
| `s1_shadow.jq` | `cat S/g887.jsonl S/f887.jsonl \| jq -n -c '…'` | `shadow_cla887_dec11_26.jsonl` |
| `s1_summary.jq` | `jq -s -c '…' S/shadow_cla887_dec11_26.jsonl` | printed |

## Definitions shared by the programs

- **Universe:** ask in [0.85, 0.99); first observation per (ticker, side, window) unless a pass says otherwise. Windows are wall-clock minutes from the grid tip: 0–20, 20–60, 60+. A quote at `m = 0` is the quote standing at tip.
- **Residual:** hit − ask (or hit − mid) in pp, SE clustered by game.
- **Steam alignment.** `dsp` = close − open of the home spread (negative = home more favoured); `dtot` = close − open of the total.
  - Spread on team T: `al = −dsp × (+1 if T is home, −1 if away) × (+1 YES, −1 NO)`.
  - Total: `al = dtot × (+1 YES, −1 NO)`.
  - `AG` if al ≤ −th, `WI` if al ≥ th, else `FL`; th = 1 point (spread), 2 points (total). Strong = 2 × th. `sus` = |dsp| ≥ 6 or |dtot| ≥ 10.
- **Contrast** (`a5`, `a8`): mean of s × (hit − mid) over non-flat contracts, s = +1 with steam, −1 against.
- **News:** `F6` = players newly Out, first seen by our snapshots in the final 6 h before tip, with forecast minutes summing to 20 or more.
- **Momentum:** `mid − pmid` over the last 5-minute step (needs the previous grid point in the file); `mid − tipmid` since tip.
- **Stale vs score** (spreads): cushion fell 5+ points over the last step and the mid fell by less than 1c.
- **Walk-forward** (`a9`): for each test date from the third date on, h = mean of s × (hit − mid) on earlier dates (first 60 minutes, non-flat, at least 200 contracts), clipped to [0, 0.05]; p = mid + s × h in the first 60 minutes.

## Check values

- Steam contrast, all windows: **+1.11 pp (SE 1.10), 91 games**. 0–20 min: +2.11 (1.42). At tip: +2.25 (1.39). First 60 min: +1.72 (1.29). Strong moves: +2.66 (1.51), 54 games. 9 of 14 dates positive.
- Walk-forward steam offset vs mid: ΔBrier **−0.000088 (SE 0.000112)**; Brier ask 0.07604, mid 0.07574, steam 0.07565; 12,338 contracts, 99 games.
- Walk-forward AG veto, first 60 min: **−0.91 pp (SE 2.04), n 2,123**. WI at 90c+, first 60 min: hit 0.971 vs ask 0.946, **+2.54 (SE 1.04), n 1,678, 84 games**.
- News: F6 games at 0–20 min +0.93 (1.59) vs none −1.39 (1.46).
- Stale vs score: `AG_stale` n 105, −3.02 (3.75); `AG_repriced` n 2,162, +0.27 (1.62).
- Shadow stage: PASS n 13,192, +0.27 (0.71); BLOCK_WIDTH n 202, −10.68 (3.67); REQUOTE_STALE_SCORE n 14.
- Join checks: `gj.jsonl` has 0 duplicate (ticker, side, minute) rows and 0 spread rows with an unmapped team; 0 injury events carry a team code outside the game's two teams; E9 flag marks 9 games.

## Traps hit

- ESPN's scheduled date is 600–900 s before the grid tip in 103 of 108 games (`tipgap`). News windows are anchored on the grid tip.
- Two games have total moves of 16 and 18 points, and three have spread moves of 6–7 points. They are flagged `sus`; `a1.nosus` and `a5.early60_nosus` drop them (the results do not change).
- `steam_pts` prints `-0` for unmoved lines on the NO or away side (2,536 rows have a zero move in all). It compares equal to 0 and lands in `FL`.
- `[inputs] as $all` plus `from_entries` is the join form; `.R += [$r]` inside `reduce` was avoided for the 65k-row file.

## Desk-check of `p1_f887.jq` and `s1_shadow.jq` (measured on the real files)

- **D1. First-observation selection hides stale rows (changes a reported count).** `s1_shadow.jq` keeps the first observation per (ticker, side, window), so `stale_vs_score` can only be true when that first row is the stale one. All in-band rows hold 105 stale rows; the shadow file shows **14**. The REQUOTE_STALE_SCORE count (14, −10.0 pp) is therefore not the stale-quote population; use `a4` (105 rows). A live caller must evaluate the quote it is about to act on (`gate_row`), not the replay helper.
- **D2. Float edge on the 1c "did not fall" test (changes a reported cell).** `(mid − pmid) > −0.01` is evaluated on doubles. Of 365 against-swing rows that fell exactly 1c, 13 were filed as stale. With an integer half-cent rule (`c2`): `AG_stale` **n 92, 38 games, −2.12 pp (SE 3.15)** instead of n 105, −3.02 (3.75); at 60+ min n 40, −4.40 (5.58) instead of n 42, −8.67 (8.08). The verdict (not significant, re-quote trigger only) is unchanged. None of the 14 shadow rows is an edge row.
- **D3. Float edges on the momentum buckets (`a3`).** Moves of exactly ±1.5c and ±4c sit on bucket boundaries: 241 of 1,634 exact +1.5c rows were filed flat, 173 of 1,326 exact −1.5c rows flat, 904 of 2,191 exact +4c rows in the +2c bucket, 324 of 1,014 exact −4c rows in the −2c bucket (1,642 rows, 2.8% of rows with a previous point). With integer half-cents (`c1`, pooled first observations): −4c or more +0.60 (1.34), −2c +0.28, flat +0.13, +2c +0.75, +4c or more +0.43 (0.75). All buckets stay inside ±1 pp; the null stands.
- **D4. The stale flag ignores how much cushion is left (design weakness).** Of the 105 stale rows, 47 still had a cushion of 20+ points after the swing and hit 47 of 47; 46 had 10–20 points (hit 0.870 vs ask 0.962, −9.2 pp, SE 6.85, 25 games); 12 had under 10 points (−4.2, SE 8.4) (`c3`). An unchanged quote on a 30-point cushion is not stale. A v2 flag should require cushion under 20 points; that cut was found after looking, so it is a lead only.
- **D5. `hasp` needs the previous 5-minute point inside the file's 0.80–0.99 ask range.** 3,723 of 62,332 in-band rows at m ≥ 5 (6.0%; 2,004 of them spreads) have no previous point, so `mom5` is null and the stale check cannot fire there. That is blind, not clean; the port documents it.
- **D6. Tip quotes are labelled as the 0–20 window.** 2,790 of the 13,408 shadow rows have `minutes_in_play` 0. This matches CLA-795's convention, but a live gate must take the phase from a trusted clock, not from `m`.
- **D7. Width block is strictly above 5c.** 85 shadow rows have a width of exactly 5c and none is blocked (0.0501 threshold). Intended, and consistent with CLA-781.
- **D8. Team-code map.** Only the six listed Kalshi codes are mapped. On Dec 11–26 every spread ticker mapped to one of the game's two teams (0 of 46,011 failures). A new mismatch would silently be treated as the away team; the port inherits this, so add a hard check before any live use.
- **D9. `null` total move.** If a game had a spread move but no total move, the jq stage would raise on `null * number`. No such game exists in the data (108 games have both); the port returns `NA` instead.
- Precedence was read through in both programs (`x*1000|round/1000`, the nested `[([a, b]|max), c]|min` clip, object values in parentheses); no defect found.
