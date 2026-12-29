# CLA-774 — Live and sharp-market integration: follow-through on CLA-729 (leg-selection rules v3), pass 2

**Worker:** Claude Architect, worker 5 · **Written:** Dec 28, 2026, 10:14–10:50 AM PT · **Scope:** NBA, NFL, NHL, NCAAB, NCAAF, MLB only · **Status:** research, spec and unexecuted prototype only. No bets, no RFQs, no SQLite, no production edits, no daemon changes, no commits.

**Builds on:** CLA-729 (v3 leg gate: `p_leg = mid`, τ/mid ordering, `DEMOTE` for ask-only admits, one prop per player, NHL ≤ 2 per game, `RUNG_INFEASIBLE`, *PROT 96¢/4¢ missing from the placer). CLA-729 stated that "all rules apply at the placer re-fetch quote, not at the pool snapshot". It did not say how old a verdict may be, how injury and sharp inputs enter, or whether the ladder is feasible once its own caps are applied. This pass does not re-run any CLA-729 test. It adds **six new passes** (N1–N6), joining the v3 gate to quote age, injury-label changes, Kalshi-side moves, steam, teammate news, lead time and the Odds API fetch cadence.

**Holdout:** graded rows are from games on Dec 25 or earlier (tracker, `CLA-635_scripts/st635.jsonl`) and Dec 26 or earlier (placed legs, `CLA-765_scripts/l765.jsonl`; tickers with a Dec 27+ date token removed). All 97 prewarm pool snapshots (Dec 26 19:19 to Dec 28 10:05 PT) were read for **quotes only**. No Dec 27+ results were opened.

**Programs and outputs:** `research/claude_architect/reports/CLA-774_scripts/`. The README has every jq program as run. `cla774_live_gate_v4.py` is an **unexecuted** Python port of the v4 layer (python3 is not available in this runner).

---

## 0. Bottom line

1. **At a 0.90 floor with CLA-729's caps, the Kalshi ladder was infeasible in all 97 snapshots.** The caps are 1 prop per player and ≤ 2 legs per game.
   - The ELIGIBLE-only posted ceiling never exceeded **13.8x** (Dec 27 08:35). Adding every HOLD and DEMOTE leg raises the best case to **44x** (fair at the mid 85x).
   - The 100x rung needs 220x posted, so it was `RUNG_INFEASIBLE` in every snapshot. So was a 50x rung at any comparable fill haircut.
   - CLA-729's uncapped ceiling (176x on Dec 27 08:05) falls to **32x** once the game cap applies. Most of that ceiling came from stacking one game.
   - Under the standing rules (90% floor, *PROT 96¢/4¢, no NO ceilings, no NCAAB), a 100x+ ticket cannot be built today without lowering the floor. That choice belongs to Blaine. **The builder must not relax the gate to fill a rung.**
2. **A verdict goes stale in hours, and re-fetching is the whole steam integration.** On the tracker (NBA+NHL, Dec 8–25, F = 0.90):
   - Legs ELIGIBLE at the first quote were still ELIGIBLE at the last pre-tip quote **96.1%** of the time when the first quote was < 3 h before tip. The rate was 92.7% at 3–8 h, 91.4% at 8–18 h and **88.2%** at 18 h+.
   - At 18 h+, the legs that flipped hit **5.6 pp** below the stale mid at F 0.90 (n 68) and **13.8 pp** below it at F 0.85 (n 87).
   - The **last mid is calibrated in every transition class** (|z| ≤ 1.68), including legs that rose into eligibility. The first mid is not: legs that rose into eligibility were **+6.6 pp** above it (z 3.9).
   - Pooled Brier is 0.0736 at the first mid and **0.0717** at the last mid (n 4,003).
   - **Rule S1:** a verdict counts only on a quote ≤ 20 min old. **Rule S2:** any leg chosen more than 8 h before tip is re-gated at placement. **No steam offset:** the re-fetched mid already contains the move.
3. **Pool snapshots age at about 3 pp of ELIGIBLE legs per 20–40 minutes.** Across pairs of same-day snapshots, the share of present ELIGIBLE legs still ELIGIBLE was:

   | Gap | Still ELIGIBLE |
   |---|---:|
   | 0–20 min | 96.7% |
   | 20–45 min | 93.3% |
   | 45–90 min | 90.1% |
   | 90–180 min | 87.0% |
   | 3–6 h | 81.8% |

   A further 7–55% of legs left the pool. Most changes are games starting or asks dropping under the floor. Mids moving 2¢ or more account for only 0.4–7.2%. This sets the 20-minute S1 age limit.
4. **Injury labels: re-quote, then use the mid. Do not block.**
   - Tracker NBA legs whose own injury label changed between the first and last quote hit **+1.4 pp above the last mid** (n 154, z 0.73). Listed YES legs were +4.3 (n 96) and listed NO legs +1.2 (n 169).
   - So `H_INJURY_LISTED` should resolve to ELIGIBLE on the re-fetched mid. It needs no haircut and no veto.
   - **Defect in the CLA-729 port:** it holds every leg whose status is not "Not listed", which includes **"Active"** (the cleared status). That wrongly held 23 leg-instances across the 97 snapshots.
   - The real injury risk is news that is public but not yet in our snapshot (CLA-765: −29.9 pp on 15 contracts). That is a latency hold, not a label rule.
