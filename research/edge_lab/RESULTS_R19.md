# RESULTS R19 — rest/B2B, quote depth, Dabble-vs-Kalshi, home flag, blowout spread (prereg 37ce8043)

Run: research/edge_lab/r19_run.py → results_r19.json. Walk-forward Oct 28–Nov 13, fits on earlier PT dates only, real Kalshi ask+fee,
game-clustered bootstrap (4,000, seed 19), BH q=.10 over 16 endpoints. Spec followed exactly; no post-hoc changes.

| ID | Cohort | OOS rows/games | dLL C−B [95% CI] | q_LL | Bets/games | ROI at ask+fee [95% CI] | q_ROI | Verdict |
|---|---|---:|---|---:|---:|---|---:|---|
| R19-01 | NBA player props ~ rest diff (B2B own − opp) | 21043/108 | -0.00002 [-0.00024, +0.00020] | 1.00 | 0/0 | n/a [n/a, n/a] | 1.00 | NOT_GO |
| R19-02 | NBA TOTAL ~ #B2B teams | 3132/108 | -0.00189 [-0.00477, +0.00099] | 1.00 | 2014/108 | +0.5% [-13.4%, +14.9%] | 1.00 | NOT_GO |
| R19-03 | NHL goals/points ~ rest diff | 10858/103 | -0.00070 [-0.00217, +0.00066] | 1.00 | 862/46 | -9.1% [-22.4%, +3.8%] | 1.00 | NOT_GO |
| R19-04 | NHL TOTAL ~ #B2B teams | 767/85 | -0.00099 [-0.00298, +0.00078] | 1.00 | 379/82 | -2.7% [-14.9%, +8.9%] | 1.00 | NOT_GO |
| R19-05 | NBA+NHL props ~ ln(1+YES ask size) | 34399/227 | -0.00008 [-0.00016, +0.00000] | 1.00 | 0/0 | n/a [n/a, n/a] | 1.00 | NOT_GO |
| R19-06 | NBA+NHL props ~ Dabble no-vig − Kalshi mid (logit) | 2631/88 | -0.00269 [-0.00495, -0.00057] | 1.00 | 309/29 | -9.2% [-22.2%, +3.0%] | 1.00 | NOT_GO |
| R19-07 | NBA+NHL props ~ home flag | 34399/227 | -0.00025 [-0.00084, +0.00033] | 1.00 | 389/16 | +0.3% [-8.4%, +8.8%] | 1.00 | NOT_GO |
| R19-08 | NBA P/R/A ~ |spread centre| (blowout) | 15516/113 | +0.00002 [-0.00026, +0.00032] | 1.00 | 270/12 | -2.8% [-7.3%, +2.1%] | 1.00 | NOT_GO |

**Verdict: all 8 NOT_GO, every q = 1.00, nothing promoted, no paper lead.** No dLL CI excludes zero favourably. R19-06 (Dabble) and R19-05
(ask size) have dLL CIs entirely on the unfavourable side (C worse than the recalibrated market).
Notes:
* R19-01 and R19-05 never cleared the +2c edge threshold (0 bets): the fitted c is ≈0.
* R19-06: Dabble match gave 3,207 rows (102 games), 2,631 OOS; mostly Nov 12–13. Bets 309 in 29 games (<60), ROI −9.2% [−22.2, +3.0].
  Dabble board decimals (no app multipliers) add nothing beyond the Kalshi mid; the recalibrated Kalshi mid also beats raw Dabble-adjusted.
* R19-07/08 bet counts concentrate in 16/12 games (the 2c rule rarely fires), far below the 60-game floor either way.
* B2B coverage: schedule from game_events (ET date); events without a match or with a team's first game dropped.
* Descriptive: mean rest differential ≈ 0 (sd 0.46 NBA, 0.42 NHL); mean B2B count per NBA game 0.34, NHL 0.23.
Do not retest Kalshi rung pricing as a function of rest/B2B, resting YES-ask depth, Dabble board no-vig, home flag or |spread| on this data.
