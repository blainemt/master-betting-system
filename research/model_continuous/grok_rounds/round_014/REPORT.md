# Round 014 — Do high-line NBA points NO legs ("cushion") beat the Kalshi ask?
Paper only. Prereg: PREREG.md (commit before scoring). Code: fetch_box.py (ESPN public box scores, 381 final 2026-27 regular-season games Oct 20–Dec 14 → box.jsonl), run_r014.py, z secondary in z_secondary.log. Rows: rows_2026-12-03_2026-12-13.csv.

## Counterargument first
- Every number here is EXPOSED. r007 and daily/ already scored NBA props in aggregate on these nights. Only the cushion cut is new. The DISC/CONF split is by date, but neither half was frozen before its games.
- 648 legs but only 48 games. Legs on the same game and the same player's ladder are highly correlated, so the game-clustered CIs are wide (±2.5–4pp).
- The preregistered LOW group (line below season average, c<0) is nearly empty. Only 1 leg in the .80–.97 NO band has c<0. Any NO points leg the market prices at 80%+ already sits about 8 points above the player's average (median c = +7.8; 88.9% have c ≥ 5). So "high line" and "high NO price" are almost the same thing, and the H2b HIGH-vs-LOW contrast (+80pp) is a 1-leg artifact. It is not reported as a result.

## Cohort
forward_tracker last pre-tip snapshot, nba player_points NO, ask .80–.97, lead ≤ 4 h (q10/median/q90 0.33/0.87/2.78 h), ≥ 5 prior games. 648 legs / 48 games / 10 tip dates (Dec 3–13; no NBA legs Dec 9 or 14). Kalshi results matched the ESPN box score on 1,691/1,691 finalized legs (100%).

## Results (y − ask in pp, game-clustered bootstrap 95% CI)
| split | legs/games/dates | hit vs ask | all y−ask | slope per point of cushion | HIGH c≥5 y−ask | HIGH y−mid |
|---|---|---|---|---|---|---|
| POOLED | 648/48/10 | .875 vs .886 | −1.09 [−3.63, +1.36] | +0.02 [−1.19, +1.21] | −1.61 [−4.36, +1.04] (n=576) | −0.77 [−3.51, +1.89] |
| DISC Dec 3–8 | 288/20/6 | .889 vs .887 | +0.15 [−3.08, +3.32] | +0.01 [−1.19, +1.43] | −0.76 [−4.70, +2.60] | +0.11 |
| CONF Dec 10–13 | 360/28/4 | .864 vs .885 | −2.08 [−5.78, +1.43] | +0.00 [−1.83, +1.95] | −2.28 [−6.27, +1.65] | −1.47 |

- Secondary z-score (line vs average in SDs): slope +0.41pp per SD [−5.39, +6.73]. By z quartile, y−ask is −1.0, −1.3, +0.2 and −2.2pp. The largest-cushion quartile is not better.
- Within ask bands (descriptive): .92–.97 with c ≥ 10 came in at −3.6pp (n=76), and .80–.86 with c 0–5 at +6.1pp (n=44). There is no monotone pattern and nothing clears noise.
- Deviation (descriptive, not preregistered): band-stratified HIGH(c≥5) minus REST(c<5) was −4.98pp [−14.18, +4.65]. If anything, more cushion did worse.
- H3, one safer rung (NO at T+5 vs NO at T, same player-game; 85 pairs/39 games): lower rung −7.44pp (ask .827), upper rung −5.14pp (ask .957). The paired difference was +2.29pp [−4.45, +10.13], so it is not significant. The upper rung loses less per leg in absolute pp, but the CI spans zero.
- Model p on the cohort: Brier 0.1072 vs ask 0.1074, which is a tie. corr(model_p − ask, c) = +0.50, so the model already leans toward high-cushion NO legs, and that lean earns nothing.

## Verdict (preregistered rule)
INCONCLUSIVE, but in substance there is no cushion effect. H1 fails: the slope is about 0 in both splits. H2 fails: the pooled HIGH CI includes 0, and both splits are below 0. The FALSIFIED threshold was not reached either, since no CI is entirely below 0. High-line points NO legs hit at about the mid and about 1–2pp under the ask, the same as every other top-band family (r009–r013).

## OT736F question
A 28-leg ticket built from these legs is priced fairly by the market leg by leg. No evidence here lets selection on "line well above usual scoring" turn a ~3–5% parlay into anything much higher. With legs about −1.1pp under the ask, 28 legs compound to roughly 0.70× the ask product ((1 − 0.011/0.886)^28 ≈ 0.70), which agrees with r013's 0.74× at K=12.

## Ticket building
No change. Do not boost or prefer NO points legs for cushion. Price them at the mid minus spread like any other leg. The model's preference for high-cushion NO adds nothing over the ask.

## Exposed vs held-out
Exposed: 648 cohort legs plus 85 rung pairs. Held-out: 0 this round. Frozen forward held-out: Dec 15–21 tip dates (run `python3 run_r014.py --from 2026-12-15 --to 2026-12-21` after a fetch_box.py refresh to 2026-12-21). Promotions: 0.

VERDICT_SUMMARY: NBA points NO cushion (line − season ppg) shows no edge vs ask (exposed): 648 legs/48 games/10 dates, slope +0.02pp per point [−1.19, +1.21], HIGH c≥5 y−ask −1.61pp [−4.36, +1.04] (y−mid −0.77), both splits ≤0; safer rung +2.29pp [−4.45, +10.13] n.s.; 88.9% of .80–.97 NO legs already have c≥5 so cushion ≈ price; INCONCLUSIVE by rule, no ticket change; held-out frozen Dec 15–21; confidence: moderate