5. **The same-player stack effect is not a live-input effect, and it is not stacked legs missing their mid.** On 3,222 unique placed NBA+NHL props (Dec 3–26):
   - **Size:** stacked minus solo is **−4.0 pp against the mid at placement** (game-clustered z −2.63). It is unchanged after excluding live, steamed-against and news-in-flight legs (−3.5, z −2.21).
   - **Who is off the mid:** stacked legs sit **on their mid (+0.2 pp)**. It is the **solo legs that beat their mid (+4.2)**.
   - **Where it lives:** the gap is in YES legs (standard −8.1, z −2.28; *PROT −5.5, z −1.31). NO ceilings show none (−0.8).
   - **Decay:** for NBA the gap shrinks from −6.5 pp (Dec 1–14, z −2.61) to −2.4 pp (Dec 15–26, z −1.03).
   - **Verdict:** keep R3 (one prop per player) as an exposure default and a forward test, not an accuracy claim. `p_leg = mid` stays correct for stacked legs.
6. **Dabble 16 is feasible from capped ELIGIBLE legs in 67 of 97 snapshots, and in all 97 once NHL legs are admitted after goalie confirmation.**
   - All-16 probability at the mid runs **0.69–0.71 on Dec 27 morning**, 0.63 at 4:10 PM and **0.59–0.62 on Dec 28 morning**.
   - The ask product overstates it by 8–11 pp.
   - P(≤ 1 miss) is 0.91–0.96 in these builds.
   - Build in the late morning to early afternoon, re-quote before finalizing, and add NHL only after about 2:30 PM PT.
7. **Sharp inputs are absent where the tickets need them most.**
   - In the latest pool, all 9 *PROT YES legs at ask ≥ 96¢ have `prob_source = model`, so the sharp share is 0. Spread and team-total legs at ask ≥ 0.90 are 56 of 60 sharp-sourced.
   - The Odds API game feed was fetched on **48 of 97 builds** (every other build, about 30–40 min apart in the daytime). Overnight gaps run up to 4.7 h.
   - **Rule S3:** a booster whose vetting used sharp or tail context older than 40 min is held for an Odds API re-fetch.
   - Sharp prices never replace the Kalshi mid as `p_leg` (CLA-643/691).

| Item | Verdict |
|---|---|
| S1: verdict only on a re-fetch ≤ 20 min old; record `quote_ts` | **Plumbing.** Needs Blaine's sign-off |
| S2: re-gate any leg chosen > 8 h before tip; switch player when it flips | **Plumbing** (N1) |
| No steam/momentum offset; re-fetch is the integration | **Keep** (N1; CLA-725 β ≈ 0) |
| S3: Odds API re-fetch for sharp-vetted boosters older than 40 min | **Plumbing** |
| I1: "Active" is not an injury hold | **Bug fix** to the CLA-729 port |
| I2: listed or changed injury label → re-quote, then mid | **Supported** (N2, null vs last mid) |
| I3: news in flight → 20-min hold (CLA-765) | **Keep** |
| R3: one prop per player | **Shadow; exposure default.** Effect is solo legs beating the mid; decaying |
| `RUNG_INFEASIBLE` with caps applied | **Fires in 97/97 snapshots at F 0.90.** Report to Blaine; never fill by relaxing |
| Dabble 16 timing: build late morning, NHL after confirmation | **Spec** (N6) |

---

## 1. Data

| Panel | Rows | Fields used | Pass |
|---|---:|---|---|
| `CLA-635_scripts/st635.jsonl` | 29,674 graded tracker legs, Dec 3–25 (scored Dec 8–25) | first quote `fm`/`fw`/`fh` (hours to tip, median 18.8 h), last quote `la`/`lm`/`lw` (median 60 min to tip), injury labels `fi`/`li` | N1, N2 |
| `CLA-765_scripts/l765.jsonl` | 10,953 placed ticket-legs → 3,222 unique NBA+NHL props at ask 0.80–0.99 | mid at placement, `mnow − m60` (60-min tracker steam), teammate news `tmN`/`tmK`, `lead` minutes, stat `st` | N3 |
| `data/prewarm_pool/pool_2026*.json` | 97 snapshots, quotes only | ask/bid, kind, phase, start, injury status, `sharp_commence_utc`, `prob_source`, `sharp_info.fetched` | N4, N5, N6 |

- **Definitions:**
  - Leg hit `y`: 1 if the leg's side won.
  - Mid: (ask + bid)/2. Width: ask − bid.
  - First ask (tracker): `fm + fw/2`.
  - v3 price verdict at floor F:
    - **OUT** if ask > 0.99, width > 8¢ or ask < F;
    - **DEM** if ask ≥ F but mid < F;
    - **ELIG** otherwise.
  - Pool passes use the full v3 BLOCK list (CLA-729 §3.2).
