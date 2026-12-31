# CLA-877 scripts: follow-through on CLA-805 (live and sharp-market integration, gate v2 failure modes), pass 3

Claude Architect worker 6, 2026-12-30, 1:43 AM to about 2:30 AM PT. Research, spec and shadow prototype only.

- No SQLite database, `-wal`/`-shm`, parquet or protected app was opened. No network call, order or RFQ. No production file edited, no daemon touched, no git command.
- **Holdout:** graded rows come only from `CLA-781_scripts/rows781.jsonl` + `g781.jsonl` (games Dec 3–26) and `CLA-769_scripts/p9_model_join.jsonl` (Dec 3–26). Every `x3_*`, `x4_*`, `x5_*`, `q3`–`q5` and `d29_*` file holds **quotes only** (pool snapshots and tracker quote rows); no Dec 27+ outcome was read.
- `python3` needed approval and was not run. Every number comes from inline single-line `jq`. `cla877_live_steam_audit_v2.py` is **unexecuted**; its 8 self-test assertions were traced by hand. `stage_v2_shadow.jq` is the body that ran.

Paths: `R` = `research/claude_architect/reports`, `S` = this directory, `POOL` = `data/prewarm_pool`. Use absolute paths when pasting.

## Files

| File | Rows | What |
|---|---:|---|
| `x1_multi_horizon.jsonl` | 32,100 | One row per settled tracker leg with decision quotes `h30, h90, h180, h360, h720`: `{t, a, b, mp, t0, a0, b0}` = last quote at or before tip − H min, its as-of `model_p`, and the last quote 60+ min before it |
| `x1_hrows.jsonl` | 96,026 | Valid leg-horizon rows: `l, H, s, g, d, y, cls, news, m, w, st2` (steam in half-cents), `gp` (model − mid, tenths of a cent), `t, t0, tip, m30, same30` |
| `q1_horizon_cells.jsonl` | 10 | S769-1 (loose / strict / half-cent only), steam-against and model-above cells per horizon × group |
| `q2_persistence.jsonl` | 6 | Flag persistence, drift to tip − 30, re-quote Brier per horizon × group |
| `t2_selection_alarm.jsonl` | 18 | `cla805.selection_alarm.v1` rows, nine flags × core / NCAAB |
| `t2b_alarm_baseline.json` | 1 | Unflagged baseline, pooled S769-1 and steam-against, placed steam-against by family |
| `x3_pool_legs.jsonl` | 57,016 | All 215 pool builds flattened: `gen, k, kind, sp, a, b, ph, st, ss, sha, shp, shs, mp, bp, rp, ps, inj, ifa` |
| `x3_build_steam.jsonl` | 57,016 | Each row joined to its screen build (latest 60–180 min older) and forward build (earliest 60–180 min later): `q, q0, q1` = `[ask_c, bid_c]`, `scr, lag, fwd` |
| `x4_tracker_quotes_d2729.jsonl` | 32,568 | Tracker quote rows for tickers dated Dec 27–29: `{l, t, a, b}` |
| `x5_prot_twin_rows.jsonl` | 28,939 | Pregame `*PROT` row-builds with the standard-twin quote at or before the screen: `m2, p0, tw0` (half-cents), `tw_w, tw_t` |
| `q3_pool_steam.json` | 1 | Coverage, flag counts, forward path after first flag |
| `q4_p3_twin_agreement.json` | 4 | Gate P3 per slate |
| `q5_phase_sharp_rank.json` | 1 | Start source, sharp age, top-50 rank overlap by build day |
| `d29_shadow_rows_v2.jsonl` | 242 | `cla877.live_steam_audit.v2` rows for the Dec 29 11:53:32 PM PT build, `y: null` |
| `stage_v2_shadow.jq` | | The executed stage body (input `x3_build_steam.jsonl`, run with `jq -c`) |
| `cla877_live_steam_audit_v2.py` | | Pure-function port with `_selftest()` (unexecuted) |
| `DEFECTS_CLA805_PORT.md` | 25 | Desk-check of the CLA-805 port |
| `multiple_testing_ledger.jsonl` | 6 | 118 outcome cells this pass |

## Programs (as run; one line each)

