# MR-91 — IDEA-411 ladder-slope guard across served families, and IDEA-410 optimism-ratio legs

Run Dec 26 2026, about 8:25–8:50 PM PT. Offline and read-only. No production code, live daemon, or live DB was touched, and no bets were placed.
PREREG `PREREG.md` (sha256 `f052457b…7c5`) was committed as `c070cf12e` at 8:37 PM PT, before any outcome scoring in this study.

## Counterarguments first
1. **The slope defect looks NFL-only.** Every other served ladder family tracks the market slope (ratio 0.90–1.10) and has zero model monotonicity breaks. IDEA-411's own counterargument holds. Confidence: high for the slope facts.
2. **The "flagged family" outcome test cannot be run on selected legs.** The only flagged serve is the pre-Dec-26 18:38Z NFL alt model. The NFL alt legs on Dec 25–26 slips carry model_p within about 0.005 of the ask (or no model_p at all), so the selector did not use the flat model_p on them. Only 9 settled flagged-family legs exist, across 3 games. Confidence: high that the test is uninformative.
3. **V-411a has an empty cohort.** No Dec 26 slip holds an NFL alt leg priced before 18:38Z (10:38 AM PT). All six slips with Dec 26 NFL alt legs were placed between 4:53 PM and 6:50 PM PT.
4. **IDEA-410: the "top-contributing" legs are not clearly worse than the ask.** On Dec 26 the point estimates are negative, but every CI includes 0. On the two headline high-ratio tickets, the top legs that have settled both hit. Dec 25 points the other way. Confidence: low.
5. **V-410b's answer depends on which legs the shrinkage is fit on.** With the preregistered fit on all quote-log rungs, the ratio collapses. Refitting on training legs with ask ≥ 0.70 (post-hoc) leaves the headline tickets at 1.69–1.81, above the 1.5 collapse line. Strategy Lab's Exp 337, fit on Dec 3–14, also found no full collapse (max 4.46). Treat "collapses" as fit-dependent. Confidence: moderate that shrinkage cuts most of the ratio; low that it collapses it.
6. **`posted_mult` is not the combo price.** It equals 1/Π(side_ask), the product of the single-leg asks. `fair_mult_model` equals 1/Π(p_cal), and p_cal is already partly shrunk. So the recorded ratio compares the product of asks with a calibrated model, not with raw model_p.

## Prior work
- IDEA-411: not done before this run.
- IDEA-410: Strategy Lab claimed it as Exp 337 at 8:22 PM PT and wrote `research/strategy_lab/exp337_idea410_REPORT.md` at 8:30 PM PT (untracked at the time). I saw its verdict before writing the PREREG, so this is a replication check, not a blind look. SL verdict: top-decile legs hit below model_p (high confidence) but sit near the ask; no demonstrated gain from a ratio cap; V-410b did not fully collapse.

## IDEA-411 slope audit (outcome-free; quote_time_log, YES side, ladders with ≥3 distinct lines)
Ladder key: props = snapshot × event × player; spreads = snapshot × event × team; totals = snapshot × event. This differs from round 540, which grouped both teams of a spread event together. That is why the flat NFL spread slope here is −0.00433/pt, against round 540's −0.00363.

| Family | Ladders | Games / dates | Median model slope | Median ask slope | Ratio | Ladders with model break | Ladders with ask break | Flag |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| NBA 3PT | 21,642 | 117 / 18 | −0.1833 | −0.1890 | 0.970 | 0% | 2.0% | no |
| NBA AST | 21,761 | 117 / 18 | −0.1296 | −0.1340 | 0.967 | 0% | 0.9% | no |
| NBA PTS | 25,434 | 117 / 18 | −0.0454 | −0.0506 | 0.898 | 0% | 0.1% | no |
| NBA REB | 24,658 | 117 / 18 | −0.1257 | −0.1310 | 0.959 | 0% | 0.2% | no |
| NHL PTS | 10,895 | 109 / 15 | −0.2409 | −0.2550 | 0.945 | 0% | 0.0% | no |
| CBB spread | 22,715 | 558 / 18 | −0.0207 | −0.0188 | 1.099 | 0% | 27.8% | no |
| CBB total | 14,296 | 559 / 18 | −0.0190 | −0.0193 | 0.984 | 0% | 30.5% | no |
| NFL spread, flat v2-frozen | 2,742 | 48 / 13 | −0.00433 | −0.02395 | **0.181** | 0% | 2.8% | **yes** |
| NFL total, flat v2-frozen | 1,371 | 48 / 13 | −0.00144 | −0.02383 | **0.060** | 0% | 0% | **yes** |
| NFL spread, alt_dist-v1 | 38 | 2 / 1 | −0.0205 | −0.0206 | 0.992 | 0% | 0% | no |
| NFL total, alt_dist-v1 | 181 | 11 / 2 | −0.0233 | −0.0240 | 0.973 | 0% | 0% | no |
| NBA spread / total alts | — | — | — | — | — | — | — | **not served**: 0 of 114,576 and 0 of 100,746 YES rows have model_p |
| NHL spread / total alts | — | — | — | — | — | — | — | **not served**: 0 of 22,088 and 0 of 49,698 YES rows have model_p |

