# Worker 3 — NHL points-under calibration

**NOT-YET for confident legs.** Earliest list-freeze contracts at model ≥89% went 18/19 (94.7%; Wilson 95% 75.4–99.1%), across only two games on October 21. Mean model 95.3%; mean ask 94.3%; observed hit exceeded ask by 0.47 percentage points. Model exceeded observed hit by 0.60 points: a small descriptive overconfidence flag, with mean model inside the Wilson interval. No >15-point model–ask disagreements in this graded subset.

Zero graded contracts survived joint model ≥89%, ask ≤90%, model–ask gap ≤15 points. Pick-log has no graded ≥89% points unders. Local live finals/scans cover NBA only. There is no NHL live validation or surviving joint-filter calibration evidence.

Source cohorts remain separate. All list versions are a freeze diagnostic, not an official-list or executable forward performance claim. Earliest captures precede filtering; later grades supply outcomes only; contradictory/nonbinary grades are excluded. Numeric joint filtering does not certify lineup or other placement gates. No production behavior changed.

Artifacts: `research/cal89/w7_nhl_unders.json`, `research/cal89/W7_NHL_UNDERS.md`; reproduce with `python3 -m research.cal89.nhl_unders`.

Validation: `python3 -m pytest -q tests/test_cal89_nhl_unders.py tests/test_cal89_report.py` — 8 passed. Tests cover threshold/gap boundaries, paired ask comparisons, empty CIs, earliest capture retention and conflicting-grade exclusion. No network, orders, push or commit.
