# CLA-584 — Cross-Sport Transfer: follow-through on CLA-543 (booster-leg counts)

**Run:** 2026-12-28 PT. Claude Architect worker, research only. **Status:** spec and prototype, shadow only. Nothing is promoted.
**Parent:** `research/claude_architect/reports/cla-543_cross_sport_transfer_2_booster_leg_counts.md` (CLA-543). Related: CLA-548 (same-game warning W548_TM, bracket lead L548_BR), CLA-262, CLA-305.
**Code and outputs:** `research/claude_architect/reports/CLA-584_scripts/`. Every number below comes from two stdlib Python scripts run in this session with `python3 -I`. They read JSONL extracts written by earlier briefs. I opened no database, made no network call, sent no RFQ or order, edited no production file and ran no git command. Games and ticket legs dated 2026-12-27 or later are dropped (`HOLDOUT`, `cla584_follow_through.py:30`, `cla584_coupling_v2.py:18`).

---

## Executive summary

1. **CLA-543's single "total and margin are coupled in MLB and NHL" flag is true, but it hides where the coupling sits.** On the full rung grid:
   - **MLB:** every tail-total NO × margin NO rung pair misses together 1.5–2.4× as often as independence predicts (z 6.1–11.5, 15 of 15 cells). The ratio is the same in both chronological halves.
   - **NHL:** the coupling exists only at **4+ and 5+ goal** margins. It is 1.2–3.6× overall, 1.8–2.1× at NO Over 9.5 + 4+, and 2.2–3.6× at 5+. A 3-goal margin is about independent of the total (1.13–1.16×).
   - **NFL:** the pre-2015 coupling (1.3–1.6×) has **faded to about 1.0** since 2015.
   - **Basketball:** NCAAB is null. NBA has a thin, non-significant lead on total NO × underdog-blowout NO.
2. **The mechanism holds, and it is not empty-net goals.** Blowouts come from the winner scoring a lot. MLB winners score 10.9 runs in a 7+ win against 6.2 on average, and losers score less (1.9 against 2.7). P(tail total misses | blowout) rises 2.58× in MLB, 1.94× in NHL, 1.28× in NFL, 0.98× in NCAAB and 0.44× in NBA, where garbage time slows scoring. Removing NHL empty-net goals *raises* the coupling ratio from 1.98 to 2.64 (3,223 games, 2024–25). With a walk-forward rating favourite, the NHL coupling sits on the **favourite's** blowout: total NO 9.5 + favourite by 4+ is 2.09× (z 5.8), while total NO 9.5 + underdog by 3+ is 1.01×.
3. **The real gain is on "bracket" pairs, not tail pairs.** A rung-specific ρ table (variant B, fitted on the first half, tested on the second) gives these results on 0/1/2-miss log loss:
   - It ties CLA-543's single ρ on tail pairs: MLB t +0.08, NHL t +0.44.
   - It beats the single ρ on total floor YES + margin NO pairs: MLB t −12.7, NHL t −9.0.
   - An exact arithmetic rule covers the extreme case. A total YES "Over T" and a margin NO "wins by over M" **cannot both miss when M ≥ T**. That rule is now in the prototype.
4. **Real Kalshi tickets (CLA-305, ≤ Dec 26) show no damage from same-game pairs.**
   - The pair legs hit at their asks: NHL −0.06 pp per leg, NBA −0.87 pp.
   - Joint misses are 2 against 1.85 expected (NHL) and 5 against 1.57 (NBA), counted per ticket. Unique pairs: 2 against 1.31 and 3 against 1.33.
   - Tickets that hold a pair do miss more (2.4–3.3 pp per leg above ask, against 0.6–1.05 pp for other tickets). But the excess sits in the *other* legs of those larger tickets (46–51 legs against 33–34), not in the pairs.
5. **The "one team-level booster per game in MLB/NHL" preference is not free.** On December NHL slates, a wave of 10 tickets with one team-level booster each fits 68% of slates under the preference, against 100% without it. In real waves, 33 of the 35 NHL waves that held a same-game total + margin pair had too few unused in-wave games to switch. Recommendation (shadow): narrow the preference to **MLB tail total NO + any margin NO** and **NHL tail total NO + 4+/5+ goal margin NO**. Exempt NHL 3-goal margins and bracket pairs. When no other game or sport is available, keep the coupled pair (≤ 0.7 pp of P(≤ 1 miss)) rather than shorten the ticket. Never take a tighter rung.
6. **The CLA-543 §9 fallback item is closed as null.** None of 19 recency-weighted or rolling rung-table variants beats the expanding table on Brier (best: NFL half-life 1,088 games, z −0.69). NFL's drift is real (+0.6 to +1.7 pp in 2020–26) but does not move Brier. Live leg probability stays the Kalshi mid.
7. **Dabble: NHL legs at p ≥ 0.70 stay calibrated in both halves** (81.8% against 84.1%; 77.8% against 77.1%). Slips with 11+ NHL legs reached 13+ hits in 7 of 20, against 4 of 28 for slips with ≤ 5 NHL legs. That rests on 60 slips and is not significant, so it remains a supply note.

---

## 1. Scope, standing rules, what ran

| Rule | How this brief handles it |
|---|---|
| Six core sports only | Loaders exist for NBA, NFL, NHL, NCAAB, NCAAF and MLB only. Real tickets with any non-core leg (for example `KXNCAAWBGAME`) are dropped (`cla584_coupling_v2.py:249`, `core` set). The prototype flags `non_core_sport` (selftest group 7) |
| Protected Picks on; `*PROT` mandatory on YES player props | Every pair here is team-level (game lines). `*PROT` series are excluded from the pair families. Nothing proposes an unprotected YES prop |
| NCAAB | Measured for transfer only. It stays off live Kalshi parlays |
| Dabble exactly 16 legs | §4.7 reads 16-leg slips only (`len(legs) == 16`) |
| Capped safer rung: switch, never a tighter rung | Kept. §5.3 changes only the fallback *after* switching game and sport. It never touches the rung |
| Hit probability and calibration over quote EV | Every test is on hits, joint misses, log loss or Brier. Asks are used only as the independence baseline on real tickets |
| Dollars | Shadow schema carries `stake_usd` |
| No look-ahead | Leg p comes from CLA-543 `build_legs`: strictly earlier dates. The NHL rating predicts a date before updating on it (`nhl_ratings`, `cla584_follow_through.py:107`). ρ tables are fitted on the first half of dates and scored on the second |

