# CLA-883 — Live and sharp-market integration: follow-through on CLA-801 (v4.1 live gate on the CLA-729 v3 leg rules), pass 3

**Worker:** Claude Architect, worker 6 (Architect/Professor; Devon builds, Maya audits) · **Written:** Dec 30, 2026, 2:22 AM to about 3:05 AM PT · **Scope:** NBA, NFL, NHL, NCAAB, NCAAF and MLB only · **Status:** research, spec and prototype only.

I placed no bets, sent or accepted no RFQs, opened no SQLite database or `-wal`/`-shm` file, read no parquet file, edited no production code, restarted nothing, and ran no git command. The Dec 27 research-only hold applies.

**Builds on:** `cla-801_implementation_prototype_follow_through_on_report_cla_774_li.md` ("CLA-801"). CLA-801 executed the v4.1 gate on 103 pool snapshots, measured `*PROT` 96¢/4¢ pass stability, proposed the shadow rule `H_PROT_WIDTH_REQUOTE`, and set forward promotion criteria in its §5. **This pass does not repeat CLA-801's outcome tests** (P1, P4, P5, P6, P8), because no new graded date is open. It does five new things:

1. **Runs CLA-801's own forward tests** on the **112 pool snapshots built since** (Dec 28 11:55 to Dec 29 23:53 PT, quotes only). These are out-of-sample for every CLA-801 number.
2. **Scores the pre-registered `H_PROT_WIDTH_REQUOTE` criterion** (recovery ≥ 30% over ≥ 200 events) and extends it: recovery by wait, by time to tip and by which side of the book moved.
3. **Adds the first graded evidence on quote width for `*PROT` legs** (161 pregame legs with bid and ask at fill, Dec 23–26), which CLA-801 listed as untested.
4. **Tests a new durability rule**, two consecutive passing reads, and **replays build-then-place** on 361 consecutive snapshot pairs.
5. **Audits v4.1 against pool schema drift** since Dec 28 and corrects one CLA-801 finding (per-leg `sharp_age_min`). The result is the **v4.2 delta** in §6.

**Holdout:** every graded row is from a game dated Dec 23, 25 or 26. Pool snapshots dated Dec 27–29 were read for quotes and metadata only. One exposure to report: the pool's top-level `watch_items` text (new on Dec 29) quotes a Dec 28–29 hit rate. I printed its first 600 characters while inspecting the schema, before knowing what it held. I did not use it, and no stage here reads that field. **Other workers should not print `watch_items`.**

**Tooling:** `python3` needs approval in this runner, so every number comes from inline `jq`. The Python in §6.3 is a specification and **was not executed**. Programs and outputs are in `research/claude_architect/reports/CLA-883_scripts/` (see `README.md`). Everything ran in seconds locally, so nothing was sent to Runpod.

---

## 0. Bottom line

1. **CLA-801's forward picture holds on 112 new snapshots, and the ladder is further from feasible.**
   - The capped ELIGIBLE ceiling peaked at **4.68x posted** (median 2.09x), against 13.77x in CLA-801's window. With HOLD and DEMOTE legs admitted it peaked at 14.3x. No new snapshot reaches 10x, and `RUNG_INFEASIBLE` now stands at **215 of 215** for the 50X rung (110x).
   - Dabble 16 fills from ELIGIBLE legs in 84 of 112 new snapshots under v4.1 and **94 of 112** under v4.2 (median Π mid 0.627, P(≤ 1 miss) 0.924).
2. **`*PROT` 96¢/4¢ instability replicates.** Of passing legs still in the pool, 86.4% pass again 0–20 min later and 80.8% at 20–45 min (CLA-801 window, same definition: 83.7% and 78.2%). Width is again **74%** of failures inside 45 min (274 of 371).
3. **`H_PROT_WIDTH_REQUOTE` meets the count half of its criterion, with a weaker forward rate.**
   - Pooled: **85 of 205** width-only failures pass again at the next read (41.5%, median 15 min later).
   - Forward only: **28 of 81 (34.6%)**, against 57 of 124 (46.0%) in CLA-801's window. The drop is −11.4 pp (z −2.12, clustered by game).
   - Two re-reads inside 45 min recover **65%** in both windows. Inside 60 min of the start only 13 of 41 (32%) recover.
   - The graded half of the criterion (≥ 100 graded recovered legs) is still open.
4. **CLA-801's description of the width failure is corrected.** The most common pattern is the **bid dropping** with the ask unchanged (100 of 220, 45%), not the ask stepping up (69, 31%). An ask-up failure recovers at the next read 57% of the time; a bid-down failure only 33%. In 74% of failures the width is exactly 5¢, one cent over the rule.
5. **First graded evidence: width at fill does not sort `*PROT` outcomes.**
   - Pregame `*PROT` YES at 96–99¢: **10 of 10** hit at width ≤ 4¢ and **26 of 26** at width 4–8¢ (13 games; 23 of the 26 on Dec 23).
   - All pregame asks: width ≤ 4¢ hit 1.7 pp over the mid (n 81, z 0.43); width 4–8¢ hit 1.2 pp over (n 78, z 0.42).
   - So the 4¢ rule is a price and durability rule, with no accuracy support in the data on disk. It removes 1,171 of 3,216 pregame 96–99¢ `*PROT` leg-instances with width ≤ 8¢ (36%).
   - **No change is recommended on 36 legs.** This is the lead the second half of the criterion needs.
