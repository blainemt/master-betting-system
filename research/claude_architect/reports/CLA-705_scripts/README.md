# CLA-705 scripts: source-status gate v3 (shadow prototype)

Written December 28, 2026, 07:40–08:10 AM PT. Research only. No SQLite database opened, and no outcome for a game dated December 27 or later read. The Dec 27–28 files used here are fills and pool snapshots, read for decision-time fields only.

## What ran and what did not

| Item | Ran? | How |
|---|---|---|
| `stage_v3_gate.jq` (leg gate) | **yes** | pasted inline (this shell refuses `jq -f`) on `fixtures_v3.jsonl`, `fwd_legs_g.jsonl` and `pool_legs_0431.jsonl` |
| Ticket stage (body in section P4 below) | **yes** | inline on `fixtures_ticket.jsonl` and `fwd_v3.jsonl` |
| `cla705_source_status_v3.py` | **no** | `python3` needs approval in this shell. Run `python3 cla705_source_status_v3.py --selftest`. The tests compare against the stored jq outputs |

## Files

| File | Rows | Content |
|---|---|---|
| `fwd_legs.jsonl` | 2,682 | P1 output: one row per ticket-leg of the 38 placed tickets (Dec 27–28), using decision-time fields only |
| `fwd_legs_g.jsonl` | 2,682 | P2 output: same rows, with the game-level Odds API commence time used as the start (fix D10) |
| `fwd_v3.jsonl` | 2,682 | v3 leg decisions (`cla705.source_status.v3`) for the forward tickets. **Read by** the pre-bet audit / post-mortem |
| `r2_fwd_tickets.jsonl` | 38 | ticket roll-up (`cla705.ticket_status.v3`) |
| `pool_legs_0431.jsonl`, `pool_v3_0431.jsonl` | 657 | the Dec 28 04:31 pool plus `rung_{100,250,500,1000}X.json`, normalised and gated. **Read by** the parlay builder |
| `fixtures_v3.jsonl` / `fixtures_v3_result.jsonl` | 26 | leg unit tests with expected decision, gate and p_leg / the jq run (26 of 26 pass) |
| `fixtures_ticket.jsonl` / `fixtures_ticket_result.jsonl` | 40 legs / 5 tickets | ticket unit tests, including Dabble 16 vs 15 (5 of 5 pass) |
| `rq_nba.jsonl` | 14,551 | NBA tracker legs: in-force mid at tip − 60, tip − 15 and tip − 5, and the number of quote changes in between |
| `rq_join.jsonl` | 14,230 | `rq_nba` joined to the CLA-672 `abs2` news class (all mids match `abs2` exactly) |
| `r1_requote_cells.json`, `r5_requote_folds.json` | — | re-quote value by news class, side, 90¢+ band and date third |
| `r3_pass_supply.json` | — | PASS-only multiplier supply across the 88 pool snapshots in `CLA-646_scripts/pool_legs.jsonl` |
| `r4_v3_vs_v2_placed.json` | — | v3 vs v2 kept legs on the CLA-695 placed panel (Dec 1–26 outcomes) |
| `r6_concentration.json` | — | players on more than 40% of a slate's tickets |

## Programs (exact bodies; run inline)

**P1 normalise placed tickets.** `cat data/real_bets/2026-12-27_D27_*.json data/real_bets/2026-12-28_D28_*.json | jq -c '<body>'`. The body is the `normalise_ticket_file()` mapping in the port: `st` = `sharp_commence_utc // start_utc` cut to the minute, `now` = `ts_pt` + 28,800 s. For rung and pool files, `tag` = `.rung // "POOL_0431"` and `now` = `generated_pt`.

**P2 game-level start (D10).** `jq -s -c '(map(select(.ss=="odds_api")) | reduce .[] as $x ({}; .[$x.gk] = ([(.[$x.gk] // $x.st), $x.st]|min))) as $c | map(. as $r | if ($c[$r.gk] != null) then (. + {st:([$r.st, $c[$r.gk]] | map(select(. != null)) | min), ss:(if $r.ss == "odds_api" then "odds_api" else "odds_api_game" end)}) else . end) | .[]'`

**P3 leg gate.** The whole of `stage_v3_gate.jq` (one line).