**Executed:**
- `cla584_follow_through.py` wrote `results_584.json` (T1–T7).
- `cla584_coupling_v2.py --selftest --validate`: 10 test groups passed. It wrote `results_584_v2.json` (T8 and the real-ticket check).
- Splits are at the median slate date: NBA 2026-12-04, NCAAB 2026-12-01, NFL 2015-10-05, NCAAF 2026-12-04, MLB 2024-07-14, NHL 2025-10-23.

**Open items from CLA-543 that this brief follows through:**
- §11 "ρ uses only the rung nearest 0.92" → T1, T8.
- §5.4 "mechanism not separately tested" → T3.
- §11 "NHL margins measured without knowing the favourite" → T2.
- §9 "recency-weighted fallback table" → T5.
- §9 "the preference costs nothing when depth exists" → T6.
- §5.9 "NHL-first Dabble fill untested" → T7.
- The real-ticket evidence for coupled pairs → T4. CLA-543 used book lines only.

---

## 2. Per-sport transfer table (the brief's core deliverable)

"Expected effect" is on true leg or pair hit probability, not on edge. "Pair" means a full-game total leg and a full-game margin leg (spread or moneyline) on one game.

| Sport | Analog | Data available | Expected effect on hit probability | Test plan (bars in §7) |
|---|---|---|---|---|
| **MLB** | Tail total NO (line +4/+5/+6 runs) and margin NO (favourite by 5/6/7+, underdog by 4/5+) on one game are **one coupled block**. Floor YES + margin NO is a bracket | 6,352 games 2023–25 (book lines); no Kalshi quotes; no `*PROT` | Tail pairs miss together 1.54–2.42×; ρ grows with margin extremity (favourite 7+: 2.30–2.42×). Bracket pairs: 0–37 joint misses where independence gives 26–150. Leg marginals are unchanged | Opening week 2027: log `cla584_pair_lint_v1` on every MLB same-game pair. Grade joint misses against v1 and v2 on the first 30 slates |
| **NHL** | Tail total NO (NO Over 8.5/9.5/10.5) + **4+/5+ goal** margin NO is coupled; **3-goal margin NO is independent**. YES Over 3.5 + 4+ margin NO is a structural bracket | 4,535 games 2023–26; empty-net goals 2024–25; 1,904 placed legs; 44 unique placed tail pairs, 10 bracket pairs | Coupled 1.19–3.55× at 4+/5+ (1.82–2.08× at Over 9.5 + 4+), 1.13–1.16× at 3. Favourite side carries it (2.09× against 1.01× for underdog by 3). ENGs dilute rather than cause it | Forward: flag every NHL ticket with a total NO + 4+/5+ margin NO. Compare realised joint misses to coupled vs independent on 300+ pairs, 15+ slates |
| **NFL** | Same two families; tail pairs now **independent** (post-2015 ratios 0.84–1.15). Floor YES + favourite NO is a bracket (0.12–0.49×) | 7,504 games 1999–2026; 1,453 placed legs; 2 unique placed tail pairs | No coupling adjustment for tail pairs. The bracket pair can lift P(≤ 1 miss) about 0.35 pp per pair | Keep ρ = 0 on tail pairs. Re-test each season. The v1 table (`cla543_xsport_booster_budget.py:25`) stays for brackets; v2's pre-2015 NFL fit is worse after 2015 |
| **NBA** | Two families per game. Total NO + favourite-blowout NO is mildly negative (garbage time, 0.45–0.89×). Total NO + underdog-blowout NO is a thin positive lead (1.46–2.68×, 4–9 joint misses) | 344 games (one season); 63 unique placed tail pairs (3 joint misses against 1.33) | No adjustment. Lead L584_NBA_DN only | Re-test on ≥ 1,000 games (end of season). Require z ≥ 3 after counting 30 cells |
| **NCAAB** | Two independent families (all 42 cells 0.74–1.89 overall, \|z\| ≤ 1.94; the largest first-half ratios reversed in the second half). Not a live-parlay sport | 2,233 games (one season); 31 unique placed tail pairs, 67 bracket-type | None. Variant A's NCAAB fits were first-half noise and hurt out of sample (t +5.5) | Research reference only. No live test |
| **NCAAF** | Two families; bowl season is thin | 311 games; ≤ 5 placed pairs of any kind | Unknown (0–5 joint misses per cell) | Keep `coupling_unknown`. Re-run after the 2027 season |

---

## 3. Results

### 3.1 T1 — rung-grid coupling surface (`t1_grid`, `cla584_follow_through.py:77`)

Each cell is a (total rung, margin rung) pair on one game. Both walk-forward class rates are in 0.80–0.99. "Ratio" is joint misses ÷ Σ (1 − p_a)(1 − p_b), and z is the Poisson z. h1 and h2 are the two chronological halves. All 203 cells are in `results_584.json` → `T1`.

**MLB (5,348 games; tail total NO × margin NO, all 15 cells):**

