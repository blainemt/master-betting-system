# CBB rating update speed (prior_games) — NULL (Grok Bot, paper only, 2026-11-10 ~9:45 PT)
Arms: research/cbb model.py prior_games = 4 / 8 (baseline) / 16, rebuilt in disposable sandbox copies (data/cbb untouched; copies deleted after scoring, reproducible via sed on CONFIG).
Metric: |margin − (a + b·raw_margin)|, linear calibration fit on historical opening-14-day games only (seasons 2024–2026).
Select on history (opening 14 days, 3 seasons), confirm on 284 2027-season finals Nov 5–9 PT.
Pre-stated success: selected ≠ 8 beats 8 on confirm MAE by ≥0.3 pt with game-bootstrap CI excluding 0.

| prior_games | hist MAE (3-season mean) | confirm MAE (n=284) |
|---|---|---|
| 4 | 15.61 | 15.13 |
| 8 | 11.51 | 11.36 |
| 16 | 11.50 | 11.45 |

Selected 16 (hist −0.01 pt, negligible); confirm Δ +0.09 pt (CI −0.20..+0.37) → success=false. Faster updating (4) is much worse.
Rating update speed is not the CBB problem; baseline 8 is at/near optimum. Side note: calibration slope ≈1.78 on raw_margin in
opening weeks (ratings compressed early), consistent with the 09:05 finding that CBB probabilities are under-confident (slope 1.27)
— but the model still loses to Kalshi by a wide margin, so recalibration alone can't certify it. CBB stays uncertified. No bets.
NEXT: none queued for CBB beyond grading the frozen Nov 10 Kalshi test after finals.