6. **New durability rule, the only result here that clears the multiple-testing bar.** A `*PROT` leg that passed on two consecutive reads passes the next read **86.9%** of the time; a leg on its first passing read passes **75.0%**. The gap is +11.9 pp (z 4.40, clustered by game), positive in both windows (+7.2 and +17.7 pp). The endpoint is whether the quote still passes, not whether the leg hits.
7. **Build-then-place replay supports S1 as plumbing.** A ticket built from one snapshot has at least one leg that no longer verifies one snapshot later (median 15 min) in 40% of Kalshi 8-leg builds and 60% of Dabble 16 builds. About 8% of legs flip, and 79% of flips (258 of 327) are legs that left the pool. Refilling by switching player completes 358 of 361 times.
8. **v4.1 has drifted against the pool in four places** (§5). The largest: `start_source = "espn_schedule"` (new Dec 29) is held as untrusted, which costs 10 Dabble 16 fills in 112 builds. v4.2 fixes all four.
9. **The 96¢/4¢ verdict is much less durable than production's 87–95¢ band.** At the next read the 87–95¢ ask verdict still holds for 96% of legs (92% with a 4¢ width test added), against 84–87% for 96¢/4¢, on about nine times the supply (§3.5). This compares durability only, not hit rate.
10. **One CLA-801 finding is withdrawn.** Per-leg `sharp_age_min` is **not** always 0. It equals the minutes since the last fetching build to within 2 min in 200 of 215 builds (0.0 on fetch builds, median 13.9 otherwise). S3 can run from the existing field, and the `sharp_fetched_utc` request is no longer needed. On the per-leg field S3 fires on 6 leg-instances in 215 builds, and on none of the 112 new ones.

| Item | Verdict after this pass |
|---|---|
| v4.1 gate on new pools | **Runs; replace with v4.2** (four drift fixes, §5–§6) |
| `H_PROT_WIDTH_REQUOTE` | **Stay in shadow.** Count met (205 events, 41.5%); forward rate 34.6%; graded half open |
| Re-quote refinements | **Shadow:** up to two re-reads inside 45 min; switch player at once inside 60 min of the start |
| `F_PROT_PASS_CONFIRMED` (new) | **Shadow ordering flag.** +11.9 pp durability, z 4.40 |
| 4¢ `*PROT` width rule | **Keep as written.** Now a tracked question: 26 of 26 wide 96¢+ legs hit |
| S1 quote ≤ 20 min | **Keep as plumbing.** 40–60% of tickets need at least one re-check after 15 min |
| S3 sharp age > 40 min | **Use per-leg `sharp_age_min`.** Withdraw the `sharp_fetched_utc` request |
| `RUNG_INFEASIBLE` | **215 of 215 snapshots** at the 50X rung. Report it; never relax the gate |
| Live change | **None recommended.** Everything here is a defect fix, plumbing or shadow |

---

## 1. Data

| Panel | Rows | Used for |
|---|---:|---|
| `data/prewarm_pool/pool_2026*.json` | 215 snapshots, Dec 26 19:19 to Dec 29 23:53 PT (22, 65, 65 and 63 per day). Quotes and metadata only | Stages 1–2, §2–§5 |
| "Old" window | The 103 snapshots CLA-801 used (to Dec 28 11:40) | Reproduction check |
| "New" window | The 112 snapshots since (Dec 28 11:55 to Dec 29 23:53) | Forward tests |
| `CLA-871_scripts/legs871.jsonl` | 215 unique `*PROT` YES legs with ask and bid at fill, Dec 23, 25 and 26. 211 graded hit or miss (4 scalar settlements dropped); 161 pregame | §4 |

**Reproduction.** My stage-1 flatten matches CLA-801's `p3_pool_legs.jsonl` on leg count, blocked count and summed ask in **103 of 103** old snapshots. My stage 2 reproduces CLA-801's old-window totals exactly: 5,448 ELIGIBLE leg-instances; holds of 1,416 (NHL), 512 (untrusted start), 264 (sharp) and 21 (injury); a 13.77x ceiling; 68 full Dabble slips.

**Definitions** (unchanged from CLA-801): mid = (ask + bid)/2; width = ask − bid; floor F = 0.90; a `*PROT` YES leg "passes" when it is pregame, in a core sport, with ask 0.96–0.99 and width ≤ 4¢. z values are clustered by game.

**Walk-forward.** No rule here has a fitted parameter. Every threshold was fixed by CLA-774 or CLA-801 before the new snapshots existed, so every new-window number is an out-of-sample evaluation. The old and new windows are the chronological split.

**Sports coverage.** The new pools hold NBA, NHL, NFL, NCAAF and, from Dec 29 21:40, NCAAB (blocked by the sport rule on every build). There are no MLB legs in December. Graded `*PROT` legs are NBA.

---

## 2. Forward run of the v4.1 gate (stage 2)

CLA-801's stage-2 program ran unchanged on all 215 snapshots (`s2_gate_by_snapshot.jsonl`). `v42` adds the four drift fixes of §5.

| Measure | Old window (103) | New window (112) |
|---|---:|---:|
| ELIGIBLE leg-instances, v4.1 | 5,448 | 4,599 |
| ELIGIBLE leg-instances, v4.2 | 5,448 | 4,632 |
| HOLD leg-instances, v4.1 | 2,061 | 2,245 |
| DEMOTE leg-instances | 106 | 83 |
| Hold: NHL goalies (time proxy) | 1,416 | 1,571 |
| Hold: untrusted start | 512 | 564 (40 are `espn_schedule`) |
| Hold: injury listed | 21 | 116 |
| Hold: sharp stale, build-level proxy | 264 (3 builds) | 0 |
| Legs in play by `game_tip_utc` yet not blocked | 0 (field absent) | 10 (3 builds) |
| Capped ELIGIBLE ceiling, max / median posted | 13.77x / 2.25x | **4.68x / 2.09x** |
| Non-blocked capped ceiling, max / median | 44.15x / 15.5x | 14.3x / 7.22x |
| Snapshots with ELIGIBLE ceiling ≥ 10x | 8 | **0** |
| Dabble 16 full, v4.1 / v4.2 | 68 / 68 | 84 / **94** |
| Dabble 16 median Π mid / P(≤ 1 miss), v4.2 | 0.663 / 0.939 | 0.627 / 0.924 |
| `*PROT` ELIGIBLE per snapshot: median / max / zero | 6 / 36 / 26 builds | 7 / 18 / 17 builds |

