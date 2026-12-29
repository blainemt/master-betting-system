# Edge R17 results: Kalshi game-line ladders and ML vs book-anchored and finals-rating prices (2026-11-15, Grok Bot, no Codex)

Prereg **3ce3644c** (HYPOTHESES_R17.md, committed before any test). Scripts: r17_extract.py (read-only sqlite, zero network) and
r17_run.py, with results in results_r17.json. Paper only. No Odds API, no Kalshi calls or orders, no live/list/bet/watcher files touched.

Data: 307 completed NBA/NHL games (master.db `events`, PT Oct 20–Nov 14). 10,380 contracts total: NBA SPREAD 4,488, TOTAL 3,944,
ML 142; NHL TOTAL 1,161, SPREAD 516, ML 129. Every contract uses its last pregame Kalshi quote. Outcomes come from ESPN finals and
match 9,617/9,617 cached Kalshi settlements (0 mismatches). Book anchor = all three of Pinnacle/FanDuel/Bovada for 238 games,
and none for 69 (no ladder or no pre-cutoff book fetch). Walk-forward test dates run Oct 28–Nov 14. BH q=.10 is applied over 17 endpoints, with a game-clustered
bootstrap (4,000 reps, seed 17).

## Verdict: nothing survives FDR (every q = 1.00), nothing promoted, nothing passes a GO rule
| ID | Cohort | OOS rows/games | dLL vs recal-market [95% CI] | q_LL | Bets/games | ROI at ask+fee [95% CI] | q_ROI | Verdict |
|---|---|---:|---|---:|---:|---|---:|---|
| R17-01 | NBA TOTAL book-Normal g | 3393/117 | -0.01657 [-0.03879, +0.00008] | 1.00 | 2395/117 | -0.3% [-9.7%, +8.7%] | 1.00 | NOT_GO |
| R17-02 | NBA SPREAD book-Normal g | 3861/117 | -0.05203 [-0.08664, -0.02144] | 1.00 | 2506/117 | -0.3% [-11.2%, +10.8%] | 1.00 | NOT_GO |
| R17-03 | NHL TOTAL book-Poisson g | 729/81 | -0.00281 [-0.00489, -0.00081] | 1.00 | 249/59 | -8.3% [-23.3%, +6.8%] | 1.00 | NOT_GO |
| R17-04 | NHL SPREAD book ML+total Skellam g | 236/59 | -0.00330 [-0.01068, +0.00224] | 1.00 | 99/54 | +0.3% [-12.0%, +11.5%] | 1.00 | NOT_GO |
| R17-05 | NBA ML Kalshi vs book no-vig | 0/0 (127 rows total, <200 training rows on every date) | — | 1.00 | 0/0 | — | 1.00 | NOT_GO (empty) |
| R17-06 | NHL ML Kalshi vs book no-vig | 0/0 (111 rows total, <200 training rows on every date) | — | 1.00 | 0/0 | — | 1.00 | NOT_GO (empty) |
| R17-07 | NBA finals-ridge rating g (pooled) | 6307/107 | -0.00336 [-0.00921, +0.00268] | 1.00 | 681/59 | -18.8% [-45.8%, +9.6%] | 1.00 | NOT_GO |
| R17-08 | NHL finals-ridge rating g (pooled) | 1316/94 | -0.00541 [-0.01077, -0.00064] | 1.00 | 397/88 | -5.5% [-15.4%, +4.1%] | 1.00 | NOT_GO |
| R17-09 | Kalshi ML favorites ask .65–.95 (NBA+NHL), no model | — | — | — | 104/104 | +6.8% [-2.9%, +15.9%] (p=0.086) | 1.00 | NOT_GO (q=1, CI spans 0) |

Kalshi ML (line_snapshot source='Kalshi') was captured for only 142 NBA and 129 NHL games, so the prereg's 200-row training
minimum was never reached for R17-05/06. They are **empty, not measured nulls**. The ML favorite endpoint (R17-09) was nominally
+6.8% (p=.086, 104 bets on 104 games). It meets the 100-game size rule, but its CI spans zero and q=1.00, so it is NOT_GO and
not a paper angle. A forward look is worth it only once more Kalshi ML capture exists.

Controls (bets using p_B = recalibrated market alone), Brier C vs B, and the last fitted c:
| ID | B-bets | B ROI [95% CI] | dBrier C vs B [95% CI] | c (last fit) |
|---|---:|---|---|---:|
| R17-01 | 2321 | +1.7% [-7.9%, +11.9%] | -0.00247 [-0.00500, -0.00034] | -0.245 |
| R17-02 | 2520 | +1.2% [-10.3%, +12.9%] | -0.02259 [-0.03852, -0.00949] | -0.108 |
| R17-03 | 243 | -6.8% [-22.9%, +8.3%] | -0.00085 [-0.00155, -0.00013] | -0.370 |
| R17-04 | 96 | +0.8% [-9.3%, +10.1%] | -0.00048 [-0.00230, +0.00122] | -0.020 |
| R17-07 | 127 | -4.9% [-64.8%, +54.2%] | -0.00133 [-0.00358, +0.00080] | -0.415 |
| R17-08 | 395 | -4.6% [-14.4%, +4.8%] | -0.00233 [-0.00440, -0.00034] | -0.008 |

The fitted c is **negative** in every family. Where the book or rating anchor disagrees with Kalshi, Kalshi's side wins.
The walk-forward fit then over-weights the anchor's tails and loses OOS: NBA SPREAD dLL −0.052, CI excluding zero (harmful).

## Exploratory (declared after the run, NOT in the BH family): raw book anchor vs Kalshi mid, no fit
| cohort | rows/games | LL(book) − LL(mid) [95% CI] |
|---|---:|---|
| nba_SPREAD | 3861/117 | +0.00104 [-0.00521, +0.00732] |
| nba_TOTAL | 3393/117 | -0.00133 [-0.00429, +0.00159] |
| nhl_TOTAL | 981/109 | -0.00388 [-0.01405, +0.00708] |
| nhl_SPREAD | 436/109 | +0.00129 [-0.00438, +0.00668] |

The book-anchored ladder prices about the same as Kalshi's own mid (all CIs span 0). Kalshi game-line ladders are already
consistent with the sportsbook main line, so there is no cross-market strike-distance edge to buy.

## Notes / limits
* master.db `events` has **no NBA/NHL finals for Oct 24–27 PT** (and no NBA Nov 3). This is a capture gap; ratings were trained
  without those games, and the dates simply drop out.
* NBA σ walk-forward converged to σ_T≈17.4 and σ_M≈14.7 (priors 18/13).
* No retuning of priors, penalties, thresholds or windows was done after outcomes.
* Do not retest: book-main-line-anchored Normal/Poisson/Skellam pricing of Kalshi game-line ladders, finals-only ridge team
  ratings as a Kalshi game-line input (this season), or Kalshi ML vs book no-vig until ≥300 Kalshi-ML games are captured.
