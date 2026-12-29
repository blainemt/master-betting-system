# CLA-433 scripts: NHL-06 penalty-drawing failure-mode and post-mortem review

Written December 27, 2026 (about 10:07 to 10:40 PM PT) by a Claude Architect parallel worker. Everything here was run as inline single-quoted `jq` from `research/claude_architect/reports/`. Python was not available without approval in this runner, so no Python ran. Only flat JSONL/JSON files written by earlier briefs were read; no SQLite database was opened. No result for games on or after December 27, 2026 was read.

## Inputs (all read-only)

| File | Use |
|---|---|
| `CLA-269_scripts/audit_legs_replay.jsonl` | 10,953 placed ticket-legs, Dec 3–26, with ticket id, stake, contracts, `y`; 2,018 NHL ticket-legs on 147 tickets |
| `CLA-244_scripts/stage_b_asof.jsonl` | 611 as-of NHL game rows (`xo_h`, `xo_a`, `lo_r`, realised `R.ppo_h/a`) and 21,995 skater rows (`dr60`, `tk60`, `xo`, `xk`, realised `y.*`) |
| `CLA-154_scripts/kl154.jsonl`, `CLA-244_scripts/fwd26_legs.jsonl` | 2,435 offered Kalshi NHL points legs (15 dates, Dec 3–26) with last pre-game bid/ask and outcome `w` |
| `CLA-341_scripts/dabble_nhl_crew.jsonl` | 446 graded Dabble NHL legs (Oct 28 – Dec 17) with slip probability `pf` |

## Outputs

| File | Rows | Content |
|---|---|---|
| `nhl_ticket_legs_raw.jsonl` | 2,018 | NHL rows of the audit replay |
| `asof_dec.jsonl` | 7,289 | stage_b rows dated Nov 28 or later |
| `legs433.jsonl` → `legs433b.jsonl` → `legs433c.jsonl` | 2,018 | placed NHL ticket-legs + as-of and realised penalty fields + buckets + date-centred index |
| `xr433.jsonl` | 612 | first row: cut points and December forecast correlation; then one `kind:"xr"` row per game with date-centred own-side index `xrh`, `xra` and game index `xrg` |
| `tickets433.json` | 147 | NHL-bearing tickets with every leg (all sports) and NHL labels |
| `universe433.jsonl` | 2,428 | offered Kalshi NHL points legs with mid, width, index, buckets, `placed` |
| `dabble433.jsonl` | 438 | Dabble NHL legs joined to the as-of skater rows (403 of 404 with `pf` matched) |
| `shadow_pm433_dec03_26.jsonl` | 2,018 | output of `stage_pm_tag.jq`, schema `cla433.nhl06_pm.v1` |

## Run order (program bodies verbatim; paste inline, the runner refuses `jq -f`)

1. Extract: `grep -h '"sport":"nhl"' CLA-269_scripts/audit_legs_replay.jsonl > CLA-433_scripts/nhl_ticket_legs_raw.jsonl` and `jq -c 'select(.d >= "2026-11-28")' CLA-244_scripts/stage_b_asof.jsonl > CLA-433_scripts/asof_dec.jsonl`.
2. Join (P1): `cat asof_dec.jsonl nhl_ticket_legs_raw.jsonl | jq -c -n '<P1>' > legs433.jsonl`. The key for a skater is `date + Kalshi team code + letters of "J. Staal"` (`JSTAAL`); the key for a leg is `ticker date + player token without its jersey digits`. NHL→Kalshi team codes: LAK→LA, NJD→NJ, SJS→SJ, TBL→TB. 1,729 of 1,734 prop legs matched (5 unmatched, all Dec 11).

```
{"LAK":"LA","NJD":"NJ","SJS":"SJ","TBL":"TB"} as $M | def kt: ($M[.] // .); def mon: {"NOV":"11","DEC":"12"}; reduce inputs as $r ({S:{},G:{},L:[]}; if $r.k == "p" then .S[$r.d + ($r.t|kt) + ($r.nm|ascii_upcase|gsub("[^A-Z]";""))] = $r elif $r.k == "g" then .G[$r.d + ($r.a|kt) + ($r.h|kt)] = $r else .L += [$r] end) | . as $D | $D.L[] | (.tk|split("-")) as $p | ("20" + $p[1][0:2] + "-" + (mon[$p[1][2:5]]) + "-" + $p[1][5:7]) as $gd | ($p[1][7:]) as $gs | $D.G[$gd + $gs] as $g | ($p[0]) as $ser | (if ($ser|test("PTS|GOAL|AST")) then "prop" else "game" end) as $kind | (if $kind == "prop" then ($p[2]|sub("[0-9]+$";"")) else null end) as $tok | (if $kind == "prop" then $D.S[$gd + $tok] else null end) as $s | ($p[-1]) as $rung | (if $ser == "KXNHLTEAMTOTAL" then ($p[2]|sub("[0-9]+$";"")) elif $kind == "prop" and $s != null then ($s.t|kt) else null end) as $team | {ticket, tk, sd, cls, ser: ($ser|sub("KXNHL";"")), rung: $rung, a, y, stake, d, gd: $gd, gs: $gs, tag, kind: $kind, gid: ($g.gid // null), matched: ($s != null), team: $team, hm: (if $team == null or $g == null then null elif $team == ($g.h|kt) then 1 else 0 end), xo_h: $g.xo_h, xo_a: $g.xo_a, xog: $g.xo, lo_r: $g.lo_r, Rh: $g.R.ppo_h, Ra: $g.R.ppo_a, hg: $g.hg, ag: $g.ag, src: $g.src, pid: $s.id, pos: $s.pos, n: $s.n, dr60: $s.dr60, tk60: $s.tk60, xo: $s.xo, xk: $s.xk, ppo: $s.y.ppo, pko: $s.y.pko, pdr: $s.y.dr, ptk: $s.y.tk, pim: $s.y.pim, toi: $s.y.toi, g: $s.y.g, ast: $s.y.a, sog: $s.y.sog}
```