**Supply by time of day** (new window, v4.2):

| Build time PT | Builds | Median ELIGIBLE | Median `*PROT` ELIGIBLE | Median capped ceiling | Dabble 16 full |
|---|---:|---:|---:|---:|---:|
| 06:00–12:00 | 17 | 56 | 15 | 2.36x | 17 of 17 |
| 12:00–18:00 | 48 | 43 | 8 | 2.39x | 43 of 48 |
| 18:00–24:00 | 47 | 34 | 1 | 1.80x | 34 of 47 |

**Two example rows** (parity targets for the unexecuted CLA-801 port):

| Snapshot PT | Regime | E / D / H / B | Capped ELIGIBLE: legs, posted, fair | Dabble 16 |
|---|---|---|---|---|
| Dec 28 11:55 | v4.1 = v4.2 | 34 / 0 / 29 / 176 | 16, 1.95x, 2.23x | 8 games, Π mid 0.573, P(≤ 1 miss) 0.899 |
| Dec 29 23:53 | v4.1 | 29 / 0 / 9 / 204 | 14, 1.52x, 1.69x | **short by 2** |
| Dec 29 23:53 | v4.2 | 33 / 0 / 5 / 204 | 17, 1.79x, 2.06x | 9 games, Π mid 0.611, P(≤ 1 miss) 0.917 |

**Reading:**
- The gate behaves on new pools as CLA-801 described. Supply, not the live layer, sets the ceiling.
- `*PROT` anchors are a morning and early-afternoon supply: a median of 15 before noon and 1 after 18:00 PT. This agrees with CLA-874's build-window finding from a different rule set.
- CLA-801's promotion test for the port ("parity on ≥ 3 new snapshots") now has jq-computed expected rows for all 112 new snapshots (the `v41` columns). The Python port itself is still unexecuted, so that criterion is **not met**.

---

## 3. `*PROT` 96¢/4¢ on the new snapshots (quotes only)

### 3.1 Pass stability replicates

`*PROT` YES legs passing in snapshot i, compared with the same leg in a later same-day snapshot j (`p7f_prot_pass_stability_by_era.json`). Gap buckets cut at 20.5, 45.5, 90.5 and 180.5 min, so the old-window row differs slightly from CLA-801's table (938 vs 971 passing instances at 0–20 min).

| Gap | Window | Pairs | Passing leg-instances | Left the pool | Of present: still pass | Of present: ask under 96¢ |
|---|---|---:|---:|---:|---:|---:|
| 0–20 min | Old | 98 | 938 | 4.7% | 83.7% | 1.1% |
| | **New** | 99 | 832 | 3.4% | **86.4%** | 2.1% |
| 20–45 min | Old | 162 | 1,853 | 5.6% | 78.2% | 2.7% |
| | **New** | 168 | 1,445 | 5.7% | **80.8%** | 2.5% |
| 45–90 min | Old | 283 | 3,395 | 12.2% | 69.7% | 3.7% |
| | **New** | 313 | 2,701 | 11.0% | 75.3% | 4.0% |
| 90–180 min | Old | 513 | 6,499 | 26.6% | 66.8% | 5.8% |
| | **New** | 557 | 5,104 | 21.3% | 69.3% | 7.1% |
| 180–360 min | Old | 806 | 13,099 | 51.7% | 61.9% | 7.5% |
| | **New** | 912 | 9,870 | 46.0% | 61.9% | 6.9% |

**Why passing legs fail within 45 min:**

| Reason | Old (528) | New (371) |
|---|---:|---:|
| Width over 4¢, ask still 96–99¢ | 392 (74%) | 274 (74%) |
| Game started | 78 (15%) | 46 (12%) |
| Ask fell under 96¢ | 58 (11%) | 51 (14%) |

The 96¢/4¢ verdict is as fragile on new data as CLA-801 found, and for the same reason.

### 3.2 The pre-registered re-quote test

**Event:** a leg passes at snapshot j−1 and fails at j on width alone (ask 96–99¢, width over 4¢), with the two snapshots on the same day and ≤ 25 min apart (`e1_prot_events.jsonl`, `a1_width_requote_forward.json`).

There are **220 events** (132 old, 88 new) on 86 distinct legs in 26 games. Width at failure is 5¢ in 163 (74%), 6¢ in 41, 7¢ in 11 and 8¢ in 5.

| Measure | Old | **New (forward)** | Pooled |
|---|---:|---:|---:|
| Events | 132 | 88 | 220 |
| Present at the next read (median 15 min) | 124 | 81 | 205 |
| **Pass again at the next read** | 57 (46.0%) | **28 (34.6%)** | **85 (41.5%)** |
| Still wide / started / ask under 96¢ | 60 / 6 / 1 | 53 / 0 / 0 | 113 / 6 / 1 |
| Pass at any read within 20 min | 46 of 109 (42.2%) | 26 of 83 (31.3%) | 72 of 192 (37.5%) |
| Pass at any read within 45 min | 87 of 132 (65.9%) | 57 of 88 (64.8%) | 144 of 220 (65.5%) |
| Pass at any read within 90 min | 97 of 132 (73.5%) | 70 of 88 (79.5%) | 167 of 220 (75.9%) |

