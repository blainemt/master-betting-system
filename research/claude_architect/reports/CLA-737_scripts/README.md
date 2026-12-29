# CLA-737 scripts — CLA-712 v2 gate replayed on placed tickets (failure-mode review)

Report: `../cla-737_failure_mode_and_post_mortem_review_follow_through_on_report.md`. Claude Architect worker 4, Dec 28, 2026.

**What ran.** Everything ran as inline single-line `jq` with absolute paths. `python3` and `jq -f` are refused in this runner. No SQLite database, network call, order, RFQ or production edit was used. Every graded row is dated Dec 26 or earlier.

`R` = `/workspace/master-betting/research/claude_architect/reports`.

## Build `in737.jsonl` (placed legs → gate input)

```
cat R/CLA-645_scripts/e645.jsonl R/CLA-711_scripts/pl711.jsonl | jq -n -c 'reduce inputs as $r ({E:{},R:[]}; if ($r|has("ticket")) then .R += [$r] else .E[$r.l] = {t0:$r.t0,a0:$r.a0,b0:$r.b0,mk:$r.mk,g:$r.g} end) | .E as $E | .R[] | ($E[.tk+":"+.sd] // {}) as $e | (if .cls=="PROT_FLOOR_YES" or .cls=="STD_PROP_YES" or .cls=="PROP_CEILING_NO" then ($e.mk // "player_x") elif .cls=="TAIL_TOTAL_NO" or .cls=="TOTAL_FLOOR_YES" then "total" else ($e.mk // "game") end) as $mk | ($e.t0 != null and $e.t0 <= .tp) as $hs | {ticket, d, game, cls0:.cls, a_rec:.a, b_rec:.b, lead_rec:.lead, ticker:.tk, side:.sd, sport, mk:$mk, game_id:.game, tip:(if .lead==null then null else (.tp + .lead*60) end), t_screen:(if $hs then $e.t0 else null end), ask_screen:(if $hs then $e.a0 else null end), bid_screen:(if $hs then $e.b0 else null end), t_quote:(if .a!=null and .b!=null then .tp else null end), ask:.a, bid:.b, now:.tp, start_verified:(.lead!=null), news:null, book:null, y, tp}' > CLA-737_scripts/in737.jsonl
```

## v2 gate (CLA-712, unchanged)

Paste the `def …` block of `R/CLA-712_scripts/programs/stage_gate_v2b.jq` (everything before `; select(.a0 …`). Then append:

`. as $o | gate("kalshi"; 0.90) | . + {ticket:$o.ticket, d:$o.d, cls0:$o.cls0, a_rec:$o.a_rec, b_rec:$o.b_rec, lead_rec:$o.lead_rec, tp:$o.tp}`

Output: `out737_k90.jsonl`.

## v2.1 gate

Paste the body of `stage_gate_v2_1.jq`, then:
- for the replay: `. as $o | (gate("kalshi"; 0.90), gate("kalshi"; 0.85), gate("research"; 0.90), gate("research"; 0.85)) | . + {cfg:(.product + "_" + (.floor|tostring)), ticket:$o.ticket, cls0:$o.cls0, a_rec:$o.a_rec, b_rec:$o.b_rec, tp:$o.tp}` → `out737_v21.jsonl`;
- for the fixtures: `. as $o | gate("kalshi"; 0.90) | {id:$o.id, action, p_leg, reasons:(.reasons - ["G5_NOT_EVALUATED","G6_NOT_EVALUATED"]), flags, ok:(.action == $o.expect and ((.p_leg - $o.expect_p)|fabs) < 0.0001)}` on `fixtures_v2_1.jsonl` → `fixtures_v2_1_out.jsonl` (8/8 `ok`).

Trap: jq prints `0.90|tostring` as `"0.90"`, so the cfg keys are `research_0.90` and so on.

## Shared helpers (used in every summary)

```
def cl(f): (map(f)) as $r | ($r|length) as $n | if $n==0 then null else (($r|add)/$n) as $m | (map({g:.game_id, r:f}) | group_by(.g) | map((map(.r)|add) - (length*$m)) | map(.*.) | add | sqrt / $n) as $se | {m:($m*1000|round/10), se:($se*1000|round/10)} end;
```

The unique-leg step is `map(select(.a_rec!=null and .y!=null)) | sort_by(.tp) | unique_by(.ticker+":"+.side)`.

Ticket A/E: `group_by(.ticket) | map(select(all(.[]; .y!=null and .a_rec!=null)))`, then for each ticket keep the legs that pass, `pa = Π a_rec`, `obs = all kept y==1`. `z_date = Σ_d(O_d−E_d)/√Σ_d(O_d−E_d)²`.

The waterfall (`q4`) attributes each ticket-leg to its first reason, in this order: G0 (either) → G8 → G3 *PROT → G2 wide → G9 → G1 → G2 one-sided → G10 → G3 floor → clean. Excess = Σ(a_rec − y).

## Check values

| file | check value |
|---|---|
| out737_k90 | 10,953 rows; unique priced graded legs 4,751; KEEP 36, REQUOTE 8, DROP 693, BLOCK 4,014 |
| q4 | 9,481 ticket-legs; excess +219.0; G0 +105.0, *PROT under 96 +66.9, G9 +40.3, G8 +32.1, wide +11.5, G10 −30.2 |
| q7 | V0: 232 tickets, obs 1, exp 5.83, z −2.42; D hard: 175, 21 vs 14.70 |
| q3 | one-sided 120 legs +2.2 (2.6); tail NO one-sided 43 legs +8.0 (2.5) |
| q9 | v2.1 wide YES DROP 401 legs −6.5 (2.3); restored ask-only 44 legs, wide-at-mid 6 legs |
| q6 | Dabble 704 legs, 41 slips, 32 of 16 legs, 0 all-hit; NHL less −10.3 (4.1) |
