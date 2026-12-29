# CLA-266 scripts: marginal effect of adding one leg

Report: `../cla-266_implementation_prototype_marginal_effect_of_adding_one_leg_b.md`

## What ran and what did not

- **Ran (2026-12-27, repo root):** every `.jq` file here, as a single-line inline `jq` program. They are the reference implementation and produced every `.jsonl` / `.json` output in this folder.
- **Did not run:** `cla266_marginal_leg.py` and `test_cla266_marginal_leg.py`. The research runner refuses `python3`. Both were written against the `jq` outputs. First step on any machine with Python:

  ```
  cd research/claude_architect/reports/CLA-266_scripts
  python3 -I test_cla266_marginal_leg.py -v
  ```

  (`-m unittest` does not find the module under `-I`.) Thirteen tests; two of them compare the port with `stage_a_rfq_marginal.jsonl` (34 variants) and `stage_b_leg_feed_2026-12-27.jsonl` (787 legs) and skip if those files are missing.

Nothing here opens a database, the network, or an order or RFQ endpoint. The Python CLI prints to stdout and writes no file.

## Files

| File | Rows | Content |
|---|---|---|
| `core_vectors.jq` → `tests/vectors.json` | | Reference `legf`, `marg`, `dswap`, `fday`; 15 leg cases, 8 marginal cases, 6 credit rows, 3 floor cases, 5 Dabble cases |
| `stage_a_rfq_marginal.jq` → `stage_a_rfq_marginal.jsonl` | 34 | Credit of each GB-145 RFQ variant, schema `cla266.rfq_marginal.v1` |
| `stage_b_leg_feed.jq` → `stage_b_leg_feed_2026-12-27.jsonl` | 787 | Leg feed for the 8:00 AM PT tracker slot (logged 8:13 AM), schema `cla266.leg_feed.v1`; md5 `0a95b3751d6f2d147a3fb07848538b48` |
| `stage_c_loo.jq` → `stage_c_loo_2026-12-26.jsonl` | 1,449 | Leave-one-out records for the 34 priced Dec 26 tickets, schema `cla266.marginal_loo.v1` |
| `stage_d_labels.jq` | | Label, calibration and Brier table by chronological fold |
| `wf_floor.jq` | | Walk-forward dollar floor on priced combos |
| `prot_twin.jq` | | Protected-floor twin rule by fold |
| `cla266_marginal_leg.py` | 410 lines | Python port: `leg_features`, `ladder`, `floor_for_day`, `marginal_record`, `loo_leg`, `ticket_summary`, `dabble_swap`, `rfq_marginal`, `build_feed` |
| `test_cla266_marginal_leg.py` | | `unittest` |

## Invocation

`R` = `research/claude_architect/reports`. Each `.jq` file is one line with no comments. Where `jq -f` is refused, paste the body between single quotes.

```
jq -n -c -f core_vectors.jq > tests/vectors.json
jq -c -s -f stage_a_rfq_marginal.jq research/discovery/gb145_rfq_experiments/rfq_round1_results.json research/discovery/gb145_rfq_experiments/rfq_round2_results.json > stage_a_rfq_marginal.jsonl
grep -h '"slot":"2026-12-27T08:00-08:00"' research/forward_tracker/log.jsonl | jq -c -s -f stage_b_leg_feed.jq > stage_b_leg_feed_2026-12-27.jsonl
jq -c -s -f stage_c_loo.jq R/CLA-079_scripts/obs.jsonl R/CLA-175_scripts/tl.jsonl      # Dec 26 rows, then one {"summary": ...} row
jq -c -s -f stage_d_labels.jq R/CLA-182_scripts/panel.jsonl R/CLA-174_scripts/panel_dec26.jsonl
jq -c -s -f wf_floor.jq R/CLA-079_scripts/obs.jsonl
jq -c -s -f prot_twin.jq R/CLA-210_scripts/prot_twin.jsonl
```

Variants run for the report and not saved as separate files:

- Stage C by posted size: same program, grouped by `def reg: if . < 20 then "R1_lt20x" elif . < 100 then "R2a_20_100x" elif . < 300 then "R2b_100_300x" elif . < 1000 then "R3a_300_1000x" elif . < 3000 then "R3b_1000_3000x" else "R4_3000x_plus" end;` applied to `1/$Ab`, with `eff_real = mean(gl) / -ln(hit rate)`.
- Stage D pooled: same program grouped by `[.band, .lab]` without the fold.
- Stage A group summary: `A` independent tight under 99¢, `B` independent 99¢+, `C1` same game tight, `C2` same game wide (`max_width > 0.0505`), `D` more than one added leg, `X` any leg outside the six sports.
- Dabble replay: `R/CLA-088_scripts/legs_all.jsonl`, `select(.size == 16 and .hit != null and .q != null and .dec != null)`, slips with at least 14 graded legs, legs sorted by `q` inside each slip.

## Golden values

