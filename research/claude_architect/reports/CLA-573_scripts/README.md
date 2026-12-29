# CLA-573 helper files

Report: `../cla-573_cross_sport_transfer_top_120_scored_threads.md`. Built 2026-12-28 with inline one-line `jq` (python3 needs approval in the parallel runner). No SQLite database was opened. All rows are dated before 2026-12-27 (each program filters `d < "2026-12-27"` or the source ends earlier). `cla573_thread_transfer_shadow.py` was **never executed**.

`R` = `research/claude_architect/reports`.

| File | Rows | Built from | Content |
|---|---|---|---|
| `tg_nba.jsonl` | 688 | `R/CLA-085_scripts/nba_feat.jsonl` | NBA 2026-27 team-games (Oct 20 – Dec 25): `rt` = total − closing total, `ra` = team margin + team closing spread (positive = covered), `L` closing total |
| `tg_ncaab.jsonl` | 4,466 | `R/CLA-044_scripts/analysis_2027.jsonl` (`lined`, `d1`) | NCAAB same fields (DraftKings close) |
| `tg_ncaaf.jsonl` | 622 | `R/CLA-062_scripts/gx.jsonl` | NCAAF Oct 27 – Dec 26 2026 |
| `tg_nfl.jsonl` | 15,012 | `data/raw/nfl_games.csv` | NFL 1999 – Dec 26 2026; `spread_line` positive = home favoured, so `ra_home = result − spread_line` |
| `tg_mlb.jsonl` | 20,906 | `R/CLA-558_scripts/oc_mlb.jsonl` | MLB 2021 – Aug 2025; `ra` = win − close no-vig probability; team codes parsed from `g` = date + HOME + AWAY (2-letter codes AZ KC SD SF TB; AZ merged into ARI) |
| `tg_all.jsonl` | 41,694 | the five above | Combined team-game rows |
| `t1_momentum_by_sport.jsonl` | 5 | `tg_all` | Lag-1 and last-3 correlation of a team's residual with its next game's residual (same team, same season). SE = 1/sqrt(n/2) because both teams of a game share the total residual |
| `t2_leg_prev_status.jsonl` | 9 | `R/CLA-090_scripts/legs_fl.jsonl` | Kalshi 85c+ (last pre-game mid) legs by whether the same entity (series + ticker entity + side) missed any 70c+ leg on its previous slate date; `gap` = hit − last mid, game-clustered SE |
| `t2b_leg_prev_status_by_class.jsonl` | 11 | same | Same, split by prop / game line and YES / NO |
| `nfl_ml_spread.jsonl` | 5,509 | `data/raw/nfl_games.csv` | NFL 2006–2026 home no-vig ML probability `ph_c` (proportional) and spread-implied `ph_s` = Φ(spread/13.45) |
| `agree_book_rows.jsonl` | 18,334 | `oc_mlb`, `oc_ncaaf`, `oc_ncaab`, `nfl_ml_spread` | Favourite by source A: `pa` = close ML; `pb` = open ML (MLB, NCAAF, NCAAB) or spread-implied (NFL) |
| `t3_agree_book.jsonl` | 29 | `agree_book_rows` | Agreement cells at T = 0.70 / 0.80 / 0.90: `agree` (A and B ≥ T), `a_only`, `b_only`; gap = hit − A, date-clustered SE |
| `t4_agree_kalshi.jsonl` | 34 | `R/CLA-103_scripts/panel_trk.jsonl` | Kalshi tracked legs, mid ≥ T (0.85 / 0.90): model `c` ≥ T (`agree`) vs `mid_only`, by half (W1 ≤ Dec 14); game-clustered SE; Brier at mid |
| `clv_book_rows.jsonl` | 12,825 | `oc_mlb`, `oc_ncaaf`, `oc_ncaab` | Side chosen by the **open** line: `po`, `pc`, `y` |
| `t5_record_vs_clv_book.jsonl` | 6 | `clv_book_rows` | Record (y − open), CLV (close − open), record vs close, each with date-clustered SE, all and 70c+ |
| `t6_mlb_team_half_persistence.json` | 1 | `oc_mlb` | 119 team-seasons with 40+ games per half (H1 = Apr–Jun): first-half vs second-half correlation of record, CLV and result vs close |
| `top120_sport_tags.jsonl` | 120 | `research/discovery/reddit_alpha/catalog.md:503-626` | Rank, subreddit, title, sport tags (keyword + subreddit judgment) |