**Against CLA-801's criterion** ("recovery ≥ 30% over ≥ 200 events **and** recovered legs hit − mid ≥ −2 pp over ≥ 100 graded legs"):
- **Count half: met.** 205 present events, 41.5% recovered.
- **But the forward rate is lower.** New minus old is −11.4 pp (z −2.12, clustered by game). The forward 34.6% has an independent-events standard error of 5.3 pp, and clustering widens it, so 30% is inside the interval.
- **Graded half: open.** No graded recovered leg exists. §4 gives the nearest evidence.

**By minutes to the start** (next-read recovery of present events):

| Minutes to start | Recovered | Share |
|---|---:|---:|
| Under 60 | 13 of 41 | 31.7% |
| 60–180 | 22 of 47 | 46.8% |
| 180 or more | 50 of 117 | 42.7% |

**By which side moved** (`a2_clustered_tests.json`):

| Pattern at the failing read | Events | Recovered at next read | Ask under 96¢ within 90 min |
|---|---:|---:|---:|
| Bid down, ask unchanged | 100 (45%) | 31 of 95 (32.6%) | 10 of 100 |
| Ask up, bid unchanged | 69 (31%) | 38 of 67 (**56.7%**) | 5 of 69 |
| Both moved out | 50 (23%) | 16 of 42 (38.1%) | 2 of 50 |

**Does a width failure warn of a price drop?** Ask under 96¢ at any read within 90 min:
- After a width failure: 17 of 220 (7.7%).
- Controls (legs passing at both j−1 and j): 78 of 1,657 (4.7%).
- Difference: +3.0 pp, z 1.73 clustered. Old +1.1 pp (z 0.55); new +5.5 pp (z 1.96).

**Reading:**
- A width failure is mostly flicker: three in four pass again within 90 min, and fewer than 1 in 12 go on to fall under 96¢.
- One re-read after about 15 min recovers 35–46%. A second re-read inside 45 min lifts that to 65% in both windows. This is the stable number, and it is the one the spec should use.
- Inside 60 min of the start the re-read is poor value (32%) and time is short. Switch player there.
- The ask-up pattern recovers best. This split is post hoc (unclustered z about 3.0 for ask-up against bid-down) and goes in the shadow row as a field, not as a rule.
- The weak price-drop signal (z 1.73) is not a reason to treat a wide read as bad news. It is a reason to keep `p_leg` on the **re-read** mid, never the earlier one.
- **Snapshot cadence limits this test.** Builds are about 15 min apart, so "re-read after ≥ 5 min" was evaluated at about 15 min.

### 3.3 New: two consecutive passing reads

Take every `*PROT` YES leg passing at snapshot j and split by its state at j−1 (≤ 25 min earlier). The outcome is whether it still passes at j+1, among legs still present.

| State at j−1 | Window | Legs present at j+1 | Pass at j+1 |
|---|---|---:|---:|
| **Passing** (confirmed) | Old | 866 | 84.9% |
| | New | 759 | 89.2% |
| | Pooled | 1,625 | **86.9%** |
| **Not passing** (first passing read) | Old | 157 | 77.7% |
| | New | 123 | 71.5% |
| | Pooled | 280 | **75.0%** |
| of which just recovered from wide | Pooled | 216 | 77.3% |

Confirmed minus first-read: **+11.9 pp, z 4.40** clustered by game (34 and 31 games). Old +7.2 pp (z 1.83); new +17.7 pp (z 4.84).

**Reading:**
- A leg that has passed twice is the more durable anchor. A leg that has just come back from a wide read is no more durable than any other first-read pass (77.3%).
- This fits the re-quote rule: a recovered leg should be taken at once on the re-read quote, not carried to a later placement.
- **Spec:** `F_PROT_PASS_CONFIRMED` orders `*PROT` anchors at build, confirmed first. It never admits a leg the gate blocks and never changes `p_leg`.
- **Limit:** the endpoint is quote durability. It says nothing about hit rate.

### 3.4 New: build-then-place replay

For each pair of consecutive same-day snapshots ≤ 25 min apart, build a capped ticket from v4.2 ELIGIBLE legs at j−1, re-gate every pick at j, and refill by switching player (`r1_build_place_replay.jsonl`). This is CLA-801's `regate_and_replace()` logic run on real pairs.

| Product | Window | Pairs | Leg slots | Flipped legs | Flips per leg | Tickets with ≥ 1 flip | Refill failed |
|---|---|---:|---:|---:|---:|---:|---:|
| Kalshi 8 legs (τ order) | Old | 92 | 736 | 54 | 7.3% | 37.0% | 0 |
| | New | 111 | 888 | 81 | 9.1% | 42.3% | 0 |
| Dabble 16 (highest mids) | Old | 65 | 1,040 | 89 | 8.6% | 63.1% | 1 |
| | New | 93 | 1,488 | 103 | 6.9% | 58.1% | 2 |

Of the 327 flips, 258 are legs that **left the pool**, 68 turned BLOCK and 1 turned DEMOTE.

**Reading:**
- After one build interval, roughly 1 leg in 12 can no longer be verified from the pool.
- "Left the pool" is not a verdict. It can be a band exit, a market close or pool rotation. Only a direct quote read at placement resolves it, and the placer already makes one.
- So S1 stands as plumbing with a measured reason: 40% of Kalshi builds and 60% of Dabble builds need at least one re-check after 15 min. CLA-801 P6 already showed the accuracy cost of quote age is nil inside the final hours. Both statements hold together.
- Switching player completes the ticket in 358 of 361 pairs, so the "never a tighter rung" rule costs nothing here.
- `*PROT` legs are rare in these picks (7 of 1,624 Kalshi slots, 124 of 2,528 Dabble slots), because the τ order prefers tight game lines.

