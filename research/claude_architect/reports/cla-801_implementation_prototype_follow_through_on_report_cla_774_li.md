# CLA-801 — Implementation prototype: follow-through on CLA-774 (live and sharp-market integration on the CLA-729 v3 leg rules), pass 3

**Worker:** Claude Architect, worker 6 · **Written:** Dec 28, 2026, 11:36 AM–about 12:05 PM PT · **Scope:** NBA, NFL, NHL, NCAAB, NCAAF and MLB only · **Status:** research, spec and prototype only. No bets, no RFQs, no SQLite, no production edits, no daemon changes, no commits.

**Builds on:** CLA-774 (pass 2). That pass proposed the v4 live layer on top of the CLA-729 v3 gate:
- **S1:** a verdict counts only on a quote ≤ 20 min old.
- **S2:** re-gate any leg chosen > 8 h before tip.
- **S3:** re-fetch sharp inputs for boosters older than 40 min.
- **I1/I2/I3:** an "Active" injury status is clear; a label change triggers a re-quote; news in flight gets a 20-min hold.
- **R3:** one prop per player.
- `RUNG_INFEASIBLE` and `DABBLE16_SHORT` codes.

Its Python port was never executed.

**This pass does not repeat CLA-774's tests.** It does four things:
1. **Executes the v4 gate** (as written, then corrected to v4.1) as two jq stages on all **103** prewarm snapshots. That is 6 more than CLA-774 had, through Dec 28 11:40 PT.
2. **Checks CLA-774's thresholds by chronological half**, with new outcome passes:
   - the S2 age split and the I2 label rule by half;
   - quote age measured from the H quote to the last quote;
   - the same-player stack effect by week, including the Dec 26 forward day;
   - Dabble 16 calibration on 30 disjoint slips.
3. **Measures \*PROT 96¢/4¢ pass stability** across snapshots, which CLA-774 did not split out.
4. **Ships a pure v4.1 prototype:** the port, 37 unit tests, a real-snapshot fixture with jq-computed expected output, a shadow schema, and an 18-item defect list for the CLA-774 port.

**Holdout:** graded rows are from games on Dec 25 or earlier (tracker, `CLA-635_scripts/st635.jsonl`) and Dec 26 or earlier (placed legs, `CLA-765_scripts/l765.jsonl`; tickers with a Dec 27+ date token removed). Pool snapshots were read for **quotes only**. No Dec 27+ result was opened.

**Programs and outputs:** `research/claude_architect/reports/CLA-801_scripts/`. The README has every jq program as run. `cla801_live_gate_v41.py` and `test_cla801_live_gate_v41.py` are **unexecuted**: python3 needs approval in this runner. The fixture parity was checked by re-running the stage-2 jq on the fixture snapshot.

---

## 0. Bottom line

1. **The CLA-774 port cannot produce a single ticket from a real pool.**
   - **Why:** the pool has no per-leg quote stamp, so `H_QUOTE_STALE` fires on every non-blocked leg.
   - **Result:** 0 ELIGIBLE legs in all 103 snapshots, so `ladder()` always returns `RUNG_INFEASIBLE` and `dabble16()` always returns `DABBLE16_SHORT`.
   - **Further defects:**
     - `gate()` appends codes to the leg's own lists, so a placement re-gate (S2) can never clear a build-time code.
     - The NHL goalie hold has no release input.
     - The injury-change test brings back the "Active" hold that I1 removed.
   - **Total:** 18 defects (§4.4). The v4.1 port fixes all of them and matches the jq gate exactly on a real snapshot (31 E / 0 D / 29 H / 179 B at 11:21 PT).
2. **With a stamped quote, the v4.1 gate behaves as CLA-774 intended. The ladder is still infeasible.**
   - The capped ELIGIBLE ceiling peaks at **13.8x posted** in every regime. With HOLD and DEMOTE legs admitted it peaks at **44.2x**.
   - In the six snapshots since CLA-774 (10:27–11:40 Dec 28), ELIGIBLE-only is **1.9–2.1x** posted. With HOLD and DEMOTE legs admitted it is **13.1–16.2x**.
   - No snapshot reaches 110x (50X rung) or 220x (100X rung).
   - Dabble 16 fills from ELIGIBLE legs in **68 of 103** snapshots under v4.1. At 11:40 the slip has P(all 16) = 0.576 at the mid and P(≤ 1 miss) = 0.901.
3. **S3 (sharp age > 40 min) is close to inert at build, and the pool's per-leg `sharp_age_min` cannot drive it.**
   - The field is **0.0 on every sharp leg and null elsewhere**.
   - Measured as minutes since the last build that fetched (`sharp_info.fetched > 0`), sharp age was **0–20 min in 100 of 103 builds**. It was 41–90 min in 3 overnight builds, which held 264 booster leg-instances.
   - S3 matters at **placement**, as now − last fetch, and the pool must write the fetch time.
4. **Quote age in the last hours before tip costs nothing measurable. S2, not S1, is the outcome-backed rule.**
   - **H quote to last quote:** legs ELIGIBLE at the H quote (usually 1–4 h before tip) hit their H mid to within about 2.3 pp at every gap from 0 to 240+ min. The largest gap was −2.3 pp (z −1.49). Brier at the H mid equals Brier at the last mid to the fourth decimal in every cell.
   - **S2:** legs first quoted ≥ 8 h out flip about twice as often as legs first quoted < 8 h out. At F 0.90 that is 11.9% vs 6.3% in the first half and 7.2% vs 4.7% in the second.
   - **Cost of flips:** flipped legs hit below their stale mid in both halves (−3.2 pp, then −5.0 pp; neither significant). Legs that stay ELIGIBLE hit their last mid.
   - **Keep S1 as compliance plumbing** (cheap; protects the *PROT verdict, point 5). Its accuracy justification is gone.
