You are working in /workspace/master-betting (Blaine's betting research repo). Codex Manager task CM-20, Dec 3 2026, America/Los_Angeles. Work ONLY under research/codex_manager/build5_floor_haircut/.

FIRST read the "Never forget" section at the top of BLAINE_STANDING_ORDERS.md. Then read research/blindspots/2026-12-03_floor-test-gates-on-padj-not-cal.md (commit cd304f4ad) and research/strategy_lab/exp166_SUMMARY.txt plus exp166_FORWARD_SPEC_cbb_hit_vs_ask.md.

HARD RULES (do not violate):
- Never ask Blaine anything. Take the recommended option, document it, finish.
- No bets, no money moves, no external messages, no Kalshi writes, no push.
- Do not kill or restart forever2.sh, forever2_watchdog, the recorder, stall_watchdog, the ops watchdog, or the :8787 app.
- No writes to live DBs. No recursive grep, find, or rg over data/ or over *.db*.
- Do NOT edit placement code in place. Forbidden to modify these live files: research/live_snipe/dec03_hp/build5.py, build4.py, cbbpool.py, guards.py, place_combo.py, place2.py, scripts/place_combo.py, any placer, the live scanner. Work on COPIES under this folder and deliver patches + tests + README.
- Do not write to live ticket/queue files: research/live_snipe/dec03_hp/rfqs.json, placed_*.json, accepted_*.lock, data/real_kalshi_combos.jsonl, research/bankroll_scaling/safe_leg_requote_log.jsonl, force_high_yes.log, inj_base_pull.json, or any other file in the live dec03_hp directory except you may READ them.
- git commit --only is allowed only for files under research/codex_manager/build5_floor_haircut/. If you commit, do not add live placement files. No push.
- Never mention Codex usage or limits in any file you write.

GOAL
Produce a patch against current HEAD (plus tests) for two build5 fixes, then dry-run the patched builder on a COPY of inputs, writing outputs only under this folder.

1) Floor-label bug. Live build5.py (research/live_snipe/dec03_hp/build5.py, last touched by b2087a7d8; snapshot at build5_orig_snapshot.py, sha256 in SNAPSHOT.json) gates NBA/NHL legs on p_adj (line 36) but writes floor_rule='cal_ge_floor' on every ticket (line 101). CBB already gates on cal_use = min(ask, p_cal) (lines 50-52). Across 15 Dec 3 live tickets, 82 of 420 legs have cal_use below the ticket floor and 0 have p_adj below it (Bd 21/53, QNa 15/22, QPa 14/15, IBa 9/36, JAa 6/33; only GAa, HCa, QDa are clean). Confirm this from data/real_kalshi_combos.jsonl with a targeted read: slate_date 2026-12-03, paper false, event != correction. That path is a known file; do not recurse data/.

   Provide BOTH:
   - Option A (preferred if feasible and sound): gate NBA/NHL on a real fitted calibration, family × side × ask bin, from settled k_legs, same idea as the CBB regular cohort in research/cbb/regular_cohort.py. Known k_legs path (do not search for others): research/mass_search/data/k_legs.parquet (columns include day, league, family, side, ask, model_p, y; days 2026-11-06..2026-11-29, 51144 NBA + 9709 NHL rows; Dec 1-2 are not in this file — note the gap vs the finding's Nov 6–Dec 2 window and proceed with what is on disk). Map pool series to family: KXNBA3PT=player_threes, KXNBAPTS=player_points, KXNBAREB=player_rebounds, KXNBAAST=player_assists, KXNBAPRA=player_points_rebounds_assists, KXNHLPTS=player_points. Fit observed hit rate by family × side × ask bin on settled y in {0,1}. Hold out by date (train earlier days, score later days) and report OOS reliability. Shrink thin cells toward league×side×ask, then side×ask, then the current policy_p (NBA YES 0.973*ask, NBA NO ask-0.015, NHL NO ask-0.015 / ask-0.105 if ask>=0.90). Document n thresholds. If the OOS fit is sound enough to use as a floor variable, the recommended live patch should: (i) set NBA/NHL cal_use to that fitted p (so EV, label, and floor agree), (ii) gate the floor on that cal_use, not on p_adj, (iii) set floor_rule to a true label such as 'cal_ge_floor' only if the gate really is on cal_use, (iv) add an assert after guards.run_pre_rfq that every remaining leg's floor variable is >= F. Quantify, on the Dec 3 pool (pool.json / cbbpool.json) and on the 15 live tickets (analysis only, do not cancel or rewrite them), how many legs and tickets would drop under option A at floors 0.70/0.75/0.80/0.85.
   - Option B (minimal): keep the p_adj gate for NBA/NHL, relabel floor_rule='p_adj_ge_floor', and still add the assert that every leg's floor variable (p_adj for NBA/NHL, cal_use for CBB) is >= F.

   Decide which option is the recommended apply based on whether A is feasible and sound. Ship BOTH patches (or one combined recommended patch plus a clearly marked alternative). If A is thin or fails OOS, recommend B for apply and still ship the A table + impact counts as research.

2) CBB haircut. Even after cd58628ca (cal_use=min(ask, p_cal) with the regular cohort), a CBB spread or total is still priced at the full ask whenever p_cal >= ask. Exp 166 shows those ask>=.80 tight-book legs hit about 1.6–2.1 pts under the ask (spreads d=-0.0173, totals d=-0.0161; ML inconclusive / not the same shortfall). Change the probability used for CBB SPREAD and TOTAL legs to min(ask - 0.02, p_cal). ML stays min(ask, p_cal). Do not change the contractual live ask, bid, fees, or posted multiple (1/prod(ask)); only cal_use / cal_joint / the CBB floor variable. Put this behind a clear constant or env flag that DEFAULTS ON (e.g. CBB_SPREAD_TOTAL_HAIRCUT=0.02, or a boolean defaulting to on with size 0.02). Document it as provisional: the frozen Exp 166 forward look starting Dec 4 (see exp166_FORWARD_SPEC_cbb_hit_vs_ask.md) decides whether the haircut stays. Do not peek at running chalk CBB d.

