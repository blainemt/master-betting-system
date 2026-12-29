# CLA-694 — Walk-forward validation: follow-through on CLA-652 ("What we ALREADY do", live and sharp-market integration), pass 2

**Worker:** Claude Architect, worker 7 · **Written:** Dec 28, 2026, 07:23–07:50 AM PT · **Scope:** NBA, NFL, NHL, NCAAB, NCAAF, MLB only · **Status:** research, spec and shadow prototype only. No bets, no RFQs, no SQLite, no production edits, no daemon changes, no commits.

**Builds on:** `cla-652_…_what_we_already_do_so_thes.md` (pass 1) and its extracts. Cross-checked against CLA-680 §3.5, which found the opposite sign on CLA-652's headline cell.

**Holdout:** graded rows are on games dated Dec 25 (tracker) or Dec 26 (placed) or earlier. The Dec 27 and Dec 28 prewarm pool snapshots were read for **quotes only**. No Dec 27+ results were opened.

**Programs and outputs:** `research/claude_architect/reports/CLA-694_scripts/` (the README has every jq body as run). `python3` needed approval in this runner, so every number comes from inline `jq`. `cla694_covered_stack_v2.py` is an **unexecuted** port.

---

## 0. Bottom line

1. **CLA-652's headline result shrinks a lot once the placer's own 8¢ width cap is applied.** CLA-652 reported that legs clearing a 0.90 floor on the ask, but not on the mid, hit **0.851** (z −2.77). That set included legs wider than 8¢, which `fast_parlay_placer.py:380` already refuses, and the burn-in days Dec 3–7.
   - Restricted to legs the placer would actually admit (walk-forward, Dec 8–25, NBA+NHL), the legs the covered stack rejects hit **0.897 against the 0.90 floor** (n 699, 129 games, z −0.23).
   - At the 0.85 and 0.95 floors they still fall short: **0.815** (−3.5 pp, z −2.25) and **0.929** (−2.1 pp, z −1.81).
   - This settles the CLA-652 vs CLA-680 disagreement. Both are right about their own sets. The very bad cell was the >8¢ legs.
2. **The mid is still the leg probability, and the ask is still too high on exactly the legs the rule targets.** On a common universe (8,074 NBA+NHL legs at asks 0.80–0.99, width ≤ 8¢):
   - In the 96–99¢ bucket the ask claims 0.971 and the legs hit **0.955** (n 828). The mid claims 0.967 and they hit **0.966** (n 445).
   - On the rejected (X) legs the ask overstates the hit rate by 0.9–4.6 pp in all six NBA+NHL cells (L and H quotes × three floors).
   - Whole-universe Brier is the same for the ask and the mid (difference −0.00008, z −0.92). The difference sits in the high-price tail, not in the average.
3. **Walk-forward fitted haircuts add nothing over the raw mid.** A per-sport × width-bucket haircut fitted on earlier dates only (arms P3 and P4) is slightly worse than the mid on Brier (z +1.0 and +1.2). Nothing should be fitted. Use the mid.
4. **Placed legs show a stronger, but mixed, signal.** For pregame placed legs, using the last tracker quote **before placement**:
   - At the 0.90 floor, legs that fail "mid ≥ floor and width ≤ 5¢" hit 5.9 pp worse against their ask than legs that pass (n 356 vs 531, game-clustered **z −3.02**). The effect is in both halves of December (−7.6 and −4.7 pp).
   - At the 0.85 floor the difference is **null** (−0.5 pp, z −0.22).
   - One floor of two clears |z| 3, and the data is historical, not forward.
5. **Two parts of the v1 spec are redundant or wrong:**
   - `B_ONE_SIDED_BID_LT30` never fires on a placer-admissible leg. Under an 8¢ cap with an ask of at least 0.85 the bid is at least 0.77; there were 0 such legs in every cell.
   - `B_WIDE_GT5C` is not an accuracy gate. Legs at 5–8¢ whose mid clears the floor hit at or above it (NBA+NHL: 0.891 at 0.85, n 64; 0.905 at 0.90, n 42). Width is a price problem.
6. **In practice the mid rule touches very few live legs.** In the 66 pool snapshots from Dec 27 08:05 to Dec 28 04:31, almost every placer-admissible leg that v1 blocks is blocked by the 96¢/4¢ *PROT rule.
   - On non-PROT legs the mid and width rules block 2–5% (5 of 306 legs at 08:05 Dec 27; 12 of 255 at 14:51; 3 of 106 at 04:31 Dec 28).
   - CLA-652's "no *PROT YES is placeable" was true only of the 04:31 AM snapshot. During Dec 27 daytime, **12–43 *PROT YES legs per snapshot** passed 96¢/4¢.
