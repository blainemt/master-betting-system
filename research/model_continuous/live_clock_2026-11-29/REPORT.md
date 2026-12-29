# Paper test: clock-aware live probabilities

The strongest counterargument to using the clock-aware estimate is that this test has no eligible scored examples. We do not know whether it improves calibration, and there is no evidence here that it beats a live ask. Confidence in either claim is **unknown**.

The [audit output](output.json) records n=0 scored snapshots, n_games=0 and n_ask=0. Brier and log-loss differences between p_clock and p_ignore are unavailable, as are comparisons with the ask and game-clustered confidence intervals. The quarter, last-six-minutes, Fox-style, sport and market splits are empty. CBB and CFB each have n=0. These are counts of eligible rows in this test, not a claim that no timestamped ask exists anywhere.

The inspected NBA archive has 1,237 compact game summaries, with scheduled starts from 2025-10-21T23:30Z through 2026-10-20T23:00Z. Their 599,275 play records contain a game period and clock but no event wall-clock field. The separate C5 NBA live box contains a clock, period, players, score and an in-game state, but no embedded capture timestamp; its game is absent from that summary archive. Filesystem modification time and a neighboring log are insufficient to establish an exact snapshot timestamp or a synchronized ask. The named matchup PBP directory contains no files, and the local NHL PBP directory has no data files; the latter contains an archive notice.

No eligible join of a verified pre-end snapshot, current player statistic, final outcome and pregame inputs was established. Under the preregistered stop rule, neither estimator was fitted or scored and no on-floor reduction rule was selected. A viable retry needs a timestamped historical in-game player snapshot or PBP event, a reliably matched final and a pregame PMF or rates fitted strictly before the game; any ask comparison also needs the YES ask timestamped at that snapshot. [audit.py](audit.py) reproduces the source inventory and writes the output file without accessing live databases or the prohibited receipts.

This is paper-only calibration research, not CURRENT 4 held-out OOS and not a certification or promotion. No Nov 29 live ticket settlement was opened.

VERDICT_SUMMARY: n=0, n_games=0, n_ask=0; p_clock minus p_ignore Brier/LL differences unavailable, and ask comparisons unavailable; confidence: unknown
