# CLA-302 scripts: follow-through on CLA-266 (marginal effect of adding one leg)

Report: `../cla-302_implementation_prototype_follow_through_on_report_cla_266_im.md`

## What ran and what did not

- **Ran (2026-12-27, 2:19–2:45 PM PT, repo root):** every `.jq` file here, pasted as a single-line inline `jq` program. They are the reference implementation and produced every `.jsonl` / `.json` output in this folder.
- **Did not run:** `cla302_followthrough.py`, `test_cla302_followthrough.py`, `cla302_marginal_leg.py`, `test_cla302_marginal_leg.py`. The research runner refuses `python3`. They were written against the `jq` outputs. First step on a machine with Python:

  ```
  cd research/claude_architect/reports/CLA-302_scripts
  python3 -I test_cla302_followthrough.py -v
  python3 -I test_cla302_marginal_leg.py -v
  ```

- `core_v2.jq` is 11.3 KB, above the runner's single-command size cap. It was executed as two halves with identical definitions (first half: `legs`, `rung_plan`, `maxbase`, `fday`, `dabble`; second half: `ticket`, `ticket_big_f`, `rung_pair`, `price_forward`) and the two objects were merged with `jq -s -c '.[0] + .[1]'` into `tests/vectors_v2.json`. The saved file is the union; it has not been run as one command.

Nothing here opens a database, the network, or an order or RFQ endpoint. **No game result dated 2026-12-27 or later is read.** From the Dec 27 receipts only pre-bet placement fields are projected (`stage_e_extract_tickets.jq`).

## Files

| File | Rows | Content |
|---|---|---|
| `stage_e_extract_tickets.jq` → `stage_e_d27_tickets.jsonl` | 23 | Pre-bet fields of the 23 Dec 27 receipts: tag, time, stake, fee, contracts, posted and fill multiple, `P` = 1 / fill multiple, legs with ask and bid |
| `stage_e_price_forward.jq` → `stage_e_price_forward.jsonl` | 23 | `cla302.price_forward.v1`: log price error of the full-credit rule, the pre-registered floor ($0.001525), the same-day shrunk floor, the CLA-297 constant and a product-of-mids variant. The program also prints a summary object |
| `stage_e_rung_pairs.jq` → `stage_e_rung_pairs.jsonl` | 18 | `cla302.rung_pair.v1`: adjacent rungs of each ticket family: legs added and dropped, posted and paid multiples, realised credit, survival of the added legs at mids |
| `stage_e_scope_floor_d27.jq` | | One-sport / multi-sport floor variants on Dec 27 (post-hoc) |
| `twin_quotes.jq` → `twin_quotes_d27.jsonl` | 384 | Standard-series YES quotes from tracker slots 12:00 and 13:00 (logged 12:14:40 and 13:07:23) |
| `stage_f_loo.jq`, `stage_f_label_v2.jq` → `stage_f_d27_loo.jsonl` | 1,689 | `cla302.marginal_loo.v2`: leave-one-out record per ticket-leg, with `label` (v1) and `label_v2` |
| `stage_f_ticket_audit.jq` → `stage_f_d27_ticket_audit.jsonl` | 23 | `cla302.ticket_audit.v1`: one pre-bet audit row per ticket |
| `stage_g_pool_feed.jq` → `stage_g_pool_feed_20261227T1411.jsonl` | 426 | `cla302.leg_feed.v2`: pre-game legs of the 2:11 PM prewarm pool, with protected quotes |
| `stage_h_size_composition.jq` | | Hit rate of legs used only on 1,000x+ tickets, on both sizes, only on smaller tickets (`CLA-175_scripts/tl.jsonl`, through Dec 26) |
| `wf_floor_scope.jq`, `wf_floor_yes_share.jq` | | Walk-forward floor split by sport scope and by YES-leg share (`CLA-079_scripts/obs.jsonl`, through Dec 26) |
| `wf_rung_reach.jq` | | Rung-reachability verdict, walk-forward on historical fills with a target, then on Dec 27 |
| `cmp_regional_fit.jq` | | Four-region price curve refit through Dec 26, scored on Dec 27 |
| `prot_own_mid_panel.jq`, `prot_own_vs_twin.jq` | | Ask against own mid on the CLA-297 graded panel (Dec 25–26); protected own mid against twin mid on Dec 27 quotes |
| `core_v2.jq` → `tests/vectors_v2.json` | | Reference `legf2`, `maxbase`, `rung_plan`, `fday`, `loo`, `ticket_audit`, `rung_pair`, `pforward`, `dabble_slip_audit`; 20 leg cases, 2 rung plans, 3 max-base, 3 floor, 4 Dabble, 2 ticket, 1 rung-pair and 1 price-forward case |
| `cla302_followthrough.py` | | Python port of `core_v2.jq` and of stages E, F, G. Not executed |
| `test_cla302_followthrough.py` | | `unittest`: vector tests plus five disk-parity tests. Not executed |
| `cla302_marginal_leg.py`, `test_cla302_marginal_leg.py`, `desk_check_cla266_port.md` | | Corrected copy of the CLA-266 port and its desk check (separate job) |
| `multiple_testing_ledger.jsonl` | 14 | Every variant tested in this brief |