## Key programs (one line each; run from the repo root)

Momentum (T1):

```
jq -s -c 'def cor: (length) as $n | (map(.[0])|add/$n) as $mx | (map(.[1])|add/$n) as $my | (map((.[0]-$mx)*(.[1]-$my))|add) as $sxy | (map((.[0]-$mx)*(.[0]-$mx))|add) as $sxx | (map((.[1]-$my)*(.[1]-$my))|add) as $syy | {n:$n, r:(($sxy/(($sxx*$syy)|sqrt))*1000|round/1000), se:((1/(($n/2)|sqrt))*1000|round/1000), b:(($sxy/$sxx)*1000|round/1000)}; group_by([.sp,.tm,.s]) | map(sort_by(.d) | . as $a | [range(1;length) | . as $i | {sp:$a[$i].sp, s:$a[$i].s, prt:$a[$i-1].rt, nrt:$a[$i].rt, pra:$a[$i-1].ra, nra:$a[$i].ra, p3rt:(if $i>=3 then ($a[$i-3:$i]|map(.rt)|add/3) else null end), p3ra:(if $i>=3 then ($a[$i-3:$i]|map(.ra)|add/3) else null end)}]) | flatten | group_by(.sp) | map({sp:.[0].sp, lag1_tot:(map([.prt,.nrt])|cor), lag1_ats:(map([.pra,.nra])|cor), last3_tot:(map(select(.p3rt!=null)|[.p3rt,.nrt])|cor), last3_ats:(map(select(.p3ra!=null)|[.p3ra,.nra])|cor)}) | .[]' R/CLA-573_scripts/tg_all.jsonl
```

The other programs are in the session transcript and follow the CLA-202 `cl()` pattern (cluster-robust SE of a mean: clusters = game `g`/`gid`/`ev`, or date `d` for book lines).

## Golden values

| Check | Value |
|---|---|
| NBA lag-1 total residual r | 0.075 (n 658, SE 0.055) |
| NFL lag-1 ATS residual r | −0.006 (n 14,119) |
| MLB lag-1 total residual r | 0.002 (n 20,757) |
| NBA 85c+ legs after a prior-day miss / hit (gap vs mid) | −0.1 (SE 1.1, n 777) / +0.4 (SE 0.5, n 3,541) |
| NCAAB Kalshi mid ≥ 0.90, model < 0.90: hit vs mid | 93.3 vs 93.0 (n 1,311) |
| NFL ML ≥ 0.80 agree / a_only gap | +2.6 (SE 1.5, n 379) / −1.1 (SE 2.5, n 252) |
| MLB open-side record / CLV date-clustered SE | 0.48 / 0.03 pp |
| MLB team-half r: record / CLV | −0.102 / 0.249 (119 team-seasons) |

## Traps

- `oc_ncaab.jsonl` picks the favourite by the close; for CLV the side is re-picked by the open (`clv_book_rows`). The NCAAB close is power-devigged and the open may not be, so NCAAB CLV of +1.3 pp (all) / +2.1 (70c+) may be partly a devig-method artifact; record vs close (−1.9 / −0.8) is the cleaner number.
- `nfl_games.csv` has closing lines only, so NFL has no open-to-close CLV on disk; NFL agreement uses ML vs spread-implied instead.
- The NBA book extract covers only 344 games (Oct 20 – Dec 25), so NBA game momentum has wide errors.
- NHL has no usable game-line extract (`nhl_espn_lines.jsonl` 139 games, 5.5/6.5 only); NHL momentum is tested only at leg level (Kalshi player points).
- jq `select(length==16)` on a row tests the object's key count, not a string length; use `select((.g|length)==16)`.
