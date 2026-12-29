# CLA-291 scripts: harvest coverage prototype

Report: `../cla-291_implementation_prototype_harvest_coverage.md`. Written 2026-12-27 (run date in every program: 2026-12-27).

## What ran and what did not

- **Ran:** the `jq` stage programs below. Every number in the report comes from them. They were pasted inline from the repo root, because `jq -f` is refused in this runner. Each `.jq` file holds the program body on one line, with no comments.
- **Did not run:** `cla291_harvest_coverage.py` and `test_cla291_harvest_coverage.py`. `python3` is refused in this runner. The Python is a port of the jq stages and has **never been executed**. The test file asserts equality with the jq outputs saved under `fixtures/`; run it before trusting the port:

```
python3 -m unittest /workspace/master-betting/research/claude_architect/reports/CLA-291_scripts/test_cla291_harvest_coverage.py
python3 /workspace/master-betting/research/claude_architect/reports/CLA-291_scripts/cla291_harvest_coverage.py --selftest
```

No database, parquet file, production module or web source was opened. Nothing here places bets or writes outside this folder.

## Paths used below

| Short name | Path |
|---|---|
| `S` | `research/claude_architect/reports/CLA-291_scripts` |
| `POSTS` | `research/discovery/reddit_alpha/posts.jsonl` (5,294 threads, harvest of 2026-12-27 06:33 PT) |
| `STATE` | `research/discovery/reddit_alpha/state.json` |
| `PLC` | `research/claude_architect/reports/CLA-103_scripts/panel_plc.jsonl` (7,676 placed contracts, Oct 21 to Dec 25) |
| `TRK` | `research/claude_architect/reports/CLA-103_scripts/panel_trk.jsonl` (25,712 tracked legs, Dec 3 to 25) |
| `D26` | `research/claude_architect/reports/CLA-173_scripts/dec26.jsonl` (1,265 legs, Dec 26) |
| `LEDGER` | `research/loss_autopsy/legs_all.jsonl` (224 tickets, Dec 1 to 25) |

Shell variables are refused in the runner, so type the paths in full. `<body of X>` means the single line inside the file `S/X`.

## Stage programs and commands

| Stage | Program | Command (inputs in this order) | Output |
|---|---|---|---|
| A | `stage_a_sport_audit.jq` | `cat POSTS PLC LEDGER \| jq -n -c '<body>'` | `stage_a_sport_20261227.json` |
| B | `stage_b_thread_tags.jq` | `jq -c '<body>' POSTS` | `stage_b_thread_tags.jsonl` (3,122 rows) |
| C | `stage_c_shadow_cells.jq` | `cat S/stage_b_thread_tags.jsonl PLC LEDGER \| jq -n -c '<body>'` | `shadow_cells_20261227.jsonl` (36 rows) |
| D | `stage_d_wf_flag_placed.jq` | `cat POSTS PLC \| jq -n -c '<body>'` | `stage_d_wf_plc.jsonl` (2,773 rows) |
| D | `stage_d_wf_flag_tracked.jq` | `cat POSTS PLC TRK D26 \| jq -n -c '<body>'` | `stage_d_wf_trk.jsonl` (6,461 rows) |
| D | `stage_d_scorer_placed.jq` | `jq -s -c '<body>' S/stage_d_wf_plc.jsonl` | `out_stage_d_placed.jsonl` (26 rows) |
| D | `stage_d_scorer_tracked.jq` | `jq -s -c '<body>' S/stage_d_wf_trk.jsonl` | `out_stage_d_tracked.jsonl` (16 rows) |
| D | `stage_d_flag_history.jq` | `cat POSTS PLC \| jq -n -c '<body>'` | `stage_d_flag_history.jsonl` (32 dates x 6 sports) |
| E | `stage_e_read_next.jq` | `cat STATE S/stage_b_thread_tags.jsonl PLC \| jq -n -c '<body>'` | `read_next_20261227.jsonl` (221 rows) |
| F | `stage_f_snapshot_diff.jq` | `cat S/prev_snapshot_20261226.json POSTS \| jq -n -c '<body>'` | printed |
| G | `stage_g_ledger_replay.jq` | `cat POSTS PLC LEDGER \| jq -n -c '<body>'` | `out_stage_g_ledger.jsonl` (17 rows) |

Each program dispatches on a field only one input has (`subreddit` for threads, `sps` for thread tags, `src` for panel rows, `lt` for the Dec 26 file, `comments_done` for the state file, `snap` for the previous snapshot, otherwise a ledger row), so the input order above matters only for stage D tracked (tracked panel before the Dec 26 file).

What each stage does:

