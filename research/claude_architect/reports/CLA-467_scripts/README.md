# CLA-467 scripts — "What we ALREADY do" post-mortem

Written Dec 27, 2026, 11:00–11:35 PM PT, by Claude Architect worker 4.

- Every number in the report came from single-line inline `jq`, run from `/workspace/master-betting`. `python3 -c` needed approval, so no Python ran.
- `cla467_coverage_lint.py` is an **unexecuted** port of stage 1 and pass L. Its parity with the jq outputs is unverified.
- No SQLite database was opened. No Dec 27+ results were used: every input leg has a `26DEC26`-or-earlier ticker token.

## Files

| File | What |
|---|---|
| `rows467.jsonl` | Stage 1: 10,953 placed ticket-legs from `CLA-453_scripts/legs453.jsonl` plus `ur`/`un` (same-player rank and count in the ticket), `gr`/`gn` (same-game rank and count), `L` (ticket length), `copy`/`ncopy` (placement order of the same ticker and side across tickets), `mdl` = max(model_p, cal_p), `f` = flag list G1–G9 |
| `tickets467.jsonl` | Stage 2: 277 tickets with L, misses, won, stake, fill multiplier, revenue, cash-out flag, A = ∏ ask, M = ∏ mid |
| `pA_calibration.json` | Unique legs: overall, side × ask band, class, sport, NHL by class |
| `pB_model_vs_mid.json` | Model − mid bands; Brier of ask, mid, model and min(model, mid) |
| `pC_pair_dependence.json` | Within-ticket unique pairs by relation: both-miss rate vs independence (observed and mid) |
| `pD_flags_qc.json` | Quote class × side; flag cells; clean legs; split before and after Dec 18 |
| `pE_ticket_counterfactuals.json` | R1–R9 and S1–S5: rescued vs exact random-drop null, passed winners, kept multiplier |
| `pF_multiplier_efficiency.json` | Paid multiplier vs ask-fair and mid-fair, by leg count |
| `pH_compliance_by_date.json` | Placed flag counts per slate date |
| `pU_universe.json` | `CLA-264_scripts/panel_cls.jsonl` width cells by class and side (no *PROT in that panel) |
| `pW_walkforward_vetoes.json` | Date-by-date veto activation and test-date leg and ticket counterfactuals |
| `pL_live_placer_counterfactual.json` | Replay of the live placer rules (L0) plus F1/F2/F3 (L1–L3) |
| `pM_booster_bands.json` | Tail-total NO and spread NO by ask band and half (NCAAB removed) |
| `pK_dabble.json`, `pK2_dabble_model_vs_novig.json` | Dabble legs from `CLA-055_scripts/legs_graded.jsonl` |

## Stage 1 (rows467.jsonl)

```
jq -s -c 'group_by(.ticket) | map( map(.) | group_by(.unit) | map(length as $n | to_entries | map(.value + {ur: .key, un: $n})) | flatten | group_by(.game) | map(length as $n | to_entries | map(.value + {gr: .key, gn: $n})) | flatten | length as $L | map(. + {L: $L})) | flatten | group_by(.tk + "|" + .sd) | map(sort_by(.ts) | to_entries | map(.value + {copy: .key, ncopy: length})) | flatten | map(. as $r | ([$r.mp, $r.cp] | map(select(. != null)) | if length > 0 then max else null end) as $mx | . + {mdl: $mx, f: ([ (if $r.cls == "PROT_FLOOR_YES" and $r.a != null and $r.a < 0.96 then "G1_prot_sub96" else empty end), (if $r.sport == "ncaab" then "G2_ncaab" else empty end), (if $r.cls == "STD_PROP_YES" then "G3_unprot_yes" else empty end), (if ($r.qc == "WIDE_5_7C" or $r.qc == "WIDE_BID_BACKED" or $r.qc == "EMPTY_BOOK") then "G4_wide_quote" else empty end), (if $r.qc == "OUT_OF_BAND" then "G5_out_of_band" else empty end), (if $mx != null and $r.mid != null and ($mx - $r.mid) >= 0.05 then "G6_model_over_mid" else empty end), (if $r.ur >= 1 then "G7_same_player_extra" else empty end), (if $r.gr >= 2 then "G8_same_game_3plus" else empty end), (if $r.copy >= 2 then "G9_reuse_3rd_copy" else empty end) ]) }) | .[]' research/claude_architect/reports/CLA-453_scripts/legs453.jsonl > /workspace/master-betting/research/claude_architect/reports/CLA-467_scripts/rows467.jsonl
```

Check: 10,953 rows.

## Stage 2 (tickets467.jsonl)