| Total NO | Margin NO | p_a / p_b | Joint misses / indep | Ratio | z | h1 ratio | h2 ratio |
|---|---|---|---|---:|---:|---:|---:|
| +4 runs | favourite by 5+ | 0.81 / 0.83 | 257 / 153.9 | 1.67 | 8.3 | 1.74 | 1.61 |
| +4 | favourite by 6+ | 0.81 / 0.88 | 228 / 108.6 | 2.10 | 11.5 | 2.25 | 1.98 |
| +5 | favourite by 7+ | 0.86 / 0.91 | 151 / 65.5 | 2.30 | 10.6 | 2.53 | 2.06 |
| +6 | favourite by 7+ | 0.89 / 0.91 | 118 / 48.8 | 2.42 | 9.9 | 2.53 | 2.29 |
| +6 | underdog by 5+ | 0.89 / 0.89 | 112 / 60.3 | 1.86 | 6.7 | 1.73 | 2.00 |
| +5 | underdog by 4+ | 0.86 / 0.85 | 190 / 116.4 | 1.63 | 6.8 | 1.63 | 1.64 |
| range, all 15 | | | | **1.54–2.42** | 6.1–11.5 | 1.41–2.53 | 1.61–2.29 |

Floor YES × margin NO, all 15 cells: ratios 0.00–0.27. Every TY5 and TY6 cell has 0–12 joint misses where independence gives 27–96.

**NHL (3,531 games):**

| Total NO | Margin NO (absolute) | Joint misses / indep | Ratio | z | h1 / h2 |
|---|---|---|---:|---:|---|
| Over 8.5 | away by 3+ | 128 / 113.2 | 1.13 | 1.4 | 0.90 / 1.37 |
| Over 9.5 | away by 3+ | 56 / 48.4 | 1.16 | 1.1 | 1.02 / 1.30 |
| Over 10.5 | away by 3+ | 35 / 30.5 | 1.15 | 0.8 | 1.04 / 1.26 |
| Over 9.5 | home by 4+ | 46 / 25.3 | 1.82 | 4.1 | 1.74 / 1.90 |
| Over 9.5 | away by 4+ | 39 / 18.8 | 2.08 | 4.7 | 1.64 / 2.50 |
| Over 8.5 | home by 5+ | 48 / 22.3 | 2.15 | 5.4 | 2.21 / 2.09 |
| Over 9.5 | away by 5+ | 19 / 6.7 | 2.84 | 4.8 | 2.05 / 3.67 |
| Over 10.5 | away by 5+ | 15 / 4.2 | 3.55 | 5.2 | 2.79 / 4.34 |

YES Over 3.5 × 4+ or 5+ margin NO: **0 joint misses** in every cell (independence gives 12–45). YES Over 3.5 × 3+ margin NO: 40 against 86.6 (0.46). The second half (from Oct 2025) runs hotter than the first in 13 of 15 tail cells. At 4-goal margins, only the Over 9.5 rung is strongly coupled (1.82–2.08×, z 4.1–4.7). Over 8.5 and Over 10.5 with a 4-goal margin are 1.19–1.52× (z 0.8–2.2).

**NFL (6,998 games), tail total NO × favourite NO, 9 full-history cells:**
- All history: ratios 1.13–1.34.
- **First half (1999 to Oct 2015): 1.30–1.61. Second half: 0.84–1.15.**
- Total NO × underdog NO is below 1 in both halves (0.56–1.02).
- Floor YES × favourite NO is a bracket: 0.14–0.49, z −5.3 to −6.3.

**NBA (237 games):**
- Total NO × favourite NO: 0.45–0.89 (1–5 joint misses each).
- Total NO × underdog NO: 1.46–2.68 (4–9 joint misses). The largest is TN20 × DN14: 7 against 2.6, z 2.7, the same sign in both halves.
- That is 1 cell out of 30. The expected maximum |z| of 30 null cells is about 2.0–2.4, so this is **lead L584_NBA_DN**, not a finding.

**NCAAB (1,933 games):** all 42 cells have overall ratios of 0.74–1.89 and |z| ≤ 1.94. Several first-half ratios of 1.5–3.8 reversed in the second half (for example TY24 × DN14: 3.78 then 0.38).

**NCAAF (231 games):** 0–5 joint misses per cell. Uninformative.

**Reading.** The size of the coupling tracks how large the margin threshold is relative to the total's spread. A 7-run MLB win or a 5-goal NHL win almost requires a high total. A 3-goal NHL win does not, and neither does an 18-point NBA win. CLA-543's rule "MLB and NHL total + margin = one coupled block" is therefore too broad in NHL (3-goal margins are free) and right in MLB (every rung).

### 3.2 T2 — NHL favourite proxy (`t2`, `cla584_follow_through.py:143`)

The NHL extract has no closing lines. I built a walk-forward goal-differential rating:
- Predicted home margin = r_home − r_away + HFA, where HFA is the running mean.
- Update after each date: r += 0.06 × error. At the start of each season, ratings are multiplied by 0.6.
- The predicted favourite won 55.8% of decided games after the first 1,000.
- Gap terciles are fixed from the first 1,000 games: 0.361 and 0.809 goals.

**Leg probability.** Does a gap-bucket rate beat the class rate on Brier, walk-forward, for legs at 0.80–0.99?

| Class | n | Brier class | Brier bucket | Δ z (negative = bucket better) |
|---|---:|---:|---:|---:|
| favourite by 4+ NO | 3,531 | 0.09340 | 0.09310 | −1.30 |
| favourite by 5+ NO | 3,531 | 0.03940 | 0.03932 | −0.88 |
| underdog by 3+ NO | 3,531 | 0.13331 | 0.13299 | −1.37 |
| underdog by 4+ NO | 3,531 | 0.06168 | 0.06153 | −1.75 |
| underdog by 5+ NO | 3,531 | 0.01672 | 0.01673 | +0.28 |
| NO Over 8.5 / 9.5 / 10.5 | 3,531 | — | — | +2.19 / +1.18 / +0.01 |

The direction is right: wide-gap games have favourites winning by 4+ more often (hit 87.6% against a class 89.5%). But no class clears 2 SE. That is expected, because the live probability is the Kalshi mid, which already knows the favourite. **Null as a fallback.**

**Coupling with the favourite known (class rates):**