5. **\*PROT verdicts are the fragile ones, and mostly through width, not price.**
   - Of *PROT YES legs passing 96¢/4¢, only **81.7%** of those still in the pool pass again in a snapshot 0–20 min later. The figure is 78.2% at 20–45 min and 61% at 3–6 h. For all ELIGIBLE legs CLA-774 found 96.7% at 0–20 min.
   - Of 552 failures within 45 min, **412 (75%) are the spread widening past 4¢** with the ask still 96–99¢, often because the ask steps up while the bid stays put. 82 are games starting and only 58 are the ask falling under 96¢.
   - Of 127 width-only failures still present at the next snapshot (median 15 min later), **57 (45%) pass again**.
   - **New shadow rule `H_PROT_WIDTH_REQUOTE`:** re-fetch once before switching player. Never take a tighter rung.
6. **Two CLA-774 readings are corrected.**
   - **CLA-774's −13.8 pp (F 0.85, 18 h+) is a first-half effect.** Split by half at F 0.85, ≥ 8 h flipped legs are −7.8 pp in Dec 8–16 and +0.8 pp in Dec 17–25.
   - **The same-player stack gap is not decaying.** By week it is −5.9, −5.1, −2.8 and −1.1 pp, then **−5.6 pp on the Dec 26 forward day** (z −1.27). It is negative in all 5 weeks.
   - **R3 stays the default cap.** The "decay" kill condition in CLA-774 §5 should be dropped.
7. **I2 (a label change triggers a re-quote, not a block) holds in both halves.**
   - Changed-label legs against the last mid: −1.9 pp (n 83) and +5.3 pp (n 71).
   - Listed-or-changed legs: +2.0 and +2.8 pp.
   - No haircut and no veto.
8. **Dabble 16 built on the last mid with caps is calibrated, on thin data.**
   - **Sample:** 30 disjoint capped slips on 8 dates (Dec 8–25, NBA+NHL tracker legs, mid ≥ 0.90).
   - **Misses:** 20 realized vs 19.3 expected.
   - **All-16:** 16 realized vs 15.9 expected.
   - **≤ 1 miss:** 25 realized vs 25.8 expected.
   - **By half:** Dec 8–16 ran over (14 misses vs 10.0) and Dec 17–25 under (6 vs 9.3). The pooled calibration rests on 8 dates.

| Item | Verdict |
|---|---|
| CLA-774 port | **Do not use.** Replace with the v4.1 pure gate (§4) |
| S1 quote ≤ 20 min | **Compliance plumbing only.** No accuracy cost found up to 4 h inside the final hours (P6) |
| S2 re-gate legs built ≥ 8 h out | **Keep.** Flip share about 2x in both halves; flipped legs below stale mid in both halves at F 0.90 |
| S3 sharp age > 40 min | **Move to placement.** The pool must write `sharp_fetched_utc`; per-leg `sharp_age_min` is always 0 |
| I1 Active is clear; I2 compares normalized statuses | **Bug fixes** to the port |
| NHL goalie hold | **Needs a `goalies_confirmed` input.** The 14:30 PT time proxy is for shadow only |
| `H_PROT_WIDTH_REQUOTE` (new) | **Shadow.** One re-fetch recovers 45% of width-only *PROT failures |
| R3 one prop per player | **Keep as the default.** Dec 26 −5.6 pp; drop the decay kill rule |
| `RUNG_INFEASIBLE` | **Fires in 103/103 snapshots** at the 50X and 100X rungs. Report it to Blaine and never relax the gate |

---

## 1. Data

| Panel | Rows | Used for |
|---|---:|---|
| `CLA-635_scripts/st635.jsonl` | 29,674 graded tracker legs, Dec 3–25. Each has first (F, median 18.8 h before tip), H (usually 1–4 h) and last (L, median 60 min) pre-tip quotes, plus injury labels | P1, P4, P6, P8 |
| `CLA-765_scripts/l765.jsonl` | 10,953 placed ticket-legs, Dec 3–26, with the mid at placement | P5 |
| `data/prewarm_pool/pool_2026*.json` | 103 snapshots, Dec 26 19:19 to Dec 28 11:40 PT, quotes only | Stage 1–2, P7 |

**Definitions** (unchanged from CLA-774 so the passes compare directly):
- **Mid and width:** mid = (ask + bid)/2; width = ask − bid.
- **Price verdict** at floor F:
  - OUT if ask > 0.99, width > 8¢ or ask < F;
  - DEM if mid < F;
  - otherwise ELIG.
- **Pool passes** use the full v3 BLOCK list.
- **Clustering:** z is clustered by game.

**Walk-forward:** no rule here has a fitted parameter. Every threshold was fixed before scoring:
- floors 0.85 and 0.90;
- the 8¢ placer cap and the 96¢/4¢ *PROT rule;
- the age cut points 8 h, 20 min and 40 min, all from CLA-774.

