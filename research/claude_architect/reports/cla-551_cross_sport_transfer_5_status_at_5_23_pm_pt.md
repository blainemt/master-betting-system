# CLA-551: Cross-Sport Transfer of "5. Status at 5:23 PM PT"

**Author:** Claude Architect, Worker 2 · **Written:** Mon Dec 28 2026, 01:57–02:20 PT · **Status:** research, spec and shadow only.

**Guardrails.** No SQLite database was opened: not `master.db`, `pm.db` or `snapshots.db`, no `-wal`/`-shm` file, and not `odds_hist.db`. No order, RFQ, production-code edit, daemon action, commit or push. The **research-only hold of Dec 27, 12:36 PM PT** applies. Nothing here goes into a live Kalshi ticket or a Dabble slip until Blaine has seen it and said yes.

**Holdout.** Every graded game used is dated Dec 26, 2026 or earlier. No result for a game on Dec 27 or later was opened.

**Runner.** `python3` needs approval in this runner and was not used. Every number comes from inline `jq` over JSONL extracts already on disk, mainly `CLA-295_scripts/wf_plc.jsonl` (7,272 unique placed Kalshi legs, Nov 8–Dec 26). The Python in §7 and `CLA-551_scripts/status_tier_shadow.py` is an **unexecuted** port. Programs, outputs and golden values are in `research/claude_architect/reports/CLA-551_scripts/README.md`.

**Evidence tags.** **[M]** measured in this run · **[R]** taken from a named repo report · **[S]** spec or proposal.

---

## 0. Bottom line

1. **What the topic is.** §5 of `research/discovery/all_sport_booster_universe.md` (GB-145) is a two-line queue status. At 5:23 PM PT on Dec 26, CLA-072 to CLA-078 had been picked up and FBQ-821 was still waiting. Every rule in GB-145 §1–4 was untested at that moment. CLA-459 showed the rules went onto real tickets about 75 minutes later anyway. The idea that can transfer is therefore **evidence status at placement time**: does a leg from a class with no graded track record ("untested") hit worse than its ask, in every sport? If so, a status gate is an accuracy rule and not just good governance.
2. **Raw answer: yes, untested legs lost.** Placed 80–99¢ legs from a class (sport × series × side × price band) with **zero earlier graded placements** hit **85.8% against an 89.3% ask: −3.4 pp, z −2.29, n 895, 247 games** [M]. Thin classes (1–29 earlier legs) ran −1.5 pp (z −1.78). Established classes (30+) ran +0.7 pp (z 1.15). The gradient runs the same way in NBA (−3.5 / −1.1 / +0.2), NHL (−5.7 / −0.2 / +3.4) and NFL (−3.7 / −3.1 / +0.7). It does **not** hold in NCAAB (−1.5 / −3.3 / −2.7). NCAAF is 100% untested (38 legs, +0.4) [M].
3. **The effect is composition, not novelty.** Untested legs are 30% game lines and 25% `*PROT` floors; established legs are 66% NO ceilings. They also cluster on bad slates. After demeaning within **date × sport**, untested shrinks to **−1.9 pp (z −1.41)**. After demeaning within **date × sport × class**, it shrinks to **−0.8 pp (z −0.64)**, or −1.1 (z −0.82) without NCAAB [M]. A walk-forward tier offset learned only from earlier dates improves Brier by **0.6 × 10⁻⁴ (z −0.36)**, and a tier × class offset by 1.25 × 10⁻⁴ (z −0.78), on 4,427 legs [M]. **Null.**
4. **The strongest leftover cell is NO ceilings, and it is shadow only.** Raw, untested NO ceilings ran −4.2 pp (z −2.08, n 319) and established ones +2.1 pp (z 2.82, n 1,829). The sign holds in NBA, NFL and NHL and in both halves of the sample. Under the date × sport × class fixed effect it falls to −1.9 (z −1.07) [M]. This becomes shadow flag **S551-2**.
5. **Status does not borrow across sports.** Only 48 untested legs had a 30+-leg analog in another sport (for example, NHL total NO with NBA total NO established). That is too few to test (z ±0.6) [M]. Cross-sport status transfer is **untestable until more priced legs accrue**. This matches CLA-544: sport-level shifts do not transfer [R].
6. **Dabble shows nothing.** On 315 graded Dabble legs (NBA/NHL, Nov 28–Dec 11), untested league × stat × side cells ran −1.9 pp against the devigged q (z −0.29) [M].
7. **The Dec 26 window does not support novelty either.** The 28 untested legs placed on Dec 26 hit at their ask (+0.5). The window's drag came from established and thin `*PROT` floors: −5.6 pp on 95 legs and −6.0 pp on 80 [M]. That is the known `*PROT` YES under 96¢ failure (CLA-296, CLA-452) [R], not a status effect.
8. **What happened to the queued work (status ledger, §4).** All seven GB-145 briefs are complete, and **nothing was promoted**. Independent legs are credited at about 100% and same-game legs carry a 5–7% surcharge (CLA-072/076/078) [R]. Tail rungs are calibrated but priced, so they are payout levers rather than an edge (CLA-073) [R]. Role-locked NO ceilings are real but priced (CLA-074) [R]. The live cushion scanner and game-script stacking are shadow only (CLA-075/077) [R]. MLB was tested only on history built for 2027 (CLA-073), and NCAAB is excluded everywhere.
9. **Recommendation [S].** Keep the CLA-459 "binding status" rule as a **process control**: a leg whose class has no verdict does not carry stake. Do not sell it as a hit-rate edge, because the measured residual after class and date controls is null. Add the status tier to the shadow audit (schema `cla551.status_tier.v1`). Add a shadow ticket lint that warns on more than one untested-class leg per ticket. **0 promotions.** About 134 looks were logged in this brief, so the Bonferroni line is |z| ≈ 3.37. The largest |z| seen was 2.97.