- Model monotonicity breaks are 0 in every family. The served ladders are monotone by construction, and the market ask is the side that breaks monotonicity (CBB ladders most of all).
- CBB quote-log model_p stops at Dec 24 00:40Z. forward_tracker has no NBA or NHL alt rows either.
- Confidence: high.

## IDEA-411 outcome arm: selected legs (distinct ticker-side on placed Dec 25–26 slips), game-clustered bootstrap B=2000
| Group | Settled legs (games) | Unsettled | Hit − ask [95% CI] |
|---|---:|---:|---|
| Flagged family (NFL spread/total) | 9 (3) | 2 | −0.002 [−0.395, +0.115] |
| Unflagged audited ladder families | 194 (17) | 34 | +0.001 [−0.045, +0.045] |
| Flagged − unflagged | | | −0.004 [−0.410, +0.138] |

Dec 26 selected legs in audited families, settled / unsettled:
- NBA 3PT: 12 / 2, hit − ask −0.090 [−0.383, +0.167]
- NBA AST: 11 / 7, +0.068 [−0.062, +0.190]
- NBA PTS: 28 / 5, +0.013 [−0.116, +0.114]
- NBA REB: 45 / 10, −0.030 [−0.109, +0.046]
- NHL PTS: 12 / 9, +0.091 [+0.087, +0.099]
- NBA/NHL alt spread and total legs carry no model_p. Settled counts are 1–2 legs each, except NHL spread and total, which are mostly unsettled (9 and 10).

Supporting universe check (quote_time_log canonical snapshot, Dec 3–26 settled; not preregistered as primary). Model Brier minus ask Brier:
- Flat NFL spread: +0.106 [+0.075, +0.135]. Flat NFL total: +0.117 [+0.081, +0.151]. The flat serve is clearly worse than the ask.
- NBA props: +0.0015 to +0.0056. NHL PTS: about +0.001.
- CBB spread: +0.017. CBB total: +0.010. Both are worse than the ask on Brier even though their slopes are fine.
- About 20–30% of historical canonical rows have no binary settlement in the caches and were excluded.

## V-411a
- Six Dec 26 slips hold NFL alt legs on WAS@MIN: D26LIVE_PROT_1000X, D26LIVE_PROT_500X, D26LIVE_PROT_100X_B, and untracked J433D7LNP, 32KXFZM2M, ODN7H3D7K.
- Placement times run from 00:53Z to 02:50Z on Dec 27, all after 18:38Z. The quote-log source at the last snapshot before each placement is alt_dist-v1.
- **Slips priced before 18:38Z: 0.**
- Descriptive only: WAS4 NO and WAS5 NO missed, and Under 50 hit. The 32KXFZM2M / ODN7H3D7K legs (MIN28 NO, Under 56) are unsettled. All four graded slips lost.

## IDEA-410
Reconstruction:
- posted_mult = 1/Π side_ask on every ticket checked.
- fair_mult_model = 1/Π p_cal, except D26_COS089_20 (14.00 recorded vs 14.879 from its legs).
- Recorded ratios: D26_80_500X 5.854, D26_80_1000X 7.539. Raw model_p ratios are 7.553 and 10.246.

Top-3 contributing legs per ticket, distinct ticker-side, Dec 26 tickets:

