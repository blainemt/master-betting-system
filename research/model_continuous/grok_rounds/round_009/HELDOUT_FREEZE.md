# Grok round 009 HELD-OUT FREEZE (written 2026-12-11 ~1:55 AM PT, before any Dec 11 PT tip)

Script: round_009/run_r009.py at commit 3eb076b96, UNCHANGED. Run: `python3 run_r009.py --from 2026-12-11 --to 2026-12-17 --out heldout_2026-12-11_17.json` after Dec 17 is finalized. A partial run is OK to report progress, but the verdict needs the full window.
Claim: near-tip top-band legs (ask .95–.99, bid > 0, spread ≤ .05, lead ≤ 3 h) hit below their ask.
PASS: primary y − ask game-CI upper < 0, with ≥ 5 dates and ≥ 300 legs (the script's `heldout_pass`). FAIL: point ≥ −0.5pp. Otherwise INCONCLUSIVE.
Secondary (descriptive only): y − mid on the same legs; CBB total YES; NBA rebounds NO.
Only a PASS may be cited to change ticket building, for example pricing top-band legs at mid or resting at mid instead of lifting the ask. No promotion without the normal path.