md5: `stage_e_d27_tickets.jsonl` `4fb467383dac41f346bdc42609717372`; `stage_f_d27_loo.jsonl` `e4bcef7cceb7e66d47a9f7a2931756ff`; `stage_g_pool_feed_20261227T1411.jsonl` `f53cc215270b2989959df0d18e90fef5`.

## Invocation

`S` = `research/claude_architect/reports/CLA-302_scripts`, `R` = `research/claude_architect/reports`. Each `.jq` file is one line with no comments and no apostrophes. Where `jq -f` is refused, paste the body between single quotes.

```
cat data/real_bets/2026-12-27_D27_*.json | jq -c -f S/stage_e_extract_tickets.jq > S/stage_e_d27_tickets.jsonl
jq -s -c -f S/stage_e_price_forward.jq S/stage_e_d27_tickets.jsonl      # 23 rows, then one summary object
jq -s -c -f S/stage_e_rung_pairs.jq S/stage_e_d27_tickets.jsonl > S/stage_e_rung_pairs.jsonl
jq -s -c -f S/stage_e_scope_floor_d27.jq S/stage_e_d27_tickets.jsonl
grep -h -E '"slot":"2026-12-27T1[23]:00-08:00"' research/forward_tracker/log.jsonl | jq -c -f S/twin_quotes.jq > S/twin_quotes_d27.jsonl
jq -s -c -f S/stage_f_loo.jq S/stage_e_d27_tickets.jsonl S/twin_quotes_d27.jsonl > S/stage_f_d27_loo.jsonl
jq -c -f S/stage_f_label_v2.jq S/stage_f_d27_loo.jsonl                  # adds label_v2; write to a temp file, then move
jq -s -c -f S/stage_f_ticket_audit.jq S/stage_f_d27_loo.jsonl S/stage_e_d27_tickets.jsonl > S/stage_f_d27_ticket_audit.jsonl
jq -c -f S/stage_g_pool_feed.jq data/prewarm_pool/pool_20261227T1411.json > S/stage_g_pool_feed_20261227T1411.jsonl
jq -s -c -f S/stage_h_size_composition.jq R/CLA-175_scripts/tl.jsonl
jq -s -c -f S/wf_floor_scope.jq R/CLA-079_scripts/obs.jsonl
jq -s -c -f S/wf_floor_yes_share.jq R/CLA-079_scripts/obs.jsonl
jq -s -c -f S/wf_rung_reach.jq R/CLA-079_scripts/obs.jsonl S/stage_e_d27_tickets.jsonl
jq -s -c -f S/cmp_regional_fit.jq R/CLA-079_scripts/obs.jsonl S/stage_e_d27_tickets.jsonl
jq -s -c -f S/prot_own_mid_panel.jq R/CLA-297_scripts/graded_bidask_legs.jsonl
jq -s -c -f S/prot_own_vs_twin.jq S/stage_f_d27_loo.jsonl
jq -n -c -f S/core_v2.jq > S/tests/vectors_v2.json

python3 -I S/cla302_followthrough.py feed data/prewarm_pool/latest_pool.json
python3 -I S/cla302_followthrough.py audit S/stage_e_d27_tickets.jsonl S/twin_quotes_d27.jsonl
python3 -I S/cla302_followthrough.py plan 0.0019 50 100 250 500 1000
```

`stage_e_price_forward.jq` and `stage_e_rung_pairs.jq` carry a `schema` key that the first exploratory run did not; all other values are identical.

## Golden values