| Ranking | Group | Settled / unsettled | Hit | Ask | Model | Hit − ask [95% CI] | Hit − model [95% CI] |
|---|---|---|---:|---:|---:|---|---|
| by log(p_cal/ask), primary | top | 27 / 17 | 0.815 | 0.870 | 0.901 | −0.055 [−0.186, +0.067] | −0.086 [−0.208, +0.027] |
| | other | 219 / 67 | 0.881 | 0.889 | 0.886 | −0.007 [−0.037, +0.024] | |
| by log(model_p/ask) | top | 23 / 16 | 0.739 | 0.857 | 0.891 | −0.118 [−0.313, +0.032] | −0.152 [−0.339, −0.008] |
| | other | 223 / 68 | 0.888 | 0.890 | 0.887 | −0.002 [−0.027, +0.030] | |
| modeled legs only (market-mid proxy legs removed) | top | 19 / 13 | 0.842 | 0.848 | 0.897 | −0.006 [−0.132, +0.135] | |

- Top − other, hit − ask: −0.048 [−0.165, +0.060] with p_cal ranking; −0.117 [−0.291, +0.011] with model_p ranking.
- Headline tickets D26_80_500X and D26_80_1000X: the top-3 legs are 3 distinct legs. 2 are settled and both hit (hit − ask +0.270). The other 21 settled legs hit − ask −0.107 [−0.307, +0.046]. The third top leg, Wagler PTS U19.5 NO, is unsettled.
- Dec 25 (V-410a overlap), ranked by model_p: top 25 settled, hit − ask +0.035 [−0.089, +0.165]; other +0.031.
- Reading: the top legs hit below model_p, which matches SL. Whether they beat the ask is unresolved. Confidence: moderate that they fall short of model_p; low on beating or missing the ask.

## V-410b
Preregistered fit: quote_time_log canonical legs with game_date_pt ≤ Dec 25, 71,361 settled ticker-sides. p = ask + w·(model_p − ask), with w fit per series × side.
Weights:
- NBA PTS NO 0.05, PTS YES 0.11
- NBA REB NO 0.13, REB YES 0.28
- NBA AST NO 0.08, AST YES 0.10
- NBA 3PT NO 0.19, 3PT YES 0.30
- NHL PTS NO 0.23, PTS YES 0.49

| Dec 26 tickets with recorded ratio (n=20) | Median | Max | >1.5 | >3 |
|---|---:|---:|---:|---:|
| Recorded (p_cal) | 1.367 | 7.539 | 10 | 3 |
| Raw model_p | 2.250 | 10.246 | 18 | 5 |
| Shrunk raw model_p | 1.147 | 1.304 | 0 | 0 |
| Shrunk p_cal | 1.066 | 1.275 | 0 | 0 |

- Headline tickets after shrinkage: D26_80_500X goes from 5.854 to 1.271 (shrunk raw) or 1.247 (shrunk p_cal). D26_80_1000X goes from 7.539 to 1.304 or 1.275.
- Under the preregistered rule, **the ratio collapses**.
- Post-hoc sensitivity, refitting on training legs with ask ≥ 0.70 (weights 0.24–0.45 for NBA props): D26_80_500X goes to 1.813 / 1.687 and D26_80_1000X to 1.973 / 1.812. D26_80_250X goes to 1.52. **No collapse** under the same rule.
- Settled Dec 26 ticket legs (n=246): Brier ask 0.10785, shrunk 0.10779, raw model 0.10927. Shrunk − ask = −0.00007 [−0.00060, +0.00037]. Shrinkage ties the ask; it does not beat it.
- Disagreement with SL Exp 337: SL fit on Dec 3–14 and got a main-ticket max of 4.457 after shrinkage. The result is sensitive to the fit sample.

## Files
`slope_audit.py`, `slope_audit.json`, `common.py`, `outcomes.py`, `idea411_outcomes.json`, `selected_by_slate_family.json`, `family_universe.py`, `family_universe.json`, `idea410.py`, `idea410_results.json`, `v410b_sensitivity.py`, `v410b_sensitivity.json`.
`ladders.csv` (29 MB per-ladder detail, regenerable from slope_audit.py) is left uncommitted.
Note: `idea410_results.json` stores the V-410b ratios inverted (model/ask direction) in `ratio_*` fields. The REPORT values are the corrected posted/model direction.
