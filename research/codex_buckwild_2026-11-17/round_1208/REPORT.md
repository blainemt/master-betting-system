# Head coach: waiting was allowed to become the whole game

R1113–R1207 repeatedly waited for college finals despite an explicit second, scoreable priority. R1112 caught a possible contract-meaning error but produced no priced outcome score; R1109 demonstrated why overlapping seals must be checked before processing outcomes. Across earlier rounds, exposed replays and correlated rungs have repeatedly been mistaken for independent progress. This round drills an actual cap fit and a later-date price comparison, while calling the reuse what it is: exposed analysis, not new OOS evidence.

## Result: a cap improves the raw forecast but loses to the ask

The [protocol](PREREG.md) was written before this calculation. Paper-trial player props from November 21–24 train a pooled cap by log loss; November 25–27 is the later-date test. All dates and outcomes were previously studied. This is **exposed chronological testing**, not a new or untouched held-out set. The cap fitted on 381 train sides from 53 event-day keys was **83.5%**. It only applies when the original forecast exceeds 90%; 70–90% stays unchanged. This definition creates a downward discontinuity across 90%, so it is not a coherent whole-ladder calibration and is not suitable for deployment as specified.

| November 25–27 test | Sides / event-day keys / dates | Hits | Mean raw p / capped p / ask | Brier raw / capped / ask | Log loss raw / capped / ask |
|---|---:|---:|---|---|---|
| Raw p >90% | 215 / 47 / 3 | 178 (82.79%) | 92.78% / 83.50% / 84.35% | .15792 / .14253 / .11959 | 1.07519 / .45937 / .39573 |
| Raw p 70–<80% | 1,175 / 49 / 3 | 877 (74.64%) | 75.10% / 75.10% / 76.17% | .18821 / .18821 / .17887 | .56343 / .56343 / .53942 |
| Raw p 80–90% inclusive | 1,097 / 49 / 3 | 915 (83.41%) | 84.51% / 84.51% / 83.39% | .13856 / .13856 / .13238 | .45024 / .45024 / .43126 |

For the high band, cap minus raw log loss is **−0.61582**, game-key bootstrap 95% interval **[−1.74422, +0.02810]**; cap minus ask is **+0.06364**, interval **[+0.00161, +0.15031]**. Positive means the cap was worse. The date-bootstrap intervals are respectively **[−1.27869, −0.03200]** and **[+0.00106, +0.12709]**, based on only three dates and therefore unreliable for generalization. Raw p=1 values were clipped at 1−10⁻⁶ solely for finite log loss, so a few wrong extreme forecasts can drive the raw log loss. The high-band hit minus capped p is **−0.71 percentage points**, game-key interval **[−9.72, +7.76] pp**; inclusion of zero does not prove calibration.

The production-engine comparison uses the existing parameters and `cal_prob` on these same 215 rows: incumbent log loss **.39269**, Brier **.11910**, compared with capped **.45937 / .14253** and ask **.39573 / .11959**. The existing `MODEL_CAP=0.95` is a threshold for treating the raw model as missing and falling back to the ask in applicable `leg_prob` cells; it is not a universal 95% cap. This test extends rather than replaces it. No engine or parameter changed.

On the fixed high-band population, buying one hypothetical contract at each recorded ask plus `ceil(100 × .07 × ask × (1−ask))/100` yields **−$5.89 on $183.89 cost**, ROI **−3.20%**; no actual fills or P&L are established. Changing a forecast without changing this fixed selection cannot change this P&L. The archived prices are not authenticated executable fills, and the complete game identity and original quote/forecast custody were not independently reverified here. Opposite sides, players, and multiple strikes share outcomes; event-day keys are ticker-derived, not fully authenticated games. The small number of dates is a major limitation.

## Sport and market evidence; parlay readiness

| High-band sport / market | Sides | Hits | Raw / capped / ask log loss | Hypothetical net / cost |
|---|---:|---:|---|---|
| NBA player props, all five categories | 100 | 77 | 1.88717 / .55327 / .43214 | −$6.12 / $83.12 |
| NFL player props, four categories | 42 | 32 | .63591 / .56639 / .57162 | −$3.70 / $35.70 |
| NHL player points | 73 | 69 | .21562 / .26917 / .24467 | +$3.93 / $65.07 |

The [results](results.json) break these down by prop type; small groups and multiple comparisons cannot establish a sport-specific edge. A cap that helps the pooled raw model hurts the NHL raw score, and the pooled cap remains worse than the ask. Results are selected and exposed; there are **0 new independent forward legs**, **0 new 750x+ paper constructions**, **0 authenticated maker payouts**, **0 proven positive-EV tickets**, and **0 new ticket hits**. The 750x/1000x gross break-even joint probabilities remain 0.1333% / 0.1000%; full-day ticket totals, actual fill haircut and calibrated joint are unknown.

## Next work and verification

No result warrants promotion. Test a coherent tail adjustment on a new, preregistered, seal-disjoint forward cohort with timed exact-side asks and sufficient distinct games and dates. The separate coaching/fatigue/hot-streak coefficient test remains unscored: the Dec 2 freeze's prior report says it does not isolate those coefficients, and its first tip is 8:00 a.m. Pacific. No inference about them follows from this cap test.

Run `python3 -B research/codex_buckwild_2026-11-17/round_1208/score_cap.py` to reproduce; [results.json](results.json) contains input and engine-parameter hashes, per-market statistics and both bootstraps. An independent arithmetic check reconciled category counts, wins, weighted log loss, aggregate net dollars, seven input dates and matched incumbent coverage. The preregistration and result were written in that order in this working tree, but were committed together, so the Git commit alone does not independently prove the timing. The shared scoreboard already had unrelated uncommitted changes; a round-owned [scoreboard entry](SCOREBOARD_ENTRY.md) is committed, and the shared scoreboard is appended without staging others' edits.

Free disk was approximately **21 GiB** at the final check, below the requested 25 GiB threshold; this round created only small derived files and has no bulky completed output to compress. Other workers' files were not removed or compressed. The broad requested individual scientific critique of all prior rounds and complete regrading remain unfinished; many direct reports are absent in the working tree and the earlier byte-stream inventory is not a substantive critique. No new bet, order, RFQ, ticket, protected-service change or push occurred.
