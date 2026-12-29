# Model 80–89% date-split OOS shrink

**PAPER/EXPERIMENTAL — production weights unchanged.**

Earliest exact-contract captures from unders_tracking (graded pregame pick_log plus official lists); win/loss only. Split all sides on the same sorted UTC game dates: first two thirds train, remaining dates held out. Same-date games never cross the split. UTC date matches the tracker; this is not a PT slate split. Existing source deduplication is retained; legs within games and alternate strikes remain correlated.

Candidate: p_new = 0.5 + alpha*(p_model−0.5) only for 0.80 ≤ Model < 0.89. Fit alpha in [0,1] by squared loss on training rows, with fixed ridge penalty 2 toward alpha=1. All other buckets unchanged. Empty training buckets imply alpha=1. No holdout tuning.

The calibration_shrink=0.85 flag shrinks **market** probability toward 0.5 in picks.true_prob(), before ordinary model/market blending (strong-disagreement safety blending follows a separate branch; see picks.py and edge_log.py). It does not directly multiply stored model_prob. This experiment uses stored Model %, never blended_prob or fair_prob, and does not undo or stack that market shrink.

Train dates: ['2026-10-21', '2026-10-22']. Holdout dates: ['2026-10-23'].

## Under

Alpha=0.410488; training bucket n=91.

Holdout baseline: {"n": 7, "hit": 0.5714285714285714, "model": 0.8411697770895341, "abs_gap": 0.2697412056609627, "brier": 0.31243434006522813}

Holdout candidate: {"n": 7, "hit": 0.5714285714285714, "model": 0.6400461006979425, "abs_gap": 0.06861752926937115, "brier": 0.24725366356263928}

Both calibration gap and Brier improve: True. Full holdout: {"n": 211, "hit": 0.6350710900473934, "model": 0.6257920223317956, "abs_gap": 0.009279067715597722, "brier": 0.22587732020914977} → {"n": 211, "hit": 0.6350710900473934, "model": 0.6191196728780463, "abs_gap": 0.015951417169347115, "brier": 0.2237149280976895}.

## Over

Alpha=0.831861; training bucket n=40.

Holdout baseline: {"n": 1, "hit": 0.0, "model": 0.8480108572638766, "abs_gap": 0.8480108572638766, "brier": 0.7191224140374148}

Holdout candidate: {"n": 1, "hit": 0.0, "model": 0.789496831415968, "abs_gap": 0.789496831415968, "brier": 0.6233052468158534}

Both calibration gap and Brier improve: True. Full holdout: {"n": 180, "hit": 0.5, "model": 0.5337094482685459, "abs_gap": 0.03370944826854594, "brier": 0.25964124458392923} → {"n": 180, "hit": 0.5, "model": 0.5333843703471686, "abs_gap": 0.03338437034716857, "brier": 0.2591089269882539}.

No promotion: this single retrospective date split is exploratory, with correlated contracts and sparse target-bucket dates. Even a favorable pooled score needs prospective game-clustered replication and market-level stability before production use. NBA 80–90% is not labeled calibrated confidence. See JSON for per-date scores and existing flag counts.

Reproduce: `PYTHONPATH=. python3 scripts/unders_oos_shrink.py`. Read-only database; no network.