- **Significance:** z is game-clustered throughout.
- **Walk-forward:** no rule here has a fitted parameter. Thresholds are Blaine's floors, the placer's 8¢ cap, CLA-276/296's 96¢/4¢ and age cut points fixed before scoring, so every number is an out-of-sample evaluation of a fixed rule. The 20-min, 8-h and 40-min constants were chosen from N5, N1 and the fetch cadence. They are spec choices, not fitted to outcomes.
- **Sports:** graded panels hold NBA, NHL and NCAAB only. NFL, NCAAF and MLB are absent (MLB is out of season), and they appear only in the quote-only pool passes. NCAAB results are research-only; the betting exclusion stays.

---

## 2. Results

### 2.1 N1 — verdict churn between the first and last quote (staleness)

**Transitions, NBA+NHL, F = 0.90** (`n1_verdict_churn.jsonl`):

| First → last | n | Games | Hit | First mid | Last mid | Hit − first mid (z) | Hit − last mid (z) | Brier first / last |
|---|---:|---:|---:|---:|---:|---|---|---|
| ELIG → ELIG | 2,457 | 142 | 0.935 | 0.933 | 0.934 | +0.2 (0.40) | +0.1 (0.18) | 0.0601 / 0.0603 |
| ELIG → DEM | 123 | 73 | 0.878 | 0.907 | 0.893 | −2.9 (−0.91) | −1.5 (−0.47) | 0.1080 / 0.1072 |
| ELIG → OUT | 83 | 48 | 0.880 | 0.911 | 0.872 | −3.2 (−0.87) | +0.8 (0.21) | 0.1078 / 0.1058 |
| DEM → ELIG | 178 | 80 | 0.916 | 0.891 | 0.909 | +2.5 (1.31) | +0.7 (0.36) | 0.0777 / 0.0769 |
| DEM → DEM | 245 | 99 | 0.882 | 0.891 | 0.892 | −0.9 (−0.38) | −1.1 (−0.44) | 0.1043 / 0.1042 |
| DEM → OUT | 281 | 103 | 0.868 | 0.885 | 0.871 | −1.6 (−0.92) | −0.2 (−0.13) | 0.1148 / 0.1138 |
| OUT → DEM | 289 | 95 | 0.917 | 0.859 | 0.891 | **+5.8 (3.47)** | +2.6 (1.68) | 0.0838 / 0.0771 |
| OUT → ELIG | 347 | 76 | 0.928 | 0.862 | 0.922 | **+6.6 (3.91)** | +0.6 (0.47) | 0.0832 / 0.0673 |
| **Pooled** | **4,003** | | 0.921 | | | | | **0.0736 / 0.0717** |

At F 0.85 the pattern is the same, with sharper fallers. ELIG → OUT legs hit 0.770 against a first mid of 0.864 (−9.4 pp, z −2.16) and are −5.9 against the last mid (z −1.32, n 126). Pooled Brier is 0.0940 first and 0.0921 last (n 6,440). NCAAB shows the same shape, much stronger, because its first quotes are wide and early: OUT → ELIG is +11.8 pp against the first mid and −0.4 against the last; pooled Brier 0.0818 → 0.0582 at F 0.90.

**ELIGIBLE at the first quote, by first-quote age (NBA+NHL):**

| F | Age at first quote | n | Still ELIG at last | Flipped: n, hit, stale mid, hit − stale mid | All ELIG@first: hit − stale mid |
|---|---|---:|---:|---|---:|
| 0.90 | < 3 h | 743 | 0.961 | 29, 0.931, 0.906, +2.5 | +1.6 |
| 0.90 | 3–8 h | 504 | 0.927 | 37, 0.865, 0.908, −4.4 | −1.6 |
| 0.90 | 8–18 h | 840 | 0.914 | 72, 0.889, 0.909, −2.0 | +0.1 |
| 0.90 | 18 h+ | 576 | **0.882** | 68, 0.853, 0.909, **−5.6** | −1.0 |
| 0.85 | < 3 h | 1,311 | 0.969 | 40, 0.775, 0.863, −8.8 | +0.3 |
| 0.85 | 3–8 h | 893 | 0.964 | 32, 0.781, 0.862, −8.1 | +0.3 |
| 0.85 | 8–18 h | 1,605 | 0.944 | 90, 0.900, 0.862, +3.8 | +1.6 |
| 0.85 | 18 h+ | 1,041 | **0.916** | 87, 0.724, 0.862, **−13.8** | −1.3 |

**Ticket cost of placing on a stale verdict** (flip share × flipped shortfall, compounded over K legs at a typical 0.93 leg probability): realized all-hit as a fraction of what the stale mids claim.

| Verdict age | K = 8 | K = 16 |
|---|---:|---:|
| < 3 h, F 0.90 | 1.008 | 1.017 |
| 3–8 h, F 0.90 | 0.973 | 0.947 |
| 18 h+, F 0.90 | 0.945 | **0.892** |
| 18 h+, F 0.85 | 0.905 | **0.818** |

**Reading:**
- The market's move between the first and last quote is information, and the last mid absorbs all of it. Legs that rose were underpriced at the first quote by about 6 pp and sit on their last mid.
- So a steam "boost" beyond the re-fetched mid has nothing to add. This agrees with CLA-725's walk-forward momentum β ≈ 0 and CLA-647's level effect.
- Legs that fall out are worse than their stale mid by 3–14 pp. They cost a 16-leg ticket 11–18% of its claimed probability when the verdict is a day old.
- The fix is to re-gate at placement and replace flipped legs. Replace by **switching player**, never by taking a tighter rung (standing order).

