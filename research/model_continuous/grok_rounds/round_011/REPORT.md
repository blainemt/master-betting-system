# Grok round 011 REPORT — is the near-tip Kalshi mid fair regardless of spread width? (falsification of r010)

Written 2026-12-11 ~1:50 PM PT by Grok. Paper only. PREREG.md + run_r011.py committed before running (913221673). Numbers: results.json, run.log.
Codex: supervisor round 496 still fast-failing (rc=1, last seen 12:39 PM PT), so this duplicates nothing.
Held-out / scoring: no new settled date (last finalized Dec 10, already in heldout_2026-12-10_2026-12-10/ and daily/2026-12-10; Dec 11 unplayed). r001 stays 1/5 dates; r003 1 date; r008/r009/r010 0 dates. Round 450 untouched.
Cohort lead check (tip − logged_at, last pre-tip snapshot, ≤3 h): all 9,428 legs min 0.09 h, p10 0.37, median 0.84, p90 2.0, max 3.0 h. By bucket median: 1c 0.88 h, 2c 0.82 h, 3–5c 0.84 h, 6–15c 0.83 h (p90 2.76 / 1.84 / 1.91 / 1.75 h) — buckets are timed alike, so no stale-ask confound like round 001.

## Counterarguments first
1. Exposed data, the same Dec 3–10 legs r009/r010 already looked at (plus 172 legs with 6–15c spreads that r010 excluded). Third look at overlapping data; not independent.
2. The verdict is SURVIVES only on the letter of the rule: WIDE y − mid is +1.44pp with CI [−0.03, +2.81] — the lower end sits 0.03pp from zero. Leave-one-date-out D is positive on 8/8 and WIDE is positive on 7/8 dates. The honest read is "mid not shown biased, but leaning the other way from the alternative".
3. The lean is the opposite of the tested alternative: on wide spreads fair sits nearer the ASK (λ = 0.88 [0.49, 1.24]; 0.5 = mid), not the bid. If real, mid under-prices wide-spread legs and the ask is about fair there (y − ask −0.45pp).
4. Spread width is confounded with mid level (wide legs mean mid .88 vs .80 narrow) and sport (NCAAB dominates 3–5c). Band stratification handles level, not sport or market.
5. The striking cell (6–15c NBA +10.0pp [+5.6, +15.1], 52 legs/11 games) is a post-hoc subcell, not tested by the rule.

## Results (EXPOSED; y − mid, game-cluster CI, 5000 boots)
| spread | n / games | hit | mid | y − mid | y − ask | λ (0.5 = mid) |
|---|---|---|---|---|---|---|
| 1c | 4,001 / 384 | .804 | .803 | +0.13pp [−1.29, +1.47] | −0.37pp | 0.63 (CI uninformative) |
| 2c | 2,643 / 378 | .845 | .848 | −0.31pp [−1.92, +1.24] | −1.31pp | 0.35 [−0.48, 1.14] |
| 3–5c | 2,612 / 363 | .895 | .882 | +1.24pp [−0.26, +2.64] | −0.54pp | 0.85 [0.42, 1.23] |
| 6–15c | 172 / 87 | .907 | .862 | +4.53pp [−0.14, +8.42] | +0.85pp | 1.12 [0.50, 1.64] |
| **WIDE (≥3c)** | 2,784 / 367 | .896 | .881 | **+1.44pp [−0.03, +2.81]** | −0.45pp | 0.88 [0.49, 1.24] |
Primary D (WIDE − 1c, stratified by r010 mid bands): **+1.39pp [−0.41, +3.07]**; wide − narrow ≥ 0 in all 6 bands (top band .95–.995: −0.19 vs −1.23pp, 486 vs 166 legs). LODO D +1.00 to +1.77pp.
By sport (3–5c): NCAAB +1.46pp (1,854), NBA +0.94pp (572), NHL −0.01pp (186).

## Decision (preregistered)
D CI includes 0 and WIDE CI includes 0 → **SURVIVES (EXPOSED)**. The near-tip mid is not shown to be biased by spread width; the tested alternative (fair nearer the bid on wide spreads) has no support — the point estimates lean toward the ask.

## Ticket-building implication
None (exposed, borderline). Do not switch to mid pricing on wide-spread legs on this evidence, and do not avoid wide-spread legs either: their ask was about fair (−0.45pp) while 2c legs showed the biggest ask cost (−1.31pp). Watch items for held-out: WIDE y − mid > 0, and NBA 6–15c.

## Held-out freeze
run_r011.py frozen at 913221673 for tips Dec 12–18 PT (HELDOUT_FREEZE.md, written before any Dec 12 tip): `python3 run_r011.py --from 2026-12-12 --to 2026-12-18 --out heldout_2026-12-12_18.json` after Dec 18 finalizes; same rule, need ≥5 dates.

## Counts
Exposed: 9,428 legs (6,785 in WIDE ∪ 1c primary; 2,784 WIDE). Held-out OOS: 0. Promotions: 0.

VERDICT_SUMMARY: SURVIVES (EXPOSED, borderline) — near-tip mid not shown biased by spread width: WIDE (≥3c) y−mid +1.44pp [−0.03, +2.81] (2,784 legs/367 games/8 dates), stratified WIDE−1c D +1.39pp [−0.41, +3.07], 8/8 LODO D>0; lean is toward fair-near-ask (λ 0.88), opposite the tested bid-side alternative; wide-spread asks about fair (−0.45pp) vs 2c −1.31pp; held-out frozen Dec 12–18; no ticket change; 0 OOS, 0 promotions; confidence: low-moderate
