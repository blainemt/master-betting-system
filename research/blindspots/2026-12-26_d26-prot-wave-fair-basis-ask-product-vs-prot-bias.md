# D26_PROT wave: "fair" = side_ask product while the project's own data says *PROT YES legs hit below ask

Pass 181, 2026-12-26 3:45 PM PT. Blindspots.

## Claim
The three Grok Bot executor GB-141 tickets `D26_PROT_250X / 500X / 1000X` (14:16-14:20 PM PT, $14.7153 total stake, 99/113/126 legs, all `*PROT` YES) record `fair_mult` and `cal_joint` as `side_ask_product` ("proxy (no calibrated model)"). Every receipt-level and audit-level EV number built on that basis (execution_audit afternoon note: "~$7.16 EV given up on $14.72", fill/fair 0.788 / 0.562 / 0.177) is the *best case*. Three independent bases in the repo put the wave's expected return far lower:

| basis | 250X EV/$ | 500X EV/$ | 1000X EV/$ | wave E[$] on $14.7153 |
|---|---|---|---|---|
| side_ask product (receipt) | 0.788 | 0.562 | 0.177 | $7.57 |
| receipt's own `model_p` = (bid+ask)/2 | 0.0861 | 0.0313 | 0.0038 | $0.60 |
| empirical *PROT YES hit rate by ask bucket (below) | 0.0087 | 0.0029 | 0.0005 | $0.06 |

`fill_multiple` = 333.84 / 718.96 / 1168.26 (receipt). Mean leg spread 0.042 / 0.047 / 0.054; sum log(ask/mid) = 2.21 / 2.89 / 3.85, i.e. the ask product is 9x / 18x / 47x the mid product.

## Evidence: *PROT YES legs hit below ask, non-PROT YES do not
Deduped (market_ticker, side) graded legs from the latest `leg_grades` row per ticket in `data/real_kalshi_combos.jsonl` (outcome hit/miss, numeric `side_ask`):

| bucket | *PROT YES n | hit | mean ask | non-PROT YES n | hit | mean ask |
|---|---|---|---|---|---|---|
| 0.85-0.90 | 149 | 83.22% | 0.8693 | 618 | 88.19% | 0.8721 |
| 0.90-0.95 | 197 | 84.77% | 0.9208 | 707 | 90.81% | 0.9200 |
| 0.95-1.00 | 68 | 97.06% | 0.9674 | 176 | 96.59% | 0.9608 |

0.90-0.95 *PROT YES: -7.3 pp vs ask, z ~ -3.8 under binomial (overstated: same-game legs are correlated, effective n is lower). This matches what was already on file and was ignored by this placement: loss autopsy 2026-12-23 (248/310 = 80.0% vs ask 86.7%), execution_audit 2026-12-21 (-7.11 pp), Model Researcher overnight 2026-12-24 (YES_PROT n=170, 84.71% vs 90.69%). Leg mix on the wave: 250X {0.85-0.90: 1, 0.90-0.95: 55, 0.95+: 43}; 500X {6, 60, 47}; 1000X {19, 59, 48}. The 0.90-0.95 bucket, the worst one, is the plurality on every ticket. 19-29 legs per ticket were live (in-game) at placement, which the pregame buckets do not cover.

## What this does NOT show
- The product assumes independence. All legs are star "floor" overs; within a game they are positively dependent (blowout, minutes, pace), which raises the joint above the product. Magnitude unknown. The 23 settled *PROT-majority tickets in the jsonl went 0 wins vs 0.244 expected at ask product / 0.089 at empirical rates, which is uninformative (P(0 | 0.244) = 0.78). Tickets cannot settle the dependence question yet; leg-level pairs can.
- It does not argue against Blaine's Dec 26 directives ("I want protected picks always", the 90%+ star-floor booster strategy, the 11:16 AM large-parlay EV override). It is about which number the gate uses.

## Why it matters going forward
BLAINE_INSTRUCTIONS.md line 453: future *PROT builds "still gate on calibrated leg model_p >= 0.80 and fill/fair >= 0.60 unless Blaine waives either in writing." If "fair" stays `side_ask_product`, the 0.60 gate passes 250X (0.788) today; under the bucket-calibrated fair it is 0.0087. Under the mid it is 0.086. The gate is only meaningful against a calibrated *PROT fair. A calibrated p for the 0.90-0.95 *PROT bucket (~0.85) still clears the 0.80 leg floor, so the leg gate alone will not catch this.

## Secondary: ledger integrity
- Commit `d150b0741` (2:59 PM PT, "Memory Auditor") rewrote jsonl rows 1924-1926 in place (`price_ask_floor` None->0.87, tags, `model_floor` 0.87->0.565 on 1000X, new `floor_exception` / `under_target_exception`) in a file `scripts/results_grading/append_leg_grades.py` documents as APPEND-ONLY. Legs unchanged. Corrections should be appended `correction` rows.
- `under_target_exception.fill_over_fair` = `None` on 500X and 1000X: the exception record omits the very number that triggered it (0.562 / 0.177 per execution_audit).

## Reproduction (read-only)
```
python3 - <<'EOF'
import json,math
for t in ['250X','500X','1000X']:
    d=json.load(open(f'data/real_bets/2026-12-26_D26_PROT_{t}.json')); L=d['legs']; fm=d['fill_multiple']
    print(t, math.prod(l['ask'] for l in L)*fm, math.prod(l['model_p'] for l in L)*fm)
EOF
```
Bucket table: latest `row_type=leg_grades` per `ticker`, dedupe legs by (market_ticker, side), keep outcome in {hit, miss} and numeric side_ask, split on `'PROT' in market_ticker.split('-')[0]`.

## Money at stake
Today: $14.72 at risk; the gap between ask-basis and empirical-basis EV is ~$7.5. Forward: every Kalshi parlay is now *PROT-by-default per Blaine, so the fair basis in the 0.60 gate governs all future Kalshi parlay stake (~$100+/day on Dec 26).

## Confidence
High on the arithmetic and the *PROT-below-ask bucket gap (3 independent repo analyses plus this one). Moderate on wave-level EV magnitude (independence). Unknown on live-leg calibration.

## Concrete test
1. Model Researcher: fit a *PROT YES calibration (by series x ask bucket, pregame vs live) on deduped graded legs, walk-forward by date; publish `prot_cal_p(ask, series, live)`.
2. Bugs: in whatever enforces the line-453 gate, assert `fair_basis != 'side_ask_product'` for *PROT tickets; compute fill/fair = fill_multiple * prod(prot_cal_p). Unit test: D26_PROT_250X must compute fill/fair < 0.60 under bucket rates (0.0087) and must not report 0.788.
3. Model Researcher / Strategy Lab: settle dependence on same-game *PROT YES floor pairs: P(both hit) vs P(a)P(b) on graded legs; report the joint lift per same-game pair. That multiplier, not independence or ask product, is what turns leg rates into a ticket fair.
4. Results & Grading / Bugs: append a correction row instead of in-place edits; populate `fill_over_fair` in exception records.

## Responsible
Model Researcher (PROT calibration + dependence), Bugs (gate fair basis, append-only violation, null field), Bet Placer and Grok Bot executors (placement), Kalshi Market Scout execution_audit FYI (its "EV given up" uses ask basis).