Every number is therefore an out-of-sample evaluation of a fixed rule. The chronological split is Dec 8–16 (H1) vs Dec 17–25 (H2), with Dec 26 as a forward day where placed data exist.

**Sports coverage:**
- Graded panels hold NBA and NHL (NCAAB was excluded from these passes; it remains a research-only sport).
- NFL, NCAAF and MLB have no graded live-layer panel. They appear only in the quote-only pool stages.

---

## 2. Executing the v4 gate on real pools (stages 1–2)

Stage 1 flattens each snapshot to compact legs and computes the v3 BLOCK test as one boolean. Stage 2 applies five HOLD regimes and builds capped tickets for each (`p3_v4_gate_by_snapshot.jsonl`):

| Regime | Definition | ELIGIBLE leg-instances (sum over 103 snapshots) | Max capped ELIG ceiling | Dabble 16 full |
|---|---|---:|---:|---:|
| `v729` | CLA-729 HOLD: NHL, or any status other than "Not listed" | 5,945 | 13.77x | — |
| `vport` | CLA-774 port as written, fed a pool (no `quote_ts`) | **0** | none | **0** |
| `vpq` | Port with `quote_ts` stamped at build: NHL always held, Active fixed, untrusted start held | 5,639 | 13.77x | 70 |
| `v41` | `vpq` + NHL released after 14:30 PT on the game's PT date + S3 on build-level sharp age | 5,448 | 13.77x | 68 |
| `v41ns` | `v41` without S3 | 5,673 | 13.77x | 71 |

v4.1 HOLD codes on non-blocked leg-instances (summed over snapshots):

| Code | Leg-instances | Note |
|---|---:|---|
| `H_NHL_GOALIES_UNCONFIRMED` (time proxy) | 1,416 | The release adds only 34 ELIGIBLE leg-instances in total (v41ns − vpq): few same-day NHL legs reach mid 0.90 after 14:30 |
| `H_START_UNTRUSTED` | 512 | `kalshi_occurrence_datetime(unreliable)`, the CLA-704 +3 h trap; 3–4 legs per current snapshot |
| `H_SHARP_STALE` | 264 | Only in **3** snapshots (overnight), where sharp age was 41–90 min |
| `H_INJURY_LISTED` | 21 | Statuses outside {null, Not listed, Active} |
| "Active", no longer held | 25 | The CLA-774 I1 fix, confirmed on 103 snapshots |

**Sharp age at build** (minutes since the last snapshot with `sharp_info.fetched > 0`):

| Bucket | Builds |
|---|---:|
| 0–20 min | 100 |
| 41–90 min | 3 |

The pool fetches the Odds API game feed on every other build, so a 40-min rule at build rarely fires. The per-leg `sharp_age_min` is 0.0 on all 87 sharp legs at 11:21 and null on the rest. CLA-635 had already flagged it as the cache-file age, so it carries no information.

**The six snapshots since CLA-774** (v4.1):

| Snapshot PT | Sharp age (min) | E / H / B | Held NHL | Capped ELIG: n, posted, fair | Non-blocked capped: n, posted, fair | Dabble 16: games, Π mid, P(≤ 1 miss) |
|---|---:|---|---:|---|---|---|
| Dec 28 10:27 | 0 | 37 / 30 / 174 | 26 | 18, 2.14x, 2.46x | 43, 16.2x, 33.0x | 9, 0.608, 0.915 |
| 10:38 | 11 | 37 / 30 / 173 | 26 | 18, 2.11x, 2.45x | 43, 16.0x, 32.8x | 9, 0.598, 0.911 |
| 10:58 | 0 | 36 / 30 / 175 | 26 | 18, 2.09x, 2.41x | 43, 15.8x, 32.0x | 9, 0.611, 0.917 |
| 11:09 | 11 | 34 / 31 / 175 | 27 | 16, 2.01x, 2.31x | 42, 15.7x, 32.7x | 8, 0.561, 0.893 |
| 11:21 | 0 | 31 / 29 / 179 | 25 | 16, 1.91x, 2.18x | 40, 13.1x, 26.5x | 8, 0.561, 0.893 |
| 11:40 | 20 | 33 / 28 / 178 | 25 | 16, 1.95x, 2.23x | 40, 13.4x, 27.1x | 8, 0.576, 0.901 |

DEMOTE is 0 in all six. On this slate every non-held leg with ask ≥ 0.90 also has mid ≥ 0.90, so the CLA-729 ask-only admit is idle.

**Reading:**
- The only regime change that alters a ticket is going from `vport` to `vpq`: stamping the quote. The other fixes move a few dozen leg-instances out of 103 × ~240.
- The ceiling is set by supply, not by the live layer. ELIGIBLE legs are mostly 96–99¢ game lines and a handful of *PROT floors, capped at two per game.

---

## 3. Outcome passes (new tests)

### 3.1 P4 — S2 and I2 by chronological half

Legs ELIGIBLE at the first quote, NBA+NHL, split by first-quote age (`p4_s2_i2_halves.json`):