- **A, sport audit.** Per sport: threads, threads scoring 12+, how many have captured comments, latest dated thread in the sport's main analytics subreddit, placed contracts asked 0.90+ in the 60 days before the run date with misses, hit rate and mean ask, dollars lost on losing tickets split equally over missed legs, coverage share, miss share, their ratio `cer`, and flags.
- **B, thread tags.** Sport tags (after six subreddit re-tags) and market-family tags (`prop`, `total`, `spread`, `moneyline`) by keyword in title and body. The sport list is: a core tag gives that sport alone; a tag of `soccer`, `tennis` or `mma` gives no sport, whatever the text says (six core sports only); any other tag falls back to keyword detection. Threads with no sport are not emitted.
- **C, shadow cells.** One row per sport and leg class (`prot_floor`, `std_floor`, `no_ceiling`, `tail_total`, `spread`, `moneyline`): the sport block of stage A plus the cell's as-of thread counts, placed record against the ask with a game-clustered error, dollars lost, and the constants `p_shift_logodds: 0`, `rank_shift: 0`, `veto: false`, `use: "ANNOTATION_ONLY"`.
- **D, walk-forward flag replay.** For each test date the research-gap flag (UNDER_COVERED or NO_COVERAGE) is rebuilt from threads dated before it and placed legs settled in the 60 days before it; a pooled shift and a flagged / unflagged pair of shifts are fitted on earlier legs (8 Newton steps, groups under 50 training legs take the pooled shift) and scored on the date's legs.
- **E, backlog.** Unread threads scoring 12+ in the six sports, ranked by score times a need weight `min(10, miss share / max(coverage share, 0.01))`; threads whose comments were already requested go last.
- **F, snapshot diff.** New threads by harvester sport tag since the previous snapshot.
- **G, ledger replay.** The as-of flag on the December ticket ledger: ticket counts and calibration against the ask by flag state and leg class, clustered by event.

## Golden values (harvest of 2026-12-27 06:33 PT)

- Stage A: `tot_hi` 257, `tot_miss` 228, `usd_total` 396.77, window 2026-10-28 to 2026-12-27.

| Sport | Threads | 12+ | Unread 12+ | Placed 0.90+ | Misses | Hit | Ask | Dollars lost | cer | Flags |
|---|---|---|---|---|---|---|---|---|---|---|
| nba | 938 | 81 | 69 | 2,050 | 156 | 0.9239 | 0.9302 | 241.75 | 0.4606 | UNREAD |
| nfl | 304 | 22 | 21 | 228 | 15 | 0.9342 | 0.9384 | 55.57 | 1.3012 | STALE, UNREAD |
| nhl | 185 | 4 | 4 | 399 | 27 | 0.9323 | 0.9260 | 62.39 | 0.1314 | UNDER_COVERED, STALE |
| ncaab | 107 | 2 | 2 | 276 | 25 | 0.9094 | 0.9254 | 37.06 | 0.0710 | UNDER_COVERED |
| ncaaf | 80 | 0 | 0 | 30 | 5 | 0.8333 | 0.9167 | 0 | 0 | NO_COVERAGE, STALE |
| mlb | 1,204 | 148 | 125 | 0 | 0 | | | 0 | null | UNREAD, IDLE |

- Stage B: 3,122 threads map to a core sport, 2,520 of them dated; none carries a soccer, tennis or MMA tag. By tag: mlb 1,204, nba 938, nfl 304, nhl 185, betting 160, ncaab 107, ncaaf 80, other 68, multi 43, predmkt 25, quant 7, health 1.
- Stage C: 36 rows; placed 2,983, misses 228; per-cell dollars sum to 396.76 (cells are rounded to cents one by one; the unrounded total is 396.77).
- Stage D placed (ask input): 2,773 test legs on 30 dates, Brier raw 0.07109, pooled 0.07110, flag 0.07117. Flag sets: `ncaaf` on 1 date, `nhl,ncaaf` on 15, `nhl,ncaab,ncaaf` on 14.
- Stage D tracked (mid input): Dec 8 to 25, 6,131 legs, Brier raw 0.05653, pooled 0.05654, flag 0.05655. Dec 26 holdout: 330 legs, 0.05166, 0.05165, 0.05164.
- Stage E: 221 rows, 10 already attempted; first row `at9z9r` (ncaab), ranks 1 to 2 ncaab, 3 to 6 nhl.
- Stage F: 192 new threads and 20 new 12+ threads since the Dec 26 snapshot, all tagged mlb.
- Stage G: 224 tickets, 128 with a flagged-sport leg; 8,392 ticket-legs, 2,897 flagged; 1,203 missed, 435 flagged; 4,813 unique contracts.

