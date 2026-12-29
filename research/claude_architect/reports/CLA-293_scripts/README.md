# CLA-293 scripts: linked GitHub repositories, selection-audit prototype

Research and shadow only. Nothing here places orders, sends or accepts RFQs, loads credentials, opens a database, or edits production code. No Dec 27 result was opened: the Dec 27 file holds ungraded candidate legs only.

**What ran.** Only `jq` ran in this session; every `python3` form was refused. All stage outputs and all fixture expected outputs are real `jq` outputs. The Python port `cla293_repo_selection_audit.py` and `test_cla293_repo_selection_audit.py` were written by desk-check against the `.jq` files and have **not been executed**.

**What it reproduces.** s1 to s3 reproduce CLA-203's Python results exactly (6,702 test legs; hindsight 1,300 legs at +2.21 pp, SE 0.75; walk-forward 641 at −1.00, SE 1.05; agreement set 4,912 at +0.35 vs mid). The null simulation uses a different random generator and lands at +2.01 / +2.68 against CLA-203's +1.98 / +2.63.

## Stage order

Run from the repo root. A saved `.jq` file cannot be run with `jq -f` in this runner, so paste its body inline as a single-quoted one-line program. Each saved file is the program text used for both the production run and the fixture run.

| Stage | Program | Command shape | Inputs | Output | Rows |
|---|---|---|---|---|---|
| s1 | `s1_wf_legs.jq` | `jq -s -c '<prog>' base > out` | `CLA-186_scripts/base.jsonl` (26,977 tracked legs, Dec 3–26) | `s1_wf_legs.jsonl` | 9,974 (ask 0.90+, width ≤ 5c; 6,702 test) |
| s2 | `s2_audit_tracked.jq` | `jq -s -c '<prog>' s1 > out` | `s1_wf_legs.jsonl` | `s2_audit_tracked.json` | 1 object |
| s3 | `s3_null_sim.jq` | `jq -s -c '<prog>' s1 > out` (background, about a minute) | `s1_wf_legs.jsonl` | `s3_null_sim.json` | 1 object |
| s4 | `s4_dup_placed.jq` | `jq -s -c '<prog>' tickets > out` | `CLA-277_scripts/ticket_inputs_replay.jsonl` (339 tickets, Oct 21–Dec 26) | `s4_dup_placed.json` | 1 object |
| s5 | `s5_shadow_writer.jq` | `cat s1 cands \| jq -c -n '<prog>' > out` | `s1_wf_legs.jsonl`, `CLA-276_scripts/shadow_legs_2026-12-27.jsonl` | `shadow_legs_2026-12-27.jsonl` | 1,310 |
| s6 | `s6_wave_dup_replay.jq` | `jq -s -c '<prog>' tickets > out` | ticket replay | `s6_wave_dup_replay.json` | 1 object (42 slates) |
| s7 | `s7_wave_dup_audit.jq` | `jq -s -c '<prog>' tickets > out` | ticket replay (or any proposed wave in the same shape) | `s7_wave_dup_audit.jsonl` | 42 waves (19 flagged) |

Other files: `rule_certificates.json` (schema `cla293.rule_cert.v1`, R1/R2/R3 all FAIL), `multiple_testing_ledger.jsonl` (10 tested versions).

## Fields

**s1 per tracked leg:** `bin` = `sport|family|side|ask band`, bands `90.0-92.4` (< 0.925), `92.5-94.9` (< 0.95), `95.0-97.4` (< 0.975), `97.5+`. `train` = date within the first 7 dates of the width-filtered panel. `rec_n`, `rec_gap` = bin count and mean (hit − ask) over strictly earlier dates. `lk_n`, `lk_gap` = the same including the leg's own date (the leak control). `r1` = `rec_n ≥ 50 and rec_gap > 0.01`. `r3` = `rec_n ≥ 50 and rec_gap < −0.01`. `r2` = `c ≠ null and c ≥ 0.90 and m ≥ 0.90`. `r1_leak` = r1 on the leak record. Width filter: `a − m ≤ 0.0251` (5c full width).