### 2.2 N5 — how fast pool verdicts decay (quotes only)

ELIGIBLE legs in snapshot i compared with a later snapshot j on the same day (`n5_verdict_stability.json`, F 0.90, CLA-729 v3 gate):

| Gap | Pairs | ELIG leg-instances | Left the pool | Of present: still ELIG | → DEM | → HOLD | → BLOCK | Mid moved ≥ 2¢ | Mid fell ≥ 2¢ |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0–20 min | 92 | 5,526 | 7.4% | **96.7%** | 0.0% | 0.0% | 3.3% | 0.4% | 0.2% |
| 20–45 min | 142 | 8,623 | 11.7% | 93.3% | 0.2% | 0.0% | 6.5% | 1.7% | 0.8% |
| 45–90 min | 251 | 15,541 | 18.8% | 90.1% | 0.3% | 0.0% | 9.5% | 3.2% | 1.5% |
| 90–180 min | 428 | 27,147 | 31.2% | 87.0% | 0.5% | 0.2% | 12.2% | 5.0% | 2.4% |
| 3–6 h | 629 | 43,712 | 55.1% | 81.8% | 0.7% | 0.4% | 17.0% | 7.2% | 3.1% |

`→ BLOCK` mixes games that started with asks that fell under the floor; the per-leg file stores the verdict, not the reason. Either way, a pool older than 20 minutes has lost about 1 in 10 of its ELIGIBLE legs, counting legs that left the pool. That justifies S1's 20-minute age limit, which matches the placer's existing re-fetch habit, now made mandatory and logged.

### 2.3 N2 — injury labels against the first and last mid

Tracker legs, ask 0.80–0.99, width ≤ 8¢, Dec 8–25 (`n2_injury_label.json`). The label is the tracked player's own ESPN status at the first and last quote.

| Group | n | Games | Hit | First mid | Last mid | Hit − first mid (z) | Hit − last mid (z) | Brier first / last |
|---|---:|---:|---:|---:|---:|---|---|---|
| NBA, never listed | 6,956 | 86 | 0.876 | 0.870 | 0.878 | +0.6 (1.22) | −0.3 (−0.67) | 0.1077 / 0.1059 |
| NBA+NHL, label changed | 154 | 23 | 0.890 | 0.866 | 0.875 | +2.4 (1.28) | **+1.4 (0.73)** | 0.0929 / 0.0945 |
| — became Day-To-Day | 38 | 6 | 0.921 | 0.862 | 0.874 | +5.9 | +4.7 | |
| — cleared from Day-To-Day | 96 | 16 | 0.865 | 0.861 | 0.872 | +0.4 | −0.8 | |
| Listed at both, Day-To-Day | 86 | 16 | 0.895 | 0.869 | 0.875 | +2.6 | +2.0 | |
| Listed or changed, YES side | 96 | 30 | 0.906 | 0.854 | 0.864 | +5.2 (2.10) | +4.3 (1.69) | |
| Listed or changed, NO side | 169 | 31 | 0.893 | 0.875 | 0.881 | +1.9 (0.81) | +1.2 (0.52) | |

NHL legs carry no labels in this panel. NCAAB has none at all.

**Reading:**
- Labelled players' legs are not worse than their last mid. If anything they run above it (small n, few games).
- `H_INJURY_LISTED` is therefore a **re-quote trigger**. After the re-fetch the leg is judged on its mid like any other.
- The tracked hazard is different: news public but not in our snapshot. CLA-765 measured it at −29.9 pp on 15 contracts in 5 games. It needs a feed-latency hold (I3), not a label rule.
- **Port defect (I1):** CLA-729 §3.3 holds on `injury_status ≠ "Not listed"`, and the port (`cla729_leg_select_v3.py:56`) does the same. The prewarm pool writes **"Active"** for cleared players (13 legs in the 10:05 snapshot; up to 109 per snapshot including blocked legs). Across the 97 snapshots that wrongly held 23 otherwise-ELIGIBLE leg-instances. Hold only on statuses outside {Not listed, Active, null}, or on a change since the build.

### 2.4 N3 — the same-player stack effect against live inputs

Unique placed props, NBA+NHL, ask 0.80–0.99, first placement per date × contract (`n3_stack_by_live_inputs.json`, `n3b_stack_within_sport.json`). Stacked means the player had two or more distinct stat series among that day's placed props.