7. **Code trace (open item from CLA-652, now closed).** The BP-85 goalie check, injury freshness and the "started game" check sit in audit pillar **P3** (`research/preflight/prebet_audit.py:1172–1278`). The fast placer refuses only on a **P1** BLOCK unless `--enforce-audit-pass` is set (`fast_parlay_placer.py:988–1004`; default False at `:1080`). P1 holds only these six checks: legs present, Dabble 16, leg shape, core 6, NCAAB and *PROT mandatory. So under the default flags, **goalie confirmation, injury freshness and in-game status are advisory** in the fast placer.

**Verdicts (§7):**

| Item | Verdict |
|---|---|
| Mid floor as a hit-rate **gate** | **HOLD.** It does not meet t ≥ 3. It stays the primary endpoint of the forward shadow test |
| `p_leg = mid` as the reported leg probability (floor display, ticket math) | **Supported on calibration.** Goes to Blaine as a reporting change |
| 5¢ width BLOCK | **Reject.** Demote to a flag |
| bid < 0.30 rule | **Drop.** It is redundant |
| Learned haircuts | **Reject** |
| Phase check, and making the P3 checks blocking | Plumbing fixes, unchanged from CLA-652. They still need Blaine's sign-off |

---

## 1. Data and method

| Panel | Rows | Use |
|---|---|---|
| `CLA-635_scripts/st635.jsonl` → `CLA-694_scripts/wf694.jsonl` | 29,674 graded tracker legs, Dec 3–25 (NBA 13,299; NCAAB 14,313; NHL 2,062). Last pre-tip quote (L) and the CLA-635 H quote, plus walk-forward haircuts | W1–W3, W7, W8 |
| `CLA-644_scripts/j644.jsonl` | 7,272 placed legs. 2,168 of them are pregame, carry a placement stamp and are in the tracker | W4, W5 |
| `data/prewarm_pool/pool_20261227T*.json` + `pool_20261228T0431.json` | 66 snapshots, quotes only | W6 |

- **Leg hit:** `y = (result == side)`.
- **Mid:** (ask + bid)/2 at the decision quote. Width = ask − bid. Bid = mid − width/2.
- **Decision quote:**
  - L is the last pre-tip quote, which is what a re-fetch at placement sees for tickets placed close to tip.
  - H is the CLA-635 H quote, typically hours before tip. It stands for the runbook's "place early" practice.
  - For placed legs the decision quote is the **latest tracker quote whose time to tip is at least the placement's** (`hz`), so no quote after placement is used.
