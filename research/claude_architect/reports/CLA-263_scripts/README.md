# CLA-263 scripts and reproduction

Every number marked [M] in the CLA-263 report came from single-line `jq` programs pasted inline on 2026-12-27 between 8:27 and 9:10 AM PT. `python3` was refused in the runner. No database was opened and no parquet was read. Run from the repo root. `S` stands for `research/claude_architect/reports/CLA-263_scripts`; type it in full, with an absolute path on both sides of a `>` redirect.

A second session (9:07 to 9:45 AM PT, same day) re-ran the golden values below, replaced Stage A and Stage B with v2 programs (class allow-list, futures guard, NO side on a protected series, optional size; the first-draft programs are kept as `*_v1.jq`), added Stage G (pre-bet audit) and rewrote the Python port against them. v2 Stage A gives the same `sp, cls, krec, pk, elig, rung, gk, bd, tier` as v1 on all 12,331 rows of `resid_panel.jsonl` and `stage_a_dec27.jsonl`, so no stored output had to be rebuilt except `universe_by_sport_2026-12-27.jsonl` (same counts, now with its schema field).

**The Python files have never been executed.** `python3` was refused in both sessions. `by_sport_engine.py` is a port of the `jq` stages and `test_by_sport_engine.py` asserts the `jq` outputs listed under "Golden values". Run the tests before any other use:

```
cd research/claude_architect/reports/CLA-263_scripts && python3 -m unittest test_by_sport_engine.py
```

## Files

| File | Rows | What it is |
|---|---:|---|
| `stage_a_normalise.jq` … `stage_f_slate_plan.jq` | | The stage programs, one line each. `jq -f` is refused in the runner, so paste the body between single quotes |
| `in_r544.jsonl`, `in_r551.jsonl`, `in_r553.jsonl`, `in_r554.jsonl`, `in_r555.jsonl` | 2,740 / 402 / 918 / 2,692 / 2,510 | Model-continuous residual slices as two priced sides per contract: `t, sp, mk, gid, d, sd, a, b, y, mp, m, w, src` (round 544 adds `lead`) |
| `in_trk_dec27.jsonl` | 1,295 | Last pre-game forward-tracker row per Dec 27 leg: `t, sd, sp, mk, gid, tip, lt, a, b, cp, mp, pl, th, tm` |
| `resid_panel.jsonl` | 11,036 | Stage A on the five files above plus `CLA-205_scripts/dec26_resid_legs.jsonl` (round 550) |
| `stage_a_dec27.jsonl` | 1,295 | Stage A on `in_trk_dec27.jsonl` (first run; carries an extra `src: "trk"`) |
| `universe_by_sport_2026-12-27.jsonl` | 1 | Stage B |
| `wf_c_all.jsonl` | 960 | Stage C, residual legs as the only test rows (8 table rows + 952 leg rows). Used for report §4 |
| `wf_c_full.jsonl` | 15,330 | Stage C, every band leg as a test row (18 table rows + 15,312 leg rows; 853 are Dec 27 and have no outcome). Used for §5, §6, §8 |
| `res_wf_full.jsonl`, `res_selection.jsonl` | 16 / 9 | Scoring output behind §5 and §6 |
| `sport_class_table_2026-12-27.json` | | The as-of table for Dec 27 |
| `shadow_by_sport_2026-12-27.jsonl` | 853 | Stage D |
| `slate_plan_2026-12-27.json` | | Stage F |
| `postmortem_by_sport_2026-12-26.json` | | Stage E |
| `tests/fixture_legs_in.jsonl`, `tests/fixture_stage_a_expected.jsonl` | 17 / 15 | Hand-built legs and the Stage A output of the saved program (v1 and v2 give identical rows; `tests/rerun_stage_a_fixture.jsonl` is the v2 re-run) |
| `tests/fixture_rule_cases_in.jsonl`, `tests/fixture_rule_cases_expected.jsonl` | 22 / 22 | v2 rule cases: first-goal and first-half touchdown scorers, overtime, futures, NO on a protected series, size under 5, guessed MLB series |
| `tests/fixture_universe_expected.json` | 1 | Stage B v2 on the 37 fixture rows with `d` set to 2026-12-27 |
| `tests/fixture_tickets_in.jsonl`, `tests/fixture_tickets_expected.jsonl` | 7 / 7 | Four Kalshi and three Dabble tickets and their Stage G rows |
| `stage_g_prebet_audit.jq` | | Stage G, one line. Input: one ticket per line `{ticket, kind, d, legs}` |
| `tickets_graded.jsonl` | 568 | Last `leg_grades` row per combo ticket of `data/real_kalshi_combos.jsonl`: `ticket, kind, tag, result, complete, n_hit, n_miss, n_void, n_unfinalized, d, legs[{t, sd, a, o}]` |
| `audit_tickets_graded.jsonl` | 568 | Stage G on the file above (each row keeps its labelled `legs` with outcome `o`, so leg-level scoring needs no second join) |
| `tests/rerun_stage_a_dec27_keys.jsonl` | 1,295 | Second-session re-run of v1 Stage A on the Dec 27 legs, as comparison keys |
| `tests/rerun_stage_d_keys.jsonl`, `tests/rerun_stage_e.txt`, `tests/rerun_stage_f.txt` | 853 / 1 / 1 | Second-session re-runs of the saved Stage D, E and F programs; each equals the stored output (853 of 853 rows; both JSON documents identical) |