| Cut | Stacked: n, hit − mid (pp) | Solo: n, hit − mid (pp) | Stacked − solo (pp) | z |
|---|---|---|---:|---:|
| All, vs ask | 2,469, −1.7 | 753, +2.2 | −3.9 | −2.90 |
| **All, vs mid at placement** | 2,469, **+0.2** | 753, **+4.2** | **−4.0** | **−2.63** |
| Pregame, no steam against, no news in flight | 2,097, +0.7 | 707, +4.2 | −3.5 | −2.21 |
| NBA only | 2,365, +0.1 | 310, +3.7 | −3.6 | −1.94 |
| NHL only | 104, +3.2 | 443, +4.6 | −1.5 | −0.68 |
| NBA NO ceilings | 1,319, +1.9 | 166, +2.6 | −0.8 | −0.31 |
| NBA *PROT YES | 563, −2.0 | 62, +3.5 | −5.5 | −1.31 |
| NBA standard YES | 483, −2.2 | 82, +5.9 | −8.1 | −2.26 |
| NBA Dec 1–14 | 567, +0.5 | 87, +7.0 | −6.5 | −2.61 |
| NBA Dec 15–26 | 1,798, 0.0 | 223, +2.4 | −2.4 | −1.03 |
| Steam flat (\|mnow − m60\| < 2¢) | 1,245, +0.4 | 369, +4.9 | −4.5 | −2.41 |
| Teammate news seen | 806, +1.8 | 95, +2.5 | −0.7 | −0.21 |
| Teammate news in flight | 150, −1.4 | 12, +1.8 | −3.2 | −0.47 |
| No teammate news | 1,409, −0.7 | 203, +4.3 | −5.0 | −2.32 |
| Lead ≥ 180 min | 764, −0.7 | 303, +3.4 | −4.1 | −1.96 |
| Lead < 60 min | 657, +3.1 | 159, +7.3 | −4.2 | −1.12 |
| NBA, any 2+ placed contracts on the player (variant) | 2,454, +0.1 | 221, +5.7 | −5.6 | −3.13 |

Stacked share is 0.87–0.93 whether teammate news is absent, seen or in flight, and 0.76–0.97 across steam states. Stacking is not a proxy for news or steam.

**Reading:**
- The stack effect is **orthogonal to every live input** tested. It keeps its size with steam flat, with no news and at long leads, so it combines additively with the S/I rules below. No live input explains it away.
- It is **not** a calibration failure of stacked legs. Stacked legs hit their mid. The gap is solo legs beating their mid, mostly YES legs, mostly in early December, and smaller in the later half.
- Under `p_leg = mid`, a ticket's stacked legs are priced correctly. The cap's accuracy benefit is only the chance that the replacement leg inherits a solo-style excess. That is a selection effect with a decaying estimate.
- CLA-765's co-miss result (45 vs 27 expected for same-player YES pairs) argues for the cap on exposure grounds. CLA-729 T2 showed positive dependence, which raises all-hit for given marginals but concentrates loss.
- **Keep R3 as the default exposure cap.** It costs little: it binds on 6.6% of *PROT leg-instances (CLA-729). Forward-test it against the **mid**, with a kill rule tied to the decay (§5).

### 2.5 N4 — ladder feasibility across the day (quotes only)

Per snapshot, v3 gate at F 0.90, legs picked in τ order with 1 prop per player and ≤ 2 legs per game (`n4_pool_feasibility.jsonl`; selected rows):

| Snapshot (PT) | Legs | ELIG | HOLD | *PROT passing | ELIG capped: n, posted, fair | Non-blocked capped: n, posted, fair |
|---|---:|---:|---:|---:|---|---|
| Dec 26 19:19 | 169 | 95 | 21 | 5 | 52, 8.2x, 15.1x | 70, 26.0x, 72.1x |
| Dec 27 08:05 | 588 | 108 | 14 | 25 | 48, 12.5x, 17.7x | 61, 31.9x, 56.5x |
| Dec 27 08:35 | 590 | 111 | 17 | 27 | 48, **13.8x**, 19.6x | 64, **44.2x**, 85.3x |
| Dec 27 11:57 | 560 | 102 | 18 | **36** | 36, 6.3x, 7.9x | 53, 20.1x, 36.7x |
| Dec 27 14:11 | 460 | 83 | 19 | 33 | 30, 3.8x, 4.6x | 46, 12.2x, 20.6x |
| Dec 27 16:27 | 263 | 30 | 12 | 5 | 16, 1.9x, 2.1x | 27, 4.2x, 6.4x |
| Dec 27 20:12 | 54 | 16 | 9 | 0 | 10, 1.4x, 1.5x | 19, 2.2x, 3.2x |
| Dec 28 08:26 | 237 | 41 | 24 | 10 | 20, 2.7x, 3.1x | 42, 15.8x, 29.8x |
| Dec 28 10:05 | 235 | 39 | 26 | 7 | 20, 2.3x, 2.8x | 43, 15.5x, 31.5x |

Across all 97 snapshots: the ELIGIBLE-only maximum is 13.8x and the non-blocked maximum is 44.2x. **Zero snapshots reach 220x, and zero reach 110x.**

**Reading:**
- At a 0.90 floor, the pool's 90%+ legs are mostly game lines and a handful of *PROT floors (peak 36 at midday Dec 27). With at most two legs per game they cannot compound past about 45x.
- The CLA-729 ceilings (176x uncapped, 34x on Dec 28 08:26) were upper bounds that the caps cut by 4–5x.
- **Timing:** the ceiling peaks in the morning build (08:00–10:00 PT on a full NBA/NFL day), before early games start and before the evening slate thins. *PROT supply peaks around midday (CLA-765: 3–6 h before start).
- **Implication for Blaine:** at 90% legs, a realistic Kalshi ticket from these pools is roughly 10–45x posted. 100x/250x/500x/1000x require a lower floor, his explicit decision, or more games on the slate. The builder reports `RUNG_INFEASIBLE` with the ceiling and stops.

### 2.6 N6 — Dabble 16 under the caps across the day (quotes only)

