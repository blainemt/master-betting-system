You are continuing a paper-only job in /workspace/master-betting. Work ONLY under research/alt_factors_2026-11-30/.

The original F1-F4 study is DONE and committed at 8164592ec1e139b6034ecc1838e621a1ac456579 (REPORT.md). Do not retune, refit, or reopen F1-F4. Do not use those results to choose, drop, or change Amendment 1 looks. Do not rewrite PREREG.md or PREREG_AMENDMENT_1.md except typo fixes that do not change the design.

Your job: implement and score ONLY research/alt_factors_2026-11-30/PREREG_AMENDMENT_1.md (commit a0277885e6910c035ddc0264413bc6a3217216cc), which was committed before these looks were scored.

Follow that amendment exactly:

A. Late-game fouling: document blocked-no-data (no event-level clock/foul PBP). Confirmed. Do not substitute FTA rates.

B. Pace by lead/trail: document blocked as the true quantity; pbp_team aggregates are PROXY only, not confirmatory.

C. One declared look: NBA 3-in-4 games, far Over Kalshi alt totals. Build 2026-27 three_in_four from schedule + game_results only (284 NBA 2026 games exist). Far = line at least 3.0 points above the contemporaneous main total (main = Kalshi TOTAL line whose last pregame mid/ask is closest to 0.50; ties as in the amendment). If no leak-free main total, blocked-no-data. Direction: far Overs are overpriced; opposite sign is a loss. Success = fee-adjusted hit-minus-ask (fee = 0.07*ask*(1-ask)), last ask >=15 min before start, ask in (0.03, 0.97), game-clustered 95% CI. Primary dates exclude PT 2026-11-28 and 2026-11-29. Also report Q-A on game totals separately (not success) and residual after the main total.

D. Leak-free min_last7 of likely starters vs alt tails. Do not impute the nba_box UTC gap 2026-10-21..2026-11-10. Do not carry 2026-10-20 minutes across the gap. After the join, if primary PT dates (excluding Nov 28-29) < 14, label TOO SHORT and stop. If not, run the declared look in the amendment.

E. Trailing t_pace residual vs the main total, then alt totals. You may use post-gap prior boxes for post-gap games without imputing the gap; that is still t_pace, not a substitute proxy. If leak-free t_pace cannot be built, blocked-no-data. Do not test Kalshi ladder shape (IDEA-82..85).

F. Injury-return: historical first_back/missed_before only for train. 2026-27 feed exists at data/raw/nba_v2/injuries (35 dated files 2026-10-21..2026-12-01). Use a pre-tip snapshot joined leak-free; if the join fails or needs the box gap imputed, blocked-join and stop.

Do not use k_legs as an NBA alt sample (it is NFL-only for SPREAD/TOTAL). Do not use Nov 28-29 outcomes to choose a rule. Do not use exp43_cache. Do not touch research/cbb_track_2026-11-30/, data/cbb/*, R_prod, production, supervisor.sh, or frozen PREREGs. No bets, RFQs, push, git add -A, or amend.

Write Python to files in this directory. Run from files. Grep new files for " ind" (allow independent, index, individual). Network only with timeout; prefer no network. Verify every number from files. Confidence high/moderate/low.

Deliverables:
- scripts and JSON/parquet for amendment looks
- AMENDMENT_1_RESULTS.md (and a short addendum section appended to REPORT.md, clearly labeled as Amendment 1, not as a change to the F1-F4 verdict)
- Carry the counterargument: "in the scores" is not "the alt rung is mispriced given the main number."
- Blunt recommendation for the amendment looks.

Git: check git diff --cached --name-only first. Other lanes may have staged files; leave them alone. git add -- <your paths> then git commit --only <your paths> -m "...". Never stage or restore another lane's files.

When finished, AMENDMENT_1_RESULTS.md and the REPORT addendum must be committed.