3. Buckets (P2): player cut points come from November skater-games with 10+ prior games (dr60 0.437 / 0.654, tk60 0.481 / 0.671; 6,630 rows). The raw CLA-244 index `xo/lo_r` drifts up through the season (monthly mean 1.005, 1.037, 1.096), so P2b replaces it with a date-centred index.

```
. + {xi:(if .xo then (.xo/.lo_r) else null end), Rown:(if .hm==null then null elif .hm==1 then .Rh else .Ra end), Ropp:(if .hm==null then null elif .hm==1 then .Ra else .Rh end), Rgame:(.Rh+.Ra)} | . + {drb:(if .dr60==null then null elif .dr60<0.437 then "L" elif .dr60<0.654 then "M" else "H" end), tkb:(if .tk60==null then null elif .tk60<0.481 then "L" elif .tk60<0.671 then "M" else "H" end), ppb:(if .ppo==null then null elif .ppo<=1 then "0-1" elif .ppo>=5 then "5+" else (.ppo|tostring) end)}
```

P2b (date-centred index; `jq -s -c` over `stage_b_asof.jsonl`; cut points are November terciles: own side 0.9502 / 1.0488, game 0.9600 / 1.0368):

```
map(select(.k=="g")) | group_by(.d) | map(([.[]|(.xo_h/.lo_r),(.xo_a/.lo_r)]|add/length) as $m | .[] | {d, gid, xrh:((.xo_h/.lo_r)/$m), xra:((.xo_a/.lo_r)/$m), xrg:(((.xo_h+.xo_a)/(2*.lo_r))/$m), Rh:.R.ppo_h, Ra:.R.ppo_a, hg, ag}) | . as $A | ... ($A[] | {kind:"xr"} + .)
```

Every input to the index (`xo_h`, `xo_a`, `lo_r`) is strictly earlier than the game date, and the centring uses only that date's pre-game values for all teams, so it is available before the first puck drop.

4. Tables (P3): unique legs are `group_by(.tk+.sd)` with the mean non-null ask (83 unique legs have no ask anywhere and are dropped from price tables). Contrasts use a date-clustered standard error: `SE = sqrt(sum_d (S_d - n_d*m)^2) / N` per arm, `z = diff / sqrt(SE_A^2 + SE_B^2)`.
5. Tickets (P4/P5): `tickets433.json` holds every leg of the 147 NHL-bearing tickets. Counterfactual: drop the legs a rule selects; a ticket is rescued if it lost, kept at least 2 legs, and all kept legs hit; payout after the drop is `contracts × Π(ask of dropped legs)`; a winning ticket loses `contracts × (1 − Π ask)`. Missing asks use the unique-leg mean, then 0.86.
6. Universe (P6): offered points legs with `ask − bid ≤ 0.0501` (quote-width filter), joined to the date-centred index by game id; the side is found by matching the leg `xo` to the game `xo_h`. `placed` is keyed by game id, player id, rung and side.
7. Walk-forward (P7): for each of the last 10 of 15 dates, a one-parameter logistic offset `logit p = logit(mid) + b·f` is fitted by 10 Newton steps (ridge 1) on earlier dates only, then scored on that date.
8. Dabble (P8): name key `first initial + surname`, ESPN→NHL codes NJ→NJD, SJ→SJS, TB→TBL, LA→LAK; signed residual `(hit − pf) × (+1 more, −1 less)`.
9. Shadow tags: `jq -c '<stage_pm_tag.jq body>' legs433c.jsonl > shadow_pm433_dec03_26.jsonl`.

## Golden values (for a re-run or a port)

- `legs433.jsonl`: 2,018 rows; 1,729 matched props; `Rh` known on all 2,018.
- `xr433.jsonl` first row: cuts `[0.9502, 1.0488]`, game cuts `[0.9600, 1.0368]`, December correlation of own index with realised own chances 0.055.
- Unique placed prop NO legs with ask: 655, hit 86.1% vs ask 86.0%.
- Ticket table: 147 tickets, $306.98 staked, 2 won.
- Walk-forward Brier (1,533 test legs, 10 dates): mid 0.12754; team index H 0.12806; low draw 0.12768; high take 0.12762; index slope 0.12797.
- Shadow tags: S1 851, S2 50, S3 674; PP_CHANCE_GAME 206, PP_HEAVY_GAME 152, PEN_TAKEN 226, RUNG1_TIGHT 671, MISCONDUCT_EXIT 1.

## Traps found here

- The CLA-244 `PP_CHANCES_HIGH` index (`xo / lo_r ≥ 1.08`) is not stationary. Team rates are season-to-date shrunk means; the league level is a rolling 150-game mean. As December penalties fell, the ratio rose: 66% of placed December NO prop legs carry the flag. Centre by date before cutting.
- Audit replay legs on Dec 21 (and others) have `a: null`; average the non-null asks per unique leg.
- jq `{k:.[0].x>0}` fails to compile; write `{k:(.[0].x>0)}`.
- The Dabble file has rows with null `team`/`player`/`pf`; guard them before indexing an object with them.
