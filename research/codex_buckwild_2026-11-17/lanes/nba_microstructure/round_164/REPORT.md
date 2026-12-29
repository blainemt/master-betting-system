# Head coach: shrink the tail, then make it beat the market

R163 showed that thin exposed rest and form data are not enough to beat the ask. R1208's raw-probability cap also lost to the existing engine and created a discontinuity. This round tested a different, signed market-anchored shrink on the same previously exposed dates. **Verdict: NOT_GO for promotion.** It improves the raw tail's log loss but loses to the ask and current engine, and the fixed paper selection loses after fees. There are no new independent forward observations.

The [protocol](PREREG.md) was committed as `a9f8d92c5` before fitting or scoring. Training on November 21–24 had **381 high-tail sides, 53 ticker-derived event-day keys, four dates and 318 hits**. On the grid, the fitted weight was **+0.226**: for original p >90%, the candidate is `clip(ask + 0.226 × (raw − ask), 0.01, 0.99)`; lower forecasts are unchanged. The sign could have been negative. This is a chronological split of **already-exposed player-prop data**, not an untouched holdout or new OOS proof. Related player rungs and sides are dependent. Ticker event keys, quote/forecast timing, settlement rules, orderbook depth and actual fills were not independently authenticated. The cutoff can introduce a discontinuity across 90%; this is not a coherent whole-ladder model.

| November 25–27, p >90% | Mean p | Hit − p | Brier | Log loss |
|---|---:|---:|---:|---:|
| Raw | 92.78% | −9.98 pp | 0.15792 | 1.07519 |
| Candidate | 86.25% | −3.46 pp | 0.12396 | 0.40516 |
| Recorded ask | 84.35% | −1.56 pp | 0.11959 | 0.39573 |
| Current engine | 84.98% | −2.19 pp | 0.11910 | 0.39269 |

The test has **215 sides, 47 event-day keys, three dates and 178 hits**. Candidate minus ask log loss is **+0.00943**, event-key bootstrap 95% interval **[−0.00324, +0.02681]**, exploratory two-sided sign p **0.3084**, BH q **0.3084**. Candidate minus engine is **+0.01247 [ +0.00138, +0.02974 ]**, p **0.0052**, BH q **0.0104**. The BH family contains the two preregistered primary comparisons, not the many prior exposed tests; neither it nor the fixed-prediction bootstrap accounts for prior exploration, fitted-weight uncertainty or only three dates. The apparent difference from the engine is descriptive, not a clean independent significance claim. Candidate minus raw is **−0.67003 [−1.95054, −0.00560]**; raw p=1 was clipped solely for finite scoring, so a few misses at extreme predictions can dominate. Calibration hit minus candidate has event-key interval **[−9.70, +2.80] pp**, not proof of calibration.

| Original model band, later dates | Sides / hits | Mean raw p | Raw / ask Brier | Raw / ask log loss |
|---|---:|---:|---:|---:|
| 70–<80% | 1,175 / 877 | 75.10% | .18821 / .17887 | .56343 / .53942 |
| 80–90% | 1,097 / 915 | 84.51% | .13856 / .13238 | .45024 / .43126 |
| Combined 70–90% | 2,272 / 1,792 | 79.65% | .16424 / .15642 | .50878 / .48719 |

The candidate leaves these three overlapping summaries unchanged; aggregate calibration alone does not make it superior to the ask. These data are the same exposed paper-trial cohort scored by R1208, not incremental legs.

A fixed rule selected high-tail sides when candidate probability exceeded recorded ask plus rounded `0.07 × ask × (1−ask)` fee. It selected **116 sides / 37 event-day keys**, with **89 hits**. Buying one hypothetical contract each costs **$94.68** and nets **−$5.68**, ROI **−6.00%**; event-key 95% interval for profit per contract is **[−$0.117, +$0.032]**. At ask +1 cent, capped at 99 cents, and recomputed fees, cost is **$95.78**, net **−$6.78**, ROI **−7.08%**. Archived asks are not verified fills; fee rounding is per contract. A forecast change by itself cannot change P&L on a fixed selection.

| High-tail player props | Sides / hits | Candidate / ask log loss | Candidate hit − p | All-side hypothetical net / cost |
|---|---:|---:|---:|---:|
| NBA | 100 / 77 | .45570 / .43214 | −7.49 pp | −$6.12 / $83.12 |
| NFL | 42 / 32 | .57683 / .57162 | −9.39 pp | −$3.70 / $35.70 |
| NHL | 73 / 69 | .23716 / .24467 | +5.46 pp | +$3.93 / $65.07 |

[Results](results.json) include the separate prop markets, Brier, calibration, raw/engine comparisons, date and event-key intervals, hashes and costs. The sport and market results are small, correlated, selected and descriptive; they do not establish sport-specific edges. The separate arithmetic [verification](verification.json) reconstructed source rows, checked the grid against an independent continuous optimizer, and reconciled all four scores, selected counts and paper costs. Reproduce using `python3 -B` on [score.py](score.py) and [verify.py](verify.py). Verification does not establish source custody or executability.

The requested coaching, fatigue and hot-streak direction was already scored on exposed proxies: R1209 and R1211 covered rest and a coaching-decision proxy, while lane R163 covered rest and winning-form proxies; all had tiny later samples and lost to the ask. These are not authentic forward tests of measured coaching, player fatigue or hot hand. Next drill: use separately frozen, seal-disjoint, timestamp-authenticated player and game-line data with more independent games and preregistered human-factor features. The Dec 2 college freeze awaits finals after the first 8:00 AM Pacific tip plus its original identity and seal gates. R803 remains **WAITING** on its existing December 18 noon Pacific and finality, native-rules and overlapping-seal gates; it was not opened or retired.

Parlay readiness: **0 new independent graded forward legs, 0 new 750x+ paper tickets, 0 authenticated maker payouts, 0 proven positive-EV tickets and 0 new hits**. Gross 750x and 1000x break-even joint chances are **0.1333% and 0.1000%**, before costs; joint calibration and actual fill haircut remain unknown. No bets, orders, RFQs, tickets, protected-service changes or push. The broad requested individual critique of every prior report was not completed.
