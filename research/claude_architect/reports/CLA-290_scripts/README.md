# CLA-290 scripts: harvest top-discoveries rules prototype (shadow only)

Written 2026-12-27 by Claude Architect Worker 8. Report: `../cla-290_implementation_prototype_2_top_actionable_discoveries_across.md`.

**The jq stages were executed; the Python was NOT.** The parallel runner refused `python3`, so `cla290_harvest_rules.py` and `test_cla290_harvest_rules.py` have never run. They were desk-checked against the jq outputs. The first commands to run, from this folder, once Python is allowed:

```
python3 -m unittest test_cla290_harvest_rules -v
python3 cla290_harvest_rules.py --selftest            # must print "selftest ok"
python3 cla290_harvest_rules.py --legs ../CLA-188_scripts/dv_rows.jsonl --out /tmp/cla290_shadow.jsonl
```

No database was opened, no Dec 27 result was read, no order or RFQ was sent, and no production file was edited. Every shadow row carries `stake_usd` 0 and `acted_on` false.

## Files

| File | Rows | What it is |
|---|---:|---|
| `legs_shadow.jsonl` | 22,573 | Stage A output on `CLA-188_scripts/dv_rows.jsonl` (schema `cla290.leg_shadow.v1`, includes `p_fair`) |
| `wf_rows.jsonl` | 14,299 | Stage B output: forward rows Dec 10–26 with the as-of band haircut `hb`, `p_wf`, `p_min`, `p_ask1` |
| `out_stage_b.json` | 1 | Stage B2 anchor scores (all, 90c+, by sport, Dec 26, props YES/NO, game legs) |
| `combo_px.jsonl` | 79 | Stage D0: December combo fills (`mve`, `fill_yes_price`, `contracts`, `stake_allin`) from `data/real_kalshi_combos.jsonl` |
| `out_stage_d.json` | 1 | Stage D ticket audit on `research/loss_autopsy/legs_all.jsonl` (ticket-leg rows, not deduplicated) |
| `out_stage_d2.json` | 1 | Stage D2 value per dollar on the 79 priced tickets |
| `out_stage_d_dedup.jsonl` | 5 | Stage D3 placed-leg calibration by class, deduplicated by ticker and side |
| `out_stage_e_dabble.json` | 1 | Stage E 16-leg ranking replay |
| `stage_a_leg_shadow.jq` | 1 line | Leg feature builder |
| `stage_b_wf_haircut.jq` | 1 line | Walk-forward ask-band haircut map (`jq -s`) |
| `stage_b2_score_anchors.jq` | 1 line | Hit, bias, Brier and paired Brier difference with date-clustered SE |
| `stage_b3_cal_selected.jq` | 1 line | Same scores on legs selected by `cal_p ≥ 0.90` |
| `stage_c_selection_audit.jq` | 1 line | CLA-200 P5 selection audit (parity run) |
| `stage_d0_combo_px.jq` | 1 line | Fill extract (`jq -c`, then `jq -s -c 'unique_by(.t) \| .[]'`) |
| `stage_d_ticket_audit.jq` | 1 line | Ticket audit by anchor and size |
| `stage_d2_ticket_value.jq` | 1 line | Join of fills and ticket legs; value per $ |
| `stage_d3_dedup_class.jq` | 1 line | Deduplicated placed-leg calibration by class |
| `stage_d4_s3_prot.jq` | 1 line | S3 cell and `*PROT` YES bands, deduplicated |
| `stage_e_dabble16.jq` | 1 line | 16-leg picker replay: rank by mid, by cal_p, by edge |
| `fixtures_in.jsonl` | 25 | 19 real `dv_rows` rows (`fx_real.jsonl`: every series, both sides, wide quotes, S3, 96c+) + 6 synthetic (`fx_synth.jsonl`: PROT YES 93c tight, PROT REB YES 97c, PROT AST YES ask-only 95c, standard PTS ask-only, NO with null cal_p, soccer) |
| `fixtures_expected.jsonl` | 25 | `stage_a_leg_shadow.jq` run inline on `fixtures_in.jsonl` (the parity reference) |
| `fx_ticket_legs.jsonl`, `fixtures_ticket.json` | 3 legs | Ticket fixture: PROT YES ask 0.93, standard REB YES 0.95 (no PROT → violation), NHL NO ceiling 0.90, all ask-only; fill price $0.70, 10 contracts, stake $7.35. Expected values computed by an inline jq run |
| `fixtures_dabble.json` | 21 candidates | Player P00 has two rungs; game G1 has 5 candidates. Expected 16 picks computed by running Stage E `pick()` inline |
| `cla290_harvest_rules.py` | — | Standard-library port: `leg_shadow`, `shadow_record`, `asof_haircut_map`, `score`, `paired_brier_diff`, `selection_audit`, `selection_audit_pass`, `ticket_audit`, `dabble_pool`, `dabble16`, CLI. Not executed |
| `test_cla290_harvest_rules.py` | — | unittest: fixture parity (1e-9), PROT haircut cases, ask-only and wide anchors, null-width quirk, soccer scope, NCAAB and NO-ceiling live flags, rounding, Stage B as-of map, scoring, selection audit known answer and gate, ticket fixture, `p_fair` not `p_price`, Dabble exactly 16, ValueError at 15, capped player skipped. Not executed |

