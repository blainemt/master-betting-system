# RESULTS R20 — persistence of Kalshi pricing residuals (prereg 5ba37e9a)

Run: research/edge_lab/r20_run.py → results_r20.json. Walk-forward Oct 28–Nov 13, fits on earlier PT dates only, features from strictly
earlier PT dates only, real Kalshi ask+fee, game-clustered bootstrap (4,000, seed 20), BH q=.10 over 16 endpoints. Spec followed exactly.

| ID | Cohort | OOS rows/games | dLL C−B [95% CI] | q_LL | Bets/games | ROI at ask+fee [95% CI] | q_ROI | Verdict |
|---|---|---:|---|---:|---:|---|---:|---|
| R20-01 | NBA props ~ player identity residual (shrunk n+3) | 19544/108 | -0.00047 [-0.00110, +0.00013] | 1.00 | 388/20 | -4.1% [-15.9%, +7.1%] | 1.00 | NOT_GO |
| R20-02 | NHL props ~ player identity residual | 9690/98 | -0.00031 [-0.00240, +0.00199] | 1.00 | 1151/80 | -9.7% [-19.3%, -0.1%] | 1.00 | NOT_GO |
| R20-03 | NBA props ~ last-game surprise e | 19544/108 | -0.00053 [-0.00120, +0.00014] | 1.00 | 417/43 | -4.1% [-15.5%, +7.3%] | 1.00 | NOT_GO |
| R20-04 | NHL props ~ last-game surprise e | 9690/98 | -0.00071 [-0.00315, +0.00161] | 1.00 | 954/65 | -10.6% [-20.9%, -0.6%] | 1.00 | NOT_GO |
| R20-05 | NBA props ~ 3-day market regime mean(y−mid) | 21043/108 | -0.00015 [-0.00088, +0.00052] | 1.00 | 781/34 | -9.3% [-16.9%, -1.9%] | 1.00 | NOT_GO |
| R20-06 | NHL props ~ 3-day market regime | 10858/103 | -0.00313 [-0.00593, -0.00080] | 1.00 | 1495/40 | -6.6% [-14.0%, +1.2%] | 1.00 | NOT_GO |
| R20-07 | NBA TOTAL ~ two teams' prior TOTAL residual | 3016/104 | -0.01182 [-0.05078, +0.01605] | 1.00 | 1533/89 | +2.9% [-8.6%, +14.1%] | 1.00 | NOT_GO |
| R20-08 | NHL TOTAL ~ two teams' prior TOTAL residual | 587/65 | -0.00205 [-0.00450, +0.00043] | 1.00 | 220/58 | -11.9% [-27.4%, +4.2%] | 1.00 | NOT_GO |

**Verdict: all 8 NOT_GO, every q = 1.00 (0.9975), nothing promoted, no paper lead.** No dLL CI excludes zero favourably.
Notes:
* Kalshi's own past pricing errors do not persist: player identity residual, last-game surprise, the 3-day market-wide residual and teams'
  prior total residuals add nothing to the recalibrated Kalshi mid. R20-06 (NHL regime) is significantly WORSE than B (dLL CI below 0).
* ROI CIs for R20-02/04 (NHL) and R20-05 (NBA) lie entirely below 0 (selected bets lose ~9–11% at ask+fee) — the residual features pick bad bets.
* R20-07 NBA TOTAL is the only positive ROI (+2.9% [−8.6, +14.1], 1,533 bets/89 games) with null dLL; not significant (q=1.00).
* Descriptive: mean prior team TOTAL residual NBA −2.1 rungs (overs historically overpriced on the ladder), absorbed by B's intercept.
Do not retest player-identity, last-game, recent-regime or team-total residual persistence of Kalshi ladder prices on this data.