The 16 highest-mid ELIGIBLE legs, 1 per player, ≤ 2 per game, using Kalshi mids as the probability reference (`n6_dabble16_pool.jsonl`):

| Snapshot | Games | *PROT legs | Π mid (all 16) | Π ask | Expected misses | P(≤ 1 miss) |
|---|---:|---:|---:|---:|---:|---:|
| Dec 26 19:19 | 13 | 3 | 0.727 | 0.818 | 0.31 | 0.961 |
| Dec 27 08:05 | 14 | 0 | 0.705 | 0.785 | 0.35 | 0.954 |
| Dec 27 12:08 | 13 | 1 | 0.691 | 0.769 | 0.37 | 0.950 |
| Dec 27 16:10 | 9 | 1 | 0.630 | 0.695 | 0.46 | 0.926 |
| Dec 27 20:12 (+NHL after confirmation) | 11 | 0 | 0.462 | 0.613 | 0.75 | 0.829 |
| Dec 28 08:26 | 9 | 2 | 0.592 | 0.680 | 0.52 | 0.908 |
| Dec 28 10:05 | 9 | 2 | 0.617 | 0.723 | 0.48 | 0.920 |

- ELIGIBLE-only builds reach 16 legs in 67 of 97 snapshots. They fall short from about 17:13 PT Dec 27 onward, as games start.
- Admitting NHL legs with mid ≥ 0.90 after goalie confirmation fills all 97.
- The ask product overstates all-16 by 7–15 pp, consistent with CLA-729 T4 (Π mid calibrated, Π ask not).
- **Dabble timing rule:** draft from the late-morning pool, finalize on a re-quote ≤ 20 min old after the ~2:30 PM PT NHL goalie/injury report, and report Π mid and P(≤ 1 miss) beside the slip.

### 2.7 Sharp-input coverage and cadence

- `sharp_info.fetched > 0` on **48 of 97** builds: the Odds API game feed refreshes every other 15–20-min build. The cache files were stamped 09:58 PT for the 10:05 build. Overnight gaps run up to 4.7 h (Dec 27 23:50 → Dec 28 04:31).
- In the 10:05 build:
  - every *PROT YES leg at ask ≥ 96¢ is `prob_source = model` (9 of 9);
  - boosters are `sharp` on 56 of 60 spread/team-total legs at ask ≥ 0.90;
  - the pool-wide split is 88 sharp, 139 model and 8 with no model p.
- `sharp_commence_utc` is present on 73–100% of non-blocked legs per build. That is a start-time stamp, not a sharp probability, so do not use it as coverage.
- Combined with CLA-763/764/765 (no tracker steam window for any *PROT leg, and Kalshi-scope legs blind to sharp steam), this means **sharp-book steam cannot gate protected star floors today**. Their protection is the 96¢/4¢ rule, a fresh re-fetch and the news-latency hold.

---

## 3. How the v3 rules combine with live, sharp and injury inputs (timing)

Order of operations for every Kalshi ticket and every Dabble 16. All times are PT; F is Blaine's floor.

```
T-build   (pool build, typically 08:00–12:00 for evening slates)
  1. v3 gate on pool quotes -> candidate list (BLOCK / HOLD / DEMOTE / ELIGIBLE)
  2. rung feasibility with caps (1/player, 2/game, NHL 2/game); emit RUNG_INFEASIBLE + ceiling
  3. flag F_EARLY_BUILD_REGATE_AT_PLACEMENT on legs > 8 h from start

T-news    (continuous)
  4. any player/teammate news newer than our injury snapshot -> H_NEWS_IN_FLIGHT for 20 min
  5. injury label changed since build, or status not in {Not listed, Active} -> H_INJURY_*

T-sharp   (each Odds API fetch, ~30–40 min)
  6. boosters whose vetting used sharp/tail context older than 40 min -> H_SHARP_STALE

T-goalies (~14:30 for NHL)
  7. NHL legs leave H_NHL_GOALIES_UNCONFIRMED only after both starters confirmed

T-place   (placer)
  8. re-fetch every leg (orderbook GET); quote_ts must be <= 20 min old (S1)
  9. re-run the full v3 + v4 gate on the re-fetched quote; HOLD_REQUOTE legs resolve on this quote
 10. replace any flipped leg by the next player's safest ELIGIBLE rung (never a tighter rung, never a DEMOTE unless Blaine asks)
 11. B_INGAME if now >= trusted start (start_source in {odds_api_commence, espn}; else HOLD)
 12. order: Kalshi by tau, Dabble by mid; caps; compute posted, fair_mid, p_win_mid, width_tax
 13. write the pre-bet shadow rows (section 4.3) and the immutable snapshot; never --skip-audit
```

What each input is allowed to do:

| Input | Gates | Boosts | Evidence |
|---|---|---|---|
| Kalshi re-fetch mid | Floor, DEMOTE, *PROT 96/4, width | Sets `p_leg` (the only probability) | N1 (last mid calibrated in every class), CLA-694/729 |
| Kalshi move since build (steam on Kalshi) | Indirectly, via the re-fetch | **None** (no momentum offset) | N1 OUT→ELIG on last mid +0.6; CLA-725 β ≈ 0 |
| Sharp-book steam (Odds API) | Booster re-vet when stale (S3) | None | CLA-643 mid absorbs DK move; blind on *PROT (§2.7) |
| Injury label | Re-quote trigger | None | N2 |
| News not yet in our snapshot | 20-min hold | None | CLA-765 |
| Live game state | `B_INGAME`, trusted start | None | CLA-764 (in-play −13 pp early), CLA-649 |
| Same-player stack | Cap of 1 per player | None | N3, CLA-729 T5b, CLA-765 W3 |