1. **Stage E tickets.** 23 tickets, 1,689 ticket-legs, $68.73 staked; every leg pre-game with a bid. Product of leg asks equals `1 / posted_mult` on all 23.
2. **Price forward (23 fills, mean absolute log error / bias).** Full credit 1.167. Floor $0.001525: 0.243 / +0.084. Same-day floor: 0.234 / +0.194. CLA-297 constant: 0.311. Product of mids plus floor: 0.437. Multi-sport protected tickets (15): 0.124 floor, 0.071 same-day. NBA-only tickets (8): 0.465 and 0.540. Under 300x posted (9): 0.186 rule, 0.124 floor. 300–3,000x (7): 0.684, 0.401. 3,000x and over (7): 2.911, 0.236. Median paid price minus product of asks: $0.00185 (protected families $0.00187, NBA-only $0.00074).
3. **Rung pairs (18).** Credit 50→100: 0.837, 0.827, 0.841. 100→250: 0.642, 0.609, 0.662 (protected), 0.978 (NBA NO), 0.527 (NBA YES). 250→500: 0.328, 0.503, 0.230, 1.056, 0.896. 500→1000: 0.000 (A, 526x to 526x), −0.071 (B, 625x to 526x), 0.049 (C90, 500x to 526x), 0.733, 0.465.
4. **Scope floor on Dec 27 (post-hoc).** Scope priors $0.001848 multi / $0.000829 one-sport: 0.147 all, 0.058 multi, 0.313 one.
5. **Stage F.** 1,689 rows on 23 tickets, 450 unique legs. `label`: `ADD_OK` 735, `PROT_TWIN_MISSING` 882, `PROT_TWIN_LT90` 40, `WIDE_QUOTE` 16, `ADD_INEFFICIENT` 9, `MAKER_CHECK` 7. `label_v2`: `ADD_OK` 1,363, `PROT_MID_LT90` 217, `ADD_INEFFICIENT` 46, `PROT_TWIN_LT90` 40, `WIDE_QUOTE` 16, `MAKER_CHECK` 7. `p_src`: mid 576, prot_mid 895, twin_mid 218. `SIZE_INEFFICIENT` 1,328; credit under 0.60: 1,234. By rung (50, 100, 250, 500, 1000): mean break-even 0.9122, 0.9303, 0.9555, 0.9828, 0.9948; mean credit 0.8947, 0.7879, 0.4920, 0.2031, 0.0616. First row: `D27_PROT_A_50X`, Anaheim spread NO, ask 0.88, credit 0.909, break-even 0.8903, `eff` 0.8344.
6. **Ticket audit.** 23 rows; expected misses 172.4 in total; stake-weighted `ev_per_usd` 0.212; mean absolute `ln_err` 0.234. `D27_PROT_A_50X`: posted 70, paid 58.8, `paid_hat` 63.2, `surv_p` 0.007781, `ev_per_usd` 0.4282. `D27_PROT_A_1000X`: posted 38,301, paid 526.3, `paid_hat` 517.0, `ev_per_usd` 0.0041.
7. **Stage G feed.** 426 pre-game legs (NBA 348, NFL 38, NHL 34, NCAAF 6); `PROT_YES` 335, `TAIL_NO` 64, `TOTAL_YES` 25, `TEAM_YES` 2. Labels: `ADD_OK` 327, `WIDE_QUOTE` 38, `PROT_MID_LT90` 38, `ADD_INEFFICIENT` 20, `MAKER_CHECK` 3. `ADD_OK`, ask 0.90+: 171 (109 protected); of those with ladder `eff` ≥ 0.60 at 20 / 100 / 250 / 500 / 1,000x: 169 / 153 / 64 / 0 / 0; median `max_base_posted_eff60` 228.6.
8. **Size composition (90c+, unique legs, through Dec 26).** `small_only` n 1,476, hit 0.9282, ask 0.9288. `both` n 416, hit 0.8990, ask 0.9293. `big_only` n 324, hit 0.8951, ask 0.9247. The `both` legs hit 0.8958 on 1,000x+ tickets and 0.8919 on smaller ones.
9. **Walk-forward floors (199 test rows).** Pooled 0.3506; scope split 0.3807 (one-sport rows 0.3836 to 0.2680, n 38; multi 0.3428 to 0.4073, n 161); YES-share split 0.3745.
10. **Rung reach (history, 175 fills with a target).** `OK` 78 fills, 51 reached 95% of target; `SIZE_INEFFICIENT` 56, 29; target above the cap 41, 9 (target 1,000: 38 fills, 7 reached, median paid / target 0.597). Dec 27: 13 of 13, 5 of 5, 2 of 5.
11. **Regional fit on Dec 27.** 0.305 all, 0.252 multi, 0.405 one; 0.494 at 3,000x and over.
12. **Protected own mid.** CLA-297 panel: 72 protected YES legs, hit 0.8472, ask 0.8692, own mid 0.8492; Brier 0.1288 (ask), 0.1279 (mid). Dec 27 quotes: 66 unique protected legs with a twin; own mid minus twin mid +0.24c, mean absolute 0.45c, 64 within 1c; LT90 by twin 11, by own mid 11, both 9.
13. **Vectors.** L1 `p_hat` 0.91, `kappa_mid` 0.8841, max base 297.8. L8 (protected, 0.91 / 0.87, no twin) `PROT_MID_LT90`. L14 `kappa_mid` 0.4647. Rung plan at $0.001525: 250 `OK` (needs 404.0x posted), 500 `SIZE_INEFFICIENT` (2,105.3x), 1,000 `TARGET_ABOVE_CAP` (cap 655.7x). At $0.0019: 250 `SIZE_INEFFICIENT` (476.2x), 500 needs 10,000x, cap 526.3x. Floor cases 0.001525, 0.000906, 0.001865. Dabble: expected hits 14.16, P(16 of 16) 0.138562.