**cl() summary:** `n`, `hit` (%), `price` (mean of ask or mid, %), `gap_pp` = 100 × mean(y − price), `se_pp` = date-clustered CR1: with cluster sums `s_k = Σ(y − p) − mu × n_k`, `se = sqrt(Σ s_k²) / N × sqrt(K / (K − 1))`, null for one cluster. Every value is rounded to 2 dp with jq `round`.

**s4:** ticket-leg rows `{d: slate, t, leg, sp, cls, a, y}`; unique legs collapse rows by exact `slate + leg id` (first row kept, `nt` = ticket count). The bin uses `sport|cls|ask band`, 30+ earlier rows, gap > +1 pp. Test = slates after `2026-11-05`. `diff` = selected minus rest gap, SE = sqrt(se1² + se2²) (ignores same-date covariance), `z` from the rounded values. It errors if either side is empty or has one date.

**s5 shadow leg (`cla293.repo_audit.leg.v1`):** `shadow_only: true`, `selection_effect: "none"`, `tight_quote` = `width_c ≤ 5` (null width counts as wide), `p_leg` = mid on a tight quote else null, `bin` (null below 0.90 ask), `bin_prior_n`, `bin_prior_hit` (4 dp), `bin_prior_gap_ask_pp`, `R1_POS_RECORD`, `R3_NEG_RECORD`, `R2_MODEL_MID_AGREE` (not gated on width), `rule_cert` (all `FAIL`), `NEEDS_PROT_TWIN` (standard YES player prop: swap to its `*PROT` twin before any Kalshi ticket), `PROT_FLOOR_OK` (`PROT_YES` only: ask ≥ 0.96), `LIVE_EXCLUDED_SPORT` (anything outside nba/nfl/nhl/ncaaf/mlb, so NCAAB stays research only). State is every s1 row dated before 2026-12-27.

**s7 wave row (`cla293.wave_dup.v1`):** one per wave (wave = slate). `n_tickets`, `stake_usd_total`, `legs_unique`, `legs_rows`, `top_leg_id` / `top_leg_nt` / `top_leg_share` / `top_leg_stake_usd`, `share_rows_on_shared_legs` (rows whose leg is on 2+ tickets), `max_same_player_nt` (distinct tickets holding any rung of one player key), `p_wave_all_lose_given_top_miss` (= `top_leg_share`: the share of the wave that dies if that one leg misses), `DUP_CONCENTRATION` = `n_tickets ≥ 4 and top_leg_share ≥ 0.50` (unrounded share). Player key: ticker part before `:` with a trailing `-<number>` rung removed, e.g. `KXNBAPTS-26NOV10DALSAC-DALLDONCIC77-30:no` → `KXNBAPTS-26NOV10DALSAC-DALLDONCIC77`. It keeps the series prefix, so it groups rungs of one player within one stat family, not across families; tickers without a numeric rung (`…-T180`) give null and are skipped.

## Fixtures (tests/)

| File | Rows | Exercises |
|---|---|---|
| `fx_s1_in.jsonl` → `fx_s1_expected.jsonl` | 40 → 24 | width 0.025 kept, 0.03 dropped, ask 0.899 dropped, null mid dropped, bands at 0.9249/0.95/0.975, null `c`, first-7-dates train flag. The 0.925 edge rows all carry width 0.03 and are dropped, so that edge is covered by the unit test on `band` |
| `fx_s1_big_in.jsonl` → `fx_s1_big_expected.jsonl` | 540 → 540 | 9 dates × 2 bins × 30 legs: bin A +1.33 pp (R1 fires from date 3, the leak variant from date 2), bin B −6 pp (R3 fires) |
| `fx_s2_expected.json` | 1 | s2 on the big fixture (2 test dates; split halves of one date each give null SE) |
| `fx_s3_expected.json` | 1 | s3 on the big fixture with **20 draws** (`range(0; 20)`, p95 index 19, share over 20), plus `gaps_raw` and `final_state`; the port takes `draws` and `raw=True` |
| `fx_s4_in.jsonl` → `fx_s4_expected.json`, `fx_s6_expected.json`, `fx_s7_expected.jsonl` | 6 tickets, 3 slates | a 60-leg training ticket on 2026-11-01 so a bin reaches 30 earlier legs; one leg id on 3 tickets (collapses to one unique leg, `nt` 3); two rungs of one player; an NCAAB `-T180` ticker; a winning ticket; ties for the top leg |
| `fx_s5_in.jsonl` → `fx_s5_expected.jsonl` | 9 → 9 | width 5 / 6 / null, ask 0.89 / 0.90, `PROT_YES` at 0.95 and 0.96, YES_PROP, NCAAB, null `cal_p`, null ask; state from the big fixture |

