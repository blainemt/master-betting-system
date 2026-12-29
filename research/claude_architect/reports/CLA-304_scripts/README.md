# CLA-304 scripts

Support files for `../cla-304_implementation_prototype_follow_through_on_report_cla_267_im.md` (follow-through on CLA-267, the GB-145 "Findings" rule engine).

Research and shadow only. No database, network call, RFQ, order, commit or production edit. Game results for slates on or after 2026-12-27 were not read; the Dec 27 receipts were read for pre-bet fields only (stage `s1` whitelist).

## What ran and what did not

- **Ran (2026-12-27, about 2:30–3:00 PM PT):** every `s*.jq` stage, as an inline single-line `jq` program. `jq -f` is refused in this runner, so a `.jq` file here is the saved program body, to be pasted inline between single quotes.
- **Did not run:** `cla304_findings_followthrough.py` and `test_cla304_findings_followthrough.py`. `python3` was refused in the session. The Python is a port of the jq stages and has only been desk-checked. No test result is claimed.

## Files

| File | Content | Ran? |
|---|---|---|
| `s0_curve_fit.jq` | Three-slope price curve refit on the CLA-079 panel (344 tickets through Dec 26) | Yes |
| `s1_receipt_extract.jq` | Whitelist of pre-bet fields from `data/real_bets/2026-12-2[67]_*.json` → `rc.jsonl` | Yes |
| `s2_forward_shadow.jq` | Schema `cla304_findings_shadow.v4` rows for the 28 forward tickets, with the ladder pass → `fwd_shadow.jsonl` | Yes |
| `s3_nested_pairs.jq` | Strict-subset ticket pairs on Dec 26–27 → `nested_fwd.jsonl` | Yes |
| `s4_waves.jq` | Same-wave rung tests (carry residual, curve only, neighbour interpolation, elasticity) → `waves.jsonl` | Yes |
| `s4b_wave_aggregate.jq` | Aggregates of `waves.jsonl` → `res_s4b.json` | Yes |
| `s5_graded_mid.jq` | Ask against mid on graded Dec 26 legs that carry a bid → `res_s5.json` | Yes |
| `s6_forward_aggregate.jq` | Return per dollar by rung and family, ladder flags, trim dollars → `res_s6.json` | Yes |
| `s6b_forward_block.jq` | Curve error, rung attainment, flag counts, leg quote statistics → `res_s6b.json` | Yes (see trap 1) |
| `s7_ladder_replay.jq` | Dominated-rung and flat-ladder checks on 193 older targeted fills → `res_s7.json` | Yes |
| `s8_chord_trim.jq` | Trim priced off the previous rung of the same wave → `chord_trim.jsonl` | Yes |
| `rc.jsonl` | 57 placed tickets (34 on Dec 26, 23 on Dec 27), pre-bet fields only | Output of s1 |
| `fwd_shadow.jsonl` | 28 shadow rows (5 late Dec 26, 23 Dec 27); every outcome field is null | Output of s2 |
| `nested_fwd.jsonl`, `waves.jsonl`, `chord_trim.jsonl` | Outputs of s3, s4, s8 | |
| `s5b_graded_mid_cents.jq` | s5 with the tight/wide split in whole cents (the version the report quotes) | Yes |
| `res_s0.json`, `res_s4b.json`, `res_s5.json`, `res_s6.json`, `res_s6b.json`, `res_s7.json` | Stored stage outputs | |
| `cla304_findings_followthrough.py` | Python port (standard library) | **No** |
| `test_cla304_findings_followthrough.py` | Unit tests and parity tests against the stored jq outputs | **No** |

## Commands

`R` = `/workspace/master-betting/research/claude_architect/reports`. Replace `<sN>` with the body of the `.jq` file, pasted between single quotes on one line.

```
cat /workspace/master-betting/data/real_bets/2026-12-26_*.json /workspace/master-betting/data/real_bets/2026-12-27_*.json | jq -c '<s1>' > R/CLA-304_scripts/rc.jsonl
jq -s -c '<s0>' R/CLA-079_scripts/obs.jsonl
jq -s -c '<s2>' R/CLA-304_scripts/rc.jsonl > R/CLA-304_scripts/fwd_shadow.jsonl
jq -s -c '<s3>' R/CLA-304_scripts/rc.jsonl > R/CLA-304_scripts/nested_fwd.jsonl
jq -s -c '<s4>' R/CLA-304_scripts/rc.jsonl > R/CLA-304_scripts/waves.jsonl
jq -s -c '<s4b>' R/CLA-304_scripts/waves.jsonl
cat R/CLA-206_scripts/tl2.jsonl R/CLA-304_scripts/rc.jsonl | jq -n -c '<s5>'
jq -s -c '<s6>' R/CLA-304_scripts/fwd_shadow.jsonl
jq -s -c '<s6b>' R/CLA-304_scripts/fwd_shadow.jsonl
jq -s -c '<s7>' R/CLA-079_scripts/obs.jsonl
jq -s -c '<s8>' R/CLA-304_scripts/rc.jsonl > R/CLA-304_scripts/chord_trim.jsonl
```

Python, once an interpreter is available (not run here):

```
python3 R/CLA-304_scripts/test_cla304_findings_followthrough.py
python3 -I R/CLA-304_scripts/cla304_findings_followthrough.py forward R/CLA-304_scripts/rc.jsonl /tmp/fwd_py.jsonl
python3 -I R/CLA-304_scripts/cla304_findings_followthrough.py ladder-replay R/CLA-079_scripts/obs.jsonl
python3 -I R/CLA-304_scripts/cla304_findings_followthrough.py selftest
```

## Check values (from the executed jq stages)