| F | Half | First quote | n ELIG | Flip share | Flipped: n, hit − stale mid (z) | Flipped: hit − last mid | Stayed: hit − last mid (z) |
|---|---|---|---:|---:|---|---:|---|
| 0.90 | H1 | < 8 h | 476 | 0.063 | 30, −0.7 (−0.10) | +1.6 | −0.7 (−0.60) |
| 0.90 | H1 | ≥ 8 h | 818 | **0.119** | 97, **−3.2** (−1.02) | −0.9 | −0.4 (−0.43) |
| 0.90 | H2 | < 8 h | 771 | 0.047 | 36, −1.9 (−0.32) | +0.3 | +0.8 (0.87) |
| 0.90 | H2 | ≥ 8 h | 598 | **0.072** | 43, **−5.0** (−0.92) | −2.1 | +0.4 (0.36) |
| 0.85 | H1 | < 8 h | 842 | 0.037 | 31, −18.5 (−2.25) | −16.1 | +0.4 (0.45) |
| 0.85 | H1 | ≥ 8 h | 1,559 | 0.074 | 115, −7.8 (−1.86) | −5.1 | +0.7 (1.11) |
| 0.85 | H2 | < 8 h | 1,362 | 0.030 | 41, −1.0 (−0.20) | +1.0 | +0.5 (0.50) |
| 0.85 | H2 | ≥ 8 h | 1,087 | 0.057 | 62, +0.8 (0.15) | +3.8 | +0.8 (0.78) |

