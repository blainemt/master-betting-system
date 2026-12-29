# CLA-768 scripts

All work ran as inline `jq` (Python needed approval and was not used). Paths are relative to `research/claude_architect/reports/`.

| File | Rows | What |
|---|---|---|
| `nba_book.jsonl` | 344 | One row per 2026-27 NBA game from `data/raw/nba_v2/summary/*.json`: DraftKings open and close total, home spread, moneylines, quarter line scores. Oct 20 to Dec 25 PT; no Dec 22-23 PT games |
| `nba_sb_asof.jsonl` | 53 | Pre-game DK lines from `data/raw/nba_v2/scoreboard/2026-12-{16,17,18,21,22,23}.json`. The `snap` field is the file mtime (PT wall clock, read as UTC, the same frame as the placed panel `pt`). Every one of these snapshots predates the placements it is joined to |
| `nba_boost_join0.jsonl` | 232 | Unique placed NBA booster legs (CLA-734 classes `tail_total`/`team_line`; first placement) from `CLA-734_scripts/x734b.jsonl`, joined to `nba_book` |
| `nba_boost_book.jsonl` | 232 | Book-implied leg probabilities: `p_o` (DK open), `p_a` (the latest pre-placement snapshot if any, else open), `p_c` (DK close, after placement: oracle bound). 210 have an ask and an outcome |
| `q1_calibration.json` | | Hit, ask, book p, Brier; halves; by type and side |
| `q2_gap_steam.json`, `q3_steam_slope.json` | | Book-minus-ask gap buckets; open-to-close and open-to-pre-bet steam buckets and clustered slopes |
| `q4_tail_calib.json` | | Normal-tail calibration on 134 Dec 1-25 games, every integer strike with model p 0.80-0.97, by segment (1Q/1H/full) and line (open/close) |
| `q5_prod_sd_calib.json`, `q5b_prod_sd_halves.json` | | Production SD constants (`prewarm_pool.py:863-864`) against SDs fitted on Oct 20-Nov 30, 85-97% band, game-clustered |
| `q6_lead_nhl_tiphour.json` | | NHL puck-line NO placed legs; tip-hour test (Sora hypothesis from CLA-734) |
| `q7_booster_lead.json` | | NBA booster placement lead (book tip times) |
| `g768_booster_gate.jq` | | Gate G768 + live stage L (one line; paste inline after a wrapper `{legs, now_pt_epoch, target_mult} \| <body>`) |
| `g768_fixtures.json` -> `g768_fixture_out.jsonl` | 3 | Fixtures; all 3 pass |
| `shadow_g768_pool1005.json`, `shadow_g768_dec28.json` | | G768 shadow rows on the 10:05 PT Dec 28 pool (both slates; Dec 28 only) |
| `multiple_testing_ledger.jsonl` | | Looks counted for this brief |

## Frozen model parameters (fit on 210 games, Oct 20 to Nov 30 PT, DK close)

| Segment | share r | SD total | SD margin | SD team total |
|---|---|---|---|---|
| 1Q | 0.2464 | 7.83 | 9.04 | 5.98 |
| 1H | 0.4978 | 11.64 | 11.56 | 8.20 |
| Full | 1.0 | 17.96 | 14.56 | 11.56 |

P(stat >= N) = 1 - Phi((N - 0.5 - mu)/sd). mu = r x line (total), r x (-home spread) (margin), r x (total +/- margin)/2 (team total). Kalshi strike semantics were checked against finals: YES iff stat >= suffix N (113 of 113 legs; spreads 54/54 vs 53/54 for "greater than").

## Key programs

Strike semantics, the calibration cells and the steam slopes are the one-liners in the session log. The G768 body is `g768_booster_gate.jq`. The fixture runner wraps it as `.[] | . as $f | ($f.input | <body>) as $o | {...} | . + {pass: (.got == $f.expect)}`.
