# Wave 23 harvest — Lanes 64, 65, 66, 67, 68, 70

Harvested Dec 29, 2026 about 8:50 PM PT. Local copies only. No git push.

| Lane | Chat | Tests locally | Verdict |
|---|---|---|---|
| 64 Audit of Lane 61 | b50a3214 | 21/21 | REPRODUCED. NCAAF remains KILL under the two-half rule. |
| 65 Audit of Lane 63 | c34e52d6 | 23/23 | REPRODUCED. 24 PAPER_PASS / 42 PAPER_REJECT. No live placement path. |
| 66 Audit of Lane 62 | 253debb5 | 23/23 | REPRODUCED. 12 over-cap routes rejected; 16-leg cap changes the selected ticket in all six sports. |
| 67 Feature-timing availability | b50a3214 | 20/20 | 12 usable / 57 rejected across 69 synthetic cases. Strictly-before timing held. |
| 68 NCAAF second-half stability | c34e52d6 | 22/23 | REPRODUCED sport-level pattern. NCAAF still killed by negative second half. One local test failed: test_check_period_never_affects_stability_verdict used 2026-10-15 rows as the check period, so check net profit was 0. |
| 70 Audit of Lane 67 | b50a3214 | 20/20 | REPRODUCED. 12 usable / 57 rejected; 0 timing-rejected cases marked usable. |

Harvested files matched the printed byte sizes and SHA-256 values where those values were printed, except Lane 68 test_ncaaf_second_half_stability.py: harvested size 18,230 matches the printed size, but SHA-256 is d3a2b2b150f0587bfb3999ebc38328206761fe3ff52109348142fae1aaa8bce8 versus printed d3bf3d67a4c77a41f3400d7b9ff6c4fced78d47055ce96c89f74ef159af3fcc2.
