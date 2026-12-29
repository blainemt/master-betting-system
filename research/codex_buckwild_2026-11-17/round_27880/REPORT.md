# Round 27880 — punter touchback opportunity study aborted

## Head-coach review

R27879 let in matches outside its preregistered history rule and used their results in later forecasts. Its numbers cannot support an improvement claim. The program has also repeated exposed historical analyses without establishing an executable market edge. Individual substantive critiques of every earlier round remain unfinished. The five candidate directions and the chosen opportunity-based equation are in [PREREG.md](PREREG.md).

## Result: no outcome was scored

The planned comparison tests whether prior punt volume and per-punt touchback frequency improve an at-least-one-touchback forecast versus a smoothed direct game-level frequency. It was registered as the third and final look on the overlapping exposed punter sample. The preregistration and [ledger entry](../../codex_manager/look_ledger/NFL_R27880_TOUCHBACK_LOOK.jsonl) were committed as `c35216684` before target outcome rows were loaded; the [scorer](study.py) and [synthetic tests](test_study.py) were committed as `9124db46a` before the one attempt.

**The attempt aborted before loading any target outcomes.** I transcribed the 2025 source hash incorrectly into the immutable registration: it contains 62 characters, while the actual SHA-256 contains 64. The missing characters are `ee` after `ebfa`. The other five input hashes matched. The unchanged 2025 source hashes to `e5e0615b3d96a3eaebfaee91e55afb4a4e7fe0caf057454177bcd7d6ad4bcfc2`; the registered hash is `e5e0615b3d96a3eaebfa91e55afb4a4e7fe0caf057454177bcd7d6ad4bcfc2`. This was my custody error, not evidence that the source file changed. The preregistration explicitly requires an abort on hash mismatch and a single attempt; it was not amended or rerun. [The abort record](../../codex_manager/look_ledger/NFL_R27880_TOUCHBACK_ABORT.jsonl) formally retires this planned attempt unscored, so it does not consume a scored look. R27790 and R27791 remain the two recorded looks on this sample; any future use still needs an independently valid registration and must honor the family and sample limits. This round reports no Brier, log loss, confidence interval, adjusted p-value or conclusion about the hypothesis.

Four synthetic tests passed: prior-only features and the fixed equation, invalid/duplicate rows, same-week collision exclusion, and equal-probability scoring. They caught a minimum-history off-by-one before the scorer was committed; that defect was corrected and the tests passed before the attempted run. The hash transcription error escaped those tests. Future registrations should generate and validate 64-character digests directly from the source files rather than copying them manually.

## Market and custody

No model, Kalshi ask, calibration, fee-adjusted ROI or 750x+ paper ticket result was produced. Existing scoreboard entries retain their prior scope. The as-of A1/A3/A4 coefficient study remains unfit and unscored under its existing gates; this round did not inspect, waive, or retire them. No fwd_dec3 gate, sealed outcomes, live database, real-bet file, placement code, protected process, bet or order was accessed.

Free disk was approximately 22 GiB, below the requested 25 GiB threshold; this round created no bulky derived files of its own eligible for compression. No files were deleted. The shared scoreboard already contains unrelated working-tree changes; this round appends its status there and includes a separately committable [scoreboard entry](SCOREBOARD_ENTRY.md).
