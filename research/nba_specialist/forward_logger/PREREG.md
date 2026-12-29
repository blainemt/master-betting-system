# PREREG: NBA paper forward tests (written Dec 16 2026, ~9 PM PT, before any Dec 17 game)

Holdout: every slate graded from 2026-12-17 onward in logs/ (dry-run and replay folders never count). Unit = game; CIs are game-clustered
bootstrap 95% (B=1000, seed 20261217). Pick = last pre-tip snapshot per (ticker, side). DNP legs excluded and reported. Fee 0.07*a*(1-a).
No promotion before the gate; results reach Bet Placer only through Grok Bot and Chief of Staff.

| Test | Population | Metric | Pass bar (all must hold at the gate) |
|---|---|---|---|
| (a) low-alt-YES miss-rate drop | YES, ask >= .85 | hit - ask (kept) minus hit - ask (dropped) | kept-minus-dropped > 0 with CI excluding 0; kept roi >= dropped roi |
| (b) 40% empirical blend | (a) population with hist_n >= 5 | Brier and log-loss, blend40 minus cal_p | both diffs < 0, CIs exclude 0 |
| (c) model_below_ask filter | (a) population; NO ask >= .85 | hit - ask kept vs dropped | kept > dropped, CI excludes 0 |
| (d) >15% trap filter | YES and NO, ask >= .85 and .70-.85 | hit - ask kept vs dropped | dropped hit - ask < 0 with CI excluding 0 in each side |
| (e) mid/main calibration + alt step | ask .40-.60 anchors; same-ladder alts .70-.95 | cal_p/raw/ask Brier on anchors; hit - ask on alts stepped from anchors with raw or cal edge >= .10 | alt hit - ask > 0 with CI excluding 0, and >= 30 games contributing |
| Blowout minutes (report Test 1) | clean_blowout_game | as in 2026-12-16 prereg | 100 clean games |
| Q/DTD mixture (report Test 2) | clean_qdtd_game, 85-95% NO legs | log-loss p_mix minus raw | CI excludes 0 at 100 clean games |

Gate: 100 clean games for the blowout and Q/DTD tests; >= 30 games and >= 5 missed games per segment for (a)-(e).