| Quantity | Value |
|---|---|
| s0 panel / slopes | 344 rows, 21 days, last day Dec 26; 0.14912, 0.28440, 0.40731 (CLA-267: 0.149, 0.284, 0.407) |
| s1 | 57 placed tickets; Dec 27: 23 tickets, 1,689 legs, every leg has a bid and an ask |
| s2 | 28 rows; all 28 targets are named rungs; flags: TRIM_AVAILABLE 13, QUOTE_DEAR 9, QUOTE_CHEAP 4, RUNG_UNREACHABLE 4, SHORT_OF_RUNG 3, LADDER_DOMINATED 4, LADDER_FLAT 1 |
| s6b curve error, all 28 | curve 0.375, ask product 1.1113, bias +0.1334 |
| s6b curve error, Dec 27 (23) | curve 0.3012, ask product 1.167 |
| s6b curve error, late Dec 26 (5) | curve 0.7147, ask product 0.8551 |
| s6b rung attainment (28) | unreachable 4, short 3, within 5% 2, over 19 |
| s6b trim | margin 8%: 13 tickets, 70 legs; margin 0: 19 tickets, 142 legs |
| s6b legs | 1,811 ticket-legs, 519 unique leg-sides; unique: median width 3c, 78 at 5c or wider, `kappa_mid` on 441 (median 0.8722) |
| s6 Dec 27 | stake $68.73; expected return $37.63 at asks, $15.78 at mids (independent legs) |
| s6 return per $1 at mids by rung | 50x 0.462, 100x 0.376, 250x 0.221, 500x 0.116, 1000x 0.051 |
| s6 dominated | D27_PROT_A_1000X, D27_PROT_B_1000X, D27_PROT_C90_1000X, D26LATE_PROT_100X |
| s3 | 8 strict-subset pairs (7 on Dec 26, 1 on Dec 27) |
| s4b Dec 27 adjacent rungs (18) | error of carry residual 0.1943, curve only 0.1939; carry worse than −8% on 5 |
| s4b Dec 27 interior rungs (13) | neighbour interpolation 0.2018, carry 0.2407, curve 0.2237; interpolation worse than −8% on 1 |
| s5 Dec 26 graded legs with a bid | 619 rows, 178 unique: ask 84.7c, mid 83.6c, hit 84.8%, Brier 0.1204 (ask) / 0.1202 (mid) |
| s7 | 193 fills on 15 days; 89 with an earlier same-family ticket; 3 dominated ($3.29), 6 flat; 0 wins among dominated tickets or their dominators |
| s2 ladder pass | 19 of 28 tickets have an earlier rung in their wave (whole-second rule) |
| s5b unique graded legs | under 5c wide: 166, hit 84.9%, Brier 0.1212 (ask) / 0.1216 (mid); 5c or wider: 12, hit 83.3%, 0.1094 / 0.1003 |
| s8 | chord trim fires on 7 tickets, 45 legs (curve trim: 13 tickets, 70 legs) |

## Traps

1. `s6b` was first run against an earlier row layout with float widths. Against the final rows the curve errors and unique-leg count are unchanged, but `kappa_n` is 1,615 (was 1,673), wide ticket-legs 196 (was 138), unique-leg `kappa_mid` count 441 (was 452) and median 0.8722 (was 0.8703). Use `res_s6b.json`.
2. Width must be compared in whole cents. `0.87 − 0.82` is `0.050000000000000044` and `0.92 − 0.87` is `0.04999999999999993`. `s5` still uses the float test; 2 of 701 Dec 26 ticket-legs change side under integer cents.
3. `s1` takes the price as `1 / fill_multiple`. The four `D26LATE_PROT_*` receipts store `fill_multiple` to two decimals, so their prices are off the tick grid (0.017001, 0.09901, 0.094967, 0.050994). The effect on a residual is under 0.001.
4. jq `grid` has no 6-decimal clean-up, so `p_hat_after` carries float noise on 9 rows (for example `0.0018000000000000002`). Dollar fields are unaffected.
5. Fixed after the desk check: "earlier rung" now means an earlier whole second (`ts[0:19]`) in s2, s7, s8 and the port. `D26LATE_PROT_250X`, `_500X` and `_1000X` were stamped 5 ms apart; under the first version the 500X and 1000X rows carried a `prev_rung` that was not known at the time. The re-run changed the `ladder` block on those two rows and nothing else (28 of 28 rows equal on every other field; no flag changed). The byte-identity re-run of s2 and s8 was made on the version before this fix; the final versions were run once.
6. The wave key (tag stem plus clock hour) splits a wave that crosses an hour boundary. `family_key` with a 60-minute window (stage `s7`, `same_family_wave` in the port) is the safer rule.
7. Fixed after the desk check: a receipt with no `slate_date` is now sealed in both `s2` and the port (jq orders null below strings, so the first version left it unsealed; no such row exists).
8. Against v3: `s2` now writes `pregame_all`, `quotes`, `n_quotes_received` and `surcharge_test` (the last three null, because a receipt logs one quote). `max_leg_width` is replaced by `max_leg_width_c` in whole cents. `YES_PROP_NO_PROT_SERIES` is folded into `PROT_MISSING`.
9. The s0 key once called `mae_insample` is the mean of |ln(price / ask product)|, the ask-product error; it is now named `mae_ask_product_insample`.
11. `s7` identifies a ticket by its market ticker, not its tag: two Dec 21 tickets share the tag `D21_NFLNBA70_100`. This moved "with an earlier same-family ticket" from 88 to 89 and nothing else.
10. In a jq program for this runner: no apostrophes, no `#`, no substring `git`, no bare word `env`, one line only.