**P4 ticket stage.** `jq -s -c '{"PASS":1.003,"G0_UNPROT_YES":0.963,"G0_NCAAB":0.963,"G1_STARTED":0.947,"G5_PROT_UNDER_96":0.921} as $f | group_by(.tag) | map(. as $L | ($L[0].path) as $p | ($L|length) as $n | (map(select(.decision=="BLOCK"))|length) as $nb | (map(select(.decision=="SWAP"))|length) as $ns | (map(select(.decision=="CONFIRM"))|length) as $nc | {schema:"cla705.ticket_status.v3", tag:$L[0].tag, slate:$L[0].slate, path:$p, n_legs:$n, n_pass:(map(select(.decision=="PASS"))|length), n_block:$nb, n_swap:$ns, n_confirm:$nc, gates:(group_by(.gate)|map({(.[0].gate):length})|add), stake:$L[0].stake, filled_mult:$L[0].fm, posted_mult_all:(if $p == "dabble" then null else (map(select(.a != null)|(1/.a)|log)|(add // 0)|exp) end), pass_mult:(if $p == "dabble" then null else (map(select(.decision=="PASS" and .a != null)|(1/.a)|log)|(add // 0)|exp) end), p_joint_pass:(map(select(.decision=="PASS" and .p_leg != null)|.p_leg|log)|(add // 0)|exp), ev_factor_shadow:(if $p == "dabble" then null else (map(($f[.gate] // 1)|log)|(add // 0)|exp) end), ticket_decision:(if ($p == "dabble" and $n != 16) then "BLOCK_DABBLE_NOT_16" elif $nb > 0 then "REBUILD" elif $ns > 0 then "SWAP" elif $nc > 0 then "CONFIRM" else "PASS" end)}) | .[]'`

The fixture run used the same body, except that `ev_factor_shadow` was computed on the Dabble path too (1.049 and 1.046 for TF1/TF2). The saved body above returns null there, because the EV table comes from Kalshi tickets. This change does not affect any ticket decision.

**P5 re-quote panel.** `grep -h '"s":"nba"' CLA-182_scripts/q.jsonl | jq -c '{l,tip,t,a,b}' | jq -s -c 'def md: if .b != null and .b >= 0.30 then ((.a + .b)/2) else .a end; group_by(.l)[] | sort_by(.t) | . as $r | ($r[0].tip) as $tip | ([$r[] | select(.t <= $tip - 3600)] | last) as $d | ([$r[] | select(.t <= $tip - 900)] | last) as $q | ([$r[] | select(.t <= $tip - 300)] | last) as $f | select($d != null) | {l:$r[0].l, md:($d|md), wd:(($d.a - ($d.b // 0))*100|round), m15:($q|md), w15:(($q.a - ($q.b // 0))*100|round), m5:($f|md), nch:([$r[] | select(.t > $tip - 3600 and .t <= $tip - 900)]|length), nch5:([$r[] | select(.t > $tip - 3600 and .t <= $tip - 300)]|length)}'`. The join to `abs2` is `cat abs2.jsonl rq_nba.jsonl | jq -n -c 'reduce inputs as $r ({}; if ($r|has("cls")) then .[$r.l] = ((.[$r.l] // {}) + {a:$r}) else .[$r.l] = ((.[$r.l] // {}) + {q:$r}) end) | …'`.

**P6 cells.** ΔBrier = mean over legs of (y − m15)² − (y − mid)². The SE is clustered by game (`tok`). The cell bodies are recorded in the report, §3.

**P7 PASS supply.** Run over `CLA-646_scripts/pool_legs.jsonl` with a simplified gate: G0 (NCAAB, player NO, unprotected YES), G1 (phase not pregame), G2–G4, and G5 at 96¢. The greedy builder sorts PASS legs with ask ≥ floor by mid, takes one leg per player and at most `cap` non-prop legs per game, and accumulates Σ ln(1/ask).

## Defects found in this pass

- **D10.** A leg without `sharp_commence_utc` falls back to the Kalshi `start_utc` even when another leg of the same game carries the Odds API commence time. On the forward tickets, 84 legs carried a Kalshi start 170–180 min late. Fix: P2, `impute_game_start()`.
- **D11.** Dabble legs were blocked by the Kalshi-only `*PROT` rules (`G0_UNPROT_YES`, `G0_PROT_FLAG`). The fixture F24 caught this. Fix: both rules now skip `path == "dabble"`.
- **D12.** v2 had no gate for player NO ceilings, which the standing orders ban on Kalshi tickets. Added `G0_NO_CEIL`. A ticket that Blaine explicitly requested (leg type `owner_requested_*`) should carry `owner_override: true`, which turns this one reason into telemetry. That override flag is specified in the spec but not yet implemented in the jq stage.
