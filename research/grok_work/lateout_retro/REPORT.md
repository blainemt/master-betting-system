# Late-Out teammate factor — retro on disjoint dates (2026-11-11 ~00:05 PT, paper only, promotion=false)
Hypothesis (from Nov 10, fixed before this look): teammates of players listed Questionable/DTD/Doubtful in the pregame forecast who then did not play → model under-prices their overs (mean p < hit) and market LL < model LL.
Panels: retro_panel.py (= daily_panel/freeze_panel.py with fixed quote cutoff 20:00 UTC = noon PT) on Nov 5/6/7; forecast pmf as filed (generated before tip); ESPN boxes fetched 23:55 PT (Nov 5–7 boxes were missing locally). Nov 9 gives 0 Kalshi prop rows before noon PT (recorder gap) → excluded.
Cohort = rows for teams with ≥1 such player (proxy for late Out; forecast status + absent from box).

| date | cohort rows/teams | model p | market | hit | LL model | LL mkt | other: model p / hit, LL model / mkt |
|---|---|---|---|---|---|---|---|
| Nov 5 | 0 | – | – | – | – | – | 0.398/0.415, 0.512/0.494 |
| Nov 6 | 671/7 | 0.414 | 0.420 | 0.428 | 0.511 | 0.489 | 0.434/0.394, 0.523/0.497 |
| Nov 7 | 124/1 | 0.428 | 0.393 | 0.419 | 0.447 | 0.477 | 0.406/0.393, 0.493/0.472 |
| Nov 10 (proxy, incl. LAC Christie) | 411/4 | 0.364 | 0.400 | 0.350 | 0.500 | 0.472 | 0.407/0.374, 0.484/0.471 |
Pre-stated success per date: Nov 6 yes; Nov 7 no; Nov 10 proxy no. Model-minus-market LL deficit is NOT larger in the cohort than in other rows on Nov 6 (0.022 vs 0.026) or Nov 7 (−0.030 vs +0.021).
Verdict: NULL. Deferring to market helps broadly, not specifically for late-Out teammates. No vacated-usage refresh work until a larger cohort (≥10 teams over ≥3 dates) shows a bigger deficit.
Side finding (descriptive, 4 dates): on non-cohort rows the model's mean over p exceeds the hit rate on 3/4 dates (Nov 6 +0.040, Nov 7 +0.013, Nov 10 +0.033; Nov 5 −0.017). That's general over-side overconfidence, consistent with the selected-leg overconfidence notes. Candidate next test: fixed over-side shift vs market, LOGO across these dates.

## CORRECTION to Nov 10 work (team label)
Tyler Herro is on MIL in this season's forecast and box (game 401909960 MIL@NY), not MIA. The pre-declared "teammates of Hart/Herro/Markkanen" sensitivity was meant to be NY/MIL/UTAH; my 22:35 and 23:13 runs used NY/MIA/UTAH by mistake. Recomputed on the frozen Nov 10 panel:
- Excluding NY/MIL/UTAH (1,073 rows): LL model 0.4744, 50/50 0.4665, form C 0.4655, market 0.4651; minutes-gap diff −0.002 (null), rule 0.4744 vs incumbent 0.4779.
- Only NY/MIL/UTAH (294 rows): model p 0.355, market 0.401, hit 0.374; LL model 0.5416 vs market 0.4936; minutes-gap diff +0.099.
So the qualitative Nov 10 conclusions stand (minutes-gap gain sits in late-Out teams; elsewhere the gap effect is null), but the earlier statement that "50/50 is the best column off the late-Out games" is wrong: off those games market ≈ form C ≈ 50/50 (0.4651/0.4655/0.4665), all better than the model (0.4744).