Booster rules are unchanged from CLA-729 §3.5 and the standing order: independent extreme tail-total or spread NO, line ≥ the tail minimum, and goalies, xG and referees checked. N4 shows boosters are most of the ELIGIBLE supply, so per-game caps decide how far they compound.

---

## 4. Spec v4 (shadow; schema `cla774.leg_select.v4`)

### 4.1 New and changed rules on top of v3

| Code | Type | Condition | Action |
|---|---|---|---|
| `H_QUOTE_STALE` (S1) | HOLD | `now − quote_ts > 20 min` or no `quote_ts` | Re-fetch; the verdict counts only on the new quote |
| `F_EARLY_BUILD_REGATE_AT_PLACEMENT` (S2) | Flag | Leg chosen when start − now > 8 h | Full re-gate at placement; replace if flipped |
| `H_SHARP_STALE` (S3) | HOLD | Booster vetted with sharp/tail input fetched > 40 min ago | Odds API re-fetch, re-vet (goalies/xG/refs for NHL tails) |
| `H_INJURY_LISTED` (I1, fixed) | HOLD | `injury_status ∉ {Not listed, Active, null}` | Re-quote, then judge on mid |
| `H_INJURY_CHANGED` (I2) | HOLD | Status at re-fetch ≠ status at build | Re-quote, then judge on mid |
| `H_NEWS_IN_FLIGHT` (I3) | HOLD | News for the player or a teammate newer than our snapshot, < 20 min old | Wait for the snapshot to catch up, then re-quote |
| `H_START_UNTRUSTED` | HOLD | `start_source ∉ {odds_api_commence, espn}` | Resolve start before placement (CLA-649 3 h trap) |
| `RUNG_INFEASIBLE` (v3, now capped) | Ticket | Capped ELIGIBLE ceiling < rung target | Report ceiling; do not relax floor, *PROT rule or caps |
| `DABBLE16_SHORT` | Slip | Fewer than 16 capped ELIGIBLE legs | Report shortfall; NHL only after confirmation; never pad with DEMOTE/BLOCK |

Unchanged from v3:
- `p_leg = mid`;
- BLOCK list;
- DEMOTE for ask-only admits;
- τ order for Kalshi and mid order for Dabble;
- caps;
- no floor margin.

### 4.2 Prototype

`CLA-774_scripts/cla774_live_gate_v4.py` (unexecuted) has:
- `gate(leg, floor, now)`: v3 blocks plus the v4 holds and flags;
- `capped()`: greedy picks under the player and game caps;
- `ladder()`: capped ceiling and `RUNG_INFEASIBLE`;
- `dabble16()`: Poisson-binomial on misses (`d[k]` = P(k misses));
- `shadow_row()`.

It mirrors the jq in README N4–N6. The jq Poisson-binomial bug found and fixed during N6 (it read the wrong tail) is the reason the port's array index is spelled out.

### 4.3 Shadow output

One row per leg per re-fetch, extending `cla729.leg_select.v3`:

```
schema "cla774.leg_select.v4", pool_generated_pt, quote_ts, quote_age_min, sharp_fetch_ts, sharp_age_min,
hours_to_start, start_source, injury_status, injury_status_at_build, news_in_snapshot, last_news_ts,
verdict_at_build, verdict_at_place, flipped (bool), replaced_by (ticker|null), block[], hold[], flag[], verdict,
ticker, side, kind, sport, game_key, player_key, ask, bid, mid, width, p_leg (= mid), floor, stake_usd
```

One row per ticket:

```
schema "cla774.ticket.v4", ticket_label, product ("kalshi"|"dabble16"), rung, target_posted, ceiling_posted_capped,
rung_feasible, n_legs, n_games, n_flipped_replaced, n_hold_resolved, max_quote_age_min, max_sharp_age_min,
posted, fair_mid, efficiency, width_tax, p_win_mid, exp_miss, p_le1_miss, stake_usd
```

The forward tracker adds `y` after settlement; research does not.

---

## 5. Promotion criteria and forward test

| Rule | Forward endpoint | Promote when | Kill when |
|---|---|---|---|
| S1 quote age ≤ 20 min | Plumbing; log `max_quote_age_min` per ticket | Blaine's sign-off | — |
| S2 re-gate early builds | Flipped legs on shadow tickets: hit − stale mid (one-sided) | Already supported historically (N1). Sign-off only | Flipped legs hit ≥ stale mid after 300 flipped legs |
| No steam offset | Brier of last mid vs any offset variant, game-clustered | Stays default | An offset beats the mid at t ≥ 3.0 forward (would need a new brief) |
| S3 sharp age ≤ 40 min | Booster hit − mid, stale vs fresh | Plumbing; sign-off | — |
| I1 Active fix | Count of HOLD rows with status Active (should be 0) | Bug fix; sign-off | — |
| I2 label → re-quote | Listed or changed legs: hit − last mid | Keep while ≥ −2 pp over ≥ 300 legs | ≤ −3 pp at t ≤ −3 |
| R3 one prop per player | Stacked − solo **vs mid**, game-clustered, one-sided, NBA+NHL props | t ≤ −3.0 forward on ≥ 300 stacked unique legs, ≥ 40 games, ≥ 10 slates, same sign both halves | t > −1.0 after 600 stacked legs, or the late-December −2.4 pp estimate replicates at z > −1 |
| `RUNG_INFEASIBLE` (capped) | Count of requested rungs reported infeasible; ceiling reported | Sign-off | — |