Inputs reused unchanged: `CLA-116_scripts/panel_trk.jsonl`, `CLA-173_scripts/dec26.jsonl`, `CLA-173_scripts/wf_plc.jsonl`, `CLA-205_scripts/dec26_resid_legs.jsonl`, `CLA-205_scripts/plc_dec26.jsonl`, `CLA-111_scripts/wf_legs.jsonl`, `research/discovery/gb145_rfq_experiments/series_table.json`, `research/model_continuous/round_5{44,51,53,54,55}/*.csv`, `research/forward_tracker/log.jsonl`.

## Run order

1. **CSV to two-sided legs** (once per round file; change the `src` tag):

```
jq -R -s -c 'split("\n") | map(select(length > 0) | gsub("\"[^\"]*\"";"Q") | gsub("\r";"")) | (.[0]|split(",")) as $h | .[1:] | map(split(",") as $r | (reduce range(0; $h|length) as $i ({}; .[$h[$i]] = $r[$i]))) | map({t: .ticker, sp: .sport, mk: .market, gid: .game_id, d: .date, a: (.ask|tonumber? // null), b: (.bid|tonumber? // null), mp: (.model_p|tonumber? // null), y: (.y|tonumber? // null)}) | map(select(.y != null and .a != null and .b != null)) | .[] | ({t, sp, mk, gid, d, sd: "yes", a, b, y, mp}, {t, sp, mk, gid, d, sd: "no", a: (1 - .b), b: (1 - .a), y: (1 - .y), mp: (if .mp != null then 1 - .mp else null end)}) | . + {a: (.a*100|round/100), b: (.b*100|round/100)} | . + {m: ((.a + .b)/2), w: ((.a - .b)*100|round/100), src: "r555"}' <round csv> > S/in_r555.jsonl
```

Round 544 names its columns differently: use `sp: (.sport|ascii_downcase), mk: .market_type, gid: .game_key, d: .game_date_pt` and keep `lead: (.minutes_to_tip|tonumber? // null)`.

