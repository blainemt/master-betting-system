# Grok round 008 HELD-OUT FREEZE (written 2026-12-10 ~9:50 PM PT, before any Dec 11 PT tip)

Script: round_008/run_r008.py at commit 76332de6c, UNCHANGED. Run: `python3 run_r008.py --from 2026-12-11 --to 2026-12-17 --out heldout_2026-12-11_17.json` after Dec 17 is finalized (or partially, to report progress; the verdict needs the full window).
Claim: legs with model p ≥ ask + .03 (EDGE) hit below their last-pre-tip ask.
PASS: pooled Q1_edge_y_minus_ask game-CI upper < 0, with ≥ 5 dates and ≥ 300 EDGE legs. FAIL: Q1 point ≥ 0. Otherwise INCONCLUSIVE.
Secondary (descriptive, no decision): CBB total EDGE Q1; EDGE split by side (YES/NO).
Only a PASS may be cited to change ticket building (rank by ask/no-vig rather than model edge; shrink p toward ask where p > ask). No promotion without the normal path.
