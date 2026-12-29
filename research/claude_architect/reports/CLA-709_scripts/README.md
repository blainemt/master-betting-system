# CLA-709 scripts: implementation prototype, follow-through on CLA-668 (linked blogs x live/sharp), pass 2

Report: `../cla-709_implementation_prototype_follow_through_on_report_cla_668_li.md`. Research only. No SQLite file was opened, no RFQ or order was sent, no daemon was touched, and no result for Dec 27 or later was read. Inputs are saved extracts only.

`python3` needs approval in this runner, so every number came from inline single-line jq. `lib709.jq` **was executed**: it ran on the 18 fixtures and on the full replay. `cla709_gate.py` and `test_cla709_gate.py` are ports and were **not executed**. Their expected outputs are in their docstrings.

`R` = `/workspace/master-betting/research/claude_architect/reports`, `S` = `R/CLA-709_scripts`. Type both in full when pasting, because the runner refuses shell variables.

## Inputs (reused, no new extraction)

| File | Rows | Use |
|---|---:|---|
| `R/CLA-645_scripts/e645.jsonl` | 32,356 | Tracker legs with first and last pre-tip quote, raw model `mp1`, tip, outcome |
| `R/CLA-653_scripts/n653.jsonl` | 15,312 | NBA news ages `age_news_s` (FRESH60 source; ESPN events cover Dec 3–21 only) |
| `R/CLA-689_scripts/n689.jsonl` | 15,312 | NBA seen-clock news counts `nwsL`/`nwL` and injury-snapshot coverage `cov4h` (Dec 3–26) |
| `R/CLA-638_scripts/placed_drift.jsonl` | 2,614 | Placed legs: fill ask, last pre-tip mid, ticket id, placement lead |

## Files written

| File | What |
|---|---|
| `panel709.jsonl` | 8,685 clean 85–99c screen legs with v1 action (CLA-668 parity), v2 news state, rule class, *PROT series flag, Protas substring-trap flag |
| `lib709.jq` | One-line gate library (`gate709`). Paste inline before a program, because `jq -f` is refused |
| `fixtures_gate_v2.jsonl` | 18 unit fixtures with `want_action`, `want_class`, `want_flags` and `want_audit` |
| `shadow_cla709_dec03_26.jsonl` | 5,620-row replay written by `lib709.jq` (schema `cla709.linked_live_gate.v2`, plus `game`, `date`, `y`) |
| `a1_actions_v2.json` | Actions by floor (0.85, 0.90), rule class × action, and pass cells by half × sport |
| `a2_news_flags_weeks.json` | News-state cells, relabelled v1 QUIET legs, flags, weekly calibration, ask-only vs mid-floor admits |
| `a3_ticket_clv_alarm.json` | Ticket CLV classes and alarm vs rest on 178 placed tickets |
| `a4_dabble16.json` | 16-leg slip replay on 12 dates: screen-ask picks vs gate picks |
| `a5_wf_flags.json` | Walk-forward shrunken offsets for three flags |
| `cla709_gate.py`, `test_cla709_gate.py` | Python port and unittest suite (not executed) |
| `multiple_testing_ledger.jsonl` | 89 cells across 6 families |

## Programs