- **X1:** `cat R/CLA-781_scripts/rows781.jsonl R/CLA-781_scripts/g781.jsonl | jq -n -c 'reduce inputs as $r ({P:{}, G:{}}; if ($r|type) == "array" then .P[$r[0]] += [[$r[6], $r[7], $r[8], $r[9]]] else .G[$r.l] = {s:$r.s, g:$r.g, d:$r.d, tip:$r.tip, y:$r.y, cls:$r.cls, news:$r.news} end) | . as $A | $A.G | to_entries[] | .key as $l | .value as $g | (($A.P[$l] // []) | sort_by(.[0])) as $p | def q($H): ($g.tip - $H * 60) as $D | ($p|map(select(.[0] <= $D))) as $pre | if ($pre|length) == 0 then null else ($pre|last) as $q1 | ($pre|map(select(.[0] <= ($q1[0] - 3600)))) as $old | (if ($old|length) > 0 then ($old|last) else null end) as $q0 | {t:$q1[0], a:$q1[1], b:$q1[2], mp:$q1[3], t0:(if $q0 == null then null else $q0[0] end), a0:(if $q0 == null then null else $q0[1] end), b0:(if $q0 == null then null else $q0[2] end)} end; {l:$l} + $g + {h30:q(30), h90:q(90), h180:q(180), h360:q(360), h720:q(720)}' > S/x1_multi_horizon.jsonl`
- **X1 rows:** integer cents `def c: ((. * 100) + 0.5 | floor)`; valid book = bid ≥ 30, width ≤ 8; keep mid ≥ 0.70, `mp`, `a0`, `b0 > 0` present; `st2 = (a + b) − (a0 + b0)` in cents-sum (half-cents); `gp = round(1000 × (mp − mid))`.
- **Q1:** per `H` × group (`core` = not NCAAB): `loose` = `st2 <= -3 and gp >= 50`; `strict` = `st2 <= -4 and gp >= 50`; `half` = `st2 == -3 and gp >= 50`; plus `st2 <= -4`, `st2 == -3` and `gp >= 50` alone. Cell = the CLA-805 `cell` + `dt` definitions (game-clustered z, date t).
- **Q2:** `group_by(.l)`, index by `H`; for flagged rows at H in {h90, h180, h360}: re-quoted = `h30.t > H.t`; still on = the same rule on the `h30` row; drift = `h30.m − H.m`; Brier of `H.m` and `h30.m` on re-quoted rows.
- **H3:** `H == "h90"`, not NCAAB, `st2 <= -4`, cut by half (`d <= "2026-12-14"`), `s|cls`, `st2 <= -6`, `m >= 0.9`, `tip − t < 10800`.
- **A1:** placed rows from `p9_model_join` (`sc, mp, p`; `p >= 0.70`), universe rows from `x1_hrows` at `h30` with `sc` = −2 / 0 / +2 from `st2 <= -3` / else / `>= 3`. Verdict: THIN if either n < 30; LEG_FEATURE if universe z ≤ −3 and gap ≤ −5; ALARM if placed z ≤ −2 and difference ≤ −10; else NULL.
- **X3:** `cat POOL/pool_2026*.json | jq -c '. as $p | (.legs // [])[] | …'`, then a `jq -n` pass that builds `D[gen][k] = [a, b]`, sorts builds by `generated_pt[0:19]` read as an epoch, and picks the screen (`last` build 3,600–10,800 s older) and forward (`first` build 3,600–10,800 s later).
- **X5:** twin key = series with `PROT` removed, same ticker tail and side; twin quote = last tracker row with `t <= scr[0:19]` (both Pacific wall clock strings).
- **Q3–Q5:** filters `ph == "pregame" and ss == "odds_api_commence"`, valid book, ticker date ≥ `26DEC27`; first flag per leg = `group_by(.k) | map(min_by(.gen))`.

## Golden values

| Check | Value |
|---|---|
| H = 30, core, valid rows | 13,182 (matches CLA-805) |
| S769-1 core, H = 30: loose / strict / half-cent only | 166 / 104 / 62 legs; 0.0 / −0.2 / +0.5 pp |
| Core steam against (true 2c), tip − 90 min | 299 legs, 119 games, +7.2 pp, z 3.18; halves +2.9 / +13.3 |
| Pooled placed steam against vs universe | 88 legs −8.6 pp (z −1.74) vs 1,635 legs +2.2 pp (z 2.03) |
| `*PROT` first-flag legs | 165; 164 under 0.955; forward 85 up / 11 down / 18 flat; +1.72c after −2.36c |
| Anchor rows (screen mid ≥ 0.955) | 1,357; 108 under at the build; 7 with a 2c move |
| P3 pooled | joint 17,461; agree 98.5% (true 2c), 95.4% (loose); pool / twin / both flags 200 / 324 / 131 |
| Sharp age over 20 min, Dec 27–29 | 0 of 17,639 |
| Latest build under v2 | 242 legs: BLOCK 141, SWAP 57, PASS 44; NCAAB 135 |

## Traps met

- `x3` quote pairs are `[ask_c, bid_c]`, in that order.
- "Still on at tip − 30" re-evaluates the rule with the `h30` screen quote, which can be older than the flagged quote, so it can span the original move.
- Pool `generated_pt` is the build-finish stamp; the file name is the build start.
- `x5` took over five minutes because the reduce appends 29k rows to one array; write rows straight out instead.
- NCAAB rows appear in pool builds from `2026-12-29T21:40:26-08:00` on (1,343 rows in 10 builds).