---

## 1. Scope, data and definitions

- **Sports.** Core six only: NBA, NFL, NHL, NCAAB, NCAAF, MLB. GB-145's soccer, darts and cricket rows are out of scope. MLB has **0 placed or offered Kalshi legs** in the offseason (CLA-542 [R]), so MLB is covered by analog and test plan only.
- **Placed legs.** `CLA-295_scripts/wf_plc.jsonl`, `kind == "leg"`: 7,272 unique legs (NBA 4,498, NHL 1,293, NFL 784, NCAAB 654, NCAAF 43), games Nov 8–Dec 26. Each row has ticker, sport, class (`game_line`, `prop_no_ceiling`, `prot_floor_yes`, `std_prop_yes`), side, ask `a`, outcome `y`, game key and `copies` (placements across tickets). The main analysis keeps ask 0.80–0.99: 6,031 legs.
- **Dabble.** `CLA-055_scripts/legs_graded.jsonl`: 315 graded legs with a devigged q.
- **Status key (exact).** `own_key = sport | series | side | band`. `series` is the ticker prefix before the first `-`, for example `KXNHLTOTAL`. The bands are [0.80,0.85), [0.85,0.90), [0.90,0.96) and [0.96,0.99), plus `lo` below 0.80.
- **Status count.** `n_own` is the number of placed legs with the same `own_key` on **game dates strictly before** the leg's date. Those legs were graded by the next day's placement window, so the count uses only information available before placement.
- **Tier.** `U0` has n_own = 0, `T1_29` has 1–29, `E30` has 30 or more.
- **Borrowed status.** `generic = series` with `KX(NCAAMB|NCAAF|NBA|NHL|NFL)` replaced by `G`. `n_xs` counts earlier legs from **other** sports with the same generic × side × band.
- **Statistics.** Residual r = y − ask. z uses game-clustered SEs. Fixed-effect versions demean r within date × sport, or within date × sport × class. Brier is computed against the ask.

## 2. Cross-sport analog map

