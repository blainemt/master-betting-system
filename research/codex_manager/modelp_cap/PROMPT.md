# Job: cap served model_p so it can never saturate at 0/1 (paper-only, local commit)

Read BLAINE_STANDING_ORDERS.md first, then research/strategy_lab/SL2_EXP90_MODELP_SATURATION_TRACE.md (commit 91eead937).

Rules: no bets, no live DB writes, no recursive grep/find over data/ or *.db*. Do NOT edit scripts/place_combo.py, live scanner, or placers (Bet Placer owns them): if a placer-side change is needed, write it up in REPORT.md instead. Do not edit supervisor.sh/forever2.sh. Do not touch sealed cohorts. No push. Commit only your files with `git commit --only <paths>` (git add new files first). The NBA injury scheduler daemon runs predict_daily.py as a subprocess every tip window; keep the carry-forward behavior (commit 642140814) and its 23 tests passing.

Problem: models/v2/nba/predict_daily.py run() writes mean=0, pmf=[1.0] for players marked Out (verify.py line 36 asserts that). Consumers (research/.../_build_day1.py pmf_yes / build_candidates ~lines 61, 216-218, and any other place that turns a pmf into a served model_p) then produce model_p_no = 1.0 for 153 NBA rows (all lost money-wise as overconfident; ~193 paper_trial rows ~1.0). Also one NFL row at 0.999086. 

Tasks:
1. Find every place where a served/ranked model_p is produced from a pmf or a probability (search scripts/, models/, research/ with scoped rg only; not data/). Add ONE shared helper (e.g. models/serve_cap.py: cap_served_p(p, lo=0.01, hi=0.99)); use the existing calibrated cap if one already exists (look for a 0.95 cap in research, e.g. the player-line cap/shrink work) and keep the stricter of the two. Non-finite p stays an error/None, never silently capped.
2. Apply it wherever model_p is served in non-placement code (predict_daily output stage, paper-trial/candidate builders, k_legs builders). Do NOT change the pmf verify assertion for Out players unless safe; the cap is applied at the served-probability stage. Also add an explicit flag field (e.g. model_p_raw, model_p_capped=true) so downstream can see capping occurred, without breaking existing readers.
3. Tests (new file tests/test_serve_cap.py): Out player pmf [1.0] -> served model_p_no <= 0.99; p=1.0 -> 0.99; p=0.0 -> 0.01; p=0.5 unchanged; NaN rejected; helper idempotent. Run the existing NBA carry-forward tests and verify tests; all must still pass.
4. Report in REPORT.md: files touched, how many of the 154 trace rows would change, and any placer-side spots that still read raw pmf (name file:line) so Bet Placer can apply the helper.

End with one line: CAP_DONE <commit> <tests passed> and exit.