2. **Dec 27 tracker legs:** `grep -h "26DEC27" research/forward_tracker/log.jsonl | jq -c '{t: .ticker, sd: .side, sp: .sport, mk: .market, gid: .game_id, tip, lt: .logged_at, a: .ask, b: .bid, cp: .cal_p, mp: .model_p, pl: .player, th: .threshold, tm: .team}' | jq -s -c 'map(select(.lt != null and .tip != null and .lt < .tip)) | group_by(.t + "|" + .sd) | map(max_by(.lt)) | .[]' > S/in_trk_dec27.jsonl`
3. **Stage A:** `cat S/in_r544.jsonl … CLA-205_scripts/dec26_resid_legs.jsonl | jq -c '<stage_a_normalise.jq>' > S/resid_panel.jsonl`; the same program on `S/in_trk_dec27.jsonl`.
4. **Stage B:** `jq -s -c '<stage_b_universe.jq>' S/stage_a_dec27.jsonl`.
5. **Stage C:** `jq -s -c '<stage_c_asof_table.jq>' CLA-116_scripts/panel_trk.jsonl S/resid_panel.jsonl CLA-173_scripts/dec26.jsonl S/stage_a_dec27.jsonl > S/wf_c_full.jsonl` (about 90 seconds). The §4 variant drops the last two files, takes test dates from the residual rows only (`map(select(.src != "trk") | .d) | unique`) and emits only residual legs.
6. **Stage D, E, F:** `jq -c '<stage_d_shadow.jq>' S/wf_c_full.jsonl`; `jq -s -c '<stage_e_postmortem.jq>' S/wf_c_full.jsonl`; `jq -s -c '<stage_f_slate_plan.jq>' S/shadow_by_sport_2026-12-27.jsonl`. The slate dates inside D, E and F are literals; change them per slate.

7. **Ticket extract and Stage G (second session):**

```
grep -h "row_type" data/real_kalshi_combos.jsonl | jq -s -c 'def iso: capture("^(?<y>[0-9][0-9])(?<m>[A-Z][A-Z][A-Z])(?<d>[0-9][0-9])") | "20" + .y + "-" + ({"JAN":"01","FEB":"02","MAR":"03","APR":"04","MAY":"05","JUN":"06","JUL":"07","AUG":"08","SEP":"09","OCT":"10","NOV":"11","DEC":"12"}[.m]) + "-" + .d; map(select(.row_type == "leg_grades" and (.legs|type) == "array" and .ticket_type == "combo")) | group_by(.ticker) | map(last) | map({ticket: .ticker, kind: "kalshi", tag, result: .ticket_result, complete: .graded_complete, n_hit, n_miss, n_void, n_unfinalized, legs: (.legs|map({t: .market_ticker, sd: .side, a: .side_ask, o: .outcome}))} | . + {d: ([.legs[].t | split("-") | .[1] // "" | (iso)?] | sort | .[0] // null)}) | .[]' > S/tickets_graded.jsonl
jq -c '<stage_g_prebet_audit.jq>' S/tickets_graded.jsonl > S/audit_tickets_graded.jsonl
```

Leg-level scoring of the audit (report §9.1 and the same-date table of §7.1): `jq -s` on `audit_tickets_graded.jsonl`; flatten `.legs[]` with the ticket's `slate_date`; keep `o` of `hit` or `miss` with a non-null `a`; one row per `d|t|sd`; `y - a` by `krec` (or by `sp|cls`) with clusters on `d`. For the same-date table the band filter (0.80 to 0.98) is applied before the one-row-per-leg step.

## Scoring programs

Shared definitions:

```
def r4: (.*10000|round/10000); def r5: (.*100000|round/100000);
def st(f; c): length as $n | (map(.y - f)|add/$n) as $r | (group_by(c) | map(map(.y - f - $r)|add)) as $c | ($c|length) as $D | {hit:(map(.y)|add/$n|r4), p:(map(f)|add/$n|r4), gap:($r|r4), se:(if $D>1 then (((($D/($D-1)) * ($c|map(.*.)|add))|sqrt)/$n|r4) else null end)};
def br(f): (map((f - .y)*(f - .y))|add/length|r5);
def cdiff(f; g; c): (group_by(c) | map({n: length, s: (map(((f - .y)*(f - .y)) - ((g - .y)*(g - .y))) | add)})) as $c | ($c|map(.n)|add) as $N | (($c|map(.s)|add)/$N) as $m | ($c|length) as $D | {diff: ($m|r5), dse: (if $D > 1 then ((($D/($D-1)) * ($c|map((.s - $m*.n) * (.s - $m*.n))|add) | sqrt) / $N | r5) else null end)};
```