1. **Stage A.** 34 variants; `credit_time` equals `credit_vs_naive` in `rfq_analysis.json` on all 34 at four decimals. Groups (time / drift mean): A n 12, 0.9990 / 0.9942 (SD 0.0229 / 0.0123); B n 4, 0.9816 / 0.9524; C1 n 8, 0.9377 / 0.9161 (mean log −0.0647 / −0.0881); C2 n 4, 0.9085 / 0.8813; D n 2, 1.0016 / 1.0100. Single-leg core-sport variants: 28, of which 10 lowered the payout on the time base.
2. **Stage B.** 787 legs (NBA 720, NHL 67; 19 games). Labels 781 `ADD_OK`, 6 `ADD_INEFFICIENT`. Blocks: 525 null, 260 `YES_PLAYER_NEEDS_PROT`, 2 `YES_PLAYER_NO_PROT_SERIES`. Not blocked, `ADD_OK`, ask 0.90+: 151; of those with ladder `eff` ≥ 0.60 at 5 / 20 / 100 / 250 / 500 / 1,000x: 151 / 151 / 146 / 100 / 0 / 0.
3. **Floor walk-forward.** 409 rows, 21 days, 255 test rows on 16 days. Error: rule 0.5473, floor 0.2835, floor with multiplier 0.2837, same-day floor 0.2596. By region (under 20x, 20–300x, 300–3,000x, 3,000x+): floor 0.0450 / 0.2525 / 0.4376 / 0.4418; same-day 0.0441 / 0.2096 / 0.3821 / 0.5778. Prior entering Dec 27: 0.001525; entering Dec 26: 0.001603; realized Dec 26 median 0.000674 (25 rows).
4. **Stage C.** 8,789 ticket-legs, 243 tickets, 18 slates (Nov 30 – Dec 26). All: ask 0.8944, hit 0.8762, break-even 0.9370, Brier (ask) 0.1066. `SIZE_INEFFICIENT` n 4,110, hit 0.8667, break-even 0.9650; `SIZE_OK` n 4,679, hit 0.8846, break-even 0.9124. First row of the Dec 26 file: ask 0.93, base posted 965.26, credit 0.3839, gain 2.8255%, break-even 0.9725.
5. **Stage D.** 22,573 legs, 22 slates. Ask 0.90+: n 12,579, Brier ask 0.0663, `p_hat` 0.0642. `ADD_OK` n 9,766, hit 0.9269, `p_hat` 0.9246; `WIDE_QUOTE` n 1,151, hit 0.8740, ask 0.9627; `ADD_INEFFICIENT` n 578, hit 0.9654; `MAKER_CHECK` n 1,084, hit 0.9806.
6. **Protected twin.** 374 legs: twin mid 0.90+ n 135, hit 0.9259; `PROT_TWIN_LT90` n 106, hit 0.8019; missing n 133, hit 0.9173.
7. **Dabble.** 38 slips, 595 legs: weakest leg 0.5789, weakest three 0.6754, other thirteen 0.6881, all 0.6857; Brier of no-vig 0.2075.
8. **Vectors.** M1 credit 0.9979, gain 8.6768; M2 gain −1.613, break-even 1.0164; M3 credit 0.5512, `eff` 0.5174, `SIZE_INEFFICIENT`; M8 (floor 0.0006) credit 0.7574, `ADD_OK`; floor case 0.000906; D1 survival 0.115468 to 0.129902.

## Traps

- **Class rule.** CLA-176's rule tests the series for the moneyline token `ML`, which matches every `KXMLB…` series, so MLB player props came out as team legs. The rule here reduces the `KXMLB` prefix to `KX` first. No output in this folder changes (no MLB leg in December; the feed checksum is identical before and after), but CLA-176's `tl.jsonl` carries the old class on its September and October MLB legs.
- **Null comparisons in `jq`.** `null < 0.6` is true. The saved `legf` guards `kappa` with `!= null`; Stage A's own label line does not, which is safe only because a null `kappa` there is always caught by an earlier branch.
- **`p_hat` rounding.** `leg_features` rounds `p_hat` to four decimals and `marginal_record` uses the rounded value. `kappa_mid` uses the unrounded one. The port follows this.
- **The floor is a daily quantity.** Realized daily medians ran from about zero to $0.0038. `breakeven_p` at 300x posted or more is only as good as the day's floor; pass same-day quote-minus-product values to `floor_for_day`.
- **Above 3,000x posted** the floor formula under-predicts the paid multiple (bias +0.39 in log); CLA-176's regional fit is better there.
- **Stage C has no bid at placement**, so `size_label` uses credit under 0.60 and understates how many legs are inefficient.
- **Ticket-legs repeat.** One leg can sit on many tickets of the same slate; errors are clustered by slate.
- **Stage A legs were mostly in play** when quoted, and three same-game asks sat on books 58–98¢ wide.
- **The tracker pool has no `*PROT` quotes.** The feed gives `prot_ticker` and the twin's mid; the protected leg's own ask must come from the builder's book read.
- **`same_game_ln` (0.057) is a marker for one addition.** Do not sum it over the legs of a ticket (CLA-175: compounding over-predicts the haircut threefold).
- `stage_b_leg_feed.jq` drops rows whose sport is outside the six; today's pool had none.
