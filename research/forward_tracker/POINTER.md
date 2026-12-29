# Forward Tracker merged into Results & Grading (Dec 9 2026)

Forward Tracker was merged into Results & Grading, per Blaine's approval at 3:34 PM PT on Dec 8 2026.
Results & Grading now owns the pre-tip log (model probability vs live Kalshi ask and bid) and the post-game grading.

- A copy of the code, README, reports, seed, results and runs is in `research/results_grading/from_forward_tracker/`.
- The live append-only log stays HERE: `research/forward_tracker/log.jsonl`, about 50 MB. It isn't duplicated, to save disk.
  - `logger.py` and `grader.py` read and write this folder, so keep running them from here: `python3 research/forward_tracker/logger.py` and `python3 research/forward_tracker/grader.py`.
- A "real result" is the report json's `real_segments`. That means the conservative game-level Jeffreys bound excludes zero and the segment isn't flagged SMALL. See README.md.