- §4 and §5: `map(select(.kind == "leg" and .y != null) | . + {pmn: (if .p_sc < .m then .p_sc else .m end)})`, then `st(.m; c)`, `br` of `.a, .m, .p_pool, .p_sp, .p_cls, .p_sc, .pmn` and `cdiff` pairs, for all legs, `krec == "ok"`, `m >= 0.90`, by `.sp` and by `.sp|.cls|.sd`. Cluster `c` is `.gk` in §4 and `.d` in §5.
- §6: `def pick1($k): group_by(.gx) | map(max_by(.[$k])) | sort_by(0 - .[$k]) | .[0:8];` on `krec == "ok" and m >= 0.90`; `def pick2($k): group_by(.gx) | map(sort_by(0 - .[$k]) | .[0:2]) | flatten | sort_by(0 - .[$k]) | .[0:16];` on `m >= 0.80`; the round-robin is `pickrr` in `stage_f_slate_plan.jq` with `.gx`, `.sp`, `.m`. Slates with fewer than 8 (or 16) picks are left out.
- §7.1: `cat CLA-173_scripts/wf_plc.jsonl CLA-205_scripts/plc_dec26.jsonl | jq -s` with class from `fam` / `ser` and `prot`, gap against `.a`, clusters on `.d`.
- §3.3: on `S/stage_a_dec27.jsonl`, `map(select(.elig and .cls == "prop_no_ceiling" and .pk != null)) | group_by(.sp)`, then `group_by(.pk + "|" + .ser) | map(sort_by(0 - .m))`.

## Golden values