## Run commands (jq)

`jq -f` is refused in the runner, so paste each file body inline. Run from the repo root with `S=research/claude_architect/reports/CLA-290_scripts` and `R=research/claude_architect/reports` (write the paths out in full; `$S` itself is refused).

```
jq -c '<stage_a_leg_shadow.jq>' R/CLA-188_scripts/dv_rows.jsonl > S/legs_shadow.jsonl
jq -s -c '<stage_b_wf_haircut.jq>' R/CLA-188_scripts/dv_rows.jsonl > S/wf_rows.jsonl
jq -s -c '<stage_b2_score_anchors.jq>' S/wf_rows.jsonl > S/out_stage_b.json
jq -s -c '<stage_b3_cal_selected.jq>' S/wf_rows.jsonl
jq -s -c '<stage_c_selection_audit.jq>' R/CLA-188_scripts/dv_rows.jsonl
jq -c '<stage_d0_combo_px.jq>' data/real_kalshi_combos.jsonl | jq -s -c 'unique_by(.t) | .[]' > S/combo_px.jsonl
jq -s -c '<stage_d_ticket_audit.jq>' research/loss_autopsy/legs_all.jsonl > S/out_stage_d.json
cat S/combo_px.jsonl research/loss_autopsy/legs_all.jsonl | jq -s -c '<stage_d2_ticket_value.jq>' > S/out_stage_d2.json
jq -s -c '<stage_d3_dedup_class.jq>' research/loss_autopsy/legs_all.jsonl > S/out_stage_d_dedup.jsonl
jq -s -c '<stage_d4_s3_prot.jq>' research/loss_autopsy/legs_all.jsonl
jq -s -c '<stage_e_dabble16.jq>' S/legs_shadow.jsonl > S/out_stage_e_dabble.json
jq -c '<stage_a_leg_shadow.jq>' S/fixtures_in.jsonl > S/fixtures_expected.jsonl
```

## Rules encoded in Stage A (`cla290.leg_shadow.v1`)

- `tight` = width under 5c and a bid present. `anchor` = mid when tight, else ask − 1c, else null (`anchor_src` mid / ask_minus_1c / none).
- `p_rank` = anchor (ranking key for every builder).
- `p_fair` = anchor − 6c when the series is `*PROT`, the side is YES and the anchor is under 96c; else the anchor. **This is the leg probability for ticket math, Dabble ranking and audits.**
- `p_price` = min(cal_p, anchor) with the same haircut. Logged only: on ask-selected 90c+ legs it loses to the mid by 20.2 Brier ×10⁻⁴ (Stage B).
- `leg_class`: player prop YES → `prot_floor`; player prop NO → `no_ceiling`; else `tail_total`, `alt_spread`, `game_line` by series name.
- `placement_series`: a standard YES player prop is placed on its `*PROT` twin (series + `PROT`).
- `s3_cell`: NBA points or assists YES (standard or PROT), ask 0.90–0.96, tight.
- `scope_ok`: core six sports. `live_ok`: core six minus NCAAB, and never a player NO leg.
- `ask_haircut_pp` = (ask − mid) in points, rounded to 0.1 (jq round, half away from zero).

