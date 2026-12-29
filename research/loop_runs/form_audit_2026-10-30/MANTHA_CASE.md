# Anthony Mantha points Less0.5 — case reconstruction

The reported slip Model64.1% is user-provided. It cannot be recovered from the allowed frozen all100 file or list snapshots: the current all100 has Mantha only as unmodelled Goals1+. The active slip directory was not read, as instructed. Do not replace the user’s cited probability with a different saved forecast and call them identical.

Saved pregame forecast8285 / nhl_points_v2: NJD–VGK ESPN401892611, locked21:01:46Z before22:00Z puck drop; native game2026020214. Daily v3_glm trained through2026-10-19 gives mean0.282933105, Poisson P0=75.36%. Reconstructed mean agrees exactly with saved daily payload. Its nonlinear projection is a correction to points_chain_h7, not a plain season-average Poisson.

| Input | Value |
|---|---:|
| points_3 | 0.66666667 |
| points_5 | 0.60000000 |
| points_10 | 0.50000000 |
| points_20 | 0.60000000 |
| points_season | 0.38461538 |
| toi_5 | 13.78666667 |
| toi_10 | 12.96000000 |
| toi_chain_h7 | 9.58973721 |
| points_rate_h7 | 0.03968030 |
| points_chain_h7 | 0.38052363 |
| pp_5 | 0.00000000 |
| pp1 | 1.00000000 |
| pp2 | 0.00000000 |
| pp_toi_h7 | 1.16756254 |

Season13 games /5 points; last5 has3 points in3 separate games, last10 has5 points. Previous-season PIT per-minute point rate0.05202547 is carried into the shrunken season prior. Current NJD season PPG is5/13=.384615, last5 PPG=.6. Own last5 mean TOI=13.7867; split-TOI h7 is only9.5897. Four of last5 split records are absent; missing is stored as0. PP1/PP2 are historical proxies, not confirmed units.

| Prior game date | Points | Total TOI | PP TOI cached | Split record known |
|---|---:|---:|---:|---|
| 2026-10-20 | 0 | 15.0000 | 0.0000 | True |
| 2026-10-22 | 1 | 11.5667 | 0.0000 | False |
| 2026-10-24 | 1 | 12.3333 | 0.0000 | False |
| 2026-10-27 | 1 | 16.1667 | 0.0000 | False |
| 2026-10-28 | 0 | 13.8667 | 0.0000 | False |

A1 fixed standalone recent/exposure estimate gives64.63%. Applying the primary earlier-selected50% blend to the saved75.36% gives69.99%; to the cited64.1% it gives64.36%. Thus it does not by itself flag the cited64.1% as an obvious low-probability under. The fixed hot-form gate (>=3 positive-point games in last5) DOES block Mantha. The >=70% gate blocks the reported64.1%, but would admit the separate saved75.36% forecast.

A6 missing-split fallback (ES=observed total TOI only where split record absent) gives mean0.454607946 and P0=63.47%, a-11.8873pp shift from the separately saved forecast. Missing PP remains unknown; this fallback is not verified current PP assignment.

ESPN public summary at fetch time shows0 goals,1 assist and17:24 remaining in period2. Less0.5 has lost if that point remains official. The game was not final, so no DB or frozen list grade was changed. Native NHL public endpoint returned403; no bypass/retry was attempted. Source URLs/timestamps are in data/raw/form_audit_2026-10-30/receipts.json.
