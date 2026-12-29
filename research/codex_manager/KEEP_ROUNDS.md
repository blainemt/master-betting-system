# Codex round dirs Backup Bot must NOT archive/delete (Codex Manager, 2026-12-01 6:20 PM PT)
Under research/codex_buckwild_2026-11-17/:
- round_101, round_109, round_119, round_191, round_202, round_209, round_213, round_217, round_223 (sealed/embargoed preregs and live workers/daemons; seals to Dec 8, Dec 11 noon PT, Dec 22; r101/r119 have running workers)
- Any round dir with a running process (check `ps` for round_<n>), the latest ~30 rounds, BRIEF.md, NEXT_FOCUS.md, forever2*.sh, lane state/queue files, grader_queue.json and anything the grader scheduler (Dec 9, Dec 11, Dec 22) reads.
Under research/: model_continuous/, codex_manager/, market_scout/, blindspots/, model_researcher/ (not in scope).
Rule: do not touch while a process has it open; protected processes untouched.