## Differences between the stage outputs and the v2 functions

- In `stage_f_d27_loo.jsonl`, `p_hat` is null for a protected leg with no twin and `p_audit` holds the own-mid fallback; `label` is the CLA-266 label and `label_v2` the new one. In `core_v2.jq` and the Python port, `p_hat` is always filled (stage F's `p_audit`) and `label` is stage F's `label_v2`. The parity test maps the names.
- `stage_f_d27_ticket_audit.jsonl` was regenerated at 2:46 PM PT after `label_v2` was added, so its `labels` object counts v2 labels (totals: `ADD_OK` 1,363, `PROT_MID_LT90` 217, `ADD_INEFFICIENT` 46, `PROT_TWIN_LT90` 40, `WIDE_QUOTE` 16, `MAKER_CHECK` 7), the same as `ticket_audit` in the port. Run `stage_f_label_v2.jq` before `stage_f_ticket_audit.jq`.
- `stage_f_loo.jq` picks the tracker slot with a constant for this slate (`12` before 13:07:23, else `13`). `audit_day` in the port takes the latest slot logged at or before the ticket time, which is the same on Dec 27 and has no look-ahead on other days.
- Label thresholds are tested on unrounded mids. On all 1,689 stage F rows and all 426 stage G rows the rounded and unrounded tests agree.

## Traps

- **Never project `status` or any result field from a Dec 27+ receipt.** Each receipt leg carries a `status` key; `stage_e_extract_tickets.jq` names every field it keeps.
- **Null `series` in receipts.** 2 of the 1,689 receipt legs have no `series` (both `KXNFLTOTAL` tail-total NO legs); take the ticker prefix. The first stage F run stopped on `endswith() requires string inputs`. Separately, 158 legs (the player NO legs of the protected families) have a null `leg_type`.
- **A NO leg on a `*PROT` series is a player ceiling**, class `PLAYER_NO`, not a protected floor.
- **Sport case.** Receipts and the prewarm pool store `NBA`; the scope test wants lower case. Stage G lower-cases; stage F rows keep upper case and carry no `kalshi_block`.
- **The tracker has no NFL quotes**, so no NFL protected leg has a twin. Of 251 unique protected YES legs on the Dec 27 tickets, 66 had a usable twin on at least one ticket.
- **`jq` null comparisons.** `null < 0.9` is true. Every threshold test on `twin_mid` or `kappa_mid` is guarded with `!= null`.
- **Python `sum()` and `round()`.** From 3.12 `sum()` compensates float addition, and `round()` rounds half to even. The port uses `_add` and `jq_round` so it matches `jq`.
- **`surv_p` and `ev_per_usd` treat legs as independent.** Tickets hold 11–20 games and up to 129 legs, so same-game legs are correlated. Compare rungs with them; do not read them as dollar forecasts.
- **Rung families are not nested.** Between adjacent rungs 1 to 58 legs are dropped as well as added.
- **`rung_pair` divides by the change in log posted multiple**; two rungs with the same posted multiple raise a division error in both `jq` and Python.
- The same-day floor (`fd`) pools every earlier fill of the day. On Dec 27 the NBA-only tickets inherited a floor learned from multi-sport protected tickets; the four NBA NO tickets were predicted 0.28 to 1.48 log units under their paid multiple.