### 3.5 New: the same durability test in production's ask band

CLA-871 reports that production's live band is 87–95¢ ask, which excludes the 96¢+ band this gate requires. I ran the next-read test on pregame `*PROT` YES legs in that band, over the same consecutive pairs (`a5_prod_band_durability.json`).

| Verdict at the earlier read | Window | Leg-instances present at the next read | Verdict still true |
|---|---|---:|---:|
| Ask 87–95¢ | Old | 9,301 | 96.6% |
| | New | 8,262 | **96.3%** |
| Ask 87–95¢ and width ≤ 4¢ | Old | 6,967 | 91.2% |
| | New | 7,140 | **92.6%** |
| Ask 96–99¢ and width ≤ 4¢ (§3.3, all passing legs) | Old | 1,023 | 83.8% |
| | New | 882 | 86.7% |

**Reading:**
- The 87–95¢ band holds about nine times the leg-instances of the 96¢/4¢ rule, and its verdict is far more durable: 96% against 84–87%.
- The 96¢/4¢ verdict is fragile because its two limits sit on the edge of a thin book. A 96¢ ask is one cent from failing on price and a 4¢ width is one cent from failing on width.
- This is a durability and supply comparison only. Which band hits better is an outcome question that CLA-808 and CLA-871 address on graded legs; nothing here changes their findings. All of the 87–95¢ rows have width ≤ 8¢, and 74–86% have width ≤ 4¢.

---

## 4. Graded evidence on `*PROT` quote width (new)

CLA-801 §3.3 said: "Not tested: whether such legs hit differently." CLA-871 has since built `legs871.jsonl`, with the bid and ask at fill for graded `*PROT` YES legs. I split its 161 pregame legs by width at fill (`o1_graded_prot_by_width.json`). Width is averaged over fill copies, so some values are fractional; bins are exclusive.

| Ask band | Width at fill | n | Games | Hit rate | Mean mid | Hit − mid (z) | Brier at mid |
|---|---|---:|---:|---:|---:|---|---:|
| **96–99¢** | ≤ 4¢ | 10 | 9 | 10 of 10 | 0.959 | +4.1 pp | 0.0019 |
| **96–99¢** | 4–8¢ | 26 | 13 | **26 of 26** | 0.948 | +5.2 pp | 0.0028 |
| Under 96¢ | ≤ 4¢ | 71 | 13 | 0.873 | 0.860 | +1.3 pp (0.30) | 0.1135 |
| Under 96¢ | 4–8¢ | 52 | 14 | 0.846 | 0.854 | −0.8 pp (−0.16) | 0.1255 |
| All | ≤ 4¢ | 81 | 16 | 0.889 | 0.872 | +1.7 pp (0.43) | 0.0997 |
| All | 4–8¢ | 78 | 17 | 0.897 | 0.885 | +1.2 pp (0.42) | 0.0846 |
| All | Over 8¢ | 2 | 2 | 0 of 2 | 0.830 | — | — |

No z is shown for the two 96–99¢ rows: every leg hit, so the clustered variance is degenerate and the computed values (9.6 and 24.8) are not usable.

**Reading:**
- Within the 96¢+ band, wide-quoted legs hit as often as tight ones: 26 of 26. For 26 independent legs the one-sided 95% lower bound on the hit rate is 0.891; with 13 games and 23 legs on one date the effective sample is smaller. The mean mid is 0.948, so the data cannot separate "hits its mid" from "hits 4 pp under".
- Across all asks, width does not sort hit − mid (+1.7 vs +1.2 pp).
- The two legs wider than 8¢ both missed, which is consistent with the placer's 8¢ cap. Two legs prove nothing.
- **What the 4¢ rule costs.** Across the 215 builds, pregame `*PROT` YES legs at 96–99¢ with width ≤ 8¢ number 3,216 leg-instances (`a4_sam_s3_and_width_supply.json`). The 4¢ rule removes 1,171 of them (36%). 763 of those are at exactly 5¢.
- **What it buys.** A leg's hit probability is its mid, so a wider leg at the same ask is a lower-probability leg at the same price. At 96¢ ask, 5¢ wide is a 93.5¢ mid against 94.0¢ at 4¢ wide. The rule is a price rule.
- **Verdict:** keep the 4¢ rule as written. This is the first graded input to the second half of CLA-801's re-quote criterion, and it points the benign way on 36 legs.

This table is in-sample for production: CLA-871 notes production's fit cutoff is Dec 26.

---

## 5. v4.1 against pool schema drift

The pool builder changed after CLA-801. I checked every field v4.1 reads (`c1_schema_timeline.jsonl`, `a3_staleness_fields.json`).

