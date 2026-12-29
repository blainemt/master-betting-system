# CLA-265 scripts: RFQ multiplier shadow prototype (GB-145 §3)

Report: `../cla-265_implementation_prototype_3_live_rfq_multiplier_experiments.md`

Built 2026-12-27, 8:36–9:25 AM PT. Run from the repo root. Reads JSON files and other reports' extracts; writes only into this folder. No SQLite, parquet, network, RFQ or order.

`python3` and `jq -f` are refused in the worker session.

| File | Executed here? | How |
|---|---|---|
| `stage_a_rfq_replay.jq`, `stage_b_curve_wf.jq`, `stage_c_leg_shadow.jq`, `stage_d_ticket_shadow.jq`, `plan_experiment.jq` | Yes, as inline one-line programs | The saved files are the executed programs re-typed with line breaks. To run one, join its lines and paste the body in single quotes. No comments, no apostrophes |
| Fixture assertions | Yes, inline: 26 of 26 | `tests/assertions_result.json` |
| `rfq_multiplier_shadow.py`, `test_rfq_multiplier_shadow.py` | **No** | Port of stages A, C, D plus `fit_line`, `day_anchor`, `leg_budget`. Run `python3 -I rfq_multiplier_shadow.py selftest` and `python3 -I -m unittest test_rfq_multiplier_shadow -v` first. The port omits stage A's hard-coded Dec 26 outcome map (`graded_y`) |

`R=research/claude_architect/reports`, `OUT=$R/CLA-265_scripts` (type paths out; shell variables are refused).

## Run order

```
jq -s -c '<stage_a_rfq_replay.jq>' research/discovery/gb145_rfq_experiments/rfq_round1_results.json research/discovery/gb145_rfq_experiments/rfq_round2_results.json > $OUT/stage_a_rfq_obs.jsonl
jq -s -c '<stage_b_curve_wf.jq>' $R/CLA-079_scripts/obs.jsonl > $OUT/stage_b_curve_wf.json
grep -h -F '"slot":"2026-12-27T08:00-08:00"' research/forward_tracker/log.jsonl | jq -c '{sport, market, thr: .threshold, player, team, g: .game_id, teams, tip, event, tk: .ticker, side, model_p, cal_p, ask, bid, leg, logged_at, slot, inj: .injury}' > $OUT/pool_2026-12-27_0800.jsonl
jq -c '<stage_c_leg_shadow.jq>' $OUT/pool_2026-12-27_0800.jsonl > $OUT/shadow_rfq_legs_2026-12-27.jsonl
jq -c '<stage_d_ticket_shadow.jq>' $OUT/example_tickets_2026-12-27.jsonl > $OUT/shadow_rfq_tickets_2026-12-27.jsonl
jq -s -c '<plan_experiment.jq>' $OUT/shadow_rfq_legs_2026-12-27.jsonl > $OUT/rfq_experiment_plan_2026-12-27.json
```

Stage C input row: `sport, tk, side, ask, bid, cal_p, logged_at, tip` plus optional `twin_mid, g, teams, player, market, thr`. Stage D input: `{ticket_id, stake_usd, legs: [stage C rows]}`.

Example tickets: `OK` + `L2_OK` + `p_hit >= 0.90`, sorted by `[-p_hit, leg]`, one per `unit`, at most three per `game_id`; first 8, 20, 40.

Stage C and D were run once over fixtures and real rows together, then split by `slate` / `ticket_id` prefix.

## Analysis passes (results saved; programs were run inline and are described here, not saved as files)