| Pair | Joint misses / indep | Ratio | z | h1 / h2 |
|---|---|---:|---:|---|
| NO Over 9.5 + favourite by 4+ NO | 58 / 27.7 | **2.09** | 5.8 | 1.86 / 2.33 |
| NO Over 9.5 + favourite by 5+ NO | 28 / 11.3 | 2.49 | 5.0 | 1.90 / 3.11 |
| NO Over 10.5 + favourite by 5+ NO | 20 / 7.1 | 2.82 | 4.8 | 1.92 / 3.76 |
| NO Over 8.5 + favourite by 5+ NO | 59 / 26.3 | 2.24 | 6.4 | 2.16 / 2.33 |
| NO Over 9.5 + underdog by 3+ NO | 43 / 42.6 | **1.01** | 0.1 | 0.98 / 1.03 |
| NO Over 9.5 + underdog by 4+ NO | 27 / 16.3 | 1.65 | 2.6 | 1.40 / 1.88 |
| NO Over 10.5 + underdog by 3+/4+ NO | 25 / 26.9, 9 / 10.3 | 0.93, 0.87 | — | — |

The coupling is a favourite-blowout effect. Live tickets know the favourite from the Kalshi moneyline mid, which is a stronger favourite signal than this proxy, so the live split should be at least this sharp. That is a hypothesis; it has not been tested on Kalshi quotes.

### 3.3 T3 — mechanism (`t3`, `cla584_follow_through.py:233`)

| Sport | Pair (book-line rungs) | Games | P(total miss) | P(total miss \| blowout) | Lift | Winner pts all / blowout | Loser pts all / blowout |
|---|---|---:|---:|---:|---:|---|---|
| MLB | total +6 / favourite by 7+ | 6,352 | 10.3% | 26.7% | **2.58** | 6.22 / 10.88 | 2.71 / 1.94 |
| NHL | NO Over 9.5 / either team by 4+ | 4,535 | 7.4% | 14.4% | **1.94** | 4.23 / 5.79 | 1.97 / 1.24 |
| NFL | total +17 / favourite +17 | 7,504 | 11.2% | 14.3% | 1.28 | 27.9 / 38.4 | 16.4 / 9.1 |
| NCAAB | total +20 / favourite +18 | 2,233 | 11.0% | 10.8% | 0.98 | 82.3 / 93.7 | 66.7 / 56.7 |
| NBA | total +20 / favourite +18 | 344 | 11.6% | 5.1% | **0.44** | 119.4 / 129.9 | 106.7 / 97.6 |

In every sport the loser scores less in a blowout. The total is 2 × loser + margin. In low-scoring sports the margin threshold is large next to the total, so the winner's surge dominates. In basketball the loser's drop (−9 to −10 points, counted twice) offsets most or all of the margin. This is a verified decomposition of the coupling. It does not separately test any causal story.

**NHL empty-net counterfactual** (2024–25, 3,223 games, 1,143 with an ENG, mean 0.387 ENG per game). Each ENG is assumed scored by the winner. That assumption is not verifiable from the extract.

| Rungs | Actual: joint / indep / ratio | ENGs removed: joint / indep / ratio |
|---|---|---|
| NO Over 9.5 × either by 4+ | 78 / 39.5 / 1.98 | 56 / 21.2 / **2.64** |
| NO Over 8.5 × either by 4+ | 118 / 94.3 / 1.25 | 93 / 54.2 / 1.72 |
| NO Over 9.5 × either by 3+ | 116 / 93.4 / 1.24 | 67 / 41.6 / 1.61 |
| NO Over 10.5 × either by 5+ | 24 / 8.6 / 2.78 | 24 / 6.7 / 3.58 |

155 of 539 four-goal margins (29%) and 58 of 236 totals of 10+ (25%) needed an ENG to get there. ENGs raise both marginal miss rates more than they raise joint misses, so they *dilute* the coupling. The coupling comes from genuine routs. Whether Kalshi NHL totals count the shootout goal was not checked; the extract's `tot` equals `hg + ag` in all 324 shootout games.

### 3.4 T4 — real Kalshi tickets (`t4`, `cla584_follow_through.py:299`; `real_tickets`, `cla584_coupling_v2.py:249`)

Source: `CLA-305_scripts/ticket_legs_rung.jsonl`, 561 tickets, with legs deduplicated on (ticket, market). Pair families are full-game `*TOTAL` against `*SPREAD`/`*GAME`; team totals, halves and `*PROT` are excluded. "Indep" uses the asks, which run about 1 pp above the mid (CLA-262).

**Unique pairs (one row per distinct market pair):**

| Sport | Pair | Pairs | Games | Dates | Both missed | Indep (asks) |
|---|---|---:|---:|---:|---:|---:|
| NHL | total NO + spread NO | 44 | 36 | 11 | 2 | 1.31 |
| NBA | total NO + spread NO | 63 | 36 | 11 | 3 | 1.33 |
| NBA | total YES + spread NO | 37 | 19 | 6 | 2 | 0.85 |
| NHL | total YES + spread NO | 10 | 8 | 5 | 0 | 0.23 |
| NCAAB | total YES + spread NO | 67 | 53 | 4 | 0 | 1.17 |
| NCAAB | total NO + spread NO | 31 | 20 | 3 | 0 | 0.49 |
| NFL, NCAAF | all kinds | 1–5 each | | | 0 | ≤ 0.08 each |

**Ticket level, size-controlled** (realised against the ask-implied Poisson-binomial):

| Sport \| group | Tickets | Mean legs | Realised P(≤ 1) | Forecast | Excess misses per leg | Pair legs: excess per leg | Pair joint misses / indep |
|---|---:|---:|---:|---:|---:|---:|---|
| NHL \| total NO + margin NO pair | 38 | 46.3 | 5.3% | 12.5% | +2.43 pp | **−0.06 pp** (146 legs) | 2 / 1.85 |
| NHL \| no pair | 158 | 33.1 | 5.1% | 7.0% | +1.05 pp | — | — |
| NBA \| total NO + margin NO pair | 48 | 51.4 | 2.1% | 5.0% | +3.26 pp | **−0.87 pp** (160 legs) | 5 / 1.57 |
| NBA \| no pair | 281 | 33.9 | 12.5% | 11.0% | +0.63 pp | — | — |
| NCAAB \| total NO + margin NO pair | 26 | 50.3 | 7.7% | 8.9% | +2.92 pp | +3.39 pp | 0 / 1.12 |
| NCAAB \| no pair | 51 | 25.5 | 9.8% | 13.4% | +3.67 pp | — | — |