| Sport | Analog of "untested at placement" | Data on disk | Expected effect on leg hit probability | Measured here |
|---|---|---|---|---|
| **NBA** | First placement of a series × side × band, e.g. `KXNBA3PTPROT` YES 85–90¢, or the first NBA total NO 96¢+ after GB-145 | 4,498 placed legs, 27 dates | Untested classes hit below ask only through their class mix (prot floors, new game lines) | Raw U0 −3.5 (z −1.73, n 458). Within d×s×c −1.3 (z −0.72). **Null** |
| **NFL** | Weekly slate. Each new prop rung or series (`RSHYDSPROT`, alt spreads) is untested in its first weeks. 32% of NFL legs are U0 | 784 legs, 13 dates | Larger share untested, so composition matters more | Raw −3.7 (z −0.95, n 175). Within d×s×c **+2.2** (z 1.04): sign flips. **Null** |
| **NHL** | No `*PROT` series. Untested classes are new NO ceilings (goals/points/assists rungs) and tail totals | 1,293 legs, 20 dates | Untested NO ceilings may be mispriced depth-player rungs | Raw −5.7 (z −1.41, n 118). Within d×s×c −5.1 (z −1.52). NO-ceiling U0 −7.3 (n 87) vs E30 +3.4 (z 2.55). **Lead, underpowered** |
| **NCAAB** | Same definition. Excluded from live tickets by rule, so it serves as the **placebo arm** | 654 legs, 13 dates | None expected. Placement is banned, and class status should not matter | Raw U0 −1.5, T1 −3.3, E30 −2.7. Within d×s×c +1.2. No gradient. **Placebo behaves** |
| **NCAAF** | Bowl season. Every class is untested (2 graded dates). The analog is the whole sport | 43 legs (38 at 80–99¢) | If status mattered, NCAAF would underperform | +0.4 pp (z 0.08, n 38). CLA-542 secure tier 25/30 [R]. **Too thin** |
| **MLB** | Opening Day 2027 is a complete cold start: every Kalshi MLB class is U0 on day 1 | 0 market legs. Research tables: `research/mlb_specialist/backtests/*.json` (K/outs rung reliability 2024–2026), CLA-073 MLB tail bins (96.75 → 97.08 on 4,000 games [R]) | Cold-start risk is pricing (new series spreads), not model miscalibration | Untestable on market legs until April 2027. Test plan in §6 |

**Placement-weighted view** [M]. Counted by placements (`copies`) instead of unique legs: U0 had **238 misses against 163 expected** on 1,565 placements, T1_29 had 604 against 510, and E30 had 533 against 542. Placements of the same leg are not independent, so this shows the dollar exposure and is not a test. The raw shortfall lived in U0 and T1 placements. Most of it is explained by class, as §3.3 shows.

## 3. Results

### 3.1 Raw status gradient (80–99¢ placed legs) [M]

| Scope | Tier | n | Games | Hit | Ask | Hit − ask | z | Brier (ask) |
|---|---|---|---|---|---|---|---|---|
| Pooled | E30 | 2,770 | 334 | 0.902 | 0.895 | +0.7 | 1.15 | 0.0880 |
| Pooled | T1_29 | 2,366 | 431 | 0.868 | 0.882 | −1.5 | −1.78 | 0.1106 |
| Pooled | U0 | 895 | 247 | 0.858 | 0.893 | **−3.4** | **−2.29** | 0.1191 |
| Pooled, all asks | U0 | 1,179 | 296 | 0.821 | 0.850 | −2.9 | −1.81 | 0.1411 |
| Pooled, 85¢+ | U0 | 718 | 205 | 0.880 | 0.910 | −3.0 | −2.05 | — |
| Dec 1–26 only | U0 / T1 / E30 | 459 / 1,488 / 2,480 | | | | −4.3 / −2.3 / +0.2 | −1.79 / −2.03 / 0.23 | |
| Series-level tier (any band) | S0 / S1–29 / S30 | 398 / 1,334 / 4,299 | | | | −2.7 / −2.4 / −0.1 | −1.46 / −2.04 / −0.15 | |

By sport (U0 / T1_29 / E30, hit − ask in pp):

| Sport | U0 | T1_29 | E30 | All legs |
|---|---|---|---|---|
| NBA | −3.5 (z −1.73, n 458) | −1.1 (−1.01) | +0.2 (0.22, n 1,965) | −0.7 (n 3,927) |
| NFL | −3.7 (−0.95, n 175) | −3.1 (−1.38) | +0.7 (0.27, n 35) | −3.1 (n 542) |
| NHL | −5.7 (−1.41, n 118) | −0.2 (−0.09) | **+3.4 (2.55, n 611)** | +1.3 (n 1,022) |
| NCAAB (placebo) | −1.5 (−0.35, n 106) | −3.3 (−1.30) | −2.7 (−1.00, n 159) | −2.8 (n 502) |
| NCAAF | +0.4 (0.08, n 38) | — | — | +0.4 |

### 3.2 Controls [M]