- **Walk-forward:**
  - Arms P0–P2 and X have no fitted parameters. Their thresholds come from earlier briefs (floor from Blaine's requests; 8¢ from the placer; 5¢ from CLA-125; 96¢/4¢ from CLA-276/296).
  - Arms P3 and P4 fit a per-sport × width-bucket haircut on **strictly earlier dates** (asks 0.75–0.99, shrunk toward zero with 50 pseudo-rows), then score day D.
  - The test window is Dec 8–25, so the fitted arms have at least 5 earlier days. Week splits are Dec 8–14, 15–21 and 22–25.
- **Significance:** game-clustered z throughout. `zf` tests hit − floor, `zp` tests hit − claimed p, and `dz` is a game-clustered two-sample difference (README).
- **Sports:** the tracker has NBA, NHL and NCAAB only. MLB is out of season, and NFL/NCAAF props are not tracked. "Live" below means NBA+NHL, the sports that can go on a Kalshi ticket. NCAAB is reported for research only, and its betting exclusion stays.

**Arms (W1):**

| Arm | Admit if | Claimed p |
|---|---|---|
| P0 (placer today) | ask ≥ F, width ≤ 8¢ | ask |
| P1 | P0 and mid ≥ F | mid |
| P2 (CLA-652 v1 covered stack) | P1 and width ≤ 5¢ and bid ≥ 0.30 | mid |
| P3 | width ≤ 8¢ and walk-forward ask haircut ≥ F | fitted |
| P4 | width ≤ 8¢ and walk-forward mid haircut ≥ F | fitted |
| X | P0 and not P2 (what v1 would remove) | ask |

All arms also require ask ≤ 0.99.

---

## 2. Walk-forward arm comparison (W1)

### 2.1 NBA+NHL, last pre-tip quote (L), Dec 8–25

| F | Arm | n | Games | Hit | Claimed p | Hit − F (pp) | z vs F | Hit − p (pp) | z vs p | Brier |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0.85 | P0 placer | 6,041 | 145 | 0.902 | 0.909 | +5.2 | 12.7 | −0.7 | −1.66 | 0.0872 |
| 0.85 | P2 v1 | 5,425 | 145 | 0.912 | 0.905 | +6.2 | 16.0 | +0.6 | 1.67 | 0.0799 |
| 0.85 | P3 fit ask | 5,607 | 145 | 0.910 | 0.909 | +6.0 | 15.4 | +0.1 | 0.34 | 0.0809 |
| 0.85 | P4 fit mid | 5,594 | 145 | 0.909 | 0.908 | +5.9 | 14.7 | +0.1 | 0.28 | 0.0817 |
| 0.85 | **X rejected** | **616** | 124 | **0.815** | 0.861 | **−3.5** | **−2.25** | **−4.6** | **−2.93** | 0.1519 |
| 0.90 | P0 placer | 3,639 | 144 | 0.927 | 0.934 | +2.7 | 5.58 | −0.7 | −1.49 | 0.0677 |
| 0.90 | P2 v1 | 2,940 | 144 | 0.934 | 0.931 | +3.4 | 7.22 | +0.2 | 0.50 | 0.0618 |
| 0.90 | P3 | 3,131 | 144 | 0.931 | 0.935 | +3.1 | 6.33 | −0.5 | −0.91 | 0.0643 |
| 0.90 | P4 | 3,135 | 144 | 0.931 | 0.934 | +3.1 | 6.42 | −0.3 | −0.64 | 0.0642 |
| 0.90 | **X rejected** | **699** | 129 | **0.897** | 0.906 | **−0.3** | **−0.23** | −0.9 | −0.65 | 0.0926 |
| 0.95 | P0 placer | 1,166 | 112 | 0.949 | 0.965 | −0.1 | −0.10 | −1.6 | −2.48 | 0.0481 |
| 0.95 | P2 v1 | 718 | 98 | 0.962 | 0.962 | +1.2 | 1.90 | +0.1 | 0.12 | 0.0362 |
| 0.95 | P3 | 851 | 109 | 0.954 | 0.967 | +0.4 | 0.59 | −1.3 | −1.75 | 0.0438 |
| 0.95 | P4 | 825 | 106 | 0.954 | 0.965 | +0.4 | 0.52 | −1.1 | −1.45 | 0.0440 |
| 0.95 | **X rejected** | **448** | 103 | **0.929** | 0.954 | **−2.1** | **−1.81** | **−2.5** | **−2.11** | 0.0671 |

P1 is within 0.1 pp of P2 everywhere: 0.911, 0.933 and 0.962 hit at the three floors. The width and bid parts of v1 remove only 11–64 legs beyond the mid rule.

### 2.2 Same, early decision quote (H)

| F | P0: n, hit, hit − p (z) | P2: n, hit, hit − p | X: n, hit, ask, hit − F (z), hit − ask (z) |
|---|---|---|---|
| 0.85 | 5,994, 0.902, −0.6 (−1.33) | 5,415, 0.911, +0.7 | 579, **0.810**, 0.855, −4.0 (−2.43), −4.5 (−2.78) |
| 0.90 | 3,536, 0.924, −0.9 (−1.72) | 2,889, 0.933, +0.2 | 647, 0.886, 0.903, −1.4 (−1.06), −1.7 (−1.25) |
| 0.95 | 1,089, 0.945, −1.9 (**−3.05**) | 679, 0.960, −0.1 | 410, **0.920**, 0.952, −3.0 (−2.49), −3.3 (−2.67) |

At the early quote, the placer rule itself (P0) misses the 0.95 floor (0.945) and its ask overstates by 1.9 pp at z −3.05. That is the only NBA+NHL cell at |z| ≥ 3. Under P2 the same floor is met (0.960).

### 2.3 NCAAB (research only; banned on live tickets)

| F | P0 hit − p (z) | P2 hit, hit − p | X: n, hit, ask, hit − F (z), hit − ask (z) |
|---|---|---|---|
| 0.85 | −1.2 (−2.29) | 0.927, +0.2 | 840, 0.881, 0.910, +3.1 (2.30), −2.9 (−2.15) |
| 0.90 | −1.2 (−2.42) | 0.949, +0.5 | 898, 0.896, 0.931, −0.4 (−0.29), −3.4 (−2.79) |
| 0.95 | −1.4 (−2.96) | 0.978, +1.0 (z 2.62) | 824, 0.917, 0.962, −3.3 (−2.96), −4.4 (**−4.04**) |

NCAAB shows the same pattern at larger n. The ask overstates the X legs by 2.9–4.4 pp.

**Reading:**
- On the set the placer actually admits, the mid floor raises the hit rate by **+1.0, +0.7 and +1.3 pp** at the three floors (P0 → P2). It does this by removing 10–38% of legs.
- The removed legs fall short of the floor at 0.85 and 0.95, but not at 0.90.
- The ask overstates them in every cell. That is the robust part: **a leg admitted only on its ask is worth less than its ask says.**

---

## 3. What drives the X set (W2), by family (W3), and estimator calibration (W8)

### 3.1 Decomposition (L quote, placer-admissible, Dec 8–25)

| Group | F | X1 tight (≤5¢), mid < F: n, hit, mid, ask, hit − F (z) | X2 wide 5–8¢, mid ≥ F: n, hit, ask (z vs ask) | X3 wide, mid < F | bid < 0.30 |
|---|---|---|---|---|---:|
| NBA+NHL | 0.85 | 538, **0.803**, 0.842, 0.851, −4.7 (**−2.74**) | 64, 0.891, 0.943 (−1.63) | 14, 0.929 | 0 |
| NBA+NHL | 0.90 | 643, 0.897, 0.892, 0.902, −0.3 (−0.20) | 42, 0.905, 0.964 (−1.54) | 14, 0.857 | 0 |
| NBA+NHL | 0.95 | 416, 0.925, 0.941, 0.952, −2.5 (−1.91) | 11, 0.909, 0.984 | 21, 1.000 | 0 |
| NCAAB | 0.85 | 310, 0.832, 0.841, 0.853, −1.8 (−0.85) | 465, 0.916, 0.955 (−2.34) | 65, 0.862 | 0 |
| NCAAB | 0.90 | 459, 0.878, 0.890, 0.904, −2.2 (−1.37) | 336, 0.908, 0.972 (**−3.12**) | 103, 0.942 | 0 |
| NCAAB | 0.95 | 542, 0.921, 0.940, 0.953, −2.9 (−2.32) | 160, 0.919, 0.988 (−2.92) | 122, 0.902 | 0 |

- **Almost all of the NBA+NHL effect comes from X1**: tight quotes whose mid sits just under the floor. At 0.85 these legs hit 3.9 pp below even their own mid (z vs mid −2.26), so there the mid floor is the right cut. At 0.90 X1 hits its mid (0.897 vs 0.892).
- **Wide legs whose mid clears the floor (X2) meet the floor** in five of six cells. They are only overpriced by the ask (z −1.5 to −3.1). Blocking them on width removes legs that are fine on accuracy. Keep width as a price flag.
- **The bid < 0.30 rule is dead code** under the 8¢ cap. The sibling brief CLA-692 found one-sided 0.97 asks hitting 52% and a quote-shape rule at t −3.6. Those legs are real, but they are wider than 8¢, so `--max-spread 0.08` already refuses them. The rule matters only if someone raises `--max-spread`.
- **Reconciliation:** CLA-652 A3's 0.851 at 0.90 (n 905) became 0.897 here (n 699 X; n 643 X1). The difference is the >8¢ legs (CLA-652 A4: n 150, hit 0.607, with one-sided books at 0.33), which the placer refuses anyway, plus Dec 3–7. CLA-680's 0.902 (fresh mid, all sports) agrees with the number here. **CLA-652's ticket-impact numbers (8-leg 0.569 → 0.495; Dabble 0.324 → 0.245 at 0.90) overstate the live effect and should not be quoted.** Corrected numbers are in §5.

### 3.2 By leg family (L quote, Dec 8–25)

| Family (proxy) | F | P0: n, hit, ask | P2: n, hit, mid | X: n, hit, ask, hit − F, z vs ask |
|---|---|---|---|---|
| NBA player YES (floor proxy; not *PROT) | 0.85 | 1,651, 0.888, 0.900 | 1,444, 0.901, 0.897 | 207, **0.797**, 0.858, −5.3, −2.17 |
| NBA player YES | 0.90 | 895, 0.911, 0.925 | 661, 0.920, 0.924 | 234, 0.885, 0.904, −1.5, −0.82 |
| NBA player NO (ceiling; banned by standing order) | 0.85 | 3,767, 0.907, 0.914 | 3,421, 0.916, 0.910 | 346, 0.821, 0.865, −2.9, −2.33 |
| NBA player NO | 0.90 | 2,399, 0.932, 0.938 | 2,013, 0.938, 0.935 | 386, 0.899, 0.907, −0.1, −0.51 |
| NHL player points NO | 0.85 | 623, 0.905, 0.900 | 560, 0.913, 0.897 | 63, 0.841, 0.853, −0.9, −0.23 |
| NHL player points NO | 0.90 | 345, 0.930, 0.924 | 266, 0.932, 0.921 | 79, 0.924, 0.903, +2.4, 0.76 |
| NCAAB total NO (tail-total booster proxy) | 0.85 | 1,498, 0.901, 0.918 | 1,245, 0.908, 0.907 | 253, 0.870, 0.904, +2.0, −1.35 |
| NCAAB total NO | 0.90 | 1,056, 0.919, 0.936 | 721, 0.928, 0.930 | 335, 0.899, 0.921, −0.1, −1.09 |
| NCAAB spread NO (spread booster proxy) | 0.90 | 2,317, 0.952, 0.963 | 2,031, 0.960, 0.954 | 286, 0.895, 0.948, −0.5, **−2.48** |

By week, NBA+NHL, X set vs floor:
- At 0.85: −5.5, −2.9 and −2.2 pp (n 190, 234, 192). The sign is the same every week, and the gap shrinks.
- At 0.90: +0.7, −1.2 and −0.4 pp (n 258, 268, 173). No signal.
- P2 beats P0 on hit rate in all six week × floor cells (+0.3 to +1.2 pp).

**Reading by family:**
- **Protected star floors.** The tracker carries standard player YES markets, not *PROT ones, so this is a proxy. Ask-only YES floors are the worst cell at 0.85 (0.797). That fits the CLA-276/296 result that *PROT YES under 96¢ fails. The 96¢/4¢ *PROT rule is stricter than any mid floor and stays the binding gate for protected legs.
- **NO ceilings.** These follow the same pattern at 0.85. They stay banned by Blaine's standing order, and nothing here argues for changing that.
- **Tail-total and spread boosters (NCAAB proxies).** The X legs are overpriced by 2.2–5.3 pp against the ask, but sit at or near the floor. For boosters the mid matters for **pricing the ticket**, not as a veto. The NBA/NHL game-total tails are not in the tracker, so there is no live-sport test for boosters (gap, §8).

### 3.3 Common-universe estimator calibration (W8: asks 0.80–0.99, width ≤ 8¢, Dec 8–25)

| Group | n (games) | Brier ask | Brier mid | Brier fit-ask | Brier fit-mid | mid − ask (z) | fit-ask − mid (z) |
|---|---|---:|---:|---:|---:|---:|---:|
| NBA+NHL | 8,074 (145) | 0.1041 | 0.1040 | 0.1041 | 0.1041 | −0.00008 (−0.92) | +0.00008 (1.04) |
| NCAAB | 7,298 (527) | 0.0811 | 0.0809 | 0.0810 | 0.0810 | −0.00017 (−0.99) | +0.00008 (0.88) |

90%+ calibration buckets (bucket on the claimed p):

| Group | Estimator | 90–93: n, hit, p | 93–96: n, hit, p | 96–99: n, hit, p |
|---|---|---|---|---|
| NBA+NHL | ask | 1,557, 0.909, 0.910 | 1,254, 0.929, 0.939 | 828, **0.955, 0.971** |
| NBA+NHL | mid | 1,475, 0.920, 0.913 | 1,062, 0.938, 0.942 | 445, **0.966, 0.967** |
| NBA+NHL | fit-ask | 1,471, 0.916, 0.915 | 1,093, 0.931, 0.943 | 567, 0.966, 0.973 |
| NCAAB | ask | 1,174, 0.898, 0.911 | 1,374, 0.927, 0.939 | 2,350, 0.968, 0.978 |
| NCAAB | mid | 1,379, 0.915, 0.913 | 1,339, 0.938, 0.943 | 1,618, 0.979, 0.971 |

**Reading:** the mid is calibrated within 0.8 pp in every bucket. The ask is 1.0–1.6 pp high in the 93–99¢ buckets, which is exactly where 90%+ legs and the 96¢ *PROT rung sit. The fitted haircut does not beat the mid. This repeats CLA-103/184/274/281 on a new split.

---

## 4. Placed legs: floor on the pre-placement quote (W4, W5)

2,168 placed pregame legs carry a CLA-182 placement stamp and a tracker path: NBA NO 953, NBA unprotected YES 408 (now banned), NCAAB lines 460, NHL NO 347. The decision quote is the latest tracker quote before placement (F 880, H 456, L 820; 12 had none and were dropped). "Pass" means quote mid ≥ F and quote width ≤ 5¢.

| F | Set | n | Games | Hit | Ask | Quote mid | Hit − F (z) | Hit − ask (z) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 0.85 | all | 1,628 | 241 | 0.900 | 0.899 | 0.884 | +5.0 (5.81) | +0.1 (0.11) |
| 0.85 | pass | 1,241 | 191 | 0.905 | 0.903 | 0.894 | +5.5 | +0.2 |
| 0.85 | fail: mid < F | 202 | 109 | 0.891 | 0.869 | 0.813 | +4.1 (1.82) | +2.2 (0.95) |
| 0.85 | fail: wide only | 185 | 103 | 0.876 | 0.905 | 0.897 | +2.6 | −2.9 (−1.08) |
| 0.90 | all | 887 | 198 | 0.912 | 0.921 | 0.904 | +1.2 (1.17) | −0.9 (−0.85) |
| 0.90 | **pass** | **531** | 130 | **0.942** | 0.927 | 0.918 | +4.2 (3.72) | +1.5 (1.29) |
| 0.90 | **fail: mid < F** | **284** | 132 | **0.863** | 0.909 | 0.872 | −3.7 (−1.91) | **−4.6 (−2.38)** |
| 0.90 | fail: wide only | 72 | 55 | 0.889 | 0.924 | 0.920 | −1.1 | −3.5 (−1.00) |
| 0.95 | all | 28 | 16 | 0.929 | 0.961 | 0.943 | not interpreted | |

Game-clustered fail-minus-pass differences, measured against the ask:

| Cut | F 0.85: fail − pass (z) | F 0.90: fail − pass (z) |
|---|---|---|
| All | −0.5 (−0.22) | **−5.9 (−3.02)** |
| NBA+NHL | +1.1 (0.48) | **−7.2 (−3.03)** |
| To Dec 14 | −0.6 (−0.24) | −7.6 (−2.84) |
| Dec 15–26 | +1.2 (0.31) | −4.7 (−1.55) |
| NBA NO | +0.6 | −7.5 (−2.38) |
| NBA YES (unprotected) | +0.6 | −7.7 (−1.38) |
| NHL | +5.3 | −4.5 (−0.95) |
| NCAAB | −1.9 | 0.0 |

**Reading:**
- At 0.90 the gate separates placed legs strongly, in both halves of the month. At 0.85 it does nothing.
- On the tracker universe (§2) the pattern is reversed: an effect at 0.85, none at 0.90.
- Two panels and two floors give opposite patterns. The safest summary is that **the per-floor hit-rate effect is not stable**. What is stable is the calibration fact: the ask overstates gate-failing legs.
- With six cells tested here and Holm over two floors, the 0.90 placed result (one-sided p ≈ 0.0013) survives inside this brief. It still does not meet the runbook's bar, because that bar asks for a **forward** t ≥ 3.0.

---

## 5. Ticket, Dabble and multiplier impact (W7, corrected)

NBA+NHL, L quote, Dec 8–25. All-hit probabilities assume independent legs, so they are illustrative. Same-game NHL legs correlate at about +0.12 (CLA-642).

| F | Set | Hit | Ask | Hit/ask (value kept per leg) | 8-leg all-hit | 16-leg all-hit (Dabble) |
|---|---|---:|---:|---:|---:|---:|
| 0.85 | P0 placer | 0.902 | 0.909 | 0.992 | 0.438 | 0.191 |
| 0.85 | P2 | 0.912 | 0.914 | 0.997 | 0.477 | 0.228 |
| 0.85 | X | 0.815 | 0.861 | **0.946** | 0.195 | 0.038 |
| 0.90 | P0 | 0.927 | 0.934 | 0.992 | 0.544 | 0.295 |
| 0.90 | P2 | 0.934 | 0.940 | 0.993 | 0.578 | 0.334 |
| 0.90 | X | 0.897 | 0.906 | 0.990 | 0.419 | 0.176 |
| 0.95 | P0 | 0.949 | 0.965 | 0.984 | 0.660 | 0.436 |
| 0.95 | P2 | 0.962 | 0.972 | 0.990 | 0.736 | 0.542 |
| 0.95 | X | 0.929 | 0.954 | **0.974** | 0.553 | 0.306 |

- **Multiplier efficiency:** each X leg on a ticket loses about **5.1%** of expected value at the 0.85 floor (0.946/0.997). On a $5 ticket that is about **$0.26 per X leg**, before the RFQ markup. At 0.90 the loss is about $0.02 per X leg; at 0.95 about $0.08.
- **Dabble 16 (Blaine builds these himself):**
  - At 0.95, filling a slip from P2 rather than the placer's set lifts the independent all-hit from 0.436 to 0.542.
  - At 0.90 the lift is 0.295 → 0.334.
  - The mid also fits Dabble because a Dabble leg has no ask to anchor on: rank by the matching Kalshi tight mid where one exists.
- **The real-pool effect is small for non-PROT legs** (§6). On a live ticket the binding rule is the *PROT 96¢/4¢ gate, not the mid floor.

---

## 6. Shadow stability on 66 pool snapshots (W6, quotes only)

The CLA-652 v1 stage was re-run on every pool snapshot from Dec 27 08:05 to Dec 28 04:31 PT.

| Snapshot (PT) | Legs | In-game | BLOCK / ELIG / HOLD | *PROT YES passing 96¢/4¢ | Placer-admissible at 0.90 | Of those, v1 BLOCK |
|---|---:|---:|---|---:|---:|---:|
| Dec 27 08:05 | 588 | 0 | 470 / 108 / 10 | 25 | 306 | 188 |
| Dec 27 11:36 | 578 | 61 | 471 / 99 / 8 | **43** | 289 | 182 |
| Dec 27 14:51 | 456 | 24 | 373 / 75 / 8 | 26 | 255 | 172 |
| Dec 27 15:12 | 382 | **117** | 331 / 47 / 4 | 26 | 155 | 104 |
| Dec 27 18:24 | 109 | 73 | 94 / 12 / 3 | 4 | 22 | 7 |
| Dec 27 23:50 | 86 | 0 | 56 / 26 / 4 | 1 | 50 | 20 |
| Dec 28 04:31 | 171 | 0 | 140 / 23 / 8 | **0** | 106 | 75 |

Block reasons among placer-admissible legs at 0.90:

| Snapshot | *PROT-driven blocks | Non-PROT blocks from mid/width only |
|---|---:|---:|
| Dec 27 08:05 (306 legs) | 183 | 5 |
| Dec 27 14:51 (255 legs) | 160 | 12 |
| Dec 28 04:31 (106 legs) | 72 | 3 |

- **In-game legs reach the pool all day.** The 15:12 snapshot had 117 of 382 legs in-game. The placer's default flags admit them, because the phase check is missing and the P3 "started" check is advisory. This is the largest live-path gap, and it does not depend on any accuracy result.
- ***PROT YES at 96¢+ and ≤4¢ does exist on Dec 27, from morning through mid-afternoon.** It thins out by evening and is gone in the early-morning pool. For the protected-anchor construction, the 4:31 AM pool is the wrong time to look.
- **Churn:** across 27 daytime snapshot pairs the ELIGIBLE set kept 2,312 legs, added 205 and dropped 238, about 8–9% turnover per 15–20 min. Some of the drops are games starting. Re-fetching at placement is necessary. A verdict made from a pool snapshot is stale within an hour.

---

## 7. Verdicts and the v2 specification

### 7.1 Promote / reject table

| Rule (CLA-652 v1) | Evidence here | Verdict |
|---|---|---|
| `B_MID_BELOW_FLOOR` as a BLOCK | Tracker X vs floor, NBA+NHL: z −2.25 / −0.23 / −1.81 (L) and −2.43 / −1.06 / −2.49 (H). Placed: −3.02 at 0.90 and −0.22 at 0.85 | **HOLD.** Does not meet t ≥ 3 forward; stays the forward-test primary endpoint as a flag |
| `p_leg = mid` (report, floor display, ticket math) | Mid calibrated within 0.8 pp in every 90%+ bucket; ask 1.0–1.6 pp high at 93–99¢; X legs overpriced by the ask in all 6 NBA+NHL cells | **Supported** as a measurement change. No leg selection changes. Goes to Blaine |
| `B_WIDE_GT5C` | X2 (5–8¢, mid ≥ F) meets the floor in 5 of 6 cells; it is only overpriced vs the ask | **Reject** as BLOCK; keep `F_WIDE_5_8C` |
| `B_ONE_SIDED_BID_LT30` | 0 legs under the 8¢ cap | **Drop** (redundant) |
| Walk-forward haircuts (P3/P4) | Brier worse than the mid (z +1.0, +1.2); no calibration gain | **Reject** |
| `B_PROT_YES_LT96_OR_GT4C` | Not re-tested on outcomes. It is the binding gate on real pools (§6) | **Keep** (CLA-276/296 evidence) |
| `B_INGAME` and making P3 checks blocking | Code trace: P3 is advisory under default placer flags; 117 in-game pool legs at 15:12 | **Plumbing.** Needs no new evidence; Blaine's sign-off still required |

**Multiple-testing ledger.** This brief adds **seven** tested versions:
- X vs floor at 0.85, 0.90 and 0.95 (3);
- placed fail-minus-pass at 0.85 and 0.90 (2);
- walk-forward haircut arms P3 and P4 (2).

The H-quote, NCAAB, family and week cells are descriptive re-cuts of these and are not separate versions.

### 7.2 v2 rules (shadow; schema `cla694.covered_stack.v2`)

```
inputs at the placer re-fetch: ask, bid (missing -> 0), phase, start_utc, kind, side, sport,
                               injury_status, game_key, floor F (Blaine's request; default 0.90)
mid = (ask + bid)/2 ; width = ask - bid
BLOCK if any of:
  B_INGAME                    phase != "pregame" or now >= start_utc
  B_WIDE_GT8C_PLACER_CAP      width > 0.08                      (existing placer rule, restated)
  B_PROT_YES_LT96_OR_GT4C     kind == prot_prop and side == yes and (ask < 0.96 or width > 0.04)
  B_ASK_BELOW_FLOOR           ask < F                           (existing placer rule)
HOLD_REQUOTE if not blocked and any of:
  H_NHL_GOALIES_UNCONFIRMED   NHL leg and both starters not confirmed (BP-85 / P3 check)
  H_INJURY_LISTED             injury label != "Not listed", or changed since the pool build
ELIGIBLE otherwise.
FLAGS (no verdict change): F_ASK_ONLY_ADMIT (ask >= F and mid < F), F_WIDE_5_8C,
                           F_NO_BOOK_STAMP, F_SHARP_AGE_IS_CACHE_AGE
p_leg = mid always; floor_basis = "mid"; ticket probability = product of p_leg (plus the
same-game caps already in the builder). Never the ask; never a steam, book or age offset.
Ranking: ELIGIBLE legs by p_leg, then the entity and game caps. If a player's safer rung is
at its cap, take another player's safest eligible rung, never a tighter rung on the same player.
```

Shadow line fields:
- From the leg: `schema, pool_generated_pt, ticker, side, kind, sport, game_key, phase, start_utc, ask, bid, mid, width, floor`.
- Gate outputs: `p_leg, floor_basis, ask_only_admit, placer_would_admit, block[], hold[], flag[], verdict`.
- For the forward test, also record: `quote_src` (pool or re-fetch), `quote_ts`, `v1_verdict`, `placed`, `ticket_label`, `stake_usd`. After settlement, the forward tracker fills `y` (research does not).

Prototype: `CLA-694_scripts/cla694_covered_stack_v2.py` (`gate_leg`, `run_pool`, `--self-test` with 8 cases). **It has not been run.** Before use, run `--self-test`, then run it on `pool_20261228T0431.json` and check that BLOCK + ELIGIBLE + HOLD = 171. v2 will block fewer legs than v1's 140, because the width and bid rules are gone.

### 7.3 Forward test and promotion criteria (replace CLA-652 §8 items 2–5)

1. Run v2 on every prewarm snapshot and on every placer re-fetch. Grading is the forward tracker's job, and research stays sealed from Dec 27+.
2. **Primary endpoint (pre-registered):** NBA+NHL+NFL legs with `F_ASK_ONLY_ADMIT` at Blaine's requested floor. Measure cumulative hit − F, game-clustered, one-sided, with **Holm across the floors actually requested**.
3. **Promote the mid floor to a BLOCK** only when all of these hold:
   - t ≤ −3.0 after Holm;
   - at least 300 flagged legs over at least 60 games and at least 10 slates;
   - the non-flagged set hits at or above F (t ≥ 0) in the same window;
   - the sign holds in both halves of the window.
4. **Volume check:** the test window has 13 NBA+NHL tracker days. Placer-admissible flagged legs arrived at about 47, 54 and 34 per day at 0.85, 0.90 and 0.95. At the observed 0.85 effect (z −2.25 at n 616), reaching t −3 needs about **1,100 flagged legs, roughly 23 slates**. Promotion before mid-January is unlikely, and that is expected.
5. **Holdout:** every third slate date is scored only at the end.
6. **Kill rule:** if the t is above −1.0 after 600 flagged legs, close the mid-floor BLOCK line and keep `p_leg = mid` for reporting only.
7. **Secondary endpoints (no promotion power):**
   - calibration of `p_leg` in the 93–96 and 96–99 buckets (target |hit − p| ≤ 1 pp);
   - X2 hit vs F, to confirm the width demotion;
   - in-game legs admitted by the placer, as a count (should be 0 after the phase fix).

---

## 8. Limitations

- The tracker has no *PROT markets and no NBA/NHL game-total tails. Protected-floor and booster results here are proxies (standard player YES; NCAAB totals and spreads). The *PROT 96¢ rule rests on CLA-276/296, not on this brief.
- NFL, NCAAF and MLB are absent from both graded panels. MLB is out of season.
- The placed panel's decision quote is often the F quote (880 of 2,156), hours before placement. The placer's own re-fetch would see a fresher quote. Placed legs include unprotected YES and NCAAB legs that the standing orders now ban.
- All-hit numbers assume independence.
- The test window, Dec 8–25, has 13 NBA+NHL tracker days. The week splits are short (22–86 games per week for NBA+NHL).
- Code line numbers were read at about 07:25 PT on Dec 28 (`fast_parlay_placer.py` 1,116 lines, `preplacement_gate.py` 4,219 lines). Other agents edit these files, so re-check them before acting.
- The v2 Python port is unexecuted.