| # | Change in the pool | First seen | Effect on v4.1 | v4.2 fix |
|---|---|---|---|---|
| D1 | `start_source = "espn_schedule"` | Dec 29 | Held as `H_START_UNTRUSTED`: 40 non-blocked leg-instances. Costs **10 Dabble 16 fills** (84 → 94 of 112) and 3 legs of ceiling at 23:53 | Add to the trusted list |
| D2 | `game_tip_utc` (listed tip; `start_utc` from the Odds API is 10 min later in the rows inspected) | Dec 29 08:07 | 10 leg-instances in 3 builds were past the listed tip yet not blocked | `B_INGAME` uses the earlier of the two clocks |
| D3 | `prob_source = "model+sharp"` | Dec 26 19:20 | v4.1 tests `== "sharp"`, so these legs skip S3: 36 non-blocked leg-instances (6 old, 30 new) | Test `sharp_p` present |
| D4 | NCAAB legs in the pool | Dec 29 21:40 | None. All are blocked by the sport rule (135 of 242 legs at 23:53) | Keep the sport block; add a unit test |
| D5 | `injury_fetched_at` | Dec 29 08:07 (63 builds) | Not read by v4.1 | Feed CLA-871's news-after-fetch rule (R1); not re-tested here |
| D6 | `open_interest`, `volume` | Dec 29 23:07 (4 builds) | Not read | Log in the shadow row. `*PROT` rows inspected show 0 for both |
| D7 | `watch_items` free text | Dec 29 | Not read. **Holds a post-holdout result** | Never print or parse it in research |

**Correction to CLA-801 finding 3 (per-leg `sharp_age_min`).** CLA-801 checked one fetching build (11:21) and concluded the field is always 0. Across all 215 builds:

| Build type | Builds | Median per-leg `sharp_age_min` | Median build-level sharp age |
|---|---:|---:|---:|
| Fetching build (`sharp_info.fetched > 0`) | 113 | 0.0 | 0 |
| Non-fetching build | 102 | 13.9 | 14 |

- The per-leg maximum is within 2 min of the build-level age in **200 of 215** builds. Within a build the spread across legs is 0 at the median.
- The exceptions are Dec 26 evening builds, where the per-leg maximum reached 112–261 min. That is a per-sport cache the build-level proxy cannot see.
- On the per-leg field, S3 fires on **6** non-blocked leg-instances in 3 builds (all NBA, Dec 26) and on **none** of the 112 new builds. CLA-801's build-level proxy held 264.
- No sharp leg has a null age (0 of 11,677 non-blocked sharp leg-instances).
- **So:** S3 runs from the existing field, and at placement the age is `(now − generated) + sharp_age_min`. CLA-801's request for a new `sharp_fetched_utc` field is withdrawn. The per-leg `quote_ts` request stands.

**Other staleness fields:**
- **Model age** on passing `*PROT` legs: median 2.5 h, 90th percentile 17.4 h, maximum 23.5 h in the new window; none over 24 h. Since `p_leg` is the mid, this is a log field and not a gate.
- **Missing model:** in 8 builds (Dec 28 22:12–23:59) more than half the legs carried `NO_MODEL_P`. Any gate that needs a model probability is blind there. v4.x is not, because it prices at the mid.
- **`*PROT` legs carry no sharp probability** in any new build (0, against 185 leg-instances in the old window). The sharp feed can gate and rank game-line boosters. It cannot see a `*PROT` anchor.

---

## 6. v4.2 specification

### 6.1 Timing contract before placement

How the gate combines the Kalshi book, the Odds API feed, injury news and in-game state. "Measured" means measured here or in the named report.

| Input | Freshness limit | On breach | Evidence |
|---|---|---|---|
| Kalshi quote, per leg | ≤ 20 min at placement (S1) | Re-read, then re-gate | §3.4: 40–60% of tickets need one after 15 min. CLA-801 P6: no accuracy cost inside the final hours |
| Leg chosen ≥ 8 h before the start (S2) | Always re-gate at placement | Flipped legs replaced by another player | CLA-801 P4, both halves |
| Odds API sharp lines, per leg (S3) | `(now − generated) + sharp_age_min` ≤ 40 min | `H_SHARP_STALE` on legs with `sharp_p` | §5: 0 of 112 new builds breach at build. Polls are every other build |
| Sharp steam | Re-read the current line | No haircut | CLA-874 item 1: the current line absorbs the move |
| Injury label | Re-read on a label change (I2) | Re-quote; `p_leg` = new mid | CLA-801 P4. CLA-871 R1 adds news-after-fetch BLOCK using `injury_fetched_at` |
| Game clock | Earlier of `start_utc` and `game_tip_utc` | `B_INGAME` | §5 D2. In-play `*PROT` legs in `legs871`: n 50 in 5 games, hit 5.9 pp under the mid (z −1.72) |
| NHL goalies | `goalies_confirmed`, else 14:30 PT proxy in shadow | `H_NHL_GOALIES_UNCONFIRMED` | CLA-801 |
| `*PROT` 96¢/4¢ verdict | Second passing read preferred | Order confirmed legs first | §3.3 |

**No live boost is specified.** Nothing in this pass or its siblings shows a live or steam signal that raises a leg's hit rate above its fresh mid. The layer gates and re-prices; it does not boost.

### 6.2 Gate delta against v4.1