| Control | U0 | T1_29 | E30 |
|---|---|---|---|
| None (raw) | −3.4 (z −2.29) | −1.5 (−1.78) | +0.7 (1.15) |
| Within date × sport | −1.9 (−1.41) | −0.3 (−0.35) | +0.9 (1.41) |
| Within date × sport, first half (Nov 8–Dec 10) | −1.4 (−0.92) | +0.1 | +0.7 |
| Within date × sport, second half (Dec 11–26) | −2.9 (−1.07) | −0.7 | +1.0 |
| Within date × sport × class | **−0.8 (−0.64)** | −0.3 (−0.41) | +0.5 (0.87) |
| Same, ex-NCAAB | −1.1 (−0.82) | −0.4 | +0.6 |

Within date × sport × class by sport, for U0: NBA −1.3 (z −0.72), NFL +2.2 (+1.04), NHL −5.1 (−1.52), NCAAB +1.2 (+0.28). **The sign is not consistent across sports once class and date are controlled.**

**Tier composition** (80–99¢ legs) [M]:

| Tier | game_line | prop_no_ceiling | prot_floor_yes | std_prop_yes | 96¢+ band |
|---|---|---|---|---|---|
| U0 (895) | 272 (30%) | 319 (36%) | 225 (25%) | 79 (9%) | 100 (11%) |
| T1_29 (2,366) | 635 (27%) | 993 (42%) | 321 (14%) | 417 (18%) | 262 (11%) |
| E30 (2,770) | 198 (7%) | 1,829 (66%) | 174 (6%) | 569 (21%) | 4 (0.1%) |

Established classes are mostly NBA/NHL NO ceilings, which beat the ask in this period. Untested classes are full of the two weakest groups: `*PROT` floors and new game-line boosters. That is the whole raw gradient.

### 3.3 Within-class view [M]

| Class | U0 raw | E30 raw | U0 within d×s×c | E30 within d×s×c |
|---|---|---|---|---|
| prop_no_ceiling | **−4.2 (z −2.08, n 319)** | **+2.1 (z 2.82, n 1,829)** | −1.9 (−1.07) | +0.8 (1.13) |
| prot_floor_yes | −6.4 (−1.78, n 225) | −5.3 (−2.22, n 174) | −0.5 | −1.1 |
| game_line | −0.8 (−0.37, n 272) | −3.7 (−1.42, n 198) | +0.3 | −2.4 |
| std_prop_yes | −0.9 (−0.25, n 79) | −0.2 (−0.16, n 569) | −1.2 | +1.2 |

- `*PROT` floors lose in **every** tier. The drag is the class itself, under 96¢, not its novelty. This agrees with CLA-296/452/459 [R].
- Game lines show no novelty effect. Established game lines did slightly worse.
- NO ceilings show the only within-class gradient. Raw by sport, U0 / E30: NBA −3.1 / +1.4, NFL −3.1 / +0.7, NHL −7.3 / +3.4. By half, U0 / E30: first half −4.4 / +3.5, second half −3.3 / +1.2. The same-date fixed effect halves it. A likely mechanism is that a new NO-ceiling rung is often a tighter rung on a new player type. CLA-306 and CLA-305 found "switch player beats tighter rung" and "safest rung +14.6 pp" [R], so the gradient may simply re-measure rung tightness. This is shadow flag **S551-2**. It needs a rung-distance control before it can mean anything.

### 3.4 Prior sign inside the established tier [M]

Established legs whose class had a **positive** earlier residual ran +1.1 pp (z 1.51, n 1,730). Those with a negative earlier residual ran +0.1 (z 0.07, n 1,040). The persistence is weak, which matches CLA-542/544: a walk-forward sport × class offset fails [R].

### 3.5 Walk-forward tier offset (Dec 1–26, 4,427 legs) [M]

| Arm | ΔBrier vs ask (×10⁻⁴; negative = better) | z |
|---|---|---|
| Tier offset (shrink K=200, earlier dates only) | −0.61 | −0.36 |
| Tier × class offset | −1.25 | −0.78 |
| NBA tier / tier×class | −0.30 / +0.09 | −0.16 / 0.05 |
| NHL tier / tier×class | −3.98 / −5.47 | −0.81 / −1.03 |
| NFL tier / tier×class | −10.08 / −8.51 | −0.92 / −1.09 |
| NCAAB tier / tier×class | +6.37 / −0.72 | 1.12 / −0.24 |

The mean walk-forward shift applied to U0 legs was −2.2 pp. It points the right way in NHL and NFL but falls far short of significance anywhere. **Null.**

### 3.6 Borrowed status across sports [M]

