# CLA-886 scripts: live layer on CLA-796 (ticket joint probability, phase certification, live joint stage)

Claude Architect worker 4, Dec 30, 2026, 02:36–03:20 AM PT. Supports `../cla-886_live_and_sharp_market_integration_follow_through_on_report_c.md`.

## Safety

- Research only. No bet, no RFQ, no Dabble slip, no production edit, no daemon touched, no git change.
- No SQLite database, `-wal`/`-shm` file or parquet file was opened. No network call.
- Holdout: every graded row is a game on or before Dec 26, 2026. `panel886_raw.jsonl` carries a `sealed` field computed from the ticker date token; it is false on all 10,953 rows. The Dec 29 11:53 PM pool was read for prices only.
- `python3` is refused in this runner. Everything ran as inline jq. `stage_886_live_joint.jq` is the body that was pasted; there is no Python port.

`R` = `/workspace/master-betting/research/claude_architect/reports`. Type full paths when running.

## Inputs (read only)

| File | Use |
|---|---|
| `R/CLA-873_scripts/legs873.jsonl` | 10,953 placed ticket-legs with repaired phase (`ph`, `frac`, `lead2`), placement `a`/`b`, labels, `y` |
| `research/loss_autopsy/legs_all.jsonl` | Ask cross-check (`la`) |
| `R/CLA-055_scripts/legs_graded.jsonl` | Graded Dabble slip legs |
| `data/prewarm_pool/latest_pool.json` | Pool generated 2026-12-29T23:53:32-08:00, prices only |

## Outputs

| File | Rows | What |
|---|---:|---|
| `panel886_raw.jsonl` | 10,953 | ticket, d, leg, game, sport, `cls0` (CLA-806 class), `cl` (CLA-796 class), `a`, `la`, `b` (null when 0), `ph`, `lead2`, `frac`, `age`, `dm2`, `mnow`, `labels`, `T`, `y`, `sealed` |
| `q1_h_by_phase.json` | | h_ask and h_mid by phase, fine phase, phase × class, game fraction |
| `w1_wf_rows.jsonl` | 172 | per test ticket: R0, R1, R2, R2f, R3, R4 scores and the fit used |
| `w2_wf_rows.jsonl` | 172 | R0, R2, R5, R6, R8 scores with variance `v` |
| `w1b_wf_rows_lastdate.jsonl` | 172 | strict re-run with ticket date = last leg date (`d:(map(.d)|max)`): R0, R1, R2, R3, R5, R9. Miss-count score R1 366.637, R2 363.644, R3 365.082, R5 389.055, R9 365.529; z vs ask R2 −3.169, R9 −3.167; R5 vs R2 +2.375 |
| `w3_full_rows.jsonl` | 232 | parameter-free R0, R2f, R9 on every ticket, and C0/C2f/C9 on the compliant pregame remainder |
| `q3_live_cert.json` | | certification cells by class × phase (× ask band) |
| `q4_mid_resid_width_steam_news.json` | | hit − mid by phase × width, steam bucket, tape age, labels |
| `q5_excess_by_live_bucket.json` | | nine-bucket excess decomposition; compliant legs by class, half and ask band |
| `q6_dabble_pair_rho.json` | | same-game and cross-game pair correlation in 32 slips |
| `stage_886_live_joint.jq` | | the stage (executed) |
| `fixture_pool886.json`, `fixture_expected886.jsonl` | 17 | synthetic fixture pool and the executed output |
| `shadow886_pool_d29_2353.jsonl` | 242 | stage output on the real pool |
| `multiple_testing_ledger.jsonl` | 1 | ledger row |

## Programs

### Panel build
```
cat research/loss_autopsy/legs_all.jsonl R/CLA-873_scripts/legs873.jsonl | jq -c -n 'foreach inputs as $r ({A:{}, o:null}; if ($r|has("combo")) then (if $r.ask != null then .A[($r.combo|split("-")[1]) + "|" + $r.ticker + ":" + $r.side] = $r.ask else . end) | .o = null else (.A[$r.ticket + "|" + $r.leg]) as $la | .o = {ticket:$r.ticket, tag:$r.tag, d:$r.d, leg:$r.leg, game:$r.game, sport:$r.sport, cls0:$r.cls, cl:(if $r.cls == "PROT_FLOOR_YES" then "PROT_YES" elif $r.cls == "PROP_CEILING_NO" then "NO_CEIL" elif ($r.cls|test("MONEYLINE")) then "ML" elif $r.cls == "STD_PROP_YES" then "YES_PROP" else "TAIL" end), a:$r.a, la:$la, b:(if $r.b != null and $r.b > 0 then $r.b else null end), ph:$r.ph, lead2:$r.lead2, frac:$r.frac, age:$r.age, dm2:$r.dm2, mnow:$r.mnow, labels:$r.labels, T:$r.T, y:$r.y, sealed:(($r.game[2:5] == "DEC" and (($r.game[5:7]|tonumber) > 26)) or ($r.game[0:2] != "26"))} end; .o // empty)' > R/CLA-886_scripts/panel886_raw.jsonl
```
`foreach` keeps the lookup in state and streams the legs, so the join is linear (the `.L += [$r]` form in CLA-873 is quadratic).