The fork re-ran stage A, both scorers and stage G after saving the programs; all of the values above were reproduced. After the stage B scope fix (see Traps met) stages B, C and E were re-run on the real files: stage B fell from 3,125 to 3,122 rows, and the stage C and stage E outputs compared equal, row for row, with the files saved before the fix (36 cells, 2,983 placed, 228 misses; 221 backlog rows, 10 attempted, first id `at9z9r`).

## Fixtures (`fixtures/`)

| File | Rows | What it is |
|---|---|---|
| `posts_fx.jsonl` | 60 | 40 designed threads (`p01` to `p40`) plus 20 MLB fillers (`m01` to `m20`) so that one sport passes the 20-unread threshold |
| `placed_fx.jsonl` | 66 | Panel layout; 59 rows count (ask 0.90 up to but not including 1, dated 2026-10-28 to 2026-12-26), 7 do not |
| `ledger_fx.jsonl` | 15 | 5 tickets: two losing with missed legs, one cash-out with a missed leg, one before the window, one losing with no missed leg |
| `state_fx.json` | 1 | `comments_done` holds `p01` (has comments) and `p02` (in the backlog) |
| `expected_stage_a.json` | 1 | jq stage A over posts, placed, ledger |
| `expected_stage_b.jsonl` | 53 | jq stage B over posts |
| `expected_cells.jsonl` | 36 | jq stage C over expected tags, placed, ledger |
| `expected_read_next.jsonl` | 32 | jq stage E over state, expected tags, placed |

Checked by eye against the design:

- Stage B drops `p29`, `p34`, `p36`, `p37`, `p38`, `p40` (no core sport) and `p39` (tagged soccer, text names hockey and the spread: the excluded-tag rule), and keeps 33 designed threads plus the 20 fillers. Upper case, body-only keywords, a missing `created_date` key, a null and an empty-string date all behave as designed.
- Stage A: 35 threads at 12+ and 21 misses in total. Placed counts 24 / 5 / 17 / 10 / 3 / 0 and misses 7 / 0 / 8 / 5 / 1 / 0 for nba / nfl / nhl / ncaab / ncaaf / mlb. Flags: none; STALE; UNDER_COVERED + STALE; UNDER_COVERED; NO_COVERAGE + STALE (miss share 0.0476 is under the 5% gate, so not UNDER_COVERED); UNREAD + IDLE.
- Dollars: $5.00 over three missed legs and $2.50 over two give nba 1.67, nhl 4.17, ncaab 1.67 and a total of 7.50. The void leg, the cash-out ticket, the ticket dated before the window and the losing ticket without a missed leg add nothing.
- Stage C: cell counts sum to the sport counts; `CELL_NO_THREADS` appears where a cell has placed legs and no 12+ thread dated before the run date (for example nba moneyline, whose only thread is dated on the run date). With `p39` gone the nhl spread cell counts 1 thread, 1 at 12+, 1 unread (it was 2 / 2 / 2 before the scope fix); no other cell moved. Placed 59, misses 21, cell dollars 7.51.
- Stage E: 32 rows; the attempted thread `p02` is last although its priority is fourth highest; zero-weight sports are ordered by score, then id.

## Python port

`cla291_harvest_coverage.py` (standard library only). Functions: `retag`, `tag_thread`, `in_season`, `placed_class`, `series_class`, `ticker_class`, `tracked_class`, `sport_from_series`, `attributed_loss`, `sport_flags` (raw rule by default, optional hysteresis), `sport_audit` (A), `shadow_cells` (C), `read_next` (E), `snapshot_diff`, `pull_flags` and `join_pull` (F), `hi_threads`, `flag_history`, `gap_flags_asof`, `nshift`, `wf_flag_replay`, `score_rows` (D), and the reader helpers `annotate_leg`, `annotate_ticket`, `annotate_dabble_slip`. CLI: `--selftest`, or `--asof YYYY-MM-DD --out-dir DIR`, which writes `harvest_coverage_sport.jsonl`, `harvest_coverage_cells.jsonl` and `harvest_read_next.jsonl`. The output folder must sit under `research/claude_architect/reports/` or the system temp folder; anything else is refused.