## How to run

```bash
# jq stages: paste each .jq body inline (see the table).
# When Python is allowed:
python3 -I -m unittest /workspace/master-betting/research/claude_architect/reports/CLA-293_scripts/test_cla293_repo_selection_audit.py
python3 -I /workspace/master-betting/research/claude_architect/reports/CLA-293_scripts/cla293_repo_selection_audit.py s7 \
  /workspace/master-betting/research/claude_architect/reports/CLA-277_scripts/ticket_inputs_replay.jsonl
```

Subcommands: `s1 tracked`, `s2 s1_rows`, `s3 s1_rows [--draws --seed --raw]`, `s4 tickets [--train-cutoff]`, `s5 s1_rows candidates [--asof]`, `s6 tickets`, `s7 tickets [--warn-min-tickets 4 --warn-share 0.50]`. `selection_audit(rule_id, unique_rows, sel_key, hindsight_gap_pp, null_p95_pp)` returns a `cla293.rule_cert.v1` certificate: PASS only if selected minus rest ≥ +1.5 pp vs the mid at z ≥ 2.5, ≥ 30 dates, ≥ 1,000 unique legs, positive in both date halves, and the hindsight gap above the null p95. Unlike the jq `diff`, it returns z = null and FAIL instead of raising on a zero or missing SE.

## jq semantics the port mirrors

- `round` is C `round`, half away from zero (probe: 2.5 → 3, −2.5 → −3, 12.5 → 13).
- `max_by` returns the **last** maximal element on ties; `min_by` returns the first (probe: `[{k:a,v:2},{k:b,v:2},{k:c,v:1}] | max_by(.v)` → `b`). In s6 and s7 the candidates are sorted leg ids (`unique_by` / `unique`), so the top leg on a tie is the alphabetically last leg id.
- `unique_by(.leg)` keeps the first element of each key and returns keys in sorted order.
- `group_by` is a stable sort by key; `add` is a left fold, and `add` of an empty array is null (s4 `miss_rows`, s6 `tickets_lost_with_top_when_share_ge_half`).
- `[] | last` is null, and every string sorts above null, so `.d <= null` is false and `.d > null` is true (s2 split halves on a panel with one test date).
- LCG: `x ← (1664525x + 1013904223) mod 2^32`, computed in doubles as `x − floor(x / 2^32) × 2^32` (exact below 2^53); `u = x / 2^32`; outcome 1 if `u < mid`. Seed 203 gives 1351802798, 2969674549, 3501742864. Bins are visited in sorted bin order, legs within a bin in input order.
- jq prints input number literals unchanged (`0.90`), so compare parsed values, not text.

## Traps met here

- `X / $N as $tg | body` parses as `X / ($N as $tg | body)`; parenthesise: `((X) / $N) as $tg`.
- Inside `.c[] | …`, a nested `[…] | index([.sport])` reads `.sport` from the array; bind `.sport as $sp` first.
- `[203 | recurse(f)] | .[0:4]` never ends (an infinite stream collected into an array) and was killed; use `[limit(4; 203 | recurse(f))]`.
- A jq regex with a trailing `$` anchor inside a single-quoted program was accepted (s7).