```
BLOCK (changes only):
  B_INGAME                 phase != pregame
                           or now >= min(start_utc, game_tip_utc) - 1 s          [D2]

HOLD_REQUOTE (changes only):
  H_START_UNTRUSTED        start_source not in {odds_api_commence, espn, espn_schedule}   [D1]
  H_SHARP_STALE            sharp_p present                                        [D3]
                           and age > 40 min, where
                             build:  age = sharp_age_min
                             place:  age = (now - generated) / 60 + sharp_age_min
                           missing sharp_age_min on a sharp leg = stale
  H_PROT_WIDTH_REQUOTE     [shadow] prot_prop yes, 0.96 <= ask <= 0.99, 0.04 < width <= 0.08:
                             minutes_to_start <  60  -> BLOCK now (switch player)
                             minutes_to_start >= 60  -> re-read after >= 5 min;
                                                        a second re-read is allowed while
                                                        the first failing read is <= 45 min old
                             passes on a re-read     -> ELIGIBLE, p_leg = re-read mid,
                                                        place on that read (do not carry it)
                             still wide              -> BLOCK (switch player; never a tighter rung)

FLAGS (shadow, no verdict change):
  F_PROT_PASS_CONFIRMED    prot_prop yes passed 96c/4c on this read and on the previous
                           read <= 25 min earlier. Anchor order: confirmed first, then -mid.
  F_PROT_WIDE_SIDE         at a width failure: "bid_down" | "ask_up" | "both"
  F_MODEL_MISSING          prob_source == NO_MODEL_P   (log only; p_leg = mid)

Unchanged: every other BLOCK and HOLD code, DEMOTE, p_leg = mid, the caps (1 prop per
player, <= 2 legs per game), tau order, RUNG_INFEASIBLE, DABBLE16_SHORT, Protected Picks
on every Kalshi ticket, *PROT mandatory on YES props, NCAAB off live tickets,
Dabble slips exactly 16 legs.
```

### 6.3 Prototype Python for the delta (unexecuted)

These functions extend `CLA-801_scripts/cla801_live_gate_v41.py`. They are pure and were desk-checked against the jq stages only.

```python
TRUSTED_START = {"odds_api_commence", "espn", "espn_schedule"}

def effective_start(start_utc, game_tip_utc):
    """Earlier of the two clocks; None only if both are missing."""
    xs = [t for t in (start_utc, game_tip_utc) if t is not None]
    return min(xs) if xs else None

def sharp_age_min(leg, now, generated, stage):
    """None means stale for a leg that carries sharp_p."""
    if leg.sharp_age_min is None:
        return None
    if stage == "build":
        return leg.sharp_age_min
    return (now - generated) / 60.0 + leg.sharp_age_min

def prot_width_state(leg):
    """'pass', 'wide', or 'other' for a pregame *PROT YES leg."""
    if leg.kind != "prot_prop" or leg.side != "yes":
        return "other"
    if not (0.9599 < leg.ask < 0.9901):
        return "other"
    w = leg.ask - leg.bid
    if w <= 0.0401:
        return "pass"
    return "wide" if w <= 0.0801 else "other"

def width_requote_action(leg, minutes_to_start, first_fail_age_min, rereads_done):
    """Shadow rule H_PROT_WIDTH_REQUOTE. Returns REQUOTE, SWITCH_PLAYER or PASS."""
    state = prot_width_state(leg)
    if state == "pass":
        return "PASS"
    if state != "wide":
        return "SWITCH_PLAYER"
    if minutes_to_start < 60:
        return "SWITCH_PLAYER"
    if rereads_done >= 2 or first_fail_age_min > 45:
        return "SWITCH_PLAYER"
    return "REQUOTE"

def wide_side(prev, cur):
    da = round((cur.ask - prev.ask) * 100)
    db = round((cur.bid - prev.bid) * 100)
    if da > 0 and db == 0:
        return "ask_up"
    if da == 0 and db < 0:
        return "bid_down"
    return "both" if (da > 0 and db < 0) else "other"

def pass_confirmed(prev_state, prev_age_min):
    return prev_state == "pass" and prev_age_min <= 25

def anchor_order(legs):
    """Confirmed anchors first, then highest mid, then tightest book."""
    return sorted(legs, key=lambda l: (not l.confirmed, -l.mid, l.ask - l.bid))
```

**Unit tests to add** (to `test_cla801_live_gate_v41.py`): `espn_schedule` is trusted; a leg past `game_tip_utc` but before `start_utc` is blocked; a `model+sharp` leg with `sharp_age_min` 41 is held and 40 is not; placement age adds elapsed minutes; an NCAAB `*PROT` leg stays blocked; a wide leg 59 min from the start switches player; a third re-read switches player; a recovered leg is priced at the re-read mid.

### 6.4 Shadow output schema

Fields added to CLA-801's rows.

`cla883.leg_gate.v42`, one row per leg per gate call:

```
(all cla801.leg_gate.v41 fields), game_tip_utc, effective_start_utc, sharp_age_leg_min,
sharp_age_place_min, model_age_h, open_interest, volume,
prot_width_state (pass|wide|other), prot_prev_state, prot_prev_age_min,
prot_pass_confirmed (bool), wide_side (bid_down|ask_up|both|null),
requote_n (0..2), requote_first_fail_ts, requote_result (recovered|still_wide|ask_fell|started|gone|null),
requote_wait_min, minutes_to_start
```

`cla883.ticket.v42`, one row per built ticket:

```
(all cla801.ticket.v41 fields), n_prot_confirmed, n_prot_first_read, n_requoted, n_requote_recovered,
n_left_pool_at_place, n_switched_player, build_gen, place_gen, build_to_place_min
```

**Who reads it:** the parlay builder reads `verdict`, `p_leg` and `prot_pass_confirmed`. The pre-bet audit reads `requote_*`, `sharp_age_place_min` and `n_left_pool_at_place`. The post-mortem joins the outcome to `prot_width_state` and `requote_result`, which is the graded test §4 could only approximate.

---

## 7. Promotion criteria

All rules stay in shadow until Blaine signs off. **This brief recommends no live change.**