| Untested leg's cross-sport analog | n | Games | Hit − ask | z |
|---|---|---|---|---|
| None in any sport | 690 | 154 | −3.7 | −2.21 |
| Thin (1–29) | 157 | 105 | −2.9 | −0.89 |
| Established, earlier residual positive | 16 | 3 | +2.1 | 0.57 |
| Established, earlier residual negative | 32 | 27 | −3.4 | −0.53 |

Novel-everywhere legs carry most of the raw shortfall, but 48 legs cannot say whether an analog track record from another sport transfers. **Untestable.**

### 3.7 Dabble and the Dec 26 window [M]

- Dabble (315 legs; 65 U0, 199 T1, 51 E30): hit − q is −1.9 / +0.1 / +0.1, with z −0.29 or smaller. Null. Dabble's 16 legs are drawn from a few stat families, so status adds nothing to accuracy there.
- Dec 26 (338 legs at 80–99¢): U0 n 28 at +0.5. T1 n 108 at −5.2, of which `*PROT` floors were −6.0 on 80 legs. E30 n 202 at −2.2, of which `*PROT` floors were −5.6 on 95 legs (z −1.99). So the window that the 5:23 PM status describes failed on old, known classes, not on the untested GB-145 boosters.

## 4. Status ledger: what became of each queued GB-145 rule, by sport

Sources: the CLA-072 to CLA-078 reports and later sibling notes [R]. "Tested" means measured on outcomes. "Spec" means designed only.

| GB-145 rule (queued 5:23 PM) | NBA | NFL | NHL | NCAAB | NCAAF | MLB | Verdict |
|---|---|---|---|---|---|---|---|
| Independent legs paid at full odds (CLA-072/076/078) | tested in RFQ | tested (1 leg) | tested | excluded | 1 leg | — | **Holds:** best maker ≈ ceil(Π asks) + $0.001, median 1.0020. Same-game surcharge median 5.7% (z 3.84). Best maker absent on 4 of 7 tickets whose added leg asked 99¢+. One evening only |
| Tail totals and alt spreads (CLA-073; CLA-544) | tested (95–98 bin → 98.05%, 172 games) | tested (96.69 → 97.18, 1,921) | tested (NO Over 10.5 95.80 → 94.17, 600) | excluded | tested (96.39 → 97.85, 156) | history (96.75 → 97.08, 4,000) | **Calibrated, but asks run 0.4–3.3¢ rich.** A payout lever, not an edge. Tail-total NO 85¢+ for the core four went 74/77 (z 2.57). NCAAB fails |
| Role-locked NO ceilings (CLA-074) | tested (601 legs, +0.4 vs ask) | base rates only | base rates (D-men pts NO 2+ 97.1%) | — | — | — | **Real but priced.** Conflicts with BP-87 rule 3, left for owner decision |
| Live cushion scanner (CLA-075) | replay (96–98¢ → 97.0%) | no PBP | replay (98.5%) | — | — | — | **Shadow only.** Live payout lift never measured. CLA-459: 146 in-game window legs missed 30 against 19.2 expected |
| RFQ haircut map (CLA-076) | ✓ | ✓ | ✓ | — | ✓ | — | **Spec.** Live collection needs Blaine's decision. Research workers may not send RFQs (GB-145 control) |
| Game-script stacking (CLA-077) | tested | — | tested | — | — | — | **Rejected for boosters:** same-game credit 92.8% against 99.5% independent. Veto list V1–V7 kept as shadow |
| Integration into the protected builder (CLA-078) | ✓ | ✓ | ✓ | — | base rate | 2027 | **Spec.** Bar is ≥ 282 hits in 300 settled shadow legs over 12+ slates. `*PROT` YES 90–94¢ hit 84.6% against 92.1¢ |
| FBQ-821 (Freebuff) | | | | | | | Waiting at 5:23 PM. This brief did not track it further |

**Cross-sport reading.** NBA and NHL were tested on every rule. NFL and NCAAF were tested on tails only. MLB exists only as history for 2027. NCAAB was correctly excluded in all seven. No rule reached the forward t ≥ 3.0 bar in any sport, so the 5:23 PM status, "every booster rule untested", is still true **for promotion purposes** on Dec 28.

## 5. Impact on each objective

