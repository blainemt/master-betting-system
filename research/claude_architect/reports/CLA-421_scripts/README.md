# CLA-421 scripts: failure-mode and post-mortem review, opponent corner and above-the-break 3 allowance (NBA-05)

Run from anywhere with absolute paths. All inputs are JSON/JSONL extracts already in `research/claude_architect/reports/` (CLA-142, CLA-232, CLA-305, CLA-088). No SQLite database, parquet file, network source or production file was opened. No result for any game on or after 2026-12-27 was read: the newest graded row used is 2026-12-26.

`python3` and `jq -f` are refused in this worker session, so every program below ran inline as a single-quoted one-line `jq` body. `R=/workspace/master-betting/research/claude_architect/reports` (type it out: shell variables are refused in the runner).

## Files

| File | Rows | Content |
|---|---:|---|
| `tl421.jsonl` | 18,202 | Every leg of the 561 graded tickets in `CLA-305_scripts/ticket_legs_rung.jsonl` (Sep 23 to Dec 26). NBA threes/points legs carry the CLA-232 as-of zone features from `CLA-232_scripts/legs232.jsonl` (`src: "plc"`, key = market ticker + side) and the realized box line `rb` from `CLA-142_scripts/g142.jsonl` (key = slate date + letters-only name) |
| `targets_unj.jsonl` | 92 | `tg: 6` stage-B targets (slate, Kalshi player prefix, ESPN team codes) for NBA ticket legs the CLA-232 panel did not cover (425 of them on Dec 26) |
| `stage_b_unj.jsonl` | 92 | CLA-232 stage B (`stage_b_asof_state.jq`, run inline on `stage_a_games.jsonl` + `sched.jsonl` + the targets) for those targets. 60 of 92 resolve to an ESPN player id; the rest use the corner-share prior (status `NO_HISTORY`, zone class `NA`) |
| `tl421b.jsonl` | 18,202 | `tl421.jsonl` with the Dec 26 features merged (`lj2: true`). 3,793 NBA threes/points leg instances, 2,268 unique leg-sides |
| `pm421_placed_nba_legs_through_20261226.jsonl` | 2,268 | Post-mortem shadow rows, schema `cla421.nba05.pm.v1` (report section 12.3): one row per unique placed NBA threes/points leg-side with zone class, failure cause, rule hits, ticket count and dollars staked |
| `dabble421.jsonl` | 235 | Graded Dabble NBA threes/points legs (`CLA-088_scripts/legs_u.jsonl`, Oct 21 to Dec 25) joined to `CLA-232_scripts/stage_b_dabble.jsonl` |
| `totals421.jsonl` | 692 | NBA `KXNBATOTAL` / `KXNBATEAMTOTAL` ticket legs joined to the as-of game three-frequency excess `xtf` built from `CLA-142_scripts/feat142.jsonl` team-game rows |

## Zone class (used everywhere)

```
def zc: if (.st == "NO_HISTORY" or .lz == null) then "NA" elif .lz >= 0.03 then "HI" elif .lz <= -0.03 then "LO" else "MID" end;
```

`lz` = `log_idx_zone` of CLA-232 section 4: `ln(cs * idx_corner + (1 - cs) * idx_atb)`, opponent allowance from all strictly earlier games on disk, `cs` = shrunk corner share `(c3a + 2.76) / (c3a + ab3a + 10)` over the player's last 20 games.

## Failure cause (used in section 4 and the shadow rows)

```
def cause: if .rb == null or .a3 == null or .pmin == null then "NO_BOX" elif (.rb.min < 0.75 * .pmin) then "MINUTES" elif (.ser|test("3PT")) then (if .s == "yes" then (if .rb.tpa < 0.6 * .a3 then "THREE_VOLUME" else "THREE_ACCURACY" end) else (if .rb.tpa > 1.4 * .a3 then "THREE_VOLUME" else "THREE_ACCURACY" end) end) else (if .s == "yes" then ((.k - .rb.pts) as $S | (3 * (.mu3 - .rb.tpm)) as $T | if $T >= $S / 2 then "THREES_SHORT" else "NON_THREE" end) else ((.rb.pts - .k + 1) as $E | (3 * (.rb.tpm - .mu3)) as $T | if $T >= $E / 2 then "THREES_LONG" else "NON_THREE" end) end) end;
```