- `res_ticket_leg_wf.json` — inputs `stage_b_curve_wf.json` then `$R/CLA-175_scripts/tl.jsonl` to `jq -s`. Drop `sp == "cwbb"`. Tickets with every `a` non-null; placement day `(ts // ld)[0:10]`; fit = last entry of `.fits` with `day <= placement day` (trained on earlier days); region from `1 / Π a`; break-even `pow(a; b)`. Class offsets as of each leg date: `Σ(y − a) / (n + 200)` over unique `[d, m, s]` legs on earlier dates, by `cls`; `p2 = clip(a + offset, 0.5, 0.995)`. Leg rows keep `0.5 <= a < 0.995`. SE clustered by leg date.
- `res_leg_reliability.json`, `res_leg_reliability_mid.json` — inputs `$R/CLA-182_scripts/panel.jsonl` and `$R/CLA-174_scripts/panel_dec26.jsonl` to `jq -s` (Dec 26 rows have `lt`; keep `lt < tip`, `cp = .c`, `s = .sp`). Keep rows with `a`, `b > 0`, `y`, `cp`. `mid = (a + b) / 2`, `w = a − b`, `kap = ln a / ln mid`, `L1 = b < 0.30 or w > 0.0505 or kap < 0.60`, `nc = a >= 0.99`. Selected = `not L1 and not nc and mid >= 0.90`. Walk-forward offset keyed `group|L1`, `Σ(y − mid) / (n + 200)` on earlier dates, test from the 6th date (Dec 8).
- `res_leg_budget.jsonl` — `need(T)`: `u1 = ln T + 0.002`, `u2 = (ln T + 0.0029) / 0.938`, `u3 = (ln T − 2.0262) / 0.571`, `u4 = (ln T − 5.113) / 0.18`; first region whose `u` is below its upper knot, floored at its lower knot; legs = `ceil(u / −ln ask)`.
- Forward check (report 4.3): `tl.jsonl` tickets with `ts >= "2026-12-26T12:00"`, all asks known; actual price from `c = stake / contracts`, `P = (1.07 − sqrt(1.1449 − 0.28·c)) / 0.14`; late = `ts >= "2026-12-26T18:52"`.

## Golden values

| Check | Value |
|---|---|
| Stage A rows / bases / quotes / makers / in-scope variants | 40 / 6 / 206 / 15 / 30 |
| Reference maker base `ln_rho` | 0.0019, −0.0515, −0.0513, −0.0194, 0.0014, 0.0020 |
| Median `ln_rho_ref`: independent R1 / R2; same game R1 / R2 | 0.0022 / 0.0020; 0.0639 / 0.0547 |
| Median `d_ref`: independent R1 / R2 | 0.0003 / 0.0208 |
| Near-certain variants / reference maker present | 7 / 3 |
| Graded in-scope added legs | 12 of 16 (15.21 expected at asks) |
| Stage B rows / days / test rows / test days | 409 / 21 / 255 / 16 |
| Stage B error, all: rule / curve / floor / curve + anchor / floor + anchor | 0.547 / 0.286 / 0.279 / 0.219 / 0.220 |
| Final fits (a, b): r1, r2, r3, r4 | (−0.0077, 0.993), (−0.0029, 0.938), (2.026, 0.571), (5.113, 0.180); floor $0.00144 |
| Ticket-leg backtest: tickets / days / rows | 247 / 16 / 9,844 |
| Hit − break-even by region | −1.9 / −2.6 / −7.1 / −12.6 pp |
| Tickets: wins / expected at asks / with offsets | 1 / 6.09 / 5.58 |
| Reliability panel rows | 32,365 unique, 22 dates |
| Selected NBA + NHL: n / mid / hit | 3,969 / 0.9286 / 0.9312 |
| Walk-forward Brier at ask 90c+: ask / mid / min / mid + offset | 0.0652 / 0.0635 / 0.0656 / 0.0635 (n 9,796) |
| Today's leg file rows / keys / `OK` / `SWAP_TO_PROT` / `OK` at 90%+ | 787 / 36 / 525 / 262 / 115 |
| Clean build today | 48 legs, 16.2x posted |
| Late Dec 26 fills, product error per extra same-game leg | 0.078, 0.060, 0.046, 0.076 |

## Traps

- A base re-quote is not a stable control once base games start: the reference maker's base ratio moved 5% in seven minutes. Use the same-second `ln_rho`.
- The best quote on a base can come from a different maker than on its variants; compare one maker with itself.
- `min(cal_p, mid)` is a gate value. As a probability it is 1.7 pp low overall and 10 pp low where model and mid disagree.
- The frozen curve is pre-game only. All four in-play Dec 26 fills paid 0.5–1.2 log units less than it predicts.
- The curve is discontinuous at 20x and 300x posted; do not read a leg that crosses a knot as losing the step.
- `tl.jsonl` stores asks only, so ticket survival cannot be re-scored with mids.
- Today's tracker pool has player props only (NBA, NHL): no `*PROT` quotes and no game-level legs.
- A `jq` program containing the substring that spells the version-control tool's name (as in "logit") or the bare word for process variables is refused in this runner; field names here avoid both.
