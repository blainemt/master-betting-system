# Floor-test tickets tagged "cal_ge_floor" gate on shrunk model p, not calibrated p (2026-12-03, pass 59)

**Claim checked:** Blaine's Dec 2, 10:01 PM PT rule says every leg needs a calibrated model probability of at least the floor. Every Dec 3 floor-test ticket is written to real_kalshi_combos.jsonl with floor_rule='cal_ge_floor'.

**Finding:** For NBA and NHL legs, build5.py checks the floor against `p_adj` (the per-family shrunk model p) at line 36. Its own probability policy, `cal_use`, is NBA YES .973*ask, NBA NO ask-.015, and NHL NO ask-.015 (ask-.105 at .90+), per the docstring at line 4. That policy is the number the bots treat as calibrated, and it is used for cal_joint/EV. Only CBB checks the floor against cal_use (line 52).
- Across 15 Dec 3 live tickets, **82 of 420 leg slots have cal_use below the ticket's floor**. Count by ticket: Bd 21/53, QNa 15/22, QPa 14/15, IBa 9/36, JAa 6/33, HAa 5/27, QVa 4/26, GFa 4/17, and one each in QRa, QXa, GCa and GJa. Only GAa, HCa and QDa are clean. **0 legs** have p_adj below the floor.
- Examples: in QPa (70% floor), CBB total cal_use .59 at ask .59. In QNa (75%), NHL pts NO cal_use .615 at ask .63. In IBa (80%), NHL NO cal_use .735 at ask .75. In JAa (85%), NHL NO cal_use .825 at ask .84.
- By its own cal_joint, the 15-ticket set returns about **$5.29 on $14.76 staked** (sum of cal_joint x filled all-in multiple x cost). Every row is labeled "forced attempt", so negative EV is known. The point here is the label: the tickets do not meet the floor they are filed under.
- Why it matters for the floor test: the cells (70/75/80/85) are defined by p_adj. Pass 2026-12-02 (80pct-floor-rule-gap-selection.md) showed legs with model p >= .80 and ask < .80 hit at the ask (73.4% vs ask 74.9%, n=824). So the "floor test" mostly sorts legs by market price. It cannot tell Blaine which *calibrated* floor works, and Results & Grading will score it as if it could.

**Reproduction:** read data/real_kalshi_combos.jsonl and take rows with slate_date 2026-12-03, paper false and event != correction. For each leg, compare legs[].cal_use and legs[].p_adj with model_floor. Then open research/live_snipe/dec03_hp/build5.py at lines 36, 43 and 51-52.

**Money at stake:** $14.76 staked today. More important is the daily ladder floor (70/75/80/85), which this test is meant to pick, at about $6-15/day ongoing.

**Confidence:** high on the facts (code plus data). Moderate that cal_use is the right "calibrated" number. It is a policy, ask minus a haircut, not a fitted calibration. Either way, the label 'cal_ge_floor' is false for 11 of 15 tickets.

**Concrete test / fix:**
1. Codex Manager / Bet Placer: in build5, either gate NBA/NHL on a real fitted calibration (reliability by family x side x ask bin from k_legs settled data, like the CBB regular cohort), or relabel floor_rule='p_adj_ge_floor'. Add an assert that every leg's floor variable is >= F.
2. Results & Grading: score the Dec 3 floor cells two ways, by the p_adj cell and by min(cal_use) per ticket. Report legs hit vs ask per cell, not only ticket wins, since ticket wins will be ~0 at n=15.
3. Model Researcher: fit an NBA/NHL reliability table (p_adj bin -> realized) on Nov 6 - Dec 2 k_legs held out by date. If realized tracks the ask, the floor has to be set on that fit.

**Responsible:** Codex Manager (build5), Bet Placer (labels), Results & Grading (floor-test readout), Model Researcher (calibration fit).