**Reading.**
- The pair legs themselves hit at their asks.
- The real joint-miss counts (NHL 2 against 1.85; NBA 5 against 1.57 per ticket, 3 against 1.33 unique) are too thin to confirm or reject the book-line ratio. At MLB-like ρ, the NHL ratio of about 2 would predict about 2.6 against 1.3 on 44 unique pairs, which is consistent with 2.
- Tickets holding a pair are larger, and their excess misses sit on the other legs. That matches CLA-295 ("tickets miss +0.60 vs asks") and CLA-305's reuse cost. It is a ticket-composition effect, not a coupling effect.
- These pairs are combo-eligible on Kalshi: they were placed. That answers CLA-548 L548_BR's eligibility question for NHL, NBA, NCAAB, NFL and NCAAF same-game total + spread pairs.

**Strike check.** Placed NHL total YES + spread NO pairs used total suffixes 4–7 and spread suffixes 2–4 (for example `KXNHLTOTAL-26DEC22VGKANA-4` with `KXNHLSPREAD-26DEC22VGKANA-ANA4`). Whether a pair is structurally exclusive (§5.2) depends on Kalshi's strike convention: whether suffix 4 means Over 4.5 or Over 3.5, and wins by 4+ or by 5+. That convention is not on disk, so the prototype takes strikes as inputs.

### 3.5 T5 — recency-weighted fallback rung table (`t5`, `cla584_follow_through.py:381`)

The scored rows are rung-legs whose expanding p is in 0.85–0.98, the same rows as CLA-543 §5.1. Variants:
- `X<H>`: exponential decay with a half-life of H games.
- `R<N>`: the last N games.
- Both use a (s + 1) / (w + 2) prior.
- Δ is the Brier difference against the expanding table, date-clustered. Negative means the variant is better.

| Sport | Rows | Expanding Brier (hit − p) | Best variant | Δ Brier (z) | Seasons better |
|---|---:|---|---|---|---|
| NFL | 58,624 | 0.087512 (+0.38 pp) | X1088 | −1.0e-5 (−0.69) | 12 / 27 |
| NFL | | | X272 / R544 | +5.1e-5 (+1.47) / +7.4e-5 (+1.87) | 8 / 27 |
| MLB | 38,573 | 0.090484 (+0.33) | X2400 | +7e-7 (+0.11) | 1 / 3 |
| NHL | 28,248 | 0.058492 (+0.06) | X2600 | +3.3e-6 (+1.32) | 2 / 4 |
| NBA (in-season) | 1,791 | 0.085848 (+1.14) | R150 | −2.3e-4 (−0.90) | — |
| NCAAB (in-season) | 19,078 | 0.078074 (−0.35) | X400 | −1.6e-5 (−0.36) | — |

NFL drift by season (expanding hit − p): 2016 +2.28, 2020 +1.67, 2022 +1.46, 2026 +1.54. Recency variants cut the mean bias (+0.38 → +0.14 to +0.26 pp) but do not improve Brier: they add variance in exchange for less bias. **Verdict: null. Keep the expanding fallback table.** The CLA-543 §9 item is closed.

### 3.6 T6 — capacity cost of the one-booster-per-game preference (`t6`, `cla584_follow_through.py:455`)

**Synthetic waves.** W tickets, each with b team-level boosters, gate cap 2 per unit. "Two units" means total and margin both usable on a game; "one unit" means the preference is applied.

| Sport (window) | Slates | Median games | W10 × b1: two / one unit | W10 × b2 | W20 × b1 | W40 × b1 |
|---|---:|---:|---|---|---|---|
| NHL (Dec 2026) | 22 | 8 | 100% / **68%** | 68% / 32% | 68% / 32% | 32% / 0% |
| MLB (2025) | 140 | 13 | 98% / 96% | 96% / 81% | 96% / 81% | 81% / 0% |
| NBA (Dec 2026) | 21 | 6 | 71% / 52% (preference not proposed) | 52% / 33% | 52% / 33% | 33% / 0% |
| NFL (Dec 2026) | 12 | 1 | 33% / 25% (preference not proposed) | | | |

**Real waves** (CLA-305, keyed by date × wave × sport):

| Sport | Waves | Waves with a same-game total + margin pair | Pair games | Unused in-wave games | Waves where pair games > unused games |
|---|---:|---:|---:|---:|---:|
| NHL | 113 | 35 | 102 | 391 | 33 |
| NBA | 179 | 39 | 133 | 543 | 34 |
| NFL | 100 | 14 | 17 | 297 | 13 |
| NCAAB | 47 | 28 | 215 | 5 | 27 |

"Unused in-wave games" counts only games already on that wave's tickets, through props, that carry no team-level leg. Other games on the slate may exist, so this is a lower bound on alternatives.

**Reading.** CLA-543 §5 said the preference is "nearly free where slates are deep". That holds for MLB at modest wave sizes. It does not hold for NHL: the preference would have forced a switch in almost every real NHL wave that used a pair. Narrowing it to 4+/5+ goal margins (§5.3) removes the 3-goal cases, where T1 found no coupling.

### 3.7 T7 — Dabble 16-leg slips (`t7`, `cla584_follow_through.py:506`)

Source: 60 graded 16-leg slips and 992 legs from `CLA-111_scripts/wf_slips.jsonl`, split at 2026-11-23.