| Check | Value |
|---|---|
| GB-145 roll-up by the mapper, NBA D26 80 / 85 / 90 / 95; `*PROT` YES | 1,127 / 892 / 634 / 324; 76 (31 at 90%+) |
| Same, NHL; NFL; NCAAF | 429 / 354 / 267 / 162; 253 / 199 / 144 / 76; 65 / 49 / 31 / 17 |
| `resid_panel.jsonl` rows; unique `t|sd`; sport mismatches; band legs | 11,036; 11,036; 0; 952 |
| Residual band legs by sport | NBA 530, NCAAB 161, NFL 117, NHL 144 |
| §4 all: hit / mid; Brier mid / sport; sport − pooled | 0.9349 / 0.9262; 0.05785 / 0.05790; +0.00006 (SE 0.00010) |
| `wf_c_full.jsonl` graded legs; test dates | 14,459; 17 |
| §5 all: Brier ask / mid / pooled / sport / class / cell / min | 0.09635 / 0.09625 / 0.09627 / 0.09627 / 0.09637 / 0.09630 / 0.09628 |
| §5 NHL prop NO: legs; hit / mid; gap (SE) | 1,093; 0.9058 / 0.8821; +0.0236 (0.0108) |
| As-of table Dec 27: training legs; dates; pooled shift; NHL shift | 18,845; 22; +0.0128; +0.1976 |
| Top 8 by mid, one per game: slates; hit; all-hit | 9; 0.9444; 5 |
| Top 8 round-robin: hit; all-hit; 7+ | 0.9167; 5; 7 |
| Top 16 by mid: slates; hit; all-hit; 15+ | 15; 0.9500; 7; 11 |
| Placed NBA `*PROT` YES: legs; hit; ask; shift | 639; 0.8482; 0.8932; −0.4155 |
| Placed NFL `*PROT` YES: legs; hit; ask | 73; 0.7397; 0.8745 |
| Dec 27 Stage A rows; eligible; rec-ok; `use_prot_twin` | 1,295; 853; 571; 281 |
| Dec 26 post-mortem: legs; misses; NBA gap (SE) | 1,043; 110; +0.0045 (0.0108) |
| `fit_shift` fixture; σ(logit(0.90) + shift) | −1.1525138179934502; 0.7397579270375064 |
| Fixture Stage A rows; eligible | 15; 13 |
| v2 against v1 labels on `resid_panel.jsonl` + `stage_a_dec27.jsonl` | 12,331 of 12,331 equal |
| GB-145 D26 80%+ sides by v2 rule, NBA: `ok` / NO on `*PROT` / standard YES | 857 / 159 / 111 (of 1,127) |
| Same, NFL; NHL; NCAAF | 213 / 17 / 23; 429 / 0 / 0; 65 / 0 / 0 |
| Fixture universe (37 rows), NBA: sides, d80, d85, d90, d95, rec-ok 80 / 90 | 12, 7, 6, 6, 4, 5 / 4 |
| Fixture tickets: verdicts in file order | PASS, FAIL, FAIL, WARN, PASS, FAIL, FAIL |
| Graded tickets; slate dates; ticket-legs; verdict FAIL / WARN / PASS | 568; 69; 18,370; 377 / 127 / 64 |
| Tickets from Nov 10; RULE FAIL; by reason (tickets, ticket-legs) | 434; 293; twin 230, 2,448; ncaab 120, 1,278; no-prot-series 20, 79 |
| Dec 26: tickets; RULE FAIL; flagged ticket-legs | 40; 19; 138 (39 unique legs) |
| Unique graded legs in band by `krec`: `ok`; twin flag; ncaab | 4,627 at 0.8833 vs 0.8890; 1,394 at 0.8859 vs 0.8877; 521 at 0.8695 vs 0.8940 |
| Same-date NBA YES props, 7 protected dates: `*PROT`; standard | 650 at −0.0425 (SE 0.0059); 156 at −0.0531 (SE 0.0125) |
| NBA standard YES props on the other 25 dates | 1,152 at +0.0076 (SE 0.0058) |
| Placed NFL `*PROT` YES: games; gap; SE by game | 7; −0.1347; 0.0665 |
| Tickets Dec 21 to 26: n; mean legs; mean games; mean extra same-game legs; one leg per game | 133; 44.8; 8.8; 36.0; 3 |

## Traps

- `(.elig // null)` turns a stored `false` into `null`, because `//` treats `false` as missing. A v1-against-v2 comparison written that way reported 10,526 false mismatches; compare `.elig` directly.
- The source sport label for NCAAF in `data/real_kalshi_combos.jsonl` is `cfb`; the mapper says `ncaaf`. Thirteen Dec 26 legs differ in label only.
- The same leg can sit on several tickets at different asks. State whether the band filter is applied before or after the one-row-per-leg step (650 against 647 NBA `*PROT` legs).
- A quoted comma inside a CSV field (the NFL totals `model_source`) shifts later columns: replace quoted strings before `split(",")`.
- `(tonumber? // null)` inside an object, never a bare `tonumber?` (CLA-205's row-drop trap).
- `stage_a_dec27.jsonl` came from the first Stage A run, which added `src: "trk"` and computed `lead` outside the program. The saved program was re-run on the residual inputs and matched the first run on all 11,036 rows for `t, sd, sp, cls, krec, elig, bd, tier, m, w, y, gk, pk, rung`.
- Stage C tells its inputs apart by a key only one of them has (`ty` tracked panel, `nf` Dec 26 tracker slice, otherwise Stage A rows).
- Round-544 rows carry a ticker key where the other rounds carry an ESPN game id; Stage C maps them through the other rounds' rows and falls back to the ticker key.