## Programs that ran (in order)

1. Join (writes `tl421.jsonl`):
```
cat $R/CLA-232_scripts/legs232.jsonl $R/CLA-142_scripts/g142.jsonl $R/CLA-305_scripts/ticket_legs_rung.jsonl | jq -c -n 'def nk: ascii_downcase | gsub("[^a-z]"; "") | sub("(jr|sr|ii|iii|iv)+$"; ""); reduce inputs as $r ({L: {}, B: {}, T: []}; if ($r | has("src")) then (if $r.src == "plc" then .L[$r.tk + "|" + $r.side] = $r else . end) elif ($r | has("players")) then ((((($r.dt | .[0:16]) + ":00Z" | fromdateiso8601) - 36000) | todate | .[0:10]) as $sd | reduce $r.players[] as $p (.; .B[$sd + "|" + ($p.n | nk)] = ($p | {t, min, pts, tpm, tpa, c3a, c3m, ab3a, ab3m, fga, s}))) else .T += [$r] end) | . as $S | $S.T[] | . as $t | ($S.L[$t.m + "|" + $t.s]) as $l | (if $l then $S.B[$l.sd + "|" + ($l.nm | nk)] else null end) as $b | $t + {nba: ($t.m | test("^KXNBA(3PT|PTS)")), ser: ($t.m | split("-") | .[0]), lj: ($l != null), nm: $l.nm, sd: $l.sd, opp: $l.opp, k: $l.k, st: $l.st, lz: $l.lz, lz10: $l.lz10, lfl: $l.lfl, cs: $l.cs, a3: $l.a3, mu3: $l.mu3, pmin: $l.pmin, pcal: $l.pcal, rb: $b}' > $R/CLA-421_scripts/tl421.jsonl
```
2. Targets for unjoined legs: Kalshi event segment characters 7..12 are the two 3-letter Kalshi team codes; player prefix = third ticker segment without digits; Kalshi-to-ESPN map `GSW GS, NYK NY, SAS SA, UTA UTAH, NOP NO, WAS WSH`.
3. Stage B: the body of `CLA-232_scripts/stage_b_asof_state.jq` joined onto one line, with the output object trimmed to `tg, slate, g, id, kp, nm, t, opp, P, f` and `f` limited to `cs, lz, lz10, lfl, mu3, a3, pmin, d_opp, d_pl, nopp`.
4. Merge (writes `tl421b.jsonl`): key `slate|kp`; status `NO_HISTORY` if no id, `THIN` if fewer than 8 window games, else `OK`.
5. Analysis passes: ticket anatomy, placed calibration by family x zone class (date-clustered SE), tracked calibration (`legs232.jsonl` `src: "trk"`, ask 0.85+, width under 5c), game-clustered contrasts, failure-cause split, two-sided counterfactuals R1 to R4, expanding walk-forward haircut (shrink `n / (n + 50)`), continuous slope of `(y - ask)` on `lz`, near-miss case files, Dabble, totals. Each program is reproduced in the report's appendix A.

## Check values

| Check | Value |
|---|---|
| Tickets / NBA threes-points leg instances / unique leg-sides | 561 / 3,793 / 2,268 |
| NBA leg instances with null ask (excluded from calibration) | 485 |
| Leg instances joined to features: CLA-232 panel / new Dec 26 stage B | 3,291 / 502 |
| Unique misses / with box line | 310 / 198 |
| Cause counts (unique misses) | MINUTES 27, THREE_VOLUME 37, THREE_ACCURACY 36, THREES_SHORT 33, THREES_LONG 33, NON_THREE 32, NO_BOX 112 |
| Zone classes (unique leg-sides) | HI 562, MID 979, LO 602, NA 125 |
| Newest graded date read | 2026-12-26 |
