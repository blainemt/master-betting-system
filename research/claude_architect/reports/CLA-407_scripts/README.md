# CLA-407 scripts: post-mortem of real NFL tickets against the NFL-02 direction stand-in

Every command below ran as written (inline single-line `jq`, absolute paths, no `cd`), December 27, 2026, 9:23–9:35 PM PT. `python3` was refused in this runner. R = `/workspace/master-betting`, S = `R/research/claude_architect/reports/CLA-407_scripts`. Write the paths out in full when you run them; shell variables are refused here.

## Stage 1: graded tickets with an NFL leg, all legs on or before Dec 26

```
grep '"row_type": *"leg_grades"' R/data/real_kalshi_combos.jsonl | jq -c 'def dt: (split("-")[1] // "") | .[0:7]; def mo: {"JAN":1,"FEB":2,"MAR":3,"APR":4,"MAY":5,"JUN":6,"JUL":7,"AUG":8,"SEP":9,"OCT":10,"NOV":11,"DEC":12}; def dnum: if test("^[0-9]{2}[A-Z]{3}[0-9]{2}") then ((.[0:2]|tonumber)*10000 + (mo[.[2:5]] // 0)*100 + (.[5:7]|tonumber)) else null end; select((.legs|length) > 0) | {combo:.ticker, tres:.ticket_result, corr:.is_correction, ref:.ref_id, stake, pnl, tag, n:(.legs|length), legs:[.legs[] | {t:.market_ticker, s:.side, ser:.series, o:.outcome, ask:.side_ask, mp:.model_p, cp:(.p_cal // .cal_use), d:(.market_ticker|dt|dnum)}]} | .maxd = ([.legs[].d | select(.!=null)] | max) | .mind = ([.legs[].d | select(.!=null)] | min) | select(.maxd != null and .maxd < 261227) | select(any(.legs[]; .ser|test("^KXNFL")))' > S/nfl_tickets_graded.jsonl
jq -s -c 'group_by(.combo) | map(min_by([.legs[] | select(.o=="unfinalized")] | length)) | .[] | .unf = ([.legs[] | select(.o=="unfinalized")] | length) | .nmiss = ([.legs[] | select(.o=="miss")] | length)' S/nfl_tickets_graded.jsonl > S/nfl_tickets_dedup.jsonl
```

The seal is applied on the ticker date token (`maxd < 261227`), not on `slate_date` (see CLA-396).

## Stage 2: side tables

```
grep '"combo_fill"' R/data/real_kalshi_combos.jsonl | jq -c 'select(.event=="combo_fill") | {combo:.ticker, stake, tag, slate_date, pp:.protected_picks, mult:.filled_mult, payout, ts:.ts_pt}' > S/fills_slim.jsonl
jq -c 'select(.sport=="nfl") | {k:(.ticker + "|" + .side), ask, lead_h, actual, thr, stat, player, live:.live_state_reason, dnp, placed, final, combo, ticket_pnl, ticket_won}' R/research/loss_autopsy/legs_all.jsonl > S/la_nfl_slim.jsonl
cat R/data/real_bets/2026-12-2*.json R/data/real_bets/2026-12-1[4-9]*.json | jq -c 'select(type=="object" and .ticker != null) | {combo:.ticker, ts:(.ts // null), stake:(.cost_dollars // .stake // null), pp:.protected_picks, legs:[(.legs // [])[] | {k:((.ticker // .market_ticker) + "|" + (.side // "yes")), ask:(.ask // .side_ask // .yes_ask // null)}]}' > S/receipts_slim.jsonl
grep -E '^2026_1[3-6]_' R/data/_guardian_backfill/2026-12-26/nfl/nfl_games.csv | cut -d, -f1,5,7,8,10 | jq -R -c 'split(",") | {g:.[0], day:.[1], tm:.[2], away:.[3], home:.[4]} | {code:((({"JAX":"JAC","LA":"LAR"}[.away] // .away)) + (({"JAX":"JAC","LA":"LAR"}[.home] // .home))), ko_utc:(((.day + "T" + .tm + ":00Z") | fromdateiso8601) + 18000), g}' > S/kickoffs.jsonl
```

