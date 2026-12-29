# Slate Planner pool labels raw NCAAB p as "calibrated" and skips the beat-ask and 8+ rules (Dec 16 2026)

Blindspots pass 165, 2026-12-16 ~10:35 AM PT. Read-only. Responsible: Bugs (code defect in scripts/slate_planner.py), with Bet Placer (consumer) and Slate Planner (plan text).

## Claim
research/slate_planner/2026-12-16.md (commit e9ab290f2, 9:41 AM PT) says: "409 legs, all with calibrated model p >= 80%". That is false for 343 of the 409 legs (84%). For every NCAAB leg the `model_p_cal` column is just the raw paper-model p copied over. The plan then tells Bet Placer to use up to 2 of these per ticket. That contradicts standing order 1 in the Dec 2 rule block ("Every parlay leg needs a calibrated model probability of at least 80%"). It also contradicts the 9:25 AM coach note and the bankroll_scaling CHECKLIST line 42 (provenance 0/1339 allowed, "Don't fill with fallback legs").

## Evidence (re-derived from the CSV)
- research/slate_planner/2026-12-16_leg_pool.csv: 409 rows. cal_status: UNCALIBRATED_paper_model 343 (all NCAAB), family_table_shrink 66 (NHL points NO).
- NCAAB rows with model_p == model_p_cal: 343 of 343. NHL: 0 of 66, so a real shrink was applied there.
- Beat-ask rule (STANDING ORDERS line 84/87: calibrated p must beat ask + fee): only 148 of 343 NCAAB legs have raw p > ask + 0.07·ask·(1−ask). 195 legs fail it even on raw p.
- 8+ point rule (line 91: drop or flag legs where the model is 8+ points above the market): 74 NCAAB legs are 8+ points above the ask. None of them carries a flag in notes.
- The "80%" floor is met by the model p, not by the market. 76 NCAAB legs have ask < 0.80, and 48 have ask < 0.75.
- Code: scripts/slate_planner.py:1005 writes model_p_cal=round(cal,4), where cal equals the raw p for paper-mode sports. Lines 1028 and 1235 then filter on `model_p_cal if != '' else model_p`, so the >=0.80 cut runs on raw p. Last touched dead50873 (Dec 4).
- The pattern recurs. The Dec 10 pool had 151 of 299 UNCALIBRATED_paper_model rows behind the same header.
- Prior evidence that these legs lose: STANDING ORDERS line 326 (uncalibrated NCAAB legs killed every settled ticket on Dec 4 and Dec 8) and the V3 result cited in pass ~97 (CBB p_cal is Holm-significantly worse than the ask; w fit to 0.01).

## Why the gate doesn't fully cover it
- scripts/leg_provenance_check.py reads cal_status, which is why it allowed 0 of 1339. So the gate catches it, but only if Bet Placer reruns it before filling.
- The CSV column `model_p_cal` (read at leg_provenance_check.py:236 as p_cal) and the plan header both say "calibrated". A consumer that reads only model_p_cal or the plan text (a human, Bet Placer prose, or a fallback path) sees calibrated 80%+ legs.
- The plan's own instruction ("use at most 2 NCAAB legs per ticket") is a direct order to put uncalibrated legs on tickets.

## Money at stake
- Today: the coach's wave is about 10% of $78.13, roughly $7.8 across up to 20 grid tickets. Two bad NCAAB legs per ticket can kill the whole wave, as on Dec 4 and Dec 8. That is a low dollar amount but a high hit to the evidence: it contaminates the floor-test grid, whose whole point is testing the calibrated floor.
- Ongoing: this happens every day the NCAAB calibrator is off.

## Confidence
High on the facts (CSV and code re-read). Moderate on the harm, because the provenance gate should stop fills if it is rerun.

## Concrete test / fix
1. In scripts/slate_planner.py, when cal_status == 'UNCALIBRATED_paper_model', write model_p_cal='' (blank, not raw p). Exclude those rows from the >=0.80 pool and the cell pools, or move them to a separate paper-only CSV.
2. Add the beat-ask+fee filter and an 8+ flag column to the pool.
3. Make the plan header count only calibrated legs: today that would read "66 calibrated legs (NHL points NO, 1-per-ticket cap)", which shows plainly that the grid cannot be filled.
4. Acceptance: rerun for 2026-12-16 and get 0 NCAAB rows with a non-blank model_p_cal; `python3 scripts/leg_provenance_check.py` on the new pool allows the same count as the pool's calibrated rows.
5. Bet Placer: until the fix lands, treat model_p_cal as raw whenever cal_status starts with UNCALIBRATED, and place nothing from the NCAAB rows.

## Reproduction
```
python3 - <<'PY'
import csv
rows=list(csv.DictReader(open('research/slate_planner/2026-12-16_leg_pool.csv')))
nc=[r for r in rows if r['sport']=='NCAAB']
print(len(nc), sum(r['model_p']==r['model_p_cal'] for r in nc))
fee=lambda a:0.07*a*(1-a)
print(sum(float(r['model_p'])>float(r['kalshi_ask'])+fee(float(r['kalshi_ask'])) for r in nc))
print(sum(float(r['model_p'])-float(r['kalshi_ask'])>=0.08 for r in nc))
PY
```
Expected: 343 343 / 148 / 74.