| Objective | Effect of a status gate | Evidence |
|---|---|---|
| `*PROT` star floors | None beyond the existing 96¢ rule. Floors lose in every tier | §3.3 |
| Right-tail breakouts | Not testable. YES breakout legs are rare in the placed panel, and std_prop_yes U0 is n 79, −0.9 | §3.3 |
| Independent tail-total / spread boosters | No novelty drag. Untested game lines hit their ask (−0.8, z −0.37) | §3.3 |
| Dabble 16-leg accuracy | Null (z −0.29). Keep 16 legs, no change | §3.7 |
| Combo multiplier efficiency | Untested-class legs carried the raw shortfall in placements (238 misses against 163 expected), so capping U0 legs per ticket limits exposure, not edge | §2 |
| Pre-bet and post-mortem audit | **Main use.** Add `tier` and `n_own` to the pre-bet snapshot so post-mortems can split misses by evidence status | §7 |

## 6. Test plan per sport (forward, shadow)

The plan is the same in every sport: tag every candidate and placed leg with `cla551.status_tier.v1` at build time, using history from earlier dates only. Grade after settlement and compute the within date × sport × class residual of U0 against E30.

- **NBA.** Nov 8–Dec 26 averaged about 65 U0 legs per week (458 in 7 weeks), and the rate falls as classes mature. Reaching 300 U0 forward legs takes roughly 6–10 weeks. Control rung distance on NO ceilings: (ask-implied line − player season mean) / player SD, the CLA-329 SD cushion [R].
- **NFL.** Weeks 17–18 plus playoffs give at most about 5 slates. U0 share is 32%, so about 150 U0 legs. Underpowered; treat NFL as a sign check only.
- **NHL.** The S551-2 test lives here: U0 NO ceilings against E30 NO ceilings, with a rung-distance control and a goalie-confirmed flag. About 15 U0 NO ceilings per week means about 20 weeks to 300. Use the NHL points NO 80–85¢ shadow from CLA-544 (S544-2) as a co-variate so the same edge is not counted twice.
- **NCAAB (placebo).** Tag the offered legs only (no placement). If U0 NCAAB shows the same within-FE gradient as NBA/NHL, the effect is a tagging artifact, and S551-1/2 are killed.
- **NCAAF.** Bowls and the CFP run through Jan 2027, all U0. Compare against CLA-542's S542-2 `secure_unproven` label. Expect ≤ 40 more legs, so descriptive only.
- **MLB (2027 cold start).** On Opening Day every MLB class is U0. Use the specialist's historical K/outs reliability buckets (`research/mlb_specialist/backtests/*.json`) as **borrowed status** (`n_xs` by analogy) and test, over April–May 2027, whether MLB legs with a research-table track record (calibrated within ±1 pp) hit their ask better than series with none. Pre-register before Opening Day. Holdout: hold out the first 4 weeks untouched.

## 7. Implementable output

### 7.1 Feature definitions (exact)

```
band(a)    = lo if a<0.80; 80 if a<0.85; 85 if a<0.90; 90 if a<0.96; 96 otherwise
series(t)  = t.split("-")[0]
own_key    = sport | series | side | band
gen_key    = sub("^KX(NCAAMB|NCAAF|NBA|NHL|NFL|MLB)", "G", series) | side | band
n_own      = count(placed graded legs with own_key, game_date < slate_date)
resid_own  = mean(y - ask) over those legs   (null if n_own = 0)
n_xs       = count(placed graded legs with gen_key, other sport, game_date < slate_date)
tier       = U0 if n_own = 0; T1_29 if n_own < 30; E30 otherwise
borrowed   = xs_none | xs_thin (1..29) | xs_est_pos | xs_est_neg (n_xs >= 30, sign of resid_xs)
```

### 7.2 Shadow rules (no live effect)

- **S551-1, untested class.** Flag every leg with tier U0. Shadow only. This is the CLA-459 K-rule "no verdict → no stake" expressed as a tag.
- **S551-2, untested NO ceiling.** Flag tier U0 with `cls == prop_no_ceiling`. Shadow only. Requires the rung-distance control before any reading.
- **Ticket lint L551.** WARN when a ticket has more than one U0 leg. This is advisory, and the ticket is never changed by it. It applies only to research replays until Blaine approves.
- Standing rules are unchanged. `*PROT` stays mandatory on every YES player prop and Protected Picks stays on. No NCAAB on live tickets. When a safer ceiling rung is at its cap, switch player rather than tightening. Dabble stays at exactly 16 legs.