Receipts are read for pre-bet asks and costs only. The glob also matches Dec 27+ receipt files, but no outcome is read from them, and no ticket with a Dec 27+ leg survives Stage 1.

Kickoff: `gametime` in `nfl_games.csv` is Eastern, so UTC = ET + 5 h (18,000 s).

## Stage 3: order-id placement times (UUIDv7)

```
grep '"row_type": *"leg_grades"' R/data/real_kalshi_combos.jsonl | jq -c 'select(.order_id != null) | {combo:.ticker, oid:.order_id}' | jq -s -c 'def hx: ascii_downcase | explode | map(if . >= 97 then . - 87 else . - 48 end) | reduce .[] as $d (0; . * 16 + $d); unique_by(.combo) | map({combo, oid, ms:(.oid | gsub("-";"") | .[0:12] | hx)}) | map(. + {pt:((.ms/1000 - 28800)|floor|todate)}) | .[]' > S/order_times.jsonl
```

Check against known times: on 56 tickets, the gap between this and the fill or ledger time has a maximum of 58 s and a median of 2 s.

## Stage 4: leg table with tree, class and direction tag

The program is in the session log. In outline, it takes `cat CLA-218_scripts/features_team_game.jsonl S/nfl_tickets_dedup.jsonl | jq -c -n 'reduce inputs …'` and builds:

- `F[week|team]` from the 2026 feature rows: `dd = dir_deep`, `natt`, expected and actual QB id.
- For each NFL leg dated Dec 1 or later:
  - Team: parsed by splitting the game code into two of the 32 Kalshi codes, then taking the longest of the two that prefixes the player code.
  - nflverse team: JAC→JAX, LAR→LA.
  - Week: 14 for Dec 10–16, 15 for Dec 17–23, 16 for Dec 24 on.
  - Direction row: the same week's row, or else the previous week's row (marked `lagged`).
  - Cut points: −0.3258314443 / +0.3150104643 for week 14 and −0.3268806946 / +0.3143182909 for weeks 15–16. These are the 10th and 90th percentiles of all earlier team-games' `dir_deep`, computed in this session from `features_team_game.jsonl` with `t <` the week code.
- Class: `pass_qb` matches PASSYDS, PASSCOMP, PASSATT, PASSTDS or PASSINT; `pass_rec` matches REC; `rush` matches RSH; `td` is KXNFLTD; then `game_total`, `spread`, `team_total`, `moneyline`.

Output: `S/dec_nfl_ticket_legs.jsonl` (864 rows).

## Stage 5: enrichment (ask fill, stake, timing)

`cat S/kickoffs.jsonl S/fills_slim.jsonl S/la_nfl_slim.jsonl S/receipts_slim.jsonl S/dec_nfl_ticket_legs.jsonl | jq -c -n 'reduce inputs …'` dispatches on a field that only one file has: `ko_utc`, `mult`, `k`, `pp`, or otherwise a leg.

- Ask: grade ask, then ledger ask, then receipt ask.
- Stake: fill stake, then `−ticket_pnl` on losing ledger rows, then receipt cost.
- Placement time: fill `ts_pt`, then ledger `placed` (ISO datetimes only).
- Timing: `LIVE` if the tag contains LIVE; `UNK` if there is no time; otherwise `PRE` or `LIVE` against kickoff.

The result is `dec_nfl_legs_enriched.jsonl`. A second pass fills missing placement times from `order_times.jsonl` and writes `S/dec_nfl_legs_v2.jsonl`. Timing counts: PRE 523, LIVE 156, UNK 185.

Trap: some `legs_all.jsonl` `placed` values are a bare date. Guard with `test("T")` before `fromdateiso8601`.

## Analysis passes (all on `S/dec_nfl_legs_v2.jsonl`)

Ticket counterfactuals (§4.4), verbatim:

