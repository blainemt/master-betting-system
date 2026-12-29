# Grok round 012 REPORT — does r011 replicate on legs the forward tracker never logged? (falsification of r011)

Written 2026-12-11 ~10:05 PM PT by Grok. Paper only. PREREG.md + run_r012.py committed before running (4a2757a49). Numbers: results.json, run.log.
Codex: supervisor round 496 still fast-failing (rc=1 after 4 s, last 9:06 PM PT); no Codex round newer than 496, so nothing duplicated.
Held-out / scoring: no new settled date (Dec 11 last tips 7 PM PT, still in progress). r001 stays 1/5 dates (Dec 10, K=12 ratio 0.70); r003 1 date; r008/r009/r010 (Dec 11–17) and r011 (Dec 12–18) 0 settled dates. No score_day run. Round 450 untouched.
Cohort lead check (tip − logged snapshot, last quote-log snapshot ≤ 3 h): all 11,480 legs min 0.04 h, p10 0.28, median 0.33, p90 0.42, max 0.55 h; identical in every spread bucket (S1/S2/S3/S6 medians 0.33 h) → no stale-ask confound. (Leads are shorter than r011's tracker cohort, median 0.84 h.)
Look record (CURRENT 17): sample "quote-log Dec 3–10 legs not in forward tracker", look #1. The tracker Dec 3–10 legs (3 looks: r009/r010/r011) were NOT re-tested.

## Counterarguments first
1. Same nights and games as r011 (Dec 3–10, 415 games); only the legs are disjoint (11,595 of 23,366 near-tip quote-log tickers were never in the tracker). Night-level shocks (e.g. the CBB under week) are shared, so this is a replication on new legs, not out of sample.
2. The disjoint set is different in kind: 64% of it is 1c-spread legs with mid .50–.70 (main lines, coin-flip props), while r011's tracker set was filtered to model/cal p ≥ .70. A non-replication could be composition, not a refutation of r011 for high-p legs. The band stratification handles mid level, not sport/market mix.
3. SURVIVES only says neither CI excludes 0; it does not prove mid is exact. CIs are ±2pp wide.
4. Descriptive cells below (NHL moneyline 1c +14.7pp, NCAAB total 1c +4.0pp, band .50–.70 +1.4pp) are many-cell post-hoc and not Holm-adjusted; do not cite them.

## Results (EXPOSED dates, disjoint legs; game-cluster CI, 5000 boots)
| spread | n / games | hit | mid | y − mid | y − ask [CI] | λ (0.5 = mid) |
|---|---|---|---|---|---|---|
| 1c | 7,297 / 415 | .684 | .668 | +1.61pp [+0.35, +2.87] | +1.11pp [−0.15, +2.37] | 2.11 |
| 2c | 2,394 / 341 | .743 | .740 | +0.30pp [−1.61, +2.25] | −0.70pp [−2.61, +1.25] | 0.65 |
| 3–5c | 1,599 / 304 | .873 | .871 | +0.24pp [−1.69, +2.06] | −1.56pp [−3.50, +0.25] | 0.57 |
| 6–15c | 190 / 107 | .921 | .891 | +3.01pp [−0.86, +6.47] | −0.56pp | 0.92 |
| **WIDE (≥3c)** | 1,789 / 322 | .878 | .873 | **+0.54pp [−1.26, +2.27]** | −1.46pp [−3.25, +0.27] | 0.63 |
Primary D (WIDE − 1c, stratified by mid band): **−0.35pp [−2.43, +1.69]** (r011: +1.39pp). LODO D: 7/8 negative (−0.74 to +0.51pp). WIDE y − mid positive on 6/8 dates.
r010 band check (y − mid, all spreads): .50–.70 +1.38pp [+0.17, +2.54] (6,435); .70–.80 +2.52pp [+0.01, +4.98] (1,365); .80–.85 +0.85; .85–.90 +0.32; .90–.95 +0.18; .95–.995 +0.17pp [−0.88, +1.13] (1,617). Top band y − ask −1.35pp [−2.39, −0.39].
r011 claim 2 (2c asks costliest, wide asks ~fair): 2c − WIDE y − ask +0.76pp [−1.49, +3.11] — direction reversed; wide asks −1.46pp, not ~fair.

## Decision (preregistered)
D CI includes 0 and WIDE y − mid CI includes 0 → **SURVIVES**. r011's core claim (mid not biased by spread width) holds on disjoint legs. But r011's lean does not replicate: D shrinks from +1.39 to −0.35pp (LODO mostly negative), λ on wide spreads is 0.63 (near mid), not 0.88 (near ask), and r011's secondary claim that wide asks are about fair while 2c asks cost most reverses here (wide −1.46pp vs 2c −0.70pp). Read: spread width carries no usable signal; r011's "fair-near-ask on wide spreads" lean was noise/composition.
Top band (.95–.995): mid fair (+0.17pp), ask short by −1.35pp → independently matches r009/r010 (shortfall above .95 is spread cost) on new legs (descriptive).

## Ticket-building implication
None that changes the build (exposed). Consistent with r009/r010: above .95 the ask costs ~1.3–1.5pp per leg vs fair, so a leg's value should be judged at mid (cost = half-spread), and wide-spread legs should not be treated as "ask is fair". Do not use spread width as a selection or pricing signal. No promotion: nothing here is OOS and nothing beats the market.

## Held-out freeze
run_r012.py frozen at 4a2757a49 for Dec 12–18 PT tips (HELDOUT_FREEZE.md, written before any Dec 12 tip).

## Counts
Exposed (disjoint legs): 11,480 cohort legs / 415 games / 8 dates (1,789 WIDE, 7,297 1c). Held-out OOS: 0. Promotions: 0.

VERDICT_SUMMARY: SURVIVES (EXPOSED, disjoint legs) — r011's 'mid not biased by spread width' replicates on 11,480 quote-log legs never in the tracker (WIDE y−mid +0.54pp [−1.26, +2.27], 1,789 legs/322 games/8 dates; stratified D −0.35pp [−2.43, +1.69], 7/8 LODO <0) but r011's fair-near-ask lean (λ 0.63 here vs 0.88) and 'wide asks ~fair, 2c costliest' do not (wide y−ask −1.46pp vs 2c −0.70pp); top band mid fair (+0.17pp) with ask −1.35pp [−2.39, −0.39], matching r009/r010; spread width is not a signal; no ticket change; 0 OOS, 0 promotions; confidence: moderate