### 7.3 Shadow-output schema `cla551.status_tier.v1` (one JSON row per leg)

| Field | Type | Meaning |
|---|---|---|
| `schema` | str | `"cla551.status_tier.v1"` |
| `slate_date` | str | YYYY-MM-DD (PT) |
| `ticker`, `sport`, `cls`, `side` | str | Leg identity |
| `ask`, `band` | float, str | Ask at build time |
| `own_key` | str | sport\|series\|side\|band |
| `n_own`, `resid_own_pp` | int, float/null | As-of track record |
| `n_xs`, `resid_xs_pp` | int, float/null | Cross-sport analog track record |
| `tier`, `borrowed` | str | Status tier and borrowed-status group |
| `shadow_flags` | list[str] | `S551-1_untested_class`, `S551-2_untested_no_ceiling`, `placebo_arm_ncaab` |
| `verdict` | str | Always `SHADOW_ONLY` |

Ticket rows use `cla551.status_tier.v1.ticket` with `n_legs`, `n_u0`, `u0_legs` and `lint` (`OK` or `WARN_U0_OVER_CAP`).

### 7.4 Prototype (unexecuted; full file `CLA-551_scripts/status_tier_shadow.py`)

```python
def tag(candidates, history, slate_date):
    own_n, own_r, xs = build_history(history, slate_date)    # only d < slate_date
    for c in candidates:
        k = own_key(c); n = own_n.get(k, 0)
        tier = "U0" if n == 0 else ("T1_29" if n < 30 else "E30")
        xn = sum(sn for sp, (sn, _) in xs[gen_key(c)].items() if sp != c["sp"])
        flags = (["S551-1_untested_class"] if tier == "U0" else []) \
              + (["S551-2_untested_no_ceiling"] if tier == "U0" and c["cls"] == "prop_no_ceiling" else []) \
              + (["placebo_arm_ncaab"] if c["sp"] == "ncaab" else [])
        yield StatusRow(..., tier=tier, n_own=n, n_xs=xn, shadow_flags=flags, verdict="SHADOW_ONLY")
```

Parity check for whoever runs it: on `wf_plc.jsonl` with each leg's own date as `slate_date`, `n_own` must equal `rows551.jsonl` row for row. The README golden values (U0 n 895 at 80–99¢) must reproduce.

### 7.5 Promotion criteria (all required; none met today)

1. At least **300 forward U0 legs** in non-NCAAB sports, over at least 12 slates, all graded after the tag was frozen.
2. The within date × sport × class residual of U0 against E30 has **t ≤ −3.0** (game-clustered).
3. Same sign in at least two of NBA, NHL and NFL, and in both forward halves.
4. NCAAB placebo |t| < 1.5.
5. Walk-forward ΔBrier of the tier × class offset below zero with z ≤ −2.0, on top of the existing 96¢ `*PROT` rule and the mid anchor (CLA-184 min(model, mid) [R]).
6. Every version counted in the multiple-testing ledger (this brief: 134 looks). Blaine's sign-off before any effect on live tickets.

## 8. Maya red-team notes

- **Composition trap.** The headline −3.4 pp (z −2.29) would pass a naive gate review. It is the class mix (`*PROT` floors, game lines) plus bad slates. Always report status effects within date × sport × class.
- **Status definition leaks nothing, but it drifts.** `n_own` only grows, so U0 legs cluster early in the season and right after a new series opens. The halves split (both negative, both |z| < 1.1) covers drift but not regime change.
- **Copies.** Placement-weighted misses (238 against 163) look dramatic but repeat the same legs across ladder rungs. Use unique legs for tests.
- **Rung tightness confound for S551-2.** New NO-ceiling keys at the same band are often tighter rungs or new player roles. Without a rung-distance control, S551-2 re-measures CLA-305/306.
- **Small cells.** NHL U0 n 118 and NFL E30 n 35. Every per-sport z is below 2 after controls.
- **Multiple testing.** About 134 looks, so Bonferroni needs |z| ≥ 3.37. The largest was 2.97 (NO-ceiling E30, first half, raw). Nothing survives.

## 9. Files

- `research/claude_architect/reports/CLA-551_scripts/rows551.jsonl`: per-leg as-of status rows (7,272).
- `res_p2_tiers.json` … `res_p8_window.json`: pass outputs (see README).
- `status_tier_shadow.py`: unexecuted shadow tagger.
- `README.md`: programs, conventions, golden values.
