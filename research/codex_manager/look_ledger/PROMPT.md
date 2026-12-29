# Job: per-sample look ledger + Holm adjustment for exposed samples (paper-only, local commit)

Read BLAINE_STANDING_ORDERS.md, then research/blindspots/2026-12-02_exposed-sample-reuse-no-look-count.md (commit 5be57c09f).

Rules: no bets, no live DB writes, no recursive grep/find over data/ or *.db*. Do NOT edit supervisor.sh/forever2.sh (running), placement code, or touch sealed cohorts. Do not overwrite round outputs. SEGMENT_SCOREBOARD.md is written by the model_continuous loop: do not hand-edit it; instead build tooling the loop can call and a separate generated file. No push. `git add` new files; commit only your files with `git commit --only`.

Problem: model_continuous re-tests the same exposed samples (84-side NBA points sample used in rounds 208, 209, 212, 213, 291, 306, 307, 317-321; Dec 1 CBB shadow sides in 309, 312-315; a player-prop tail-cap family ran 8 variants in ~2 hours; ~15 more exposed rounds 5-6 AM) with uncorrected 95% CIs and no look count. At 12 looks, spurious 'beats ask' chance up to ~46%.

Tasks:
1. Build research/model_continuous/look_ledger.py + data file research/model_continuous/LOOK_LEDGER.jsonl: per sample id (define stable ids: nba_points_84sides, cbb_dec1_shadow, player_tail_cap, etc.), rounds that looked at it, test/variant, estimate, CI. Backfill from the existing round dirs/score.json (read round_NNN files only; no data/ walks). Provide functions: register_look(sample_id, round, variant, effect, ci, n), look_count(sample_id), is_closed(sample_id) (closed to new sensitivities after 3 looks), holm_adjust(sample_id) that Holm-adjusts the exposed intervals across all looks on that sample (document the p-value/CI conversion you use).
2. Generate research/model_continuous/LOOK_COUNTS.md (separate from SEGMENT_SCOREBOARD.md) showing look count, closed/open, and Holm-adjusted verdict per sample; add a CLI `python research/model_continuous/look_ledger.py --render`.
3. Backtest: list every round on the 84-side NBA sample whose unadjusted CI excluded 0 and whether it survives Holm across all looks. Put it in research/codex_manager/look_ledger/REPORT.md with the exact counts.
4. Tests: tests/test_look_ledger.py (counts, closure at 3, Holm monotonic and >= unadjusted p).
5. Do NOT touch IDEA_QUEUE.md (Codex Manager adds the round rule there).

End with one line: LOOK_DONE <commit> <tests passed> and exit.