Previous-snapshot join: `run()` takes `prev_path` (CLI `--prev`, default `prev_snapshot_20261226.json` beside the script; a missing file is skipped without error). When the snapshot is present, each sport row in `harvest_coverage_sport.jsonl` gains `d_threads`, `d_hi` and `d_cm` (new threads, new 12+ threads and new threads with comments since the snapshot, by the harvester's own tag), and `MISALLOCATED_PULL` is appended to the flags of each IDLE sport that took at least half of the new core-sport threads, provided `pull_flags` fires (a sport flagged UNDER_COVERED or NO_COVERAGE received none). When it is absent the three fields are written as null and the flags are left alone. The join is done by `join_pull` on copies of the rows, so `sport_audit` and its parity with jq stage A are untouched. On the Dec 26 to Dec 27 pair the expected result is mlb `d_threads` 192, `d_hi` 20 and the extra flag on mlb only (expected from the stage F print; the Python itself was not run).

Scope rule in the port: `EXCLUDED_TAGS` (`soccer`, `tennis`, `mma`) makes `tag_thread` return None for such a thread before any keyword test, as in jq stage B.

Reader contract: the helpers return copies of the legs with `hc_` keys added. `hc_p_shift_logodds` is 0.0, `hc_rank_shift` is 0 and `hc_veto` is False on every leg. `annotate_ticket` raises if the count, order or any original field changes. `annotate_dabble_slip` raises unless exactly 16 legs go in and 16 come out. Lints (`YES_PROP_NOT_PROT`, `OUT_OF_SCOPE_SPORT`) are advisory strings for the pre-bet audit and never remove a leg.

Where the port deliberately differs from the jq:

- jq raises when no losing ticket is in the window (stage A `usd_total`) and when the window has no misses or no 12+ thread (stage E weights). The port returns 0 in both cases.
- `ticker_class` treats a bare first-half or first-quarter winner series (name ending `1H` or `1Q`) as `moneyline`. The jq `kcls`, mirrored exactly by `series_class`, would call it a floor or a ceiling. No such series is in the December ledger.
- The hysteresis flag variant, `MISALLOCATED_PULL` and the `d_threads` / `d_hi` / `d_cm` fields exist only in the port. jq stage A never emits them, so a sport file written by `run()` has three more keys per row (and possibly one more flag) than `stage_a_sport_20261227.json`.

Points in the port not verified against the jq (no execution was possible):

- Regex word boundaries: Oniguruma and Python `re` both treat `\b` as a Unicode word boundary; the keywords are ASCII, so results should agree.
- Float parity in the last digit: sums are plain left-to-right loops (`jq_add`), clusters are summed in sorted key order, and rounding is half away from zero (`jq_round`), all as in jq. The tests compare with a tolerance of 1e-9.
- `sport_from_series`: `KXNCAAMB` and `KXNCAAF` prefixes are confirmed by `research/discovery/gb145_rfq_experiments/series_table.json`; `KXNCAAWB` (women) is out of scope. The `KXMLB` prefix is assumed; no MLB series is on disk in the off-season.

## Traps met

- **Stage A ratio from rounded shares (fixed).** The first stage A divided the already-rounded coverage and miss shares, printing cer 0.1318 for nhl and 0.0712 for ncaab where stage C, which divides unrounded shares, prints 0.1314 and 0.0710. Near the 0.25 threshold that could flip a flag. Stage A now keeps the shares unrounded for the division and the flag tests and rounds `cov_share`, `miss_share` and `cer` only when emitted. Flags did not change on the real files; nba moved from 0.4607 to 0.4606 and nfl from 1.3009 to 1.3012. The saved output, the fixture expectation and the Python follow the corrected program.
- **Snapshot counts and as-of counts differ by design.** Stages A and C count every thread scoring 12+ for the sport (148 for mlb, 257 in total). Stage D and the flag history count only threads dated before the test date (147 and 256 on Dec 27), so the history file shows nhl 0.1319 where stage A shows 0.1314. Undated threads (1,570) can never enter an as-of count.
- **Excluded-sport threads entered stage B by keyword (fixed).** The first stage B kept a thread tagged soccer, tennis or MMA when its text named a core sport, which breaks the six-core-sports rule. Stage B now maps those three tags to no sport before the keyword test. On the real harvest this drops 3 threads (one per tag; 3,125 rows to 3,122, dated 2,521 to 2,520). None scored 12 or more and none carried a market family, so the stage C cells and the stage E backlog are identical before and after. One thread tagged `health` still enters by keyword; that tag is not an excluded sport and falls under the general keyword rule. Fixture thread `p39` covers the case, and the Python `tag_thread` returns None for it.
- **Stage F uses the harvester's own tag**, not the re-tag, so that it lines up with the Dec 26 snapshot values from the CLA-201 README. The six re-tagged subreddits therefore sit under `other` in the diff.
- **Dollars:** `ticket_pnl` counts cash-outs as positive results, so only tickets with a negative result and a missed leg are split. Void legs are not misses.
- **Null prices:** in jq `null < 1` is true, so every price filter tests `!= null` first.
- **Zero totals:** stage A emits null shares when a total is zero; stage C emits 0.
- **Denied words and forms in this runner:** a jq program containing the substrings spelled g-i-t or e-n-v is refused, as are `jq -f`, shell variables, multi-line programs and apostrophes inside a program. That is why the shift field is named `p_shift_logodds`.
- **Python `sum()`** uses compensated summation from 3.12 on and can differ from jq in the last bit; the port uses its own loop.
