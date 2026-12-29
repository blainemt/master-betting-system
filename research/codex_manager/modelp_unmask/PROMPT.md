# Job: stop masking saturated model_p; mark it missing instead of clamping (paper-only, local commit)

Read BLAINE_STANDING_ORDERS.md, then research/blindspots/2026-12-02_serve-cap-masks-saturation-filters.md (commit 37e2b48a1) and research/codex_manager/modelp_cap/REPORT.md (cap commit 524a0cac8, helper models/serve_cap.py).

Rules: no bets, no live DB writes, no recursive grep/find over data/ or *.db*. Do NOT edit scripts/place_combo.py or the live scanner or placers. Do not edit supervisor.sh/forever2.sh. Keep NBA carry-forward tests and the 28 serve-cap tests meaningful (update tests whose expectation was the clamp). No push. `git add` new files, commit only your files with `git commit --only`.

Problem: the 6:34 AM clamp to [0.99, 0.01] quietly disables every check that used to catch broken 100%/0% legs. In the 7:08 AM leg dataset 448 broken legs now look like strong opinions (184 NO legs at 0.99 hit 53%, equal to the market). It gives fake edges to big-parlay research.

Tasks:
1. In research/mass_search/build_data.py and the paper-trial/candidate builder: a raw model_p >= 0.95 or <= 0.05 that comes from a pmf point mass / saturation is marked missing (NaN) with a model_p_saturated=True flag, and model_p_raw kept. Do NOT clamp those to 0.99/0.01. (Keep the shared helper but add a mode/function, e.g. serve_p_or_nan, that returns NaN for saturated; clamping may remain only for display/where NaN would crash and then must carry the flag.) Downstream filters must treat NaN as 'no model opinion' (use ask / skip), never as strong edge.
2. engine/alt_ladder.cal_prob: add a low-side guard (model_p <= 0.05 -> use the ask), mirroring the existing high-side guard. Minimal change; this file is read by the builder, not a placer entrypoint.
3. Cap/guard the live-path spots the 524a0cac8 patch left uncapped, using the same saturated->missing semantics where a NaN is safe and a clamp+flag otherwise: models/v2/runtime.py:87 and :117, models/nba_event_forecasts.py:61, models/capture_alias.py:44, scripts/alt_parlay_build.py:35, scripts/tonight_candidates.py:35. Read each first; if one is truly a placement path, leave it and list it in REPORT.md for Bet Placer instead.
4. Tests (tests/test_serve_unmask.py): rows with raw 1.0 and 0.0 come out NaN with model_p_saturated; lpj's p2 equals the ask for them; model_p 0.5 unchanged; cal_prob(0.03, ask) returns the ask. Re-run all related tests; report counts.
5. REPORT.md: files touched, how many of the 448 broken legs are now NaN, and rerun the leg dataset hit-rate check for the 184 NO legs (should now be excluded from model-opinion buckets).

End with one line: UNMASK_DONE <commit> <tests passed> and exit.