### Shared definitions (w1, w2, w3)
```
def clip: if . < 0.005 then 0.005 elif . > 0.995 then 0.995 else . end;
def pb($q): reduce $q[] as $x ([1]; . as $d | ($d|length) as $L | [range(0; $L + 1)] | map(. as $k | (if $k < $L then $d[$k] * (1 - $x) else 0 end) + (if $k > 0 then $d[$k - 1] * $x else 0 end)));
def hf($R): if ($R|length) < 200 then null else (($R|map(1 - .y)|add) / ($R|map(1 - .a)|add)) end;
def mf($R; $min): ($R|map(select(.m != null))) as $B | if ($B|length) < $min then null else (($B|map(1 - .y)|add) / ($B|map(1 - .m)|add)) end;
def sc($P; $k): ($P|map(clip)) as $p | ($p|map(log)|add|exp) as $pc | (pb($p|map(1 - .))) as $d | {pc:$pc, ll:(if $k == 0 then (0 - ($pc|log)) else (0 - ((1 - $pc)|log)) end), ms:(0 - (([$d[$k], 1e-12]|max)|log)), e:($p|map(1 - .)|add), v:($p|map(. * (1 - .))|add)};
```
- `pb` is the Poisson-binomial miss-count distribution; `ms` is the miss-count score.
- Per leg: `pg` = PRE if `ph` starts `P_`, LIVE if it starts `L_`, else UNK. `m` = (a + b)/2 when `b` is not null. `c6` = P96 / PLO (split at ask > 0.9549) or `cl`. `early` = `ph == "L_0_20"` or `frac < 0.25`.
- Tickets: `group_by(.ticket)`, kept only if every leg has `a`. Ticket date = first row's `d`. Test dates = the sorted unique ticket dates from index 5.
- Fit on legs of tickets with `d < D`: `hg`, `hPRE`, `hLIVE`, `hUNK` (hf); `mg`, `mPRE`, `mLIVE` (mf, 200); class `c_<c6>` and class × phase `cp_<c6>_<pg>` (mf, 200); `mE` on early legs (mf, 100).

Rules (leg probability):
| Rule | Expression |
|---|---|
| R0 | `.a` |
| R1 | `1 - hg * (1 - .a)` |
| R2 | `.m` if present, else R1 |
| R2f | `.m` if present, else `1 - 1.15 * (1 - .a)` |
| R3 | `1 - (h<pg> // hg) * (1 - .a)` |
| R4 | `1 - (m<pg> // mg) * (1 - .m)` if `.m`, else R3 |
| R5 | `1 - (c_<c6> // mg) * (1 - .m)` if `.m`, else R1 |
| R6 | `1 - (cp_<c6>_<pg> // c_<c6> // mg) * (1 - .m)` if `.m`, else R1 |
| R8 | early legs `1 - max(mE, 1) * (1 - .m)`, other legs `.m`; no bid → R1 |
| R9 | `max(.m, .a - 0.025)` if `.m`, else `1 - 1.15 * (1 - .a)` |

Compliant remainder (w3): legs with `c6` in P96, TAIL, ML, `sport != "ncaab"`, `pg == "PRE"`; scored with the remainder's own miss count.

Date-clustered z of a per-ticket difference `f`:
```
def cz($R; f): ($R|map(f)) as $v | ($v|add) as $s | ($v|length) as $n | ($s / $n) as $m | ($R|group_by(.d)|map((map(f)|add) - $m * length)|map(. * .)|add) as $q | if $q > 0 then ($m / (($q|sqrt) / $n)) else null end;
```

