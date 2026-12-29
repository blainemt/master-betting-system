# Papers / reports actually read this dig

Only items I opened and used. I did **not** add Kelly (1956), Shin (1993), or other classics to this list: I used the standard textbook formulas (documented in `../methods.md`) but did not fetch or read those PDFs end-to-end this run. Firecrawl search excerpts of the Wikipedia Kelly page are not a paper reading.

All times America/Los_Angeles. No Nov 28–29 settlements were used to choose a rule.

| ID | What I read | URL / path | Finding I actually took | Maps to |
|---|---|---|---|---|
| R1 | Quant models paper-only scoring report, 2026-11-30 | `/workspace/master-betting/research/quant_models_2026-11-30/REPORT.md` | Legal k_legs sample 59,874 legs / 261 games, train Nov 6–21, eval Nov 22–27 (Nov 28–29 excluded at parquet read). The 1.465× same-game miss clustering figure does **not** hold on the pooled legal cut: D **1.1787**, p **0.0925**. Locked train copula rho **0.015**. C1/C2, S1–S4, ensemble, minutes, and Kelly shadow: no promotions. Eval window is six days. | IDEA-94 (dedupe / do not cite 1.465); E2 / E4 (same negative direction on Kelly and copula, different universes) |
| R2 | Strategy Lab Exp 51 write-up | `/workspace/master-betting/research/strategy_lab/EXPERIMENT_LOG.md` § Exp 51 (lines 2763–2783) and `exp51_idea82_83_results.json` (I read the JSON verdicts, not only the log prose) | Window 2026-10-21..11-27 PT, n_days=29, n_games=212, n_legs=24,956, reported_positive=[]. Ladder ≈ Gaussian around the main. Fee-adjusted hit−ask ALL SPREAD −3.28 [−3.42, −3.12], TOTAL −3.45 [−3.52, −3.36]; every distance bucket ≤0. IDEA-83 75%+ far−near −0.38 [−4.59, +4.26], verdict NOT CONFIRMED. | IDEA-82, IDEA-83 (closed as a positive); do not start a new “alts are mispriced by distance” idea |
| R3 | This dig’s own experiment write-up | `../methods.md` and `../experiments/results.json` (produced this run; formulas and numbers re-verified from those files) | E1: ask-only logloss 0.51490 beats model-only 0.55088 on 9,804 NBA game rungs, 121 games, 2026-10-21..11-22, n_days=21. E2: one-rung-per-game flat $1 pnl −6.72; half/full Kelly 19.33 / 0.04 from $1,000. E3: de-vig methods tied on prior MLs (n=23,508, n_days=3,632). E4: rho≈0, independence stands (n=245, n_days=32). None promoted. | E1–E4; IDEA-94 |

Nothing in this catalog is a license to promote a model or change sizing.
