# CLA-558 scripts: cross-sport transfer of the 2026-12-24 discovery "Verdict"

Built 2026-12-28 between 02:12 and 02:35 PT with inline one-line `jq` (the parallel runner asks for approval before running `python3`). No database was opened. Every input is an earlier jq extract under `research/claude_architect/reports/`. All rows predate 2026-12-27.

`R` = `research/claude_architect/reports`.

| File | Rows | Built from | What it holds |
|---|---|---|---|
| `t1_asof_sport_horizon.jsonl` | 32 | `R/CLA-187_scripts/asof.jsonl` | Tight-width (≤ 5c) as-of Kalshi quotes by sport × band (80–90c, 90c+) × checkpoint `hk` (0 = 10 min, 1 = 1 h, 2 = 3 h, 3 = 6 h, 4 = 12 h, 5 = 24 h before start): n, mid, hit, game-clustered gap (hit − mid) with SE, Brier at mid |
| `t2_paired_early_late.jsonl` | 13 | same | Same leg, early checkpoint vs the 10-minute quote: paired Brier(early) − Brier(10 min), game-clustered SE |
| `oc_nba.jsonl` | 344 | `R/CLA-085_scripts/nba_feat.jsonl` | NBA 2026-27 games: open/close total (`to`/`tc`), open/close home spread, actual total, home margin |
| `oc_ncaab.jsonl` | 2,233 | `R/CLA-044_scripts/analysis_2027.jsonl` | NCAAB 2026-27 (Nov 1 – Dec 23): open/close favourite probability (DraftKings, power devig at close), favourite won, open/close total, actual |
| `oc_ncaaf.jsonl` | 311 | `R/CLA-062_scripts/gx.jsonl` | NCAAF Oct 27 – Dec 26 2026: open/close home no-vig moneyline probability, open/close total, actual |
| `oc_mlb.jsonl` | 10,453 | `R/CLA-046_scripts/sbr_clean.jsonl` | MLB 2021 – Aug 2025: open/close home no-vig moneyline (`mlo`/`mlc`), open/close total |
| `t3_ml_open_close.jsonl` | 3 | `oc_ncaaf`, `oc_mlb`, `oc_ncaab` | Favourite-by-open legs: logistic slope at open and close (Newton, 25 steps), paired Brier open − close (date-clustered), probability bands, walk-forward (first half of dates trains the open-line Platt, second half tests) |
| `t4_totals_open_close.jsonl` | 4 | `oc_*` | Total residual SD at open and close; tail rates beyond line ± K (K = 20 NBA/NCAAB, 17 NCAAF, 4.5 MLB). The `halves` field in this file has a bug (shows 100); use `t4b` |
| `t4b_totals_discordance.jsonl` | 4 | `oc_*` | Paired discordant tail games (tail vs open only / vs close only), halves recomputed correctly |
| `t5_markup_by_sport.jsonl` | 339 + 5 | `R/CLA-175_scripts/tl.jsonl` + `R/CLA-187_scripts/tk.jsonl` | Per real ticket: dominant sport (> 50% of legs, else `mixed`), `yv` = ln(P/A), fixed-curve prediction `f`, residual `r`; last 5 rows are per-sport OLS of `r` on ln n |
| `t6_markup_wf.json` | 1 | `t5` ticket rows | Walk-forward (test from the 11th distinct date; 283 tickets, 32 days) MAE: flat median, fixed curve, curve + training mean, curve + same-game share, curve + per-sport same-game share |
| `t7_placed_lead_by_sport.jsonl` | 15 | `R/CLA-187_scripts/plc_hz.jsonl` | Placed 85c+ legs, unique by (market, side, lead bucket): hit − ask by sport × lead from placement to start, game-clustered SE |
| `cla558_horizon_markup_shadow.py` | | | Shadow tagger prototype (schema `cla558.shadow.v1` / `cla558.ticket.v1`), never executed |

## Key program (t1), one line, no apostrophes

```
jq -s -c 'def cl(f): (map(f)|add/length) as $mu | (group_by(.g)|map((map(f)|add) - length*$mu)|map(.*.)|add) as $ss | (length) as $n | (group_by(.g)|length) as $G | [($mu*1000|round/10), ((($G/($G-1))*$ss|sqrt)/$n*1000|round/10)]; map(. + {m: ((.a+.b)/2), w: (.a-.b)}) | map(select(.w <= 0.0501 and .m >= 0.80)) | map(. + {band: (if .m >= 0.90 then "90+" else "80-90" end)}) | group_by([.sp,.band,.hk]) | map({sp: .[0].sp, band: .[0].band, hk: .[0].hk, n: length, legs: (map(.l)|unique|length), mid: (map(.m)|add/length*1000|round/10), hit: (map(.y)|add/length*1000|round/10), gap_se: cl(.y - .m), brier_mid: (map((.y-.m)*(.y-.m))|add/length*100000|round/100000)})| .[]' R/CLA-187_scripts/asof.jsonl > t1_asof_sport_horizon.jsonl
```

The other programs follow the same pattern; the logistic fit is the CLA-187 P3 Newton step without the ridge term, and the walk-forward markup loop is CLA-187 P5 with `x2 = (n − ng)/n` added.

## Golden values

| Check | Value |
|---|---|
| NBA 90c+ as-of gap at 10 min / 12 h | +0.1 (SE 0.5, n 3,422) / −0.9 (SE 0.8, n 1,034) |
| NCAAB 90c+ gap at 10 min / 24 h+ | +0.3 (SE 0.4, n 5,590) / +1.7 (SE 1.3, n 149) |
| NHL 80–90c gap at 10 min / 6 h | +2.6 (SE 1.4) / +3.8 (SE 1.5) |
| Walk-forward horizon Platt − pooled Platt (Brier) | NBA −0.000005 (SE 0.000013), NCAAB −0.000002 (SE 0.000008), NHL +0.000013 (SE 0.00002) |
| NCAAB open-line slope / close slope | 1.262 (SE 0.082) / 1.058 (SE 0.070) |
| NCAAB open favourites ≥ 90%: open / close / hit | 95.1 / 97.2 / 97.8 (n 498) |
| MLB open / close slope | 0.957 / 0.932 |
| NBA under-tail discordance (open only / close only) | 12 / 0 |
| Markup walk-forward MAE: fixed curve / + same-game share / + per-sport share | 0.3317 / 0.3433 / 0.3398 |
| NBA placed 85c+ in-play hit − ask | −3.4 pp (SE 1.7, 277 legs, 20 games) |

## Traps

- `t4_totals_open_close.jsonl` `halves` are wrong (`length/(length)` inside a filtered map gives 1). Use `t4b`.
- NCAAB favourite in `analysis_2027.jsonl` is chosen by the close; the program re-picks the side by the open line so the open-time decision does not use the close.
- The tracker (`asof.jsonl`) holds only NBA player props, NCAAB game lines and NHL player points. NFL, NCAAF and MLB have no Kalshi horizon panel on disk.
- `plc_hz.jsonl` only joins tips for tracked games, so NFL/NCAAF placed legs drop out of t7.