| Rule | Status after this pass | Promote when | Kill when |
|---|---|---|---|
| v4.2 pure gate | jq stages executed on 215 snapshots; Python unexecuted | All unit tests pass and Python output equals the jq `v42` columns on ≥ 3 new snapshots; sign-off | Any parity mismatch |
| `H_PROT_WIDTH_REQUOTE` | Count half met (205 events, 41.5%); forward 34.6% | Forward recovery within 45 min ≥ 50% over ≥ 200 further events **and** recovered legs hit − re-read mid ≥ −2 pp over ≥ 100 graded legs | Recovery within 45 min under 40% over 200 events, or recovered legs ≤ −3 pp at t ≤ −3 |
| Re-quote cut at 60 min to start | New, 41 events | ≥ 100 events inside 60 min with next-read recovery still under 40% | Recovery inside 60 min ≥ 50% over 100 events |
| `F_PROT_PASS_CONFIRMED` ordering | +11.9 pp durability, z 4.40, both windows | Same sign and z ≥ 3.0 on ≥ 1,000 further leg-reads **and** confirmed legs hit − mid no worse than first-read legs over ≥ 100 graded each | Durability gap under 3 pp over 1,000 leg-reads |
| 4¢ `*PROT` width rule | Kept. 26 of 26 wide 96¢+ legs hit | A change to 5¢ needs ≥ 150 graded pregame 96–99¢ legs at width 4–5¢, hit − mid ≥ −2 pp, forward t ≥ 3.0 against the tight group, both halves the same sign | Wide legs hit − mid ≤ −3 pp at t ≤ −3: close the question |
| S3 from per-leg `sharp_age_min` | Field validated on 215 builds | Plumbing; sign-off | The field stops tracking the fetch time (check weekly: 0.0 on fetch builds) |
| S1, S2, I2, R3, NHL hold | Unchanged from CLA-801 | As CLA-801 §5 | As CLA-801 §5 |

**Holdout:** every third forward slate date is scored only at the end, as in CLA-694/729/774/801.

### Multiple-testing ledger

`CLA-883_scripts/multiple_testing_ledger.jsonl` adds **25 tested versions**: the re-quote recovery (1), its horizons (3), its time-to-start cells (3), the side-moved cells (3), the new-vs-old recovery contrast (1), the price-drop contrast with two window splits (3), the two-read durability contrast with two window splits (3), the graded width splits (3), the replay products (2), the S3 field and stability replications (2), and the production-band durability comparison (1).

The Holm threshold for the smallest p is 0.05/25, about |z| 3.09 two-sided. **One test clears it:** two-read durability (z 4.40 pooled, 4.84 forward). Its endpoint is quote durability, so it promotes nothing on accuracy grounds. No other test clears.

---

## 8. Worked examples (quotes only, F = 0.90)

1. **A ticket at the latest build, in dollars.** At Dec 29 23:53 PT the v4.2 capped ELIGIBLE set is 17 legs at 1.79x posted and 2.06x fair.
   - A $5 ticket pays about $8.95. P(win) at the mids is 1/2.06 = 0.485, so the expected return is about $4.34 on $5. The gap is the width tax.
   - A $5 request for the 100X rung returns `RUNG_INFEASIBLE`: 1.79x against a 220x target, and 2.47x even with every HOLD leg admitted. Nothing is placed.
   - Under v4.1 the same build gives 14 legs at 1.52x, because four `espn_schedule` legs are held (D1).
2. **Dabble 16 at the same build.** v4.1 returns `DABBLE16_SHORT` by 2. v4.2 fills 16 legs across 9 games with Π mid 0.611, expected misses 0.485 and P(≤ 1 miss) 0.917. No `*PROT` leg is on it. Blaine places Dabble slips himself.
3. **A `*PROT` anchor that goes 5¢ wide three hours before the start.**
   - v4.1 blocks it and switches player.
   - v4.2 shadow: `H_PROT_WIDTH_REQUOTE`, `wide_side` logged. One re-read at about 15 min recovers 35–46%; a second inside 45 min brings it to 65%.
   - If it recovers, it is priced at the re-read mid and placed on that read. If not, switch to another player's safest passing rung. Never take this player's tighter rung.
4. **The same anchor 40 min before the start.** v4.2 switches player at once: inside 60 min only 13 of 41 recovered.
5. **Choosing between two passing anchors at build.** One has passed on the last two reads and one has just come back from a wide read. Order the first ahead: 86.9% against 77.3% to still pass at the next read.

---

## 9. Limitations

- **Unexecuted Python.** The §6.3 functions and the CLA-801 port have not run. The jq stages ran on all 215 snapshots.
- **Quote-only forward tests.** §2, §3 and §5 use no outcomes. They measure supply, verdict durability and plumbing, not hit rate.
- **Snapshot cadence.** Builds are about 15 min apart. A re-read after 5 min, and any flicker shorter than a build interval, is unobserved.
- **Clustering.** The 220 width events come from 86 legs in 26 games. Counts are leg-instances; z values are clustered by game, and the recovery percentages carry wider intervals than their counts suggest.
- **"Left the pool" is ambiguous** (§3.4). The replay cannot tell a band exit from pool rotation.
- **Small graded sample.** §4 has 36 pregame 96¢+ legs, all hits, 23 on one date, NBA only, and in-sample for production.
- **Research gate and production differ.** CLA-871 reports production's live band as 87–95¢ ask, which excludes the 96¢+ band this gate requires. §3.5 compares durability across the two bands; the re-quote and two-read tests were run on the 96¢/4¢ rule only.
- **Window overlap.** The old window is CLA-801's; only the new window is out-of-sample for it. Pooled figures mix the two.
- **Sports.** NFL and NCAAF appear only in pool stages. There are no MLB legs in December and no graded `*PROT` legs outside NBA.
- **Proxies carried from CLA-801:** the 14:30 PT NHL release, and build-level sharp age for the v4.1 columns.
- **Holdout exposure:** the `watch_items` text described at the top. No analysis used it.
- **Code references.** No production file was read in this pass. Statements about production come from CLA-871.