### Certification cell (q3)
Filter: `a > 0.8449`, non-NCAAB, known phase; one row per `d|leg|p3` at the earliest `T`, with `p3` = PRE / LIVE_EARLY / LIVE_LATER.
```
def wil($p; $n): 1.645 as $z | (($p + $z * $z / (2 * $n) - $z * ((($p * (1 - $p) / $n) + ($z * $z / (4 * $n * $n)))|sqrt)) / (1 + $z * $z / $n));
deff_obs = (sum over games of (hits_g - p * n_g)^2) / (n * p * (1 - p)); deff_used = max(deff_obs, leg-weighted sport deff {nba 1.09, nhl 1.35, ncaab 1.86, nfl 1.35, ncaaf 1.35}, 1); n_eff = n / deff_used; lb = wil(p; n_eff)
```
The NFL and NCAAF deff of 1.35 is an assumption (CLA-780 estimated NBA, NHL and NCAAB only).

### Residual cells (q4) and buckets (q5)
- q4: two-sided, non-NCAAB, known phase; one row per `d|leg|pg`; `e = y - mid`; game-clustered t as in CLA-873's `cl` helper keyed on `d + game`. Width buckets on integer cents: under 3, 3–5, 6–10, over 10. Steam buckets on `dm2` (half-cents): under −3, −3..−1, 0, 1..3, 4+.
- q5: first matching bucket in this order: UNK phase; early in play; later in play; pregame NCAAB; pregame `PROT_YES` with ask < 0.9549; pregame `YES_PROP`; pregame `NO_CEIL`; pregame compliant with no bid or width > 5.49¢; pregame compliant tight. `x = (1 - y) - (1 - a)`, z clustered on `d`.

### Dabble pairs (q6)
Slips with 16 legs and non-null `p`, `hit`, `event_id`. For each pair: `z = (hit_i - p_i)(hit_j - p_j) / sqrt(p_i(1-p_i)p_j(1-p_j))`; mean by same-game and cross-game, slip-clustered t.

### Stage
```
jq -c '<body of stage_886_live_joint.jq>' data/prewarm_pool/latest_pool.json > R/CLA-886_scripts/shadow886_pool_d29_2353.jsonl
jq -c '<same body>' R/CLA-886_scripts/fixture_pool886.json > R/CLA-886_scripts/fixture_expected886.jsonl
```
`now` is the pool's `generated_pt` (fixed −08:00 offset, correct for December). For a live run, replace it with the submit clock.

## Check values

- Panel: 10,953 rows, 277 tickets; ask on 9,481 (232 tickets); `a == la` on 9,140 of 9,140 shared rows; bid on 9,156; sealed 0. Nine tickets span more than one date (all first-dated Dec 23).
- q1: all h_ask 1.190, h_mid 0.996; PRE 1.151 / 0.996; LIVE 1.420 / 0.975.
- w1: 172 tickets, 10 dates, 7,515 legs, 1,060 misses, 1 clean. Miss-count score: R0 385.274, R1 367.170, R2 363.717, R2f 363.619, R3 365.575, R4 374.926. Last fit: hg 1.166, hPRE 1.133, hLIVE 1.419, mg 0.981.
- w2: R5 390.033, R6 382.739, R8 362.772; φ R0 1.387, R2 0.945.
- w3: 232 tickets, 15 dates; miss-count score R0 514.361, R2f 590.443, R9 494.607; compliant 84 tickets, 628 legs, 57 misses, 51 clean; C0 75.226, C2f 88.506, C9 80.809.
- q5: total excess +218.97; buckets 1–6 +236.42; buckets 7–9 −17.55.
- q3: PRE 2,752 legs LB 0.891; LIVE_EARLY 204 legs LB 0.777; P96|PRE 64 of 64, LB 0.956.
- q6: same-game ρ 0.023 (425 pairs), cross-game 0.011 (3,415 pairs).
- Stage on the real pool: BLOCK 135, HOLD 57, PASS 50; `HOLD_INJ_STALE` 57 (every `*PROT` leg, stamp age 1,411 min). Fixtures: 17 of 17 as designed.

## Traps met

- `legs873.jsonl` `a`/`b` are the stored placement ask and bid (from the CLA-650 join); `p_c` is the mid in cents. `*PROT` legs have `a`/`b` but no tracker fields (`mnow`, `age`, `dm2`).
- A bid of 1–30¢ under a 90¢ ask passes a "bid exists" test. Any rule that uses the mid must test width, not just bid presence.
- Ticket rows span dates on 9 tickets; date a ticket by its last leg for a strict walk-forward.