**P0 panel** (writes `panel709.jsonl`). Check: 8,685 rows; the v1 action counts on `ask_screen >= 0.90` are PASS 3,843, DROP_FLOOR_ON_MID 1,031, PASS_REPRICED 301, PASS_REQUOTED_NEWS 221, PASS_ALERT_HOLD 174, DROP_BOOK 44 and BLOCK_INPLAY 6, which is exact CLA-668 parity. Classes: PLAYER_NO_CEILING 5,268, UNPROT_YES_PROP 1,755, NCAAB 1,662. Substring-trap rows: 5.
```
cat R/CLA-653_scripts/n653.jsonl R/CLA-689_scripts/n689.jsonl R/CLA-645_scripts/e645.jsonl | jq -n -c 'def r4: . * 10000 | round / 10000; def clean($a; $b): ($a != null and $b != null and (($a - $b)|r4) <= 0.05 and $b >= 0.30); reduce inputs as $r ({A:{}, C:{}, L:[]}; if ($r|has("age_news_s")) then .A[$r.l] = {age:$r.age_news_s, nws:$r.nws, nw:$r.nw} elif ($r|has("cov4h")) then .C[$r.l] = {cov:$r.cov4h, s:$r.nwsL, o:$r.nwL} elif ($r|has("tip")) then .L += [$r] else . end) | .A as $A | .C as $C | .L[] | select(.y != null and .a0 != null and .b0 != null and .a1 != null and .b1 != null and .a0 >= 0.85 and .a0 <= 0.99 and clean(.a0; .b0)) | (.l|split(":")) as $lp | ($lp[0]|split("-")[0]) as $series | $lp[1] as $side | ((.a0 + .b0)/2) as $m0 | ((.a1 + .b1)/2 | r4) as $m1 | clean(.a1; .b1) as $ok1 | ($A[.l]) as $nz | ($C[.l]) as $cz | (if $nz == null then "NA" elif ($nz.age != null and 60 >= $nz.age) then "FRESH60" elif $nz.nws > 0 then "BETWEEN_SAME" elif $nz.nw > 0 then "BETWEEN_OPP" else "QUIET" end) as $news1 | (if .s != "nba" or $cz == null or $cz.cov == 0 then "NOT_EVALUATED" elif ($nz != null and $nz.age != null and 60 >= $nz.age) then "FRESH60" elif $cz.s > 0 then "BETWEEN_SAME" elif $cz.o > 0 then "BETWEEN_OPP" else "QUIET" end) as $news2 | (if .mp1 == null then null else ((.mp1 - $m1)|r4) end) as $gap | ($gap != null and ($gap >= 0.10 or (0 - 0.10) >= $gap)) as $alert | (($m1 - .a0)|r4) as $clv | (.t1 >= .tip) as $live | (.mk|startswith("player_")) as $prop | ($series|endswith("PROT")) as $prot | (if .s == "ncaab" then "NCAAB_RESEARCH_ONLY" elif $prop and $side == "yes" and ($prot|not) then "UNPROT_YES_PROP" elif $prop and $side == "yes" and 0.96 > $m1 then "PROT_YES_SUB96" elif $prop and $side == "yes" then "PROT_YES_96" elif $prop then "PLAYER_NO_CEILING" else "GAME_LINE" end) as $cls | (if .a0 < 0.90 then null elif $live then "BLOCK_INPLAY" elif ($ok1|not) then "DROP_BOOK" elif 0.90 > $m1 then "DROP_FLOOR_ON_MID" elif $alert then "PASS_ALERT_HOLD" elif $news1 == "FRESH60" then "PASS_REQUOTED_NEWS" elif (0 - 0.0299) >= $clv then "PASS_REPRICED" else "PASS" end) as $v1 | {schema:"cla709.linked_live_gate.v2", leg:.l, series:$series, sport:.s, market:.mk, side:$side, game:.g, date:.d, tip_ts:.tip, t_screen:.t0, t_last:.t1, n_quotes:.n, ask_screen:.a0, bid_screen:.b0, ask_last:.a1, bid_last:.b1, clean_last:$ok1, mid_screen:$m0, mid_last:$m1, clv_c:($clv*100|r4), model_p_last:.mp1, model_gap:$gap, model_alert:$alert, news_v1:$news1, news_state:$news2, in_play:$live, is_prot_series:$prot, prot_substring_trap:((.l|test("PROT")) and ($prot|not)), rule_class:$cls, v1_action:$v1, y:.y}' > S/panel709.jsonl
```

**Unit tests** (expect 18 rows with `ok: true`):
```
jq -c '<paste lib709.jq> . as $in | gate709 as $o | {id:$in.id, ok:(($o.action == $in.want_action) and ($in.want_class == null or $in.want_class == $o.rule_class) and ($in.want_flags == null or (($in.want_flags|sort) == ($o.flags|sort))) and ($in.want_audit == null or $in.want_audit == $o.audit_verdict)), got:$o.action, cls:$o.rule_class, flags:$o.flags, audit:$o.audit_verdict}' S/fixtures_gate_v2.jsonl
```

