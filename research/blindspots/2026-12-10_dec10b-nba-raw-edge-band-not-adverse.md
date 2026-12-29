# DEC10B selection rule vs forward tracker: no break, weakly supported (2026-12-10, pass 129)

**Claim tested:** DEC10B (order 01a26233, 15 NBA props, 14.22x, $1.0484 all-in, placed 3:04 PM PT) picks legs where the raw model p beats the ask by more than the fee and by no more than 5c, with asks of 0.83-0.84. Every leg uses cal_source raw. Is that subset adversely selected the way CBB isotonic bins were (pass 106)?

**Evidence (re-derived read-only):**
- research/forward_tracker/log.jsonl, NBA non-game props, last snapshot with logged_at < tip, src not import*, joined to results.jsonl (yes/no only). This gives 2,771 graded legs over 6 dates (results fetched through Dec 10 2:08 AM).
- Ask band 0.78-0.90:
  - All legs: n 1,281, hit 0.848 vs ask 0.847 (+0.1c, date CI -1.9 to +1.8).
  - DEC10B rule (fee < model-ask <= 0.05): n 234, hit 0.876 vs ask 0.845, **+3.1c**, date-cluster CI **-0.9 to +5.5c**. Mean raw model 0.872, tracker cal_p 0.849.
  - model <= ask+fee: n 989, -0.8c (CI -2.9 to +1.2).
  - edge > 0.05: n 58, +3.4c (CI +0.0 to +9.9).
- Receipt check: all 15 legs clear the per-leg fee screen. Ask product is 0.0657 (posted 15.23x), the fill is 0.066 plus fee for 0.0703 per contract all-in, and the raw model product is 0.0966 (model EV 1.37).
- Game concentration: CHIORL 3 legs (Powell PTS 10+ YES, Buzelis REB 8+ NO, Wagner 3PT 3+ NO); 2 each in MINSAC, DENGSW, UTALAL.

**Read:** On NBA props, the raw-model edge band is not adversely selected over these 6 dates. The point estimate is the opposite, and the calibrator (cal_p 0.849) would have erased an edge that actually showed up. The CI includes 0 and there are only 6 dates. At the CI low end (-0.9c per leg), the 15-leg EV is about 0.8. At the point estimate, it is about 1.6.

**Money at stake:** $1.05 today. The question is whether NBA props get the same treatment as CBB.
**Confidence:** low (6 dates).
**Concrete test (Results & Grading / Model Researcher):** keep this exact selection (NBA props, ask 0.78-0.90, fee < raw p - ask <= 0.05, last pre-tip snapshot) as a frozen forward cell. Score hit - ask with a date-cluster bootstrap once there are 15 or more dates. Also score whether the calibrator's cal_p under-predicts in this cell. Do not apply the CBB isotonic adverse-selection conclusion to NBA props without it.
**Responsible:** Results & Grading (cell), Model Researcher (calibrator in this cell). Not routed now: low confidence, no action needed.

