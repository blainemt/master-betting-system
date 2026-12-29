# Worker 4 — algorithm evidence

Overall **NOT-READY for confident live picks**. Report: `research/cal89/W8_SCARCITY.md`; full reconstructed scored universe and counterfactual rows: `research/cal89/w8_scarcity.json`; reproducible read-only script: `python3 -m research.cal89.scarcity`.

- NBA PROP YES: 2,081 scored, 1,927 ask≤90¢; maximum served model at affordable asks **87.5106%** (Klay Thompson threes over 0.5). All 26 model≥89 YES legs are above 90¢. NHL points unders: 212 scored, 145 ask≤90¢; maximum **99.5056%** (Connor McDavid under 3.5).
- NBA cached YES rows use book-strike/proxy calibration, not direct market blending. Calibrated PMF compression and costly easy strikes explain scarcity; observed model/ask correlation is .8555. NHL unders use raw, uncalibrated PMFs. Existing NHL 18/19 evidence is only two games/one date and zero priced joint-filter outcomes, so higher numbers do not establish higher quality.
- Counterfactual gap .20 vs .15: **28→31 numeric legs (+3), full leg admission 0→0**. Added Draisaitl under 2.5, McDavid under 2.5, Knuble under 0.5 still lack confirmed lineup evidence. NBA gains zero. No production cap assignment or relaxation.
- Historical limitation: reconstructing the archived timestamp with current local model artifacts yields joint intersection 31 versus archived 32; report explicitly distinguishes reconstruction from immutable historical replay. Full 4,486-row universe retained instead of inferring results from 50 near misses.

Validation: 43 tests passed across tests/test_cal89_scarcity.py, tests/test_cal89_nhl_unders.py, tests/test_cal89_report.py and tests/test_parlay_rules.py. New tests exercise exact .15/.20 boundaries, invalid/missing probabilities/prices, canonical YES-side omission, maxima below threshold, unchanged production cap, and preservation of lineup/blowout/back-to-back gates.

Changes confined to research/cal89/*, tests/test_cal89_scarcity.py and this summary. No commit, push, orders or production changes.