## Golden values

| Check | Value |
|---|---|
| Stage A rows / tight | 22,573 / 20,226 |
| Stage A classes | alt_spread 4,962, game_line 240, no_ceiling 8,483, prot_floor 3,375, tail_total 5,513 |
| Stage A S3 cell | 431 (403 Dec 3–25 + 28 Dec 26, matches CLA-200) |
| Stage A ask − mid, tight 90c+ | 1.037 points on 10,869 legs |
| Stage A mean `p_fair`, tight 90c+ | **0.931379** on 10,869 legs (equal to the mean mid 0.931379: `dv_rows` has no `*PROT` series, so no haircut fires; hit rate 0.933665; mean `p_price` 0.912839) |
| Stage B forward rows | 14,299 (Dec 10–26) |
| Stage B at 90c+ (7,652 legs) Brier | ask 0.0596, ask − 1c 0.0596, as-of band 0.0597, mid 0.0596, cal_p 0.0618, min(cal_p, mid) 0.0616 |
| Stage B paired Brier ×10⁻⁴ vs mid, 90c+ | as-of band +1.00 (SE 0.39); ask − 1c +0.25 (0.28); min(cal_p, mid) +20.21 (4.49) |
| Stage B3 cal_p ≥ 0.90, min − mid ×10⁻⁴ | all +1.59 (0.79); NBA −0.05 (0.17); NCAAB +3.43 (1.59) |
| Stage C (parity with CLA-200) | 15 folds; prior +4.4 / −5.5; top −0.8 (1.9) n 669; bottom +0.9 (0.8) n 788; all −0.8 (0.2) n 14,299 |
| Stage D tickets | 215 graded; 1 with every leg hit; expected 6.93 (asks), 5.91 (ask − 1c), 5.47 (`p_fair`) |
| Stage D2 priced tickets | 79; stake $87.62; fair value $42.44; at asks $57.49; returned $1.89; median price / product of asks 1.503; median value per $ 0.454 (≤8 legs 0.921, 9–20 0.556, 21–50 0.400, >50 0.247) |
| Stage D3 PROT_YES (deduplicated) | 512 legs, hit 83.0; vs ask − 1c −4.3 (SE 1.5); vs `p_fair` +1.4 (1.2) |
| Stage D4 PROT YES 90–96c | 204 legs, hit 84.8 against ask 92.3 |
| Stage D4 S3 | PROT 70 legs, 80.0 against 92.2; standard 102 legs, 86.3 against 91.6 |
| Stage E (15 slates) | by mid 230 of 240 hits (7 perfect slips); by cal_p 229 (5); by edge 208 (1) |
| Fixture ticket | p_ticket_fair 0.719476; breakeven multiplier 1.38990; value per $ 0.97888; expected misses 0.31; 1 PROT violation; 1 NO ceiling |

## jq quirks the port reproduces (and possible defects)

1. `null < 5` is true in jq, so a row with a bid and a null width is treated as tight and anchored at its (possibly null) mid. No `dv_rows` row has a null width, so no number above is affected; the port mirrors it for parity (`test_null_width_with_bid_is_tight_like_jq`). Production code should require a width.
2. A wide quote (5c+) is anchored at ask − 1c, not dropped. CLA-125 showed wide quotes overstate hit rates; Stage B validated ask − 1c only on tight quotes. Consider `anchor = null` for wide quotes before promotion.
3. `[.sp] | inside([...])` is a substring test in jq (`"nb"` would pass). The port uses exact membership; they differ only on non-standard sport codes.
4. jq `round` is half away from zero; the port uses `jround`, not Python `round`.
5. The Stage D stages use ask − 1c for every placed leg because `legs_all.jsonl` has no bid.