DRY-RUN
- Copy inputs you need into a sandbox under this folder (pool.json, cbbpool.json, bad_teams.txt, a copy of guards.py used only as an import for the sandbox, copies of placed_*.json / rfqs.json if needed for leftover-rung logic, inj_base_pull.json if needed). Never write back to the live directory.
- Because first Dec 3 tips are 4:00 PM PT and MINLEAD defaults to 40 minutes, freeze the clock or set MINLEAD=0 (and the same env on both current and patched runs) so the comparison is not emptied by time. You may add a BUILD5_NOW_UTC hook only in sandbox copies; the production patch should stay minimal and should not require a new clock hook.
- Run current HEAD build5 --dry and the patched build5 --dry with the same FLOOR/TARGET/ONLY/MINLEAD/etc., from the sandbox CWD, and write all logs and ticket-like outputs only under this folder. Use --dry so the copy never posts an RFQ. Do not set FORCE_HIGH_YES=1 (guards would append force_high_yes.log; if you must touch guards in the sandbox, point log_dir at this folder).
- Report leg and ticket diffs vs current (legs added/removed, cal_use changes, posted/cal_joint changes) at least for a representative grid of floors (70/75/80/85) and one or two targets. If leftover-rung / USED tickers make a full ticket impossible, still report candidate-pool diffs (legs that pass the floor+filters before selection).
- Confirm `patch -p1 --dry-run` is clean against current HEAD for every patch you deliver (run it; do not leave the live tree dirty — revert any accidental apply).

TESTS
Add pytest tests under this folder (e.g. test_build5_floor_haircut.py) that do not need the network or live DBs. They should cover:
- The finding's 82/420 vs 0 p_adj-below counts on a compact fixture of the 15-ticket cal_use/p_adj/floor fields (you may extract a small fixture from real_kalshi_combos.jsonl; do not commit the whole jsonl).
- Option A lookup (or B label) and the assert that a below-floor leg is rejected.
- CBB SPREAD/TOTAL cal_use = min(ask-0.02, p_cal); ML unchanged; flag default ON and off-path restores old min(ask, p_cal).
- Patch dry-run clean, if practical as a test.

OUTPUTS in this folder (keep total size reasonable; do not git-add large pool.json copies if you can avoid it — prefer diffs, tables, and small fixtures):
- Patches against current HEAD, e.g. build5_option_a.patch, build5_option_b.patch, and/or the recommended build5.patch, plus any new module file (e.g. nba_nhl_ask_cal.py + its table json) and a patch that adds that module under research/live_snipe/dec03_hp/ or research/cbb/ — pick a sensible home and document it.
- Tests and fixtures.
- README.md with apply steps (dry-run first), which option is recommended and why, how to revert, the CBB haircut flag, and the Exp 166 provisional note.
- IMPACT.md or a section in README: option A drop counts on the Dec 3 pool and on the 15 live tickets; dry-run diffs vs current.
- RESULT.txt with a single final RESULT line.
- Do not commit copies of live rfqs/placed files.

At the end of your work, you may `git add` only files under research/codex_manager/build5_floor_haircut/ and `git commit --only` those files with message: "codex manager: CM-20 build5 floor-label + CBB haircut patches (not applied)". No push. If the index is messy, skip the commit and leave the files in the folder.

End your final message with exactly one line:
RESULT: <recommended option A or B, key drop counts, haircut flag, tests passed, patch dry-run clean yes/no, files written>