```
cat research/claude_architect/reports/CLA-454_scripts/tickets454.jsonl research/claude_architect/reports/CLA-467_scripts/rows467.jsonl | jq -c -n 'reduce inputs as $r ({K:{}, R:{}}; if ($r|has("fillmult")) then .K[($r.tk|split("-")[1])] = $r else .R[$r.ticket] += [$r] end) | . as $s | $s.R | to_entries[] | .key as $t | .value as $v | ($s.K | to_entries | map(. as $e | select($t | startswith($e.key))) | .[0].value // {}) as $k | {ticket: $t, d: $v[0].d, tag: $v[0].tag, L: ($v|length), nm: ($v|map(select(.y==0))|length), won: ($v|all(.y==1)), stake: $v[0].stake, fillmult: $k.fillmult, revenue: $k.revenue, cashed: $k.cashed, live: $k.live, A: ($v|map(.a // empty)|if length == ($v|length) then reduce .[] as $x (1; . * $x) else null end), M: ($v|map(.mid // empty)|if length == ($v|length) then reduce .[] as $x (1; . * $x) else null end), nflag: ($v|map(select((.f|length) > 0))|length), sports: ($v|map(.sport)|unique)}' > /workspace/master-betting/research/claude_architect/reports/CLA-467_scripts/tickets467.jsonl
```

Check: 277 tickets, 4 won, 274 with a fill multiplier, 232 with A, 223 with M, $661.14 staked.

## Shared helper (passes A and D)

```
def st: (length) as $n | if $n == 0 then {n:0} else (map(.y)|add/$n) as $h | (map(.a)|add/$n) as $pa | (group_by(.game)|map(map(.y - .a)|add)) as $gr | ... {n, g, hit, ask, gap_pp, z: (Σ_g r_g)/sqrt(Σ_g r_g²), brier_ask, mid, brier_mid ...} end;
```

Unique legs everywhere are `sort_by(.ts) | unique_by(.tk + "|" + .sd) | map(select(.a != null))`.

## Pass E (ticket counterfactuals with the exact random-drop null)

```
def lc($n; $k): (($n+1)|lgamma) - (($k+1)|lgamma) - (($n-$k+1)|lgamma);
p_rand per ticket = if m == 0 or k < m then 0 else exp(lc(L-m; k-m) - lc(L; k))
rescued = m > 0 and every missed leg flagged
kept_mult = 1 / prod(ask of unflagged legs)
```

The full bodies of passes E, L and W are saved verbatim in `passes_E_L_W.jq.txt`. The rule list is in the report §4: R1–R9 = single flags G1–G9; S1 = G1+G2+G3; S2 = S1+G4; S3 = S2+G7; S4 = S3+G9; S5 = S4+G6.

## Pass W (walk-forward)

A flag is active at date D if, on unique legs with `d < D`, it has n ≥ 50, mean(y − a) ≤ −0.03 and game-clustered z ≤ −2. Test legs and tickets are those on dates where at least one flag is active. Result: G1 and G4 active from Dec 24.

## Pass L (live placer replay)

L0 keeps a leg if all of these hold:
- the sport is not NCAAB;
- 0.80 ≤ a ≤ 0.99;
- w is not null and w ≤ 8;
- for YES: series ends in `GAME`, or is in `TEAMTOTAL_SERIES`, or (is not a team booster and contains `PROT`);
- for NO: series is in `TEAM_BOOSTER_SERIES`.

L1 = L0 and not (PROT_FLOOR_YES with a < 0.96). L2 = L1 and w ≤ 4. L3 = L2 and ur == 0.

The series sets are copied from `research/live_snipe/fast_parlay_placer.py:62-68` at commit `c3203d137`. `extreme_tail_problem` was not replayed.

## Parity check for the Python port (to run when Python is allowed)

```
python3 research/claude_architect/reports/CLA-467_scripts/cla467_coverage_lint.py --legs research/claude_architect/reports/CLA-453_scripts/legs453.jsonl --out /workspace/master-betting/research/claude_architect/reports/CLA-467_scripts/shadow_port_check.jsonl
```

Expected:
- 10,953 rows.
- Unique-leg (first copy) counts of the `live_rule_l0`, `shadow_keep_l1`, `shadow_keep_l2` and `shadow_keep_l3` legs: 889, 327, 279, 261.
- Flag counts on unique legs: G1 686, G4 649, G7 355.

Known intended difference: the port's G1 also fires on any `*PROT` YES ticker, even without `cls`.

## Traps met

- jq: inside `map(select($t | startswith(.key)))`, `.key` indexes the string; bind the element first (`. as $e`).
- jq: `{early: .[0].d < "x"}` needs parentheses around the comparison.
- `add` over an empty list is null; guard per-group divisions.
- `panel_cls.jsonl` predates the *PROT series, so it has no universe test for the 96c rule. The placed legs and CLA-276/296/394 cover it.