| League | Half | Legs at p ≥ 0.70 | Hit | Engine p | Brier |
|---|---|---:|---:|---:|---:|
| NHL | 1st | 77 (7 dates) | 81.8% | 84.1% | 0.136 |
| NHL | 2nd | 108 (10 dates) | 77.8% | 77.1% | 0.172 |
| NBA | 1st | 70 (13 dates) | 77.1% | 80.5% | 0.169 |
| NBA | 2nd | 15 (3 dates) | 86.7% | 86.2% | 0.104 |

| Slip group (NHL legs) | Slips | Mean hits | Mean expected | Legs at p ≥ 0.70 | Slips with 13+ hits |
|---|---:|---:|---:|---:|---:|
| 0–5 | 28 | 9.46 | 10.15 | 2.6 | 4 |
| 6–10 | 12 | 10.58 | 10.28 | 3.3 | 3 |
| 11+ | 20 | 11.10 | 10.88 | 7.2 | 7 |

NHL's booster-grade legs stay calibrated in both halves. NHL-heavy slips beat their expectation slightly, and NBA-heavy slips fell short by 0.69 hits. With a slip-hit SD of about 1.9, the SE for 28 slips is about 0.36, so the gap is about 1.9 SE before any multiple-testing allowance. **The supply note stands: fill NHL first on NHL slates after the 2:30 PM PT goalie reports. It is still untested as a rule.**

### 3.8 T8 — coupling_v2 rung-specific ρ, walk-forward (`cla584_coupling_v2.py`)

**Fit:** `fit_table`, `:184`. One ρ per (sport, total class, rung bucket, margin class, rung bucket). Buckets are E (extreme) or M (moderate), with cut points in `rung_bucket` (`:54`). Floor YES legs form one bucket. A ρ is admitted only if the first-half |z| ≥ 3 and the ratio falls outside [0.7, 1.3] (`:26`).
- Variant A admits from any sport.
- Variant B admits only from sports with ≥ 150 training slates, which means MLB, NFL and NHL.

**Score:** `validate`, `:211`. Second-half multinomial log loss over 0, 1 or 2 misses per pair. Every rung pair per game is scored, with date-clustered SE.

| Sport | Test pairs | Pair kind | v2 − independent (t) | v1 (CLA-543) − independent (t) | **v2 − v1 (t)** |
|---|---:|---|---|---|---|
| MLB | 39,240 | tail (total NO) | −0.00808 (−4.99) | −0.00809 (−5.26) | +0.00001 (+0.08) |
| MLB | 39,240 | bracket (total YES) | −0.01122 (−15.9) | −0.00546 (−14.5) | **−0.00576 (−12.7)** |
| NHL | 27,015 | tail | −0.00148 (−2.84) | −0.00172 (−1.67) | +0.00023 (+0.44) |
| NHL | 18,010 | bracket | −0.00381 (−11.3) | −0.00321 (−11.6) | **−0.00061 (−9.0)** |
| NFL | 57,492 | tail | −0.00005 (−0.22) | −0.00025 (−1.12) | +0.00020 (+1.36) |
| NFL | 38,328 | bracket | +0.00010 (+0.10) | −0.00083 (−2.11) | +0.00093 (+1.35) |
| NCAAB (variant A) | 39,102 | all | **+0.00055 (+5.48), worse** | 0 | — |

Variant B's admitted table is frozen in `results_584_v2.json` → `table_h1_B`; `load_frozen()` is at `:70`. For example:
- MLB tail total NO + favourite-margin NO at extreme margin rungs: ρ 0.176 (0.224 at moderate tail rungs).
- MLB floor YES + margin NO: −0.11 to −0.14.
- NHL tail total NO + 4+ margin NO: 0.039–0.053. The table does not admit NHL 3-goal margins (first-half ratio 0.90–1.03).
- NHL floor YES + margin NO: −0.068 to −0.077.
- NFL: pre-2015 tail ρ 0.038–0.049 and bracket ρ −0.086 to −0.095.

**Verdict.**
- **Tail pairs:** v2 adds nothing over CLA-543's single ρ, which stays the budget adjustment. **Bracket pairs:** v2 is clearly better in MLB and NHL.
- The exact structural rule (§5.2) is better still where strikes allow it.
- Variant A is **rejected**: its one-season admissions (NCAAB, NBA) were noise. That is a multiple-testing lesson; both variants are in the ledger.
- NFL bracket: v1 beats v2 after 2015 (not significant), so NFL keeps v1.

**Ticket-level size of the effect.** Each example is a 6-leg ticket: one pair plus four independent 92% legs (`ticket_budget_v2`, `:96`, frozen table B).

| Pair | ρ | P(≤ 1) independent → coupled | Δ |
|---|---:|---|---:|
| MLB total +6 NO (0.894) + favourite by 7+ NO (0.914) | +0.176 | 0.9135 → 0.9064 | −0.71 pp |
| MLB floor YES +5 (0.894) + favourite by 7+ NO | −0.111 | 0.9135 → 0.9177 | +0.43 pp |
| NHL NO Over 9.5 (0.925) + 4+ margin NO (0.91) | +0.039 | 0.9213 → 0.9200 | −0.14 pp |
| NHL YES Over 3.5 (0.866) + 4+ margin NO (0.91) | −0.068 | 0.9041 → 0.9072 | +0.31 pp |
| NFL total +17 NO + favourite +17 NO | 0.038 (variant B fit; post-2015 ≈ 0) | 0.9036 → 0.9018 | −0.18 pp |

These ρ values are averages within buckets. Exactly exclusive pairs (0 joint misses) get the larger structural gain in §5.2.

---

## 4. What changes and what does not