**Reading:**
- **What replicates:** the ≥ 8 h flip share is about 1.5–2x the < 8 h share in all four F × half cells.
- **Cost at F 0.90:** flipped ≥ 8 h legs sit below their stale mid in both halves, by −3.2 and −5.0 pp. Each cell is under |z| 1.1.
- **The large F 0.85 shortfalls** (CLA-774's −13.8 pp at 18 h+) are an H1 effect that does not repeat in H2.
- **Legs that stay ELIGIBLE** hit their last mid in every cell (|z| ≤ 1.11).
- **So S2 is a staleness fix, not an edge.** Placing on a stale mid over-claims by the flip share × shortfall. Re-gating replaces those legs with calibrated ones.

**I2.** These are legs whose own ESPN label was listed or changed, with ask 0.80–0.99 and width ≤ 8¢, scored against the last mid:

| Half | Listed or changed: n, pp (z) | Changed only: n, pp (z) |
|---|---|---|
| H1 | 150, +2.0 (0.92) | 83, −1.9 (−0.62) |
| H2 | 115, +2.8 (1.34) | 71, +5.3 (2.46) |

The sign is not stable and neither half is below −2 pp. I2 stays a re-quote trigger with `p_leg` = the re-fetched mid.

### 3.2 P6 — quote age, measured from the H quote to the last quote

These are legs ELIGIBLE at the H quote, NBA+NHL, Dec 8–25, by the gap between the H and last quotes (`p6_quote_age_outcome.json`):

| F | Gap | n | Flip share | Hit − H mid (z) | Hit − last mid | Brier at H / at last |
|---|---|---:|---:|---|---:|---|
| 0.90 | 0–20 min | 69 | 0.000 | +1.0 (0.37) | +1.0 | 0.0547 / 0.0547 |
| 0.90 | 20–60 min | 942 | 0.068 | +0.1 (0.11) | 0.0 | 0.0638 / 0.0638 |
| 0.90 | 60–120 min | 469 | 0.030 | −1.3 (−0.89) | −1.4 | 0.0748 / 0.0749 |
| 0.90 | 120–240 min | 237 | 0.055 | −2.3 (−1.49) | −2.4 | 0.0845 / 0.0845 |
| 0.90 | 240+ min | 182 | 0.044 | +4.7 (4.87, 7 games) | +4.7 | 0.0240 / 0.0240 |
| 0.85 | 0–20 min | 125 | 0.000 | −1.1 (−0.43) | −1.1 | 0.0913 / 0.0913 |
| 0.85 | 20–60 min | 1,791 | 0.042 | +0.8 (1.12) | +0.7 | 0.0803 / 0.0802 |
| 0.85 | 60–120 min | 869 | 0.031 | −0.4 (−0.42) | −0.6 | 0.0887 / 0.0885 |
| 0.85 | 120–240 min | 442 | 0.016 | −0.6 (−0.50) | −0.7 | 0.0914 / 0.0912 |
| 0.85 | 240+ min | 382 | 0.044 | +2.8 (2.40) | +2.8 | 0.0658 / 0.0661 |

**Reading:**
- Within the final hours before tip, a quote up to 4 h old prices these legs as well as the newest one.
- The gap columns show no monotone cost. Brier is identical at the H and last mids.
- The 240+ cell's z is not reliable (7 games).
- **So S1's 20-minute age limit has no accuracy support from outcomes** on tracker props. The costly staleness is the overnight-to-game-day gap (P4).
- **Keep S1 anyway as compliance plumbing.** A re-fetch is one orderbook GET per leg, and the *PROT 96¢/4¢ verdict flickers on a 15-min scale (P7). The placer re-fetches before every order already.
- **Caveat:** the tracker has no *PROT markets, so P6 says nothing about *PROT accuracy.

### 3.3 P7 — *PROT 96¢/4¢ pass stability (quotes only)

This compares *PROT YES legs passing in snapshot i with the same leg in a later same-day snapshot j (`p7_prot_pass_stability.json`):

| Gap | Pairs | Passing leg-instances | Left the pool | Of present: still pass | Of present: ask fell under 96¢ |
|---|---:|---:|---:|---:|---:|
| 0–20 min | 99 | 971 | 5.1% | **81.7%** | 1.2% |
| 20–45 min | 159 | 1,858 | 5.4% | 78.2% | 3.6% |
| 45–90 min | 269 | 3,252 | 12.7% | 69.7% | 5.2% |
| 90–180 min | 457 | 6,097 | 28.4% | 66.2% | 7.3% |
| 180–360 min | 628 | 11,566 | 58.5% | 61.2% | 3.7% |

**Why passing *PROT legs fail within 45 min** (552 present-but-failing leg-instances):

| Reason | Count | Share |
|---|---:|---:|
| Book widened past 4¢, ask still 96–99¢ | 412 | 75% |
| Game started | 82 | 15% |
| Ask fell under 96¢ | 58 | 11% |

**Does the width failure revert?** Take legs passing at snapshot j−1 that fail at j only on width. Of 139 such leg-instances, 127 are still present at j+1, a median of 15 min later. **57 of the 127 (45%) pass again.**

**Reading:**
- The 96¢/4¢ rule is the most volatile verdict in the stack. The volatility is spread flicker in thin *PROT books, not the price moving against the player.
  - In the Dec 28 cases inspected (§6 example 2), the ask stepped up 2¢ with the bid unchanged, then stepped back.
- Switching player on the first wide read throws away about half of the qualifying *PROT supply. That supply is only 0–36 legs per snapshot (CLA-774 N4).
- **Spec:** `H_PROT_WIDTH_REQUOTE` (shadow) re-fetches once after ≥ 5 min when ask is 0.96–0.99 and width is 4–8¢. If the leg is still wide, switch player.
- **Not tested:** whether such legs hit differently. That needs graded *PROT quote paths, which the tracker lacks (CLA-778: `placed_asof` has no *PROT quotes). Until then this is a supply rule, not an accuracy rule.

### 3.4 P5 — same-player stack effect by week, with the Dec 26 forward day

Unique placed NBA+NHL props, ask 0.80–0.99, stacked minus solo against the mid at placement, game-clustered (`p5_stack_by_week.json`):

| Week | Stacked n | Solo n | Stacked − mid | Solo − mid | Stacked − solo (pp) | z |
|---|---:|---:|---:|---:|---:|---:|
| Dec 1–7 | 100 | 142 | −1.1 | +4.8 | −5.9 | −1.65 |
| Dec 8–14 | 510 | 206 | +1.3 | +6.3 | −5.1 | −1.44 |
| Dec 15–21 | 896 | 259 | +0.4 | +3.1 | −2.8 | −1.12 |
| Dec 22–25 | 780 | 80 | −0.1 | +1.0 | −1.1 | −0.35 |
| **Dec 26 (forward)** | 183 | 66 | −0.8 | +4.8 | **−5.6** | −1.27 |

**Reading:**
- The gap is negative in 5 of 5 weeks. Stouffer's combination of the five weekly z values is about −2.6, the same as CLA-774's pooled −2.63, so it adds no new significance.
- Dec 26 reverses the apparent decay.
- The YES-only splits have 3–56 solo legs per week. The Dec 26 YES z of −10.9 comes from one handful of games and should not be cited.
- Stacked legs still sit on their mid, so `p_leg = mid` stays right for them. R3 remains an exposure and selection default.

### 3.5 P1 — ticket-level replay of S2 (small)

**Method:**
- For each date (NBA+NHL tracker, 13 dates with all three quotes), build a capped ticket from ELIGIBLE legs at the **first** quote: 8 legs in τ order (Kalshi-style) or the 16 highest mids (Dabble-style).
- Then re-gate it at the **last** quote: keep the survivors and refill by switching player.
- Compare with a ticket built fresh at the last quote, and with one built at the H quote (`p1_ticket_regate_v2.jsonl`; identical to the first run after excluding flipped players from the refill).

**F = 0.90, pooled:**

| Product | Arm | Complete tickets | Legs | Misses | Expected misses (claim) | All-hit | Expected all-hit |
|---|---|---:|---:|---:|---:|---:|---:|
| Kalshi 8 (τ) | Stale, at first mid | 11 | 96 | 8 | 8.77 | 6 | 5.12 |
| | Re-gated at last | 11 | 96 | 7 | 8.57 | 6 | 5.23 |
| | Fresh at last | 11 | 96 | 6 | 9.04 | 5 | 4.99 |
| | Built at H | 11 | 96 | 9 | 9.03 | 5 | 4.99 |
| Dabble 16 (mid) | Stale, at first mid | 8 | 166 | 7 | 5.73 | 6 | 4.83 |
| | Re-gated = stale (0 flips) | 8 | 166 | 7 | 6.43 | 6 | 4.55 |
| | Fresh at last | 8 | 166 | 7 | 5.82 | 4 | 4.83 |

On the Kalshi arm, 16 of 96 picks flipped and 14 of those hit. Dabble picks (mids 0.97+) never flipped.

**Reading:**
- At this size, 8–11 tickets per arm, no arm is distinguishable from another.
- Every arm's realized misses are within about 1.5 of its claim.
- The leg-level evidence (P4, CLA-774 N1) carries the S2 decision. P1 shows the refill logic runs and does not hurt.

### 3.6 P8 — Dabble 16 calibration on disjoint capped slips

**Method:**
- On each date, build up to four disjoint 16-leg slips from ELIGIBLE legs (F 0.90) at the last quote. Each slip uses the highest mids, with 1 per player and ≤ 2 per game.
- Score them against the Poisson-binomial at the mid (`p8_dabble16_disjoint_slips.json`).
- Only 8 dates had 16+ capped legs.

| Slips | Half | Misses / expected | All-16 / expected | ≤ 1 miss / expected |
|---:|---|---|---|---|
| 15 | H1 (Dec 8–16) | 14 / 10.02 | 6 / 7.80 | 11 / 12.80 |
| 15 | H2 (Dec 17–25) | 6 / 9.32 | 10 / 8.10 | 14 / 13.05 |
| **30** | Pooled | **20 / 19.34** | **16 / 15.90** | **25 / 25.85** |

- Pooled calibration is good, but the halves err in opposite directions on 4 dates each. The slips on one date share players (later slips take other rungs of capped players), so they are not independent.
- Treat this as confirmation that the CLA-774 N6 numbers (Π mid 0.58–0.71) are honest. It is not proof.
- These are tracker legs, not Dabble's board or payout.

---

## 4. Prototype v4.1

### 4.1 Files

| File | What | Status |
|---|---|---|
| `cla801_live_gate_v41.py` (493 lines) | `Leg`, `Ctx`, `Verdict` (frozen); `gate()` (pure); `sharp_age_by_snapshot()`; `capped()` with `excluded_players`; `kalshi_ceiling()`; `ladder()`; `rung_check()`; `poisson_binomial_misses()`; `dabble16()`; `regate_and_replace()`; `shadow_leg_row()`; `shadow_ticket_row()`; a compact-row adapter | **Unexecuted.** Desk-checked against the jq |
| `test_cla801_live_gate_v41.py` (269 lines, 37 tests) | Every block code (including the Protas name trap); Active, null and Day-To-Day; NHL release by proxy and by `goalies_confirmed`; sharp age 40 vs 41; quote staleness at placement only; purity; caps; τ order; Poisson-binomial [0.9, 0.8] → [0.72, 0.26, 0.02]; Dabble short and full; re-gate switch-player; ladder; shadow rows; fixture parity | **Unexecuted** |
| `fixtures/p3_fixture_snapshot.json` | The real 11:21 PT snapshot (239 legs, quotes only) | |
| `fixtures/p3_fixture_expected.json` | Stage-2 jq rerun on that snapshot. It equals the `p3_v4_gate_by_snapshot.jsonl` row on every number (31/0/29/179; ELIG 16 legs 1.91x/2.18x; non-blocked 40 legs 13.13x/26.49x; Dabble 8 games, Π mid 0.561, P(≤ 1 miss) 0.893) | **jq executed** |
| `DEFECTS_CLA774_PORT.md` | 18 numbered defects in the CLA-774 port, with line numbers and fixes | |

### 4.2 Gate logic (as executed in jq stage 2 and ported)

```
stage in {build, place}; floor F (default 0.90); now = pool generated time at build, wall clock at place

BLOCK if any:
  B_INGAME                 phase != pregame or now >= start - 1 s
  B_NONCORE_OR_NCAAB       sport not in {NBA, NFL, NHL, MLB, NCAAF}
  B_WIDE_GT8C              width > 0.0801
  B_ASK_GT99               ask > 0.9901
  B_ASK_BELOW_FLOOR        ask < F - 0.0001
  B_PROT_YES_LT96_OR_GT4C  kind == prot_prop, side yes, ask < 0.9599 or width > 0.0401
  B_PLAYER_NO_CEILING      prop and side no
  B_YES_PROP_NOT_PROT      kind == player_prop, side yes        (kind, never a ticker substring)

HOLD_REQUOTE if any (and not blocked):
  H_NHL_GOALIES_UNCONFIRMED  NHL and not released; release = goalies_confirmed if set,
                             else (shadow proxy) generated PT >= 14:30 on the game's PT date
  H_INJURY_LISTED            status not in {null, "", Not listed, Active}
  H_INJURY_CHANGED           stage == place and norm(status_at_build) != norm(status),
                             norm maps {null, "", Not listed, Active} to CLEAR
  H_START_UNTRUSTED          start_source not in {odds_api_commence, espn}
  H_SHARP_STALE              prob_source == sharp and sharp age > 40 min (build: minutes since last
                             fetching build; place: now - sharp_fetched_utc); missing age = stale
  H_QUOTE_STALE              stage == place and (quote_ts missing or older than 20 min)
  [shadow v4.2] H_PROT_WIDTH_REQUOTE  prot_prop yes, 0.96 <= ask <= 0.99, 0.04 < width <= 0.08:
                             re-fetch once after >= 5 min, then BLOCK if still wide (switch player)

DEMOTE if mid < F - 0.0001 (ask-only admit); else ELIGIBLE.  p_leg = mid always.
FLAG F_EARLY_BUILD_REGATE_AT_PLACEMENT at build when start - now > 8 h (stored on the build row).
```

**Ticket assembly:**
- **Kalshi:** ELIGIBLE legs in τ = ln(mid)/ln(ask) ascending order, then −mid. At most 1 prop per player and ≤ 2 legs per game; a capped player is skipped, never swapped for another rung. Report `RUNG_INFEASIBLE` with the ceiling when posted < target (110x for 50X, 220x for 100X).
- **Dabble 16:** the 16 highest mids (width as tiebreak) under the same caps. Report Π mid, P(≤ 1 miss) and expected misses. Report `DABBLE16_SHORT` rather than padding.
- **Placement:** `regate_and_replace(picks, fresh, n)` keeps the picks still ELIGIBLE on the re-fetched quote and excludes each flipped leg's player. It refills from fresh ELIGIBLE legs in product order under the caps.

### 4.3 Shadow output schema

One row per leg per gate call, `cla801.leg_gate.v41`:

```
schema, stage, pool_generated_pt, quote_ts, quote_age_min, sharp_age_build_min, hours_to_start,
start_source, injury_status, injury_status_at_build, verdict_at_build, verdict, flipped, replaced_by,
block[], hold[], flag[], ticker, side, kind, sport, game_key, player_key, ask, bid, mid, width,
p_leg (= mid), floor
```

One row per built ticket, `cla801.ticket.v41`:

```
schema, product (kalshi|dabble16), label, rung, target_posted, ceiling_posted_capped, rung_feasible,
n_legs, n_games, n_flipped_replaced, max_quote_age_min, sharp_age_build_min, posted, fair_mid,
p_win_mid, exp_miss, p_le1_miss, stake_usd
```

**Who reads it:**
- The parlay builder reads `verdict`, `p_leg` and the caps.
- The Dabble builder reads `verdict` and `mid`.
- The pre-bet audit reads `hold[]`, `quote_age_min`, `flipped`/`replaced_by`, `rung_feasible` and `max_quote_age_min`.
- The post-mortem joins `y` after settlement. The forward tracker adds `y`; research does not.

**Two pool fields are needed for v4.1 to run at full fidelity.** Both are requests to whoever owns `prewarm_pool.py`, not edits made here:
- a per-leg `quote_ts`, the orderbook GET time;
- a build-level `sharp_fetched_utc`.

Until they exist, the stage-2 jq derives the build-level sharp age from the snapshot sequence.

### 4.4 CLA-774 port defects (summary; full list in `DEFECTS_CLA774_PORT.md`)

| # | Line(s) | Severity | Defect | v4.1 fix |
|---|---|---|---|---|
| 1 | :45, :101 | Critical | `H_QUOTE_STALE` fires whenever `quote_ts` is None, and the pool has none. Result: 0 ELIGIBLE in 103/103 snapshots | Stale check at `stage == place` only; build uses generated time |
| 2 | :50–52, :94–115 | High | `gate()` appends to the leg's own lists. Re-gating piles up codes and can never clear one, so S2 cannot work | Frozen `Leg`; `gate()` returns a new `Verdict` |
| 3 | :95–96 | High | The NHL hold has no release input | `goalies_confirmed`; time proxy for shadow only |
| 4 | :99 | High | The injury-change test treats None as "Not listed". An Active leg with no build status counts as changed (re-holding 25 leg-instances), and Not listed → Active holds | Normalize both sides to CLEAR; test only at placement |
| 5 | :103 | Medium | S3 needs a fetch stamp the pool never writes | Build-level sharp age from the snapshot sequence; `sharp_fetched_utc` requested |
| 6 | :105 | Low | The news-in-flight hold has no feed, so it is inert | Left out of v4.1 until a feed exists (CLA-708: the ESPN lag makes it slow) |
| 7 | :114 | Medium | The early-build flag is recomputed at every call, so the build lead is lost | Set at build only, stored on the row |
| 9 | :156, :162 | Medium | No 50X rung; the 1000X target of None counts as feasible and takes the whole pool | Explicit targets; `rung_check()` |
| 10–11 | :199–208 | Medium | The shadow row is missing promised fields; there is no ticket row and no re-gate/replace; `capped()` cannot exclude a flipped player | `shadow_*_row()`; `regate_and_replace()`; `excluded_players` |
| 12 | :25–28 | Low | `_ts` drops time-zone offsets (a PT stamp lands 8 h off) and crashes on space-separated stamps | `parse_epoch()` with offsets |
| 13–18 | various | Low | Dabble tie-break differs from the jq; NHL cap branch is dead; `player_key` raises IndexError on short tickers; untrusted start used for `B_INGAME`; sport test is case-sensitive; latent `tau()` division by zero | See file |

Defect 8 (cosmetic: the 5–8¢ wide flag is also set on blocked legs) is in the file.

---

## 5. Promotion criteria and forward test

All rules stay shadow until Blaine signs off. This brief recommends **no live change**.

| Rule | Forward endpoint | Promote when | Kill when |
|---|---|---|---|
| v4.1 pure gate replacing the CLA-774 port | Fixture parity (37 tests pass when python is available) plus shadow counts per snapshot equal to the jq stage 2 | All tests pass and parity holds on ≥ 3 new snapshots; Blaine's sign-off | Any parity mismatch |
| S2 re-gate (≥ 8 h) | Flipped legs on shadow tickets: hit − stale mid, game-clustered, one-sided | Already supported (CLA-774 N1, P4 both halves); sign-off only | Flipped ≥ 8 h legs hit ≥ stale mid after 300 flipped legs |
| S1 ≤ 20 min | Compliance: `max_quote_age_min` per ticket logged ≤ 20 | Plumbing; sign-off | — |
| S3 at placement | Booster hit − mid, sharp age > 40 vs ≤ 40 | Plumbing once `sharp_fetched_utc` exists | — |
| NHL `goalies_confirmed` | Count of NHL legs ELIGIBLE before confirmation (must be 0) | Plumbing | — |
| `H_PROT_WIDTH_REQUOTE` (v4.2) | Share of width-only *PROT failures that pass on re-fetch; later, graded hit − mid of recovered legs vs legs never wide | Recovery ≥ 30% over ≥ 200 events **and** recovered legs hit − mid ≥ −2 pp over ≥ 100 graded legs | Recovered legs hit − mid ≤ −3 pp at t ≤ −3 |
| R3 one prop per player | Stacked − solo vs mid, NBA+NHL props, game-clustered | Exposure default now. Accuracy claim needs t ≤ −3.0 forward on ≥ 300 stacked legs, ≥ 40 games, ≥ 10 slates, same sign both halves | t > −1.0 after 600 stacked legs. (CLA-774's decay kill rule is withdrawn: Dec 26 −5.6 pp) |
| I2 label → re-quote | Listed/changed legs: hit − last mid | Keep while ≥ −2 pp over ≥ 300 legs | ≤ −3 pp at t ≤ −3 |
| Dabble 16 calibration | Realized vs Poisson-binomial misses per slip; P(≤ 1 miss) reliability | Already consistent (P8); keep reporting Π mid and P(≤ 1 miss) beside every slip | Realized misses exceed expected by > 2 SE over ≥ 40 slips |

**Holdout:** every third forward slate date is scored only at the end (as in CLA-694/729/774).

### Multiple-testing ledger

`CLA-801_scripts/multiple_testing_ledger.jsonl` adds **32 tested versions**:

| Pass | Versions |
|---|---:|
| P1 | 6 |
| P4 | 10 |
| P5 | 5 |
| P6 | 10 |
| P8 | 1 |

The Holm threshold for the smallest p is 0.05/32 (|z| ≈ 3.16 two-sided). **No outcome test in this brief clears it.** The two cells above |z| 2.4 do not count:
- P6 240+ min (z 4.87) has 7 games.
- P4 I2 H2 (z 2.46) has the opposite sign in H1.

No new rule is promoted on accuracy grounds. Every change here is a defect fix, plumbing or a shadow supply rule.

---

## 6. Worked examples (quotes only, F = 0.90)

1. **Rung request, in dollars.** At 11:40 PT the capped ELIGIBLE ceiling is 16 legs at 1.95x posted (fair 2.23x).
   - Suppose Blaine asks for a $5 100X ticket. The gate returns `RUNG_INFEASIBLE`: the ceiling is 1.95x against a 220x target, or 13.4x even with every HOLD and DEMOTE leg admitted. Nothing is placed.
   - The best compliant ticket pays about $9.75 on $5 before any fill haircut. P(win) at the mids is 1/2.23 = 0.45, so the expected return is about $4.37 on $5. The width tax is the gap.
2. **A *PROT floor going wide (real Dec 28 quotes).** `KXNBAASTPROT-26DEC28GSWPHX-PHXDBOOKER15-2` YES:
   - **08:10:** 0.96 ask, 3¢ wide, passes.
   - **08:26:** the ask steps up to 0.98 with the bid unchanged at 0.93. Width is 5¢, so v4.1 BLOCKs it under the 4¢ rule.
   - **08:41:** back to 0.96 ask, 3¢ wide, passing again.
   - **Again later:** the same pattern repeated at 09:16 → 09:28 → 09:36, and on `KXNBAASTPROT-26DEC28GSWPHX-GSWYLENDEBORG1-2` over the same window.
   - **Under the v4.2 shadow** the 08:26 read becomes `H_PROT_WIDTH_REQUOTE`. One re-fetch after ≥ 5 min recovers it (P7: about 45% recover by ~15 min).
   - **If it is still wide,** switch to the next player's safest passing *PROT rung. Never take this player's tighter rung.
3. **Overnight build, evening placement.**
   - A leg chosen at the 08:26 build for a 7:40 PM tip carries `F_EARLY_BUILD_REGATE_AT_PLACEMENT`.
   - At placement, `regate_and_replace()` re-gates it on the re-fetched quote. P4 says about 7–12% of such legs flip, and they hit 3–5 pp below their stale mid.
   - Survivors keep `p_leg` = the new mid. Flipped legs are replaced from other players.
4. **Dabble 16 at 11:40.** 16 capped ELIGIBLE legs across 8 games, 0 *PROT.
   - Π mid is 0.576, expected misses 0.54, P(≤ 1 miss) 0.901.
   - The 25 NHL legs stay held until goalies are confirmed (~14:30). Re-build after confirmation on a re-quote ≤ 20 min old.
   - Blaine places Dabble slips himself.

---

## 7. Limitations

- **Unexecuted Python.** The port and the 37 tests were desk-checked only. The jq stages that the port mirrors ran on all 103 snapshots, and the fixture matches them exactly.
- **No *PROT outcomes in any graded panel.** P6's "quote age is free" applies to standard props and NO ceilings. P7 is quote-only.
- **Small ticket-level samples.** P1 has 8–11 tickets per arm and P8 has 30 slips on 8 dates.
- **Proxies:**
  - The NHL release uses a 14:30 PT time proxy, not real goalie confirmation.
  - The build-level sharp age assumes the fetch happens at the build that reports `fetched > 0`.
- **First ask is reconstructed** as `fm + fw/2` for tracker first quotes, as in CLA-774.
- **Missing sports.** NFL, NCAAF and MLB have no graded live-layer panel. They appear only in pool stages, where NFL and NCAAF legs pass through the same gate.
- **Code references** are to `CLA-774_scripts/cla774_live_gate_v4.py` as read on Dec 28 about 11:40 PT. No production file was read for line numbers in this pass.
