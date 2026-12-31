# CLA-881 scripts: live layer v3, forward quote-only replay of CLA-804's rates

Report: `../cla-881_live_and_sharp_market_integration_follow_through_on_report_c.md`. Claude Architect Worker 5, 2026-12-30, about 2:06–2:55 AM PT.

Research only. No SQLite file, `-wal`/`-shm`, parquet or protected app was opened. No order, RFQ, network call, production edit, daemon action or git write. No Dec 27+ **outcome**, fill or settlement was read: the Dec 28–29 pool rows are quotes and metadata only. The one outcome test uses placements on games dated Dec 21–26.

`python3` needs approval in this runner, so every number came from an inline one-line `jq` program with absolute paths. `live_layer_v3.jq` holds the exact definitions that ran (paste the body inline; `jq -f` is refused). `cla881_live_layer.py` is a line-for-line port and was **not executed**. To check parity: `python3 cla881_live_layer.py --selftest fixtures881.jsonl` should print `30/30 fixtures ok`.

`R` = `/workspace/master-betting/research/claude_architect/reports`, `S` = `R/CLA-881_scripts`. Write paths out in full when re-running.

## Files

| File | Rows | What |
|---|---:|---|
| `f881.jsonl` | 57,016 | `R/CLA-874_scripts/pool874.jsonl` (215 builds, Dec 26 19:19 → Dec 29 23:53 PT) with epoch clocks (`ge` build, `se` start_utc, `te` game_tip_utc, `ce` sharp_commence_utc), integer-cent `ac`/`bc`, mid `m`, family `fam`, injury-stamp age `ifa` (min) and `fwd` (build after Dec 28 11:41 PT) |
| `layer_in_fwd.jsonl` | 28,857 | Forward rows adapted to the layer input: `ask_build` = the same leg's ask at the previous build (≤ 30 min back, else its own), `pool_mid_60` = mid at the build 45–75 min back nearest 60, `tip_occ` = start_utc only when neither trusted clock exists, `inj_snap_ts` = build − stamp age |
| `live_layer_v3.jq` | — | `cfgR` (CLA-804 research band), `cfgP` (proxy of `leg_policy_v2.json` as read Dec 30 02:15), `cfgV` (= P with a 15-min injury hold), `lay($c)` |
| `fixtures881.jsonl` | 30 | Unit rows with `expect`, optional `expect_reason`, `expect_flag`, `expect_p`, `cfg`. jq run: **30/30** |
| `cla881_live_layer.py` | — | Stdlib port plus `--selftest`. Unexecuted |
| `shadow_d29_2353.jsonl` | 242 | `lay(cfgV)` on the Dec 29 23:53 build, plus `act_r` and `act_p` |
| `q1_clock_fwd.json` | — | Occurrence-only rows: offset vs commence, pregame-labelled rows past the shifted start, band counts by sport |
| `q2_reprice_fwd.json` | — | Consecutive builds ≤ 30 min apart, pregame on a trusted clock: ask moves, exits from the 96c/30c band and from the production band, by family |
| `q4_injury_age_fwd.json` | — | NBA/NFL `*PROT` pregame rows: injury-stamp age cuts by day, status labels, hours-before-start of the stamp |
| `q5_layer_fwd_tally.json` | — | Action × reason by family, per-build supply, pool-path steam counts, in-play blocks by clock source, under R and P |
| `q6_injury_age_prodband_outcomes.json` | — | Outcome test on `R/CLA-804_scripts/inj804.jsonl`: NBA `*PROT` YES, ask 87–95c, by snapshot age |
| `multiple_testing_ledger.jsonl` | 7 | 84 looks, 15 outcome-bearing, 0 promotions |

There is no `q3` file: the steam counts are in `q5`.

## Key programs (one line each when run)

- **Panel**: `jq -c 'def ep: if . == null then null else (.[0:16]+":00Z"|fromdateiso8601) end; ((.g|ep)+28800) as $ge | … {g:.g[0:16], ge:$ge, fwd:(.g > "2026-12-28T11:41"), …, fam:(prot_prop or leg type with "prot" → PROT; "spread" → AS_NO; "total_no" → TT_NO; "total_yes" → TOT_YES; else OTHER)}' R/CLA-874_scripts/pool874.jsonl > S/f881.jsonl`
- **Adapter**: `jq -s -c 'group_by(.tk + .s)[] | sort_by(.ge) | . as $L | range(0; length) as $i | $L[$i] | select(.fwd) | . as $r | (nearest-60 look-back row) as $h | (previous build within 1800 s) as $pv | {…}' S/f881.jsonl > S/layer_in_fwd.jsonl`
- **q2 predicates**: 96c band = `ac >= 96 and bc >= 30`; production band = `ac >= 87 and 95 >= ac and bc > 0 and 4 >= (ac - bc)`; pair kept when gap ≤ 1800 s, the later row is forward, both rows are labelled pregame and the later row's `min(ce, te)` is after its build.
- **q5 tally** used the same decision chain as `lay` in a compact form (no `QUOTE_STALE`, `HOLD_REQUOTE` or `BLOCK_NEWS_AFTER_FETCH` branch; none can fire on pool rows, where `quote_ts = now` and `bid_build`, `inj_news_ts` are absent).
- **q6**: `jq -s -c 'def cl(f): … game-clustered mean residual with G/(G−1) …; map(select((.cls|test("PROT")) and .sd == "yes" and .lead_min >= 8 and .snap_age != null and .a != null)) | group_by(.tk) | map(min_by(.now)) | … select(.ac >= 87 and 95 >= .ac) | buckets 60 / 360 min' R/CLA-804_scripts/inj804.jsonl`

## Check values

- Forward set: 112 builds, 28,857 rows (PROT 17,130; AS_NO 5,585; TT_NO 2,819; TOT_YES 2,817; OTHER 506).
- Occurrence offset: 170 min on 80 of 80 comparable rows.
- Fixtures: `{"n":30,"ok":30,"bad":[]}`.
- Shadow, Dec 29 23:53: 38 KEEP, 19 HOLD_REFRESH, 3 REPRICE, 170 DROP_BAND, 9 DROP_EVIDENCE, 3 BLOCK_INPLAY.

## Traps met here

- Pool timestamps come in three shapes (`…+00:00`, `…Z` with seconds, `…T01:00Z` without). Parse with `.[0:16] + ":00Z"`.
- Inside `(.flags | index(.expect_flag))` the second path is read from the array. Bind it first: `.expect_flag as $ef`.
- The model tip (`game_tip_utc`) is 10 minutes before the Odds API commence on 87% of NBA rows that have both. Decide which clock "lead" means before comparing with another report.
- jq `round` goes half away from zero and Python `round` goes half to even. The port only rounds integer-cent differences, so the two agree on real quotes.
- `exitp_w` in `q2` counts exits where the width test failed; it overlaps the above/below counts (393 reasons on 375 exits).