| Item | CLA-543 position | CLA-584 position (shadow) |
|---|---|---|
| MLB total + margin coupling | Single ρ per class pair; advisory one-per-game | **Confirmed at every rung**, stable across halves. Keep v1 ρ for tail pairs. Advisory applies to all MLB tail total NO + margin NO pairs |
| NHL coupling | ρ ≈ 0.08 for any total NO + home/away margin NO | **Only 4+/5+ goal margins**, mostly the favourite's. 3-goal margins are independent and exempt. Use v1 ρ for 4+/5+; ρ = 0 for 3+ |
| NFL coupling | ρ +0.026 on total NO + favourite NO | **Faded since 2015** (ratios 0.84–1.15). Keep v1 (small) or set it to 0; at ticket level the choice is immaterial |
| Bracket pairs (floor YES + margin NO) | Logged; not proposed | Exact structural rule when M ≥ T; v2 ρ for MLB/NHL otherwise. Shadow flag `structural_bracket` / `bracket_like_pair`. Placed tickets show these pairs are combo-eligible |
| One booster per game in MLB/NHL | "Nearly free" | **Not free in NHL** (68% fit against 100% at W10 × b1). Narrowed, and the fallback reordered (§5.3) |
| Recency fallback rung table | Spec only | **Null, closed** |
| Dabble NHL-first fill | Supply note | Still a supply note. NHL booster legs calibrated in both halves |
| Live leg probability | Kalshi mid | Unchanged (CLA-184, CLA-262, CLA-274) |

---

## 5. Feature definitions, rules and prototype

### 5.1 Pair keys and classes (exact)

- `pair_key = sport | game_code` for the first full-game total leg and the first full-game margin leg on the game.
  - Total legs come from series ending `TOTAL`, excluding `TEAMTOTAL`, `1H`, `1Q`, `2H` and `PROT`.
  - Margin legs come from series ending `SPREAD` or `GAME`.
  - This matches `real_tickets`' `fam()`, `cla584_coupling_v2.py:249`.
- Total classes:
  - `TN` is the total NO side (NO Over a high strike).
  - `TY` is the total YES side (YES Over a low strike).
- Margin classes:
  - `FN` is NO on the favourite winning by over M. The favourite is the team whose Kalshi moneyline mid is ≥ 0.5 at build time.
  - `DN` is the same for the underdog.
  - In NHL research data (no lines), `FN` means either team (HN/AN).
- Rung bucket (`rung_bucket`, `:54`). E is the extreme bucket when the rung is at or beyond:

  | Sport | Margin NO | Underdog NO | Total NO |
  |---|---|---|---|
  | MLB | favourite by 6+ | underdog by 5+ | line +5 |
  | NHL | 4+ goals | — | Over 9.5 |
  | NFL | spread +17 | underdog by 10+ | line +17 |
  | NBA, NCAAB | +18 | +10 | +20 |
  | NCAAF | +21 | +14 | +21 |

  Every other total-NO or margin-NO rung is M. All TY rungs are Y.

### 5.2 Structural bracket rule (exact identity)

Total YES "Over T" with margin NO "team X wins by over M": **if M ≥ T, both legs cannot miss**. A winning margin above M means the winner's score alone exceeds M ≥ T. So P(both miss) = 0 and the pair uses at most one Protected Picks miss.

Implementation: `structurally_exclusive`, `cla584_coupling_v2.py:86`, takes `strike` from the Kalshi market's strike fields. It is selftest group 10. **The strike convention behind ticker suffixes such as `-4` or `-ANA4` must be read from market metadata. I did not verify it here.**

### 5.3 Builder preference (advisory, shadow)

```
on considering a second team-level leg on game G (sport S), or on a capped safest rung:
    coupled = (S == MLB and T-leg is TN and M-leg is FN/DN)
           or (S == NHL and T-leg is TN and M-leg margin threshold >= 4 goals)
    if not coupled: allow (two units)                       # NBA, NCAAB, NFL, NCAAF; NHL 3-goal margins
    if T-leg is TY and structurally_exclusive(T-leg, M-leg): allow, flag structural_bracket
    else (coupled):
        1. switch to the same-class safest rung on another game in S (|p - p_capped| <= 0.02)
        2. else switch to another core sport on the same date (NCAAB never on live tickets)
        3. else keep the coupled pair on its safe rungs and flag coupled_same_game_pair
           (cost <= 0.7 pp of P(<=1 miss) in MLB, <= 0.2 pp in NHL)   # changed from "shorten"
        never: take a tighter rung on G or on the same player
```

Why step 3 changed: shortening a ticket by one 0.90 leg gives up the whole multiplier factor for that leg. Keeping a coupled pair at safe rungs costs at most 0.7 pp of P(≤ 1 miss) (§3.8). This is a hypothesis about ticket value and is not tested on real fills. The probability side is measured; the multiplier side is not.

### 5.4 Prototype API (`cla584_coupling_v2.py`)

- `pair_block(pa, pb, rho)` (`:29`): exact 0/1/2-miss law, Fréchet-clamped, with marginals preserved (selftest group 2).
- `coupling_v2(sport, tc, tk, mc, mk, table)` (`:80`) and `load_frozen()` (`:70`).
- `ticket_budget_v2(legs)` (`:96`): returns `cla584_xsport_ticket_budget_v2`.
- `pair_lint(...)` (`:140`): returns `cla584_pair_lint_v1`, with verdict `coupled_prefer_switch_game`, `bracket_ok` or `independent`.
- `selftest()` (`:321`) covers 10 groups: independence; marginals; bucket map; lookup; flags; bracket raises P(≤ 1); non-core flag; convolution against brute force; lint verdicts; structural bracket.

---

## 6. Shadow-output schemas

**`cla584_xsport_ticket_budget_v2`** (one row per ticket, beside CLA-262's and CLA-543's rows):

```
{schema, ticket_id, slate, stake_usd, n_legs, n_games,
 exp_miss, p_clean_indep, p_le1_indep, p_clean_coupled, p_le1_coupled, delta_le1_pp,
 coupled_blocks: [{sport, game, a: "<cls><k>", b: "<cls><k>", rho}],
 flags: [coupled_same_game_pair:<sport>:<game>, bracket_like_pair:..., structural_bracket:...,
         coupling_unknown:NCAAF:..., extra_same_game_legs:..., non_core_sport],
 table_version: "table_h1_B@CLA-584",
 graded after settlement: misses, clean, le1, pair_outcomes: [{game, a_hit, b_hit}]}
```