**Replay** (writes `shadow_cla709_dec03_26.jsonl`). Check: 5,620 rows; PASS 2,665, BLOCK_RULE 1,874, DROP_FLOOR_ON_MID 1,031, DROP_BOOK 44, BLOCK_INPLAY 6; audit HOLD 47; PASS hit 93.4 vs p_leg 93.4.
```
jq -c 'select(.ask_screen >= 0.90) | {id:.leg, ticker:(.leg|split(":")[0]), side, sport, market, ask_screen, bid_screen, ask_last, bid_last, quote_age_min:0, now_ts:.t_last, tip_ts, model_p_raw:.model_p_last, news_state, sharp_age_min:null, mid_moves_10m:null, floor:0.90, rules_secondary_protected:null, game, date, y} | . as $in | (<paste lib709.jq> gate709) + {game:$in.game, date:$in.date, y:$in.y}' S/panel709.jsonl > S/shadow_cla709_dec03_26.jsonl
```

**A1 actions** (`a1_actions_v2.json`): `act($F)` = null if the screen ask is below F; otherwise BLOCK_INPLAY, then DROP_BOOK, then DROP_FLOOR_ON_MID (mid below F), then BLOCK_RULE (NCAAB, UNPROT_YES_PROP, PROT_YES_SUB96), else PASS. The cell has n, games, hit, mean screen ask, mean mid, residuals against both, a game-clustered SE of y − mid (with a G/(G−1) correction) and Brier at the ask and at the mid. Grouped by action, by rule × action and by half × sport for PASS. Check at F 0.90: PASS n 2,665, r_p −0.0 (SE 0.5), Brier 0.06168 at the ask and 0.06139 at the mid.

**A2 news/flags/weeks** (`a2_news_flags_weeks.json`): eligible = PLAYER_NO_CEILING, pregame, clean last book; pass = ask_screen and mid_last ≥ 0.90. Check: BETWEEN_SAME n 140, r_p −3.3 (SE 2.3); ALERT_HOLD n 47, r_p −7.2 (SE 5.0); W1 −1.7, W2 −0.3, W3 +0.8; ask-only admits at 0.90: n 340, hit 90.3, mid 89.2.

**A3 tickets** (`a3_ticket_clv_alarm.json`): group `placed_drift` by ticket. Fields: mean CLV = mean(mid_last − a); ip = legs with lead ≤ 0; xa = misses − Σ(1 − a); xm = misses − Σ(1 − mid_last); allhit over joined legs; Π a and Π mid. The alarm fires on any in-play leg or a mean CLV of −3c or worse. In the JSON, `clv_c` is printed ×10: divide by 10 to get cents. Survival z = (actual − Σ Π) / sqrt(Σ Π(1 − Π)). Check: alarm 38 tickets, all-hit 10, Σ Π a 13.86 (z −1.73), Σ Π mid 9.99 (z 0.01); rest 140, 55 vs 50.13 vs 48.39.

**A4 Dabble 16** (`a4_dabble16.json`): per date, non-NCAAB, pregame. Greedy top 16, one leg per game+player key (`split("-")[1:3]`) and at most 2 per game. S ranks by screen ask (≥ 0.85); G ranks by clean last mid (≥ 0.85). Uses `def pick(f)`, not `pick($key)`, because a `$` parameter is evaluated against the array. Check: 12 dates; S 182 hits, 6 perfect (8.60 expected at asks, 6.09 at mids); G 183 hits, 5 perfect (6.78 at mids).

**A5 walk-forward** (`a5_wf_flags.json`): A2 pass set, test dates from Dec 10. The flag offset is the mean of (y − mid) on earlier flagged legs, shrunk by n/(n+k), clipped to [0.005, 0.995]. Check: same-team news k100 dBrier −1.3e-5 (SE 5.5e-5); alert k100 −1.2e-5 (SE 4.5e-5); alert k0 +1.31e-4.

## jq traps met here
- `test("PROT")` on the full ticker flags NHL players named Protas (`WSHAPROTAS21`, `WSHIPROTAS62`) as protected. Read *PROT from the series segment: `split("-")[0] | endswith("PROT")`. The tracker extract holds **no** real *PROT legs.
- In `X | add / (map(...) | length)`, the right side also runs on the input of `add`, so bind `$F` first (A5 first draft error).
- `def pick($key)` with `sort_by(0 - $key)` fails ("Cannot index array"); use `def pick(f)`.