```
jq -s -c 'def pas: (.cls=="pass_qb" or .cls=="pass_rec"); def hitrm($nm): if $nm=="R1_dir_short" then (pas and .timing=="PRE" and .dir=="DIR_SHORT") elif $nm=="R2_dir_long" then (pas and .timing=="PRE" and .dir=="DIR_LONG") elif $nm=="R3_dir_any" then (pas and .timing=="PRE" and (.dir=="DIR_SHORT" or .dir=="DIR_LONG")) elif $nm=="R4_qb_no_history" then (pas and .dir=="QB_NO_HISTORY") elif $nm=="R5_all_nfl_passing" then pas elif $nm=="R6_prot_yes_under96" then (.s=="yes" and .prot and .ask != null and .ask < 0.96) elif $nm=="R7_live_nfl" then (.timing=="LIVE") else (pas and .ask != null and .ask < 0.85) end; group_by(.combo) as $T | ["R1_dir_short","R2_dir_long","R3_dir_any","R4_qb_no_history","R5_all_nfl_passing","R6_prot_yes_under96","R7_live_nfl","R8_pass_ask_under85"] | map(. as $nm | ($T | map(. as $legs | ($legs | map(select(hitrm($nm)))) as $rm | {tnm:$legs[0].tnm, stake:$legs[0].stake, rm_n:($rm|length), rm_miss:($rm|map(select(.o=="miss"))|length), rm_hit:($rm|map(select(.o=="hit"))|length), rm_hit_noask:($rm|map(select(.o=="hit" and .ask==null))|length), mult_lost:($rm|map(select(.o=="hit" and .ask != null and .ask > 0)|1/.ask)|reduce .[] as $x (1; . * $x))}) | map(select(.rm_n > 0))) as $A | {rule:$nm, tickets:($A|length), rm_legs:($A|map(.rm_n)|add), rm_miss:($A|map(.rm_miss)|add), rm_hit:($A|map(.rm_hit)|add), saved:($A|map(select(.tnm > 0 and .rm_miss == .tnm))|length)})' S/dec_nfl_legs_v2.jsonl
```

P1, one leg per player per ticket:

```
jq -s -c 'def pas: (.cls=="pass_qb" or .cls=="pass_rec" or .cls=="rush"); group_by(.combo) | map(. as $L | ($L | map(select(pas and (.o=="hit" or .o=="miss"))) | map(. + {player:(.t|split("-")[2]|sub("[0-9]+$";""))}) | group_by(.player) | map(select(length > 1) | sort_by(0 - (.ask // 0)) | .[1:]) | add // []) as $rm | {tnm:$L[0].tnm, rm_n:($rm|length), rm_miss:($rm|map(select(.o=="miss"))|length), rm_hit:($rm|map(select(.o=="hit"))|length), mult_lost:($rm|map(select(.o=="hit" and .ask != null and .ask > 0)|1/.ask)|reduce .[] as $x (1; . * $x))}) | map(select(.rm_n > 0)) | {tickets:length, rm_legs:(map(.rm_n)|add), rm_miss:(map(.rm_miss)|add), rm_hit:(map(.rm_hit)|add), saved:(map(select(.tnm > 0 and .rm_miss == .tnm))|length), misses_before:(map(.tnm)|add), misses_after:(map(.tnm - .rm_miss)|add), median_mult_lost:(map(.mult_lost)|sort|.[length/2|floor]*100|round/100)}' S/dec_nfl_legs_v2.jsonl
```

Other passes, in outline:

- Leg-level tag × band table (§4.1): distinct legs per ticker, side and timing; `summ` gives legs, hits, mean ask, hit minus ask and Brier on the legs that have an ask.
- Ticket miss distribution (§3).
- Same-player stacking (§4.5).
- Swap (§4.6): for each flagged pre-game leg, unflagged same-date, same-side legs with an ask within 0.05.

Panel passes on `CLA-313_scripts/panel.jsonl`:

- Miss depth by flag (`.c` contains floor, `p0 >= 0.85`, `y == 0`, ratio `x / line`).
- Game type by own and opponent flag, built from a `g|tm → fl` lookup.

## Notes and traps

1. `cd dir && jq … > file` is refused. Use absolute paths on both sides of every redirect.
2. A jq object value that is an expression with `+` needs parentheses: `{k:(.a + .b)}`.
3. `avg` over an empty list gives `null / 0`. Guard with `if length > 0`.
4. `expiration_value` is present for only 68 of 372 distinct December NFL prop legs.
5. 26 of 87 tickets have no stake in any file read (mostly `U_…` and `untracked_…` tags).
6. Direction rows for CIN, IND, WAS and MIN on Dec 26 are the lagged week-15 rows.