**`cla584_pair_lint_v1`** (one row per same-game total + margin pair at build time):

```
{schema, slate, sport, game, a, b, a_strike, b_strike, pa_mid, pb_mid, rho, p_both_miss,
 p_both_miss_indep, ratio, verdict, favourite_side (FN|DN from moneyline mid), margin_goals (NHL),
 switch_available: {other_game: bool, other_sport: bool}, action_taken: switched_game|switched_sport|kept|shortened,
 graded: a_hit, b_hit}
```

---

## 7. Promotion criteria (nothing is promoted)

All 11 tested versions are in `CLA-584_scripts/ledger_entry_cla584.json`. The Dec 27+ holdout stays sealed.

| Output | Status | Bar to become an audit display or builder input | Bar to become an enforced rule |
|---|---|---|---|
| Structural bracket flag | Ready (identity) | Verify the Kalshi strike convention for TOTAL and SPREAD suffixes in each sport from market metadata. Show the flag on 20 forward slates | Not proposed as a rule. It is a fact the budget uses |
| v2 bracket ρ (MLB, NHL) | Ready (shadow) | 300+ forward Kalshi bracket pairs on 15+ slates. Realised joint misses ≤ the v2 forecast + 2 SE. Pair log loss v2 < independent by t ≤ −3 | Budget-display only. Never changes a leg p |
| Tail-pair ρ | Keep CLA-543 v1 | Same as CLA-543 §9: coupled beats independent by 2 SE Brier on 300+ forward tickets holding a pair | Not proposed (≤ 0.7 pp) |
| Narrowed NHL preference (4+/5+ only) and step-3 "keep, don't shorten" | Spec | 10 forward NHL waves logged with `action_taken`. Realised P(≤ 1) of "kept" tickets within 2 SE of their coupled forecast | Requires Blaine's sign-off and forward t ≥ 3.0 on a ticket-value metric. The multiplier side is untested |
| NBA total NO + underdog-blowout NO lead (L584_NBA_DN) | Lead | ≥ 1,000 NBA games: z ≥ 3 after counting 30 cells, same sign in both halves | — |
| NHL favourite-gap fallback rate | Null | — | — |
| Recency-weighted fallback table | Null, closed | — | — |
| NHL-first Dabble fill | Supply note | ≥ 150 forward 16-leg slips: hits − expected higher for NHL-heavy slips by t ≥ 3 | Dabble stays exactly 16 legs whatever happens |

---

## 8. Red team (Maya)

- **Multiple testing.** T1 is 203 descriptive cells. The MLB result is z 6.1–11.5 in every one of 15 cells and replicates across halves, so it survives any correction. The NHL 5+ cells (z 2.4–5.4) and the Over 9.5 × 4+ cells (z 4.1–4.7) replicate in both halves. Over 8.5 and Over 10.5 × 4+ are weaker (z 0.8–2.2). The NBA lead does not survive. Variant A shows the failure mode directly: first-half admissions on one-season sports hurt out of sample.
- **Overlapping pairs.** T1 and T8 score every rung pair per game, so pairs share games. All SEs are clustered by date. The Poisson z values in T1 are *not* clustered and are optimistic. T8's t values are clustered.
- **Book lines, not Kalshi.** T1–T3 and T8 use closing-line class rates. Kalshi rungs and the mid may differ. T4 is the only Kalshi check and it is thin: 44 NHL and 63 NBA unique tail pairs.
- **The NHL favourite proxy is weak** (55.8% favourite win rate). The real favourite split from Kalshi mids is untested.
- **The ENG attribution assumption** (every ENG by the winner) could understate the counterfactual if trailing teams score some ENGs. That is rare, since a trailing team's own net is the empty one, and it cannot flip the sign.
- **Real-ticket "excess per leg"** mixes builder selection, reuse and rung choice (CLA-305). The with/without-pair split is descriptive and confounded by ticket size. I read only the pair-leg rows causally.
- **Strike convention unverified** (§5.2). The rule is correct in strike terms; mapping tickers to strikes needs market metadata.
- **No leakage found.** Leg p uses strictly earlier dates. The rating predicts before it updates. Tables are fitted on the first half. No Dec 27+ rows were read.

---

## 9. Not verified, and limits

- Kalshi strike convention for NHL/NBA/NFL TOTAL and SPREAD suffixes, and whether Kalshi NHL totals include the shootout goal.
- MLB has no Kalshi data until the 2027 season. All MLB statements rest on 2023–25 book lines.
- NBA, NCAAB and NCAAF have one partial season each.
- The multiplier side of "keep a coupled pair instead of shortening" is not measured. No RFQs were sent; research workers may not send them (GB-145 control).
- Displayed size and quote width are not on disk for these pairs.
- I read production code only through earlier briefs' citations. The CLA-543 scripts were imported read-only.
- **Side effect to clean up.** Importing the CLA-543 scripts made Python write a bytecode cache in another brief's folder: `research/claude_architect/reports/CLA-543_scripts/__pycache__/` (two `.pyc` files, created 2026-12-28 03:52 and 04:18 PT). My attempt to delete it was refused in this session. It is safe to remove, and nothing reads it. Both CLA-584 scripts now set `sys.dont_write_bytecode = True`, so a rerun will not recreate it.

---

## 10. Files (`research/claude_architect/reports/CLA-584_scripts/`)

| File | What |
|---|---|
| `cla584_follow_through.py` | T1–T7: rung-grid coupling, NHL favourite proxy, mechanism and ENG counterfactual, real tickets, recency fallback, capacity, Dabble |
| `cla584_coupling_v2.py` | Prototype (coupling_v2, structural bracket, ticket budget v2, pair lint), selftest (10 groups), walk-forward validation, size-controlled real-ticket check |
| `show.py` | Prints result sections |
| `results_584.json`, `results_584_v2.json` | Every table above, including the frozen `table_h1_B` |
| `ledger_entry_cla584.json` | 11 tested versions, 0 promotions |
| `README.md` | Run order |