**Holdout:** every third forward slate date is scored only at the end, as in CLA-694/729.

**Volume:** the research-only hold means no placed volume, so R3 and I2 can only be scored on shadow-built tickets graded by the forward tracker.

### Multiple-testing ledger

`CLA-774_scripts/multiple_testing_ledger.jsonl` adds **15 tested versions**:
- N1: 8 flipped-leg cells (descriptive);
- N2: 3;
- N3: 4 (primary plus three robustness or variant cells).

The N3 splits by side, steam, news and lead are descriptive and not counted. The Holm threshold for the smallest p is 0.05/15 = 0.0033 (|z| ≈ 2.94 two-sided). **No outcome test in this brief clears it.** N3's multi-leg variant (z −3.13) was chosen after the primary cell, so it is exploratory. N1's OUT → ELIG first-mid gap (z 3.9) is a known level effect (CLA-725), not a rule.

---

## 6. Worked examples (quotes only, F = 0.90)

1. **Stale ELIGIBLE leg at placement.** A *PROT YES leg built at 08:26 at 0.97/0.95 for a 7:40 PM PT tip is about 11 h out, so it carries `F_EARLY_BUILD_REGATE_AT_PLACEMENT`.
   - At placement the re-fetch shows 0.95/0.92: the ask is under 96¢, so the leg gets `B_PROT_YES_LT96_OR_GT4C`.
   - The builder drops it and takes the next player's safest passing *PROT rung. It never takes this player's tighter rung.
   - N1 says about 12% of such legs flip by tip, and those hit about 5.6 pp below the stale mid.
2. **Injury change.** An NBA standard leg's player goes from Not listed to Day-To-Day between build and placement, giving `H_INJURY_CHANGED`.
   - On re-fetch the mid moved from 0.93 to 0.91, so the leg is ELIGIBLE at `p_leg` 0.91.
   - If the label read "Active", no hold applies (I1).
3. **Booster with stale sharp context.** `KXNHLSPREAD-26DEC28LAVAN-VAN3` NO at 0.90/0.89 (mid 0.895) carries goalie HOLD, `F_ASK_ONLY_ADMIT` and, before the Odds API refresh, `H_SHARP_STALE`.
   - After 14:30 confirmation and a fresh fetch, the re-quote decides ELIGIBLE (mid ≥ 0.90) or DEMOTE.
   - At most 2 legs come from LA–VAN.
4. **Rung request on today's pool, in dollars.** At 10:05 PT the capped ELIGIBLE ceiling is 2.3x. With every HOLD and DEMOTE leg admitted it is 15.5x (43 legs).
   - Suppose Blaine asks for a $5 100x ticket. The builder returns `RUNG_INFEASIBLE` (ceiling 15.5x against a 220x target) and places nothing.
   - The best capped $5 ticket at 15.5x posted pays about $47 at a 0.60 fill ratio. P(win) at the mid is 1/31.5 = 3.2%, so expected return is about $1.50 on $5.
5. **Dabble 16 from the 10:05 pool.** 16 capped ELIGIBLE legs across 9 games, 2 of them *PROT. Π mid is 0.617 against Π ask 0.723; expected misses 0.48; P(≤ 1 miss) 0.920. Finalize after the NHL goalie report, on a re-quote ≤ 20 min old.

---

## 7. Limitations

- **Proxies.** The tracker has no *PROT markets and no NBA/NHL tail totals, so N1/N2 rest on standard props, NO ceilings and NCAAB lines. The *PROT conclusions borrow from CLA-276/296/715/729.
- **Missing sports.** NFL, NCAAF and MLB have no graded panel here.
- **The first ask is reconstructed** as `fm + fw/2`. Rounding to the cent can move a leg across a floor by half a cent.
- **N5 `→ BLOCK` mixes started games with price drops.** The age limit is set on total churn, which is the quantity the placer faces.
- **N4/N6 use Kalshi mids as probability.** That is calibrated historically at the leg and slip level (CLA-694/729), but these snapshots' outcomes are sealed.
- **Dabble legs and prices differ from Kalshi**, so N6 is a feasibility and probability reference, not Dabble's payout.
- **N3 is observational.** The solo excess may be which players the builder used once, not a property of stacking. The effect also shrank over December.
- **Code references** were read on Dec 28 about 10:25 PT: `cla729_leg_select_v3.py:56` (injury hold); `prewarm_pool.py` has no "Active" handling (grep). Other agents edit these files, so re-check before acting.
- **The Python port is unexecuted.** The jq it mirrors ran on all 97 snapshots.
