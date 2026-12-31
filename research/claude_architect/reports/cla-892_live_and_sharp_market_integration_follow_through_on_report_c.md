# CLA-892: Live and sharp-market integration of the CLA-785 wave-stem rules (follow-through on the walk-forward of CLA-755, pass 3)

**Claude Architect, Worker 4, 2026-12-30, 03:10–03:50 AM PT. Research, spec and prototype only.**

- No bet was placed. No RFQ was created or accepted. No Dabble slip was built. No production code was edited, no daemon was touched, nothing was committed or pushed.
- No SQLite database, `-wal`/`-shm` file or parquet file was opened. No network call was made. No secret was read or printed.
- Holdout: every graded row is a game on Dec 3–26, 2026 (the panel's `sealed` flag is false on all 10,953 rows). Pool snapshots from Dec 26–29 were read **for prices only**; no outcome of a Dec 27+ game was opened.
- `python3` is refused in this runner. Every number below comes from inline `jq` that ran. The Python module in `CLA-892_scripts/` is a port that **was not executed**.
- Nothing ran on Runpod or Agent37: the heaviest pass took under a minute locally.

Evidence tags: **[M]** measured in this pass, **[R]** taken from a named earlier report, **[P]** proposed and not tested.

---

## 0. Verdict

CLA-785 tested the v755 wave rules (one rung per stem, a stem on at most half of a wave's tickets, one booster rung per game) on placed tickets and found them correct as exposure controls and worthless as probability rules. It left three gaps that only a clock can close: its "wave" was the whole slate date, its flags used tickets placed later the same day, and it had no phase, steam or news input.

This pass adds the clock. I joined the CLA-785 stem flags to the repaired placement clock and live fields of the CLA-873/886 placed-leg panel, rebuilt the tagger **as-of** (time-clustered waves, only earlier waves visible), and then tested each way the stem rules could combine with in-play state, Kalshi steam, injury news and the Odds API sharp lines. I also read 215 pool builds (Dec 26–29, prices only) to measure how long a wave plan stays valid.

**Result: promote nothing. 255 new looks, 0 promotions. The topic stands at 1,165 looks and 0 promotions.** The stem rules stay shadow-only, with three corrections to how they are specified.

| # | Question | Result | Consequence |
|---|---|---|---|
| 1 | Do the stem flags survive when computed as-of placement? | Yes, unchanged, and still not a calibration signal. Without NCAAB: as-of tighter rung −3.0 (SE 2.0, n 325), as-of over-cap +0.3 (3.9, n 86), clean −1.5 (0.8, n 4,767). Flags that only exist in hindsight: −3.6 (4.7, n 100). | CLA-785's conclusion did not depend on look-ahead. Use the as-of tagger from now on; it is the only one a builder can run. |
| 2 | Was CLA-785's one bad fold (flagged legs −10.4 in Dec 15–21) a stem effect? | No. It was in-play placement. Flagged legs in that fold: placed in play −16.0 (4.2, n 53, 9 games), placed pre-game −5.1 (5.5, n 76). Across all dates, flagged pre-game legs run **+0.2 (2.3, n 263)** against clean −1.3 (0.9). | Inside a phase the flags add nothing. The phase gate carries the whole effect. |
| 3 | Is re-buying a stem in a later wave ("re-entry") a miss signal? | Raw yes: pre-game re-entries −4.2 (1.6, n 1,077) against first entries −0.3 (0.7, n 3,375). But it is `*PROT` YES under 96c (−9.0 on 411 re-entries, bought at 90.5c against 87.7c first time) plus two dates. In standing-compliant classes: +0.2 (4.4, n 87). Date-level paired t −1.80. Walk-forward offset: Brier −0.0010 overall, **+0.0003 (worse) outside `*PROT` under 96c**. | Not a probability rule. R755-5 (96c floor) already removes the legs that drive it. |
| 4 | Does re-entry after the game has started cost more? | Pre-game stem re-bought in play: −7.2 (4.1, n 145); first 25% of the game −9.6 (6.4), later −5.2 (4.7). 38% of all in-play legs (302 of 791) were re-entries on stems already held. | Covered by the phase gate. As a stem rule: **a stem closes for new tickets when its game starts** (R892-3). |
| 5 | Would any live, steam or news tag have saved a ticket? | 15 tickets lost by exactly one leg. **0 of 15** killing legs were in play, re-entered, cross-wave stacked, steam-against or news-flagged. **15 of 15** sit in classes that standing rules already exclude or caution: 5 `*PROT` YES under 96c, 3 unprotected YES props, 5 player NO ceilings, 2 NCAAB lines. | The live layer rescues 0 tickets. Class admission is where one-miss tickets die. |
| 6 | How concentrated is a real wave? | With true placement waves (53 multi-ticket waves): 33 (62%) carry one stem on more than half their tickets, and in **22 (42%)** a single stem's miss killed more than half the wave. CLA-785's date-level count was 5 of 17 dates. All 6 in-play-majority waves put one stem on every ticket. | CLA-785 understated concentration. R785-3 must report kill share per placement wave. |
| 7 | Does an over-cap stem miss more? | It depends on class, not on the cap: `*PROT` 96c+ **0 of 33**, tail/spread lines 5 of 47, `*PROT` under 96c 16 of 104, NO ceilings 36 of 181, unprotected YES 19 of 71, moneylines 12 of 27. | Replace the flat 50% cap by a **kill budget** (R892-2): share × (1 − p) ≤ 0.05. 96c+ anchors may sit on every ticket. |
| 8 | What does each gate layer remove? | Class layer removes legs at −5.0 (1.5, n 1,778). Phase layer −3.0 (1.6, n 451). **Stem layer 0.0 (1.6, n 801)**: these legs hit at their ask. In the compliant universe the stem layer removes winners (+1.7): it takes out 37 of the 78 pre-game 96c+ anchors, and all 37 hit. Steam and news layer −0.9 (2.9, n 179). | The stem and steam layers cost 27–43% of supply and buy no accuracy. Keep them as logs. |
| 9 | Can steam be evaluated on the legs we are allowed to place? | Not from Kalshi. Kalshi tracker steam exists on 0% of `*PROT`, line and moneyline legs. Borrowing it from another rung or stat of the same player covers 6% of blind legs (2% of blind `*PROT`). In forward pools 0 of 949 admitted anchors have a sharp price of their own, but **99% sit in a game whose lines are sharp-priced**. | Steam for anchors and boosters has to come from the Odds API game lines of the same event (R892-5). Missing is NOT_EVALUATED, never PASS. |
| 10 | Does a game-line move matter for the anchor? | When a spread or total rung in the game was re-picked within the hour, 27.1% of admitted anchors left admission against 19.0% in quiet games (3 of 3 days). Their mean mid did not move (−0.03c against −0.05c). | A re-read trigger, not a probability signal (shadow S892-1). |
| 11 | How long is a wave plan valid? | An admitted anchor is still admitted after one build step (≤ 25 min) 84% of the time and after an hour 73% (81% of those not yet started). The pool lists **one rung per stem in every build** (0 of 52,289 stem rows have two), so a failed anchor has no same-player fallback. | Plan time-to-live 20 minutes; on a failed re-read switch player (R892-4). |
| 12 | Does R785-2 (mid band before κ) hold on live quotes? | 149 build pairs an hour apart, 4 days. Mid-first top 8: mean mid 95.9c, 80% admissible at build, 60% an hour later. κ-first top 8: 91.0c and **0.3% admissible**. Mid-first minus κ-first an hour later: +6.2, +5.1, +4.5, +5.4c by day (pooled +5.0c on the 135 pairs where both lists have survivors). No regression to the mean (−0.07c). | R785-2 passes its own bar on 4 of the 10 slates it requires. κ-first cannot find a 96c anchor at all. |

**Bottom line for winning each leg.** Nothing in the live or sharp feeds makes a v785 flag predictive. Two things carry every result: the class of the leg (`*PROT` YES at 96c or more went 112 of 112 wave-legs here, in every phase) and whether the game had started (first quarter of the game: −8.1 pp for clean legs). The stem ledger is worth building for a different reason: it is the only place where wave concentration, re-entry and plan staleness are visible, and real waves are far more concentrated than CLA-785's daily view showed.

---

## 1. Data, clocks and leakage control

| File (all under `research/claude_architect/reports/`) | Rows | Window | Used for |
|---|---|---|---|
| `CLA-785_scripts/t785_tagged_legs.jsonl` | 5,032 unique placed legs with stem, rung rank and R1/R2 flags | Dec 1–26 | flags to join |
| `CLA-886_scripts/panel886_raw.jsonl` (built from CLA-873 `legs873`) | 10,953 placed ticket-legs with placement epoch `T`, phase `ph`, game fraction `frac`, placement ask and bid, exact 60-minute Kalshi mid move `dm2` (half-cents), labels, outcome | Dec 3–26, 22 slate dates | every placed-leg test |
| `CLA-883_scripts/s1_pool_legs215.jsonl` | 215 pool builds, 52,289 pregame stem rows | Dec 26 19:19 – Dec 29 23:53 PT | quote-only tests (§2.8–2.11), shadow stage |

Built here (`CLA-892_scripts/`):

- `j892.jsonl`: the panel with CLA-785 flags joined on date + leg. 9,583 of 10,953 ticket-legs join (87.5%); the rest are legs CLA-785 dropped.
- `a892.jsonl`: the **as-of tagger** output, 10,772 ticket-legs on 273 tickets (181 ticket-legs without a placement clock are left out). The stem is re-parsed from the ticker for every row, so unjoined legs are tagged too.
- `wl892.jsonl`: one row per leg per wave, 6,909 rows (6,211 without NCAAB). This is the unit of every calibration cell, so a leg copied onto 15 tickets of one wave counts once.

**Clock.** `T` is the placement epoch repaired by CLA-873 (order-created time where the stored clock was wrong). Tickets are sorted by `T` within a slate date; a gap of more than 1,800 seconds starts a new wave. That gives **72 waves on 22 dates** (CLA-785 had 17 date-level "waves").

**As-of rule.** A wave is built as one batch, so a flag may use the tickets of its own wave and of earlier waves, never later ones:

| Flag | Definition |
|---|---|
| `r1w` | a safer rung of the same stem is in the same wave |
| `r1c` | a safer rung is in the same or an earlier wave (as-of R1) |
| `r1d` | a safer rung is anywhere on the date (CLA-785's look-ahead version) |
| `r2w` | stem tickets in this wave > max(1, ⌊wave tickets / 2⌋), waves of 2+ tickets |
| `r2c` | the same count over this and earlier waves (as-of cumulative R2) |
| `reent` | the stem is already held from an earlier wave; `fpg` is the phase of its first placement |

Safer means a lower strike for YES and a higher strike for NO. The stem is game │ entity │ base series │ side, with `PROT` stripped from the series (suffix test, so the player name Protas cannot match).

**Parity with CLA-785.** On joined rows the date-level R1 flag agrees on 9,338 of 9,407 (897 both, 36 new only, 33 old only). R2 differs more (413 both, 239 old only) because the panel holds more tickets on 7 dates (for example Dec 22: 8 against 4; Dec 21: 36 against 27), which raises the date cap. Nothing below depends on the date-level R2.

**Standard errors** are clustered by game and centred on the cell mean. `gap` = hit rate − placement ask, in pp. Cells are reported without NCAAB unless stated (the live NCAAB exclusion stands).

**What is not leak-free.** Every placed-leg result sits inside the Dec 3–26 window that earlier briefs also used. The walk-forward tests (§2.3) train on earlier dates only, but the rules were written with this window in view. The pool tests are forward in calendar time but have no outcomes.

---

## 2. Results

### 2.1 As-of flags against date-level flags [M]

One row per leg per wave, placement ask known.

| Cell (no NCAAB) | n | Games | Hit | Ask | Gap (SE) | Brier |
|---|---|---|---|---|---|---|
| Clean, date-level | 4,731 | 172 | 87.0 | 88.5 | −1.5 (0.8) | 0.110 |
| R1 date-level (CLA-785 version) | 425 | 75 | 80.0 | 83.1 | −3.1 (2.0) | 0.154 |
| Clean, as-of | 4,767 | 164 | 86.9 | 88.4 | −1.5 (0.8) | 0.111 |
| **R1 as-of** (`r1c`) | 325 | 68 | 80.0 | 83.0 | −3.0 (2.0) | 0.151 |
| R1 within the wave (`r1w`) | 221 | 63 | 76.9 | 82.0 | −5.1 (2.5) | 0.170 |
| R1 seen only in hindsight | 100 | 40 | 80.0 | 83.6 | −3.6 (4.7) | 0.164 |
| R2 as-of cumulative only | 86 | 22 | 86.0 | 85.7 | +0.3 (3.9) | 0.094 |
| R2 within the wave only (`r2w`) | 410 | 76 | 85.4 | 88.8 | −3.4 (1.4) | 0.112 |

- The as-of tagger reproduces CLA-785: tighter rungs hit about 3 pp under their ask with an SE of 2, and nothing separates them from clean legs at a level worth acting on.
- Of 522 date-level R1 wave-legs, 262 are stacked inside one wave, 135 across waves, and 125 are flagged only because a safer rung was bought **later**. So a quarter of CLA-785's R1 flags could not have been raised at placement.
- The within-wave over-cap cell (−3.4, z −2.4) is the largest. §2.6 shows it is class and phase composition: after those two layers the same flag runs −0.6 (2.4).

### 2.2 Flags by phase: the fold-3 dip was in-play placement [M]

| Flagged legs (date-level R1 or R2) | n | Games | Hit | Ask | Gap (SE) |
|---|---|---|---|---|---|
| Fold 3 (Dec 15–21), placed pre-game | 76 | 17 | 75.0 | 80.1 | −5.1 (5.5) |
| **Fold 3, placed in play** | 53 | 9 | 64.2 | 80.1 | **−16.0 (4.2)** |
| Fold 4 (Dec 22–26), pre-game | 170 | 30 | 87.1 | 84.7 | +2.4 (3.0) |
| Fold 4, in play | 96 | 14 | 84.4 | 86.2 | −1.8 (4.3) |

| As-of flag × phase, all dates | Clean: n, gap (SE) | Flagged: n, gap (SE) |
|---|---|---|
| Pre-game | 4,238, −1.3 (0.9) | 263, **+0.2 (2.3)** |
| In play, first 25% of the game | 190, **−8.1 (2.3)** | 52, −10.1 (5.2) |
| In play, later | 265, −0.6 (2.0) | 85, −4.4 (3.9) |
| Start unknown | 74, −1.8 (4.8) | 11, −8.7 (17.2) |

- The fold-3 in-play cell is the only one in this pass above the Holm bar (z −3.81 against 3.72). It does not replicate in fold 4 (−1.8), it rests on 9 games, and the clean in-play legs of the same fold ran −2.1 (5.0). I do not treat it as a stem signal.
- Pre-game, flagged legs are at their ask. The early in-play loss is the same for clean and flagged legs and replicates CLA-745/868 [R].
- By as-of flag and fold, pre-game only: −12.7 (n 12), +1.3 (26), −6.5 (67), +3.8 (158). No stable sign.

### 2.3 Re-entry: a stem bought again in a later wave [M]

| Entry type (no NCAAB) | n | Games | Hit | Ask | Gap (SE) |
|---|---|---|---|---|---|
| First entry, pre-game | 3,375 | 163 | 87.4 | 87.7 | −0.3 (0.7) |
| First entry, in play | 427 | 47 | 84.3 | 88.1 | −3.7 (1.7) |
| **Re-entry, pre-game → pre-game** | 1,077 | 73 | 85.0 | 89.2 | **−4.2 (1.6)** |
| **Re-entry, pre-game → in play** | 145 | 23 | 80.0 | 87.2 | −7.2 (4.1) |
| … of which first 25% of the game / later | 63 / 82 | 11 / 15 | 79.4 / 80.5 | 89.0 / 85.7 | −9.6 (6.4) / −5.2 (4.7) |

The pre-game re-entry gap looks like a finding (difference −3.9, z about −2.2). Four checks take it apart.

**By class (pre-game):**

| Class | First: n, gap (SE) | Re-entry: n, ask, gap (SE) |
|---|---|---|
| `*PROT` YES 96c+ | 57, +2.7 (57 of 57) | 21, 97.8, +2.2 (21 of 21) |
| `*PROT` YES under 96c | 527, −4.6 (2.0) | 411, **90.5**, **−9.0 (3.0)** |
| Unprotected YES prop | 526, −2.0 (1.7) | 88, 86.5, −2.4 (4.3) |
| Player NO ceiling | 2,057, +0.9 (0.9) | 540, 88.8, −0.9 (2.2) |
| Tail and spread lines | 199, +1.5 (2.6) | 58, 87.9, 0.0 (6.0) |
| Standing-compliant (96c+ anchors, lines, moneylines) | 265, +1.7 (2.2) | 87, +0.2 (4.4) |

The class table counts every pre-game re-entry with a known ask (1,126, including 49 whose stem was first bought in play or with an unknown start); the entry table above shows the pre-game → pre-game subset (1,077). 37% of re-entry legs are `*PROT` under 96c against 16% of first entries, and those re-entries were bought 2.8c higher than first entries of the same class. Weighted by the re-entry class mix, the within-class difference is about −2.6 pp. Measured against max(mid, ask − 2.5c) instead of the ask, first entries run +0.8 (0.7) and re-entries −2.7 (1.6), so the gap is not a wide-book artefact.

**By lead time:** the sign holds in all three lead buckets (120+ min: −5.6 against −1.4; 30–120: −2.3 against +0.9; under 30: −2.6 against +0.4), so it is not "late waves are closer to tip".

**By date:** re-entry minus first entry on the 9 dates with 10+ of each: +0.7, +3.1, −3.7, −14.6, −15.8, −4.5, 0.0, +0.5, −2.1. Mean −4.0, SD 6.7, **paired t −1.80**, 5 of 9 negative. Without `*PROT` under 96c: t −1.54. Two dates (Dec 16, 17; 71 legs) carry it.

**Walk-forward offset** (offset = mean of hit − ask on earlier dates, shrunk by n/(n+200), applied to the next date):

| Arm | Test dates | n | Brier at ask | Brier with offset | Dates better |
|---|---|---|---|---|---|
| All pre-game re-entries | 9 | 1,026 | 0.12276 | 0.12176 | 6 |
| Re-entries, `*PROT` under 96c | 3 | 131 | 0.14821 | 0.14268 | 2 |
| First entries, `*PROT` under 96c | 4 | 263 | 0.13742 | 0.13556 | 4 |
| **Re-entries, everything else** | 9 | 615 | 0.10140 | **0.10169** | 4 |
| Within-wave over-cap, first entries | 7 | 82 | 0.12384 | 0.12471 | 4 |

The offset helps only where the class rule already applies, and it helps first entries of that class too. **Re-entry is closed as a probability signal.**

Same-leg re-buys, by price path since the first purchase: 2c+ lower −7.1 (6.1, n 65), within 1c −3.4 (1.6, n 867), 2c+ higher −6.1 (5.7, n 81). Neither buying the dip nor chasing is distinguishable; both are thin.

### 2.4 One-miss tickets [M]

273 tickets with a placement clock; 4 won; **15 lost by exactly one leg**.

| Tag on the killing leg | Count of 15 |
|---|---|
| Placed in play | 0 (one had no verified start) |
| Re-entry of a held stem | 0 |
| Cross-wave tighter rung (`r1c`) or cumulative over-cap (`r2c`) | 0 |
| Kalshi mid down 1c+ in the hour before placement | 2 (both NCAAB lines) |
| News in flight / steam-against label | 0 |
| Within-wave over-cap (`r2w`) | 5 (four are the same `*PROT` rebounds leg at 90c on Dec 25) |
| `*PROT` YES under 96c | 5 |
| Unprotected YES prop | 3 |
| Player NO ceiling | 5 |
| NCAAB line | 2 |

Every killing leg belongs to a class that a standing rule or R755-5 already bars or cautions. None was a 96c+ anchor or a non-NCAAB game line. A removed leg is not a rescued ticket (the replacement has to hit), but the direction is plain: one-miss tickets are lost at class admission, not at the live layer.

By ticket type: 202 pre-game-only tickets (2 won, 14 one-miss, 5.6 misses on 36 legs), 53 mixed (1 won, 1 one-miss, 7.3 misses on 56 legs), 18 all in play (1 won, 0 one-miss, 5.8 misses on 27 legs). Mixed tickets carry 22 re-entry legs each.

### 2.5 Kill share by placement wave [M]

53 waves with two or more tickets (NCAAB legs left out).

| Wave type | Waves | Mean top-stem share | Top stem on > 50% of tickets | One stem's miss killed > 50% of the wave |
|---|---|---|---|---|
| Pre-game only | 33 | 0.64 | 18 | 12 |
| Mixed | 14 | 0.71 | 9 | 6 |
| In-play majority | 6 | **1.00** | 6 | 4 |
| **All** | 53 | | **33** | **22** |

The 22 killing stems by class: 9 player NO ceilings, 7 `*PROT` YES (5 under 96c, 2 with no recorded ask), 3 unprotected YES props, 3 moneylines. **None was a `*PROT` YES at 96c or more.** 10 of the 22 were re-entered stems, and 3 of the 4 killed in-play waves died on a stem already held from an earlier wave.

Over-cap stems (share above 50%) and whether any rung missed:

| Class | Wave-stems | Over 50% | …missed | Miss rate |
|---|---|---|---|---|
| `*PROT` YES 96c+ | 104 | 33 | **0** | 0% (95% upper bound 8.7%) |
| Tail and spread lines | 378 | 47 | 5 | 11% |
| `*PROT` YES under 96c | 1,019 | 104 | 16 | 15% |
| `*PROT` YES, ask not recorded | 197 | 38 | 10 | 26% |
| Player NO ceiling | 2,854 | 181 | 36 | 20% |
| Unprotected YES prop | 931 | 71 | 19 | 27% |
| Moneyline | 66 | 27 | 12 | 44% |

A flat cap treats a 97c anchor and a 73c moneyline the same. The risk a cap is meant to bound is share × miss probability, which is what R892-2 uses.

### 2.6 Layered gate replay on placed legs [M]

Layers applied in order; each row shows what the layer removes and what remains.

| Layer (all classes as placed, no NCAAB; start n 5,178, gap −1.6, Brier 0.1129) | Dropped: n, gap (SE), Brier | Kept: n, hit, ask, gap (SE), Brier |
|---|---|---|
| L1 class: drop `*PROT` YES under 96c and unprotected YES props | 1,778, **−5.0 (1.5)**, 0.139 | 3,400, 88.2, 88.1, +0.2 (0.8), 0.099 |
| L2 phase: drop in-play and unknown start | 451, **−3.0 (1.6)**, 0.122 | 2,949, 88.7, 88.1, +0.6 (0.9), 0.096 |
| L3 stem: drop re-entry, as-of tighter rung, within-wave over-cap | 801, **0.0 (1.6)**, 0.101 | 2,148, 89.1, 88.2, +0.9 (0.8), 0.093 |
| L4 steam and news: drop own mid down 1c+ or news in flight | 179, −0.9 (2.9), 0.108 | 1,969, 89.3, 88.3, +1.0 (0.8), 0.092 |

| Same layers on other universes | L1 drop | L2 drop | L3 drop | L3 keep |
|---|---|---|---|---|
| Without player NO ceilings (start n 2,318, −3.8) | 1,778, −5.0 (1.5) | 188, −2.4 (3.2) | 150, **+1.7 (3.0)** | 202, +1.0 (2.5) |
| Asks of 90c+ (start n 2,445, −1.9) | 866, −5.1 (2.0) | 207, −2.3 (1.9) | 359, −0.4 (2.4) | 1,013, +0.5 (0.9) |

- L1 and L2 remove losing legs. Both were already known; this is a replication on the wave-leg unit.
- **L3 removes 27% of the remaining legs at exactly their ask.** In the universe without NO ceilings it removes 43% (150 of 352) and they out-hit the legs it keeps. Those 150 include **37 of the 78 pre-game 96c+ anchors, all 37 winners**, plus 105 lines (93 hit) and 8 moneylines (5 hit). The 56 legs dropped for the within-wave cap alone (29 anchors, 27 lines) went 56 of 56.
- L4 removes 6–8% with no effect. On the classes standing rules allow, L4 cannot fire at all (§2.7).

### 2.7 Steam and news: coverage first [M]

Kalshi tracker steam (`dm2`) by class, pre-game legs:

| Class | Legs | With a steam input | Down 1c+: n, gap (SE) | Flat: n, gap (SE) |
|---|---|---|---|---|
| Player NO ceiling | 2,597 | 1,580 (61%) | 132, −4.0 (3.4) | 1,275, +1.5 (1.3) |
| Unprotected YES prop | 614 | 456 (74%) | 38, −17.6 (9.5) | 379, −1.0 (2.2) |
| `*PROT` YES (both bands) | 1,016 | **0** | | |
| Tail and spread lines, moneylines | 274 | **0** | | |

- The tracker does not follow `*PROT` series or game lines [R: CLA-773, CLA-873], so every class the standing orders allow is steam-blind on Kalshi data.
- **Borrowing inside a stem or a player does not fix it.** Of 3,883 blind wave-legs, another rung of the same stem has a steam input for 50 (1.3%), another leg of the same player and side for 237 (6.1%), and any leg of the same game for 1,154 (29.7%). For blind `*PROT` legs the player-level figure is 30 of 1,480 (2.0%).
- Where both exist, a player's legs do move together: own leg down 1c+ in 23.3% of cases when a sibling is down 1c+ (34 of 146) against 7.0% otherwise (73 of 1,042). But blind legs with a sibling down 1c+ hit at their ask (−0.1, SE 5.2, n 28).
- Own steam down 1c+ across classes: −6.2 (3.2, n 179); down 2c+: −4.6 (6.6, n 37). That is the known steam-against selection effect on standard-series props [R: CLA-769], in classes that are barred anyway.
- News in flight at placement: −3.2 (3.9, n 210, 21 games). A stale tracker quote pre-game: +1.2 (1.3, n 832). Neither is a signal, in line with CLA-767/889 [R].

Right-tail breakouts: a player NO ceiling whose Kalshi mid fell 1c+ in the hour before placement is the market pricing a higher breakout chance, and those legs ran −4.0 against +1.5 for flat ones (difference z about −1.5). It is the only steam cell with usable coverage, it is below any bar, and the class is barred live.

### 2.8 Sharp-price coverage in forward pools [M, prices only]

| | Dec 26 19:19 – Dec 28 11:40 (103 builds) | Dec 28 11:40 – Dec 29 23:53 (112 builds) |
|---|---|---|
| `*PROT` YES pregame legs | 17,110 | 16,158 |
| …with a sharp price of their own | 138 (0.8%) | **0** |
| Admitted anchors (ask 96–99c, two-sided, width ≤ 4c) | 1,096 | 949 |
| …own sharp price | 6 | 0 |
| …some line in the same game has a sharp price | 1,082 (98.7%) | 940 (99.1%) |
| …injury stamp present | 0 | 662 (69.8%) |
| Game-line legs with a sharp price | 8,128 of 8,565 (94.9%) | 9,444 of 10,456 (90.3%) |
| Sharp age on lines: ≤ 5 min / 5–10 / 10–20 / none | 49.7% / 15.0% / 30.2% / 5.1% | 50.2% / 5.7% / 34.4% / 9.7% |

- A steam check on an anchor can only be made at game level. The data to do it is present for 99% of anchors.
- The sharp read is never older than 20 minutes, but a third of line legs are 10–20 minutes old at build. With a 10-minute freshness rule (two cycles of the 5-minute feed) 56–65% are fresh and the rest need one more pull.
- In the Dec 29 23:53 build every one of the 57 `*PROT` legs carried an injury stamp **1,411 minutes old**. The stamp is a build artefact, not a status check [R: CLA-881 reached the same conclusion from the 6-hour rule].

### 2.9 Does a game-line move predict an anchor leaving admission? [M, prices only]

Admitted anchors at one build, followed to the first build 45–90 minutes later, games not yet started.

| Game lines in that hour | Anchors | Still admitted | Present, not admitted | Gone | Not-stay | Mean mid change |
|---|---|---|---|---|---|---|
| Quiet | 1,294 | 1,048 | 230 | 16 | **19.0%** | −0.05c |
| A spread or total rung was re-picked | 431 | 314 | 109 | 8 | **27.1%** | −0.03c |

By day: Dec 27 29.7% against 20.2%, Dec 28 17.2% against 16.4%, Dec 29 27.3% against 18.9%. Unclustered z 3.6, but the build pairs overlap heavily and there are three days, so this is direction only.

The anchors that leave do so on width or ask flicker; the mid does not fall. **A game-line move is a reason to re-read the game's stems, not a reason to mark a leg down.** Shadow S892-1.

### 2.10 Pool structure and plan validity [M, prices only]

**One rung per stem.** In 215 builds no stem carries two rungs: 0 of 33,268 `*PROT` rows, 0 of 8,902 spread rows, 0 of 8,903 team-total rows, 0 of 653 game-total rows. The rung is chosen upstream by the pool builder. Two consequences:

1. Inside one build R755-1 is satisfied by construction. Rung stacking can only arise **across builds**, which is why 135 of 397 as-of R1 flags are cross-wave.
2. When an anchor fails a re-read there is no other rung of that player in the pool. The standing rule (switch player, never a tighter rung) is the only move available.

**Rung churn**, same stem at a later build:

| Class | After 45–90 min: different rung / gone | After 3–4 h: different rung / gone |
|---|---|---|
| `*PROT` props | 0.3% / 13.2% | 0.4% / 40.9% |
| Team totals | 0.8% / 12.0% | 0.9% / 29.9% |
| Game totals | 3.1% / 15.3% | 0.0% / 53.6% |
| **Spreads** | **8.0%** / 5.9% | **10.9%** / 22.5% |

Spread boosters are where a later wave is handed a different rung of a stem an earlier wave already holds. That is the mechanical source of cross-wave booster stacking (XB1 in CLA-793 [R]), and the reason the ledger must persist across waves.

**Safest-rung stability** of admitted anchors:

| Horizon | Window | Anchors | Same rung still admitted | Not admitted | Started | Gone |
|---|---|---|---|---|---|---|
| One build step (≤ 25 min) | Dec 28–29 | 1,060 | 83.8% | 11.7% | 3.4% | 1.1% |
| | Dec 26–27 | 960 | 80.9% | 14.0% | 3.4% | 1.7% |
| 45–90 min | Dec 28–29 | 1,032 | 72.7% | 16.8% | 9.8% | 0.8% |
| | Dec 26–27 | 954 | 64.5% | 18.0% | 16.2% | 1.3% |

Never once did a safer or tighter rung of the same stem take over. About one anchor in eight leaves admission between two consecutive builds, in line with the 18% in 20 minutes that CLA-801 measured on the older builds [R]. Mean supply is 9.5 admitted anchors per build.

### 2.11 R785-2 on live quotes: mid band before κ [M, prices only]

Candidates: `*PROT` YES, pregame, two-sided, ask 90–99c, width ≤ 8c (mean 100 per build). Top 8 by each order, one leg per player, followed to the build 45–90 minutes later. 149 build pairs on 4 days.

| Order | Mean mid at build | Admissible at build (96c, ≤ 4c) | Present an hour later | Survivors' mid: then → later | Admissible an hour later | Fell 2c+ |
|---|---|---|---|---|---|---|
| Mid band, then κ, then width (R785-2) | 95.9c | 79.9% | 82.6% | 95.96 → 95.89 | 59.6% | 1.2% |
| κ first | 91.0c | **0.3%** | 80.4% | 90.99 → 90.89 | 0.1% | 1.9% |

- The two lists share 0.23 legs of 8.
- Mid-first minus κ-first, mean mid an hour later, paired on the 135 pairs where both lists still have a survivor: +6.2c (4 pairs, Dec 26), +5.1c (38, Dec 27), +4.5c (48, Dec 28), +5.4c (45, Dec 29); pooled +5.0c. Four days of four. (A first version of this line counted a pair with no survivors as a zero mid; the packaging desk-check caught it and these are the corrected values.)
- The top mid band does not regress: survivors drift −0.07c. Picking the highest mids at build is not a winner's-curse trap over an hour.
- A κ-first builder essentially never picks a leg that R755-5 would admit. The two rules cannot coexist; R785-2 is the one consistent with the 96c floor.

### 2.12 Class by phase [M]

| Class | Pre-game: n, gap (SE) | In play, first 25%: n, gap (SE) | In play, later: n, gap (SE) |
|---|---|---|---|
| `*PROT` YES 96c+ | 78, +2.6 (78 of 78) | 15, +1.3 (15 of 15) | 16, +2.0 (16 of 16) |
| `*PROT` YES under 96c | 938, −6.5 (2.2) | 67, −14.6 (5.9) | 42, +0.7 (2.2) |
| Unprotected YES prop | 614, −2.1 (1.8) | 5 | 80, −3.0 (3.5) |
| Player NO ceiling | 2,597, +0.5 (1.0) | 117, −6.5 (3.7) | 105, −0.4 (3.1) |
| Tail and spread lines | 257, +1.1 (2.8) | 37, −6.8 (9.5) | 99, −2.2 (4.4) |

With 3 unknown-start legs, `*PROT` YES at 96c+ is **112 of 112** wave-legs in this panel. This is the same window as CLA-785's 85 of 85 and the siblings' counts, so it is a consistent re-count on a different unit, not new evidence. Tail and spread boosters are at their ask pre-game and follow the early in-play pattern in direction (37 legs).

Boosters and R755-3: tail and spread legs flagged as a tighter rung ran −1.8 (3.6, n 108) against +0.5 (2.9, n 294) for clean ones. No difference; the rung costs its price [R: CLA-785 W6].

---

## 3. Integration spec v892 (shadow)

Nothing here changes a live probability, pool, ticket or Dabble slip. Protected Picks stay on for every Kalshi parlay, `*PROT` stays mandatory on YES player props, and NCAAB stays off live tickets.

### 3.1 Rules

| Code | Status | Rule | Evidence |
|---|---|---|---|
| R755-1, R755-3, R755-5, RESCREEN | Keep, unchanged | One rung per stem; one booster rung per game per wave; YES props only on `*PROT` at 96c+; current mid, no offset | CLA-785; §2.1, §2.6, §2.12 |
| R785-2 MID_FIRST_ORDER | Keep (shadow), **forward quote support** | Sort by ⌊mid × 50⌋ descending, then κ descending, then width ascending; one leg per player | §2.11 |
| **R892-1 STEM_LEDGER_ASOF** | New (audit) | One ledger per slate, keyed game │ entity │ base │ side, persisted across waves. A wave is a batch of tickets placed within 1,800 s. Flags `r1c`, `r2w`, `reent` use the current and earlier waves only. | §2.1, §2.10 |
| **R892-2 KILL_BUDGET** | New (audit, replaces the flat cap in R755-2) [P] | A stem may sit on at most share_max = min(1, 0.05 / (1 − p)) of a wave's tickets, with p = placement ask for 96c+ anchors and tight mid otherwise. 97c → every ticket; 90c → half; 85c → a third. Report expected kill = share × (1 − p) per stem and the wave maximum. | §2.5: over-cap miss rate 0% to 44% by class |
| **R892-3 STEM_CLOSES_AT_START** | New (audit; restates the phase gate per stem) | Once a stem's game has started the stem takes no new ticket. No in-play top-up of a held stem. If Blaine asks for a live wave: game fraction ≥ 0.25, tight two-sided book, and never a stem already in the ledger. | §2.3: −7.2 (n 145); §2.5: 3 of 4 killed in-play waves |
| **R892-4 PLAN_TTL** | New (process) | A wave plan is valid for 20 minutes from its pool build. Each anchor is re-read at submit; on failure (ask under 96c, ask above 99c, width above 4c, one-sided, started) switch to the next player in R785-2 order. Rebuild the pool after 120 minutes [R: CLA-675]. | §2.10: 84% survive one step, 73% an hour |
| **R892-5 GAME_STEAM_BORROW** | New (shadow status, no probability change) | Steam status of an anchor or booster comes from the Odds API lines of its own game. FRESH if the newest line read is ≤ 10 minutes old; HOLD for one pull if 10–20; NOT_EVALUATED if the game has no sharp line. A re-picked spread or total rung (or a move of one strike step) since the plan forces a re-read of every stem in that game. | §2.8, §2.9 |
| **R892-6 INJURY_AT_SUBMIT** | New (process) | Fetch injury status at submit; accept a stamp ≤ 15 minutes old. A listed player blocks **every stem of that player** for the wave. A teammate ruled Out forces a re-read of the team's stems, not a block [R: CLA-708/767, news is a re-quote trigger]. A missing fetch is a HOLD, never a pass [R: CLA-650]. | §2.8: 23.5-hour stamps on all 57 `*PROT` legs |
| Re-entry offset, stem-level steam borrowing, news veto | **Closed** | | §2.3, §2.7 |
| S892-1 | Shadow lead | Game-line re-pick → anchor exit hazard +8 pp per hour | §2.9 |

### 3.2 Timing and staleness

| Clock (PT, T = planned submit) | Action | Staleness test |
|---|---|---|
| Pool build | Prewarm pool; stamp the plan | Plan age ≤ 20 min at submit; pool age ≤ 120 min |
| NHL slates | No plan before goalie and injury reports (about 2:30 PM) | standing order |
| T − 20 to T − 2 min | Odds API pull for every game in the plan; injury fetch | newest line read ≤ 10 min; injury stamp ≤ 15 min |
| T − 60 s | Re-read every leg; run the ledger; apply R785-2 order to fill replacements | ask, bid, width, phase and start re-computed from this read, never from the pool row |
| Start check | Start time from two sources (Odds API commence, ESPN schedule); use the earlier; require ≥ 10 min to start | unverified start = BLOCK [R: CLA-704/745/881] |
| After a game starts | Its stems close in the ledger | |

### 3.3 How each priority is served

- **Protected star floors.** Unchanged in content: 96c+ `*PROT` YES only. New: such anchors are exempt from the 50% cap (R892-2), because capping them forces substitution into legs that lose 5–9 pp, and they are re-read at submit because one in eight leaves admission within 25 minutes.
- **Right-tail breakouts.** No live or sharp input improved a NO-ceiling decision. The one cell with coverage (ceiling whose mid fell 1c+ before placement, −4.0) is logged as a tag. The class stays barred.
- **Tail-total and spread boosters.** Calibrated pre-game. The live risk is mechanical: the pool re-picks 8% of spread rungs per hour, so a later wave can stack a second rung on a held stem. The persistent ledger (R892-1) plus one rung per game per wave (R755-3) closes it. Sharp status comes straight from the leg's own line (90–95% covered).
- **Dabble 16.** No new graded slips exist since CLA-785 (44 slips, cap already binding). The transferable parts are operational: exactly 16 legs, one leg per player, ordered by mid (the κ-first order selects legs 5c lower), finalised after goalie and injury reports, with the player-level injury block of R892-6. Blaine places slips himself.
- **Combo multiplier efficiency.** The stem layer as a hard gate would remove 27–43% of otherwise eligible legs for no accuracy. Run as a kill budget it removes none of the 96c+ anchors. In-play top-ups are doubly bad: the legs lose 7 pp and in-play tickets are paid about 0.4× a matched pre-game ticket [R: CLA-777].
- **Pre-bet and post-mortem auditing.** The schema in §3.5 gives one row per leg with every status, and one row per wave with its kill budget. The post-mortem joins the same key to fills.

### 3.4 Pseudocode

```
def build_wave(pool, ledger, now, n_tickets, ladder):
    assert now - pool.built_at <= 20*60                       # R892-4
    odds = odds_api_pull(games(pool))                         # 5-minute feed
    inj  = injury_fetch(players(pool))                        # at submit, R892-6
    cands = []
    for leg in pool.legs:
        q = kalshi_read(leg.ticker)                           # fresh read, not the pool row
        s = parse_stem(leg)                                   # R785-1: suffix test for PROT
        r = []
        if leg.sport == "NCAAB":                      r += ["BLOCK_NCAAB"]
        start = min_verified_start(leg)                       # Odds API commence, ESPN schedule
        if start is None:                             r += ["BLOCK_START_UNKNOWN"]
        elif start - now < 10*60:                     r += ["BLOCK_TOO_CLOSE_OR_STARTED"]
        if ledger.started(s):                         r += ["BLOCK_STEM_CLOSED"]      # R892-3
        if s.cls == "PROT_YES":
            if q.bid in (None, 0):                    r += ["BLOCK_ONE_SIDED"]
            elif q.ask < 0.96:                        r += ["BLOCK_PROT_LT96"]        # R755-5
            elif q.ask > 0.99:                        r += ["BLOCK_ASK99"]
            elif q.ask - q.bid > 0.04:                r += ["HOLD_WIDTH_REREAD"]
            st = inj.get(s.entity)
            if st is None or st.age > 15*60:          r += ["HOLD_INJ_FETCH"]
            elif st.status in LISTED:                 r += ["BLOCK_INJ_LISTED"]       # all stems of the player
        elif s.cls in ("PROP_NO", "PROP_YES_UNPROT"): r += ["BLOCK_CLASS"]
        else:                                                  # lines: boosters and winning sides
            if not 0.90 <= q.mid <= 0.97:             r += ["OUT_OF_BAND"]            # R755-3 admit band
        g = odds.game(leg.game)                               # R892-5
        if g is None:                                 r += ["SHARP_NOT_EVALUATED"]
        elif g.age > 10*60:                           r += ["HOLD_SHARP_STALE"]
        elif g.rung_moved_since(pool.built_at):       r += ["REREAD_GAME_LINE_MOVED"]
        if ledger.has_safer_rung(s, leg.strike):      r += ["LOG_R1_CROSS_WAVE"]      # log only
        if ledger.holds(s):                           r += ["LOG_REENTRY"]            # log only
        cands.append((leg, q, s, r))
    ok = [c for c in cands if not any(x.startswith(("BLOCK", "HOLD", "OUT")) for x in c.r)]
    ok.sort(key=lambda c: (-floor(c.q.mid*50 + 1e-6), -log(c.q.ask)/log(c.q.mid), c.q.ask - c.q.bid))   # R785-2
    ok = first_per_player(ok)
    tickets = fill_ladder(ok, ladder, n_tickets,
                          share_max=lambda c: min(1.0, 0.05 / (1 - p_of(c))))         # R892-2
    ledger.append(wave_id(now), tickets)                                              # R892-1
    return tickets, audit_rows(cands, tickets, ledger)
```

`p_of` is the placement ask for a 96c+ `*PROT` anchor [R: CLA-741, the ask anchor beats the mid for this class] and the tight two-sided mid for every other class. HOLD reasons clear with one re-read or one pull; a second failure drops the leg and takes the next player.

**What ran.** The as-of tagger ran on all 10,772 placed ticket-legs (`a892.jsonl`). The pool stage (everything above except the ledger, which starts empty, and the game-line-moved check, which needs two pulls) ran on the Dec 29 23:53 build, prices only:

| | Legs |
|---|---|
| In the build | 242 |
| NCAAB (standing exclusion) | 135 |
| Other sports | 107 |
| …BLOCK: `*PROT` YES under 96c | 54 |
| …BLOCK: line outside the 90–97c band | 24 |
| …eligible lines (sharp fresh) | 22 |
| …lines pending a sharp read | 4 |
| …**anchors admitted** | **3** of 57 `*PROT` YES legs, all pending an injury fetch (stamp 1,411 min old) |

Three anchors at 96–97c in an overnight build is consistent with CLA-673's finding that anchors appear inside 12 hours of tip [R]. The stage output is `shadow892_pool_d29_2353.jsonl`.

### 3.5 Shadow-output schema `cla892.stem_live_leg.v1`

Leg row:

| Field | Type | Meaning |
|---|---|---|
| `build_T`, `read_T` | int | pool build epoch; epoch of the submit read |
| `t`, `stem`, `cls`, `sport`, `rung` | str, str, str, str, num | ticker:side; game│entity│base│side; class; sport; strike |
| `lead_min`, `start_src`, `phase` | int, str, str | minutes to verified start; source; `pregame` / `live` |
| `a`, `b`, `m`, `w` | float | ask, bid, mid, width at the submit read |
| `band`, `kap`, `anchor_rank` | int, float, int | ⌊m×50⌋; ln ask / ln mid; R785-2 rank among admitted anchors |
| `sharp_own`, `sharp_age`, `game_sharp`, `game_line_moved` | bool, float, str, bool | own sharp price; its age in minutes; `FRESH` / `STALE` / `NOT_EVALUATED`; rung re-picked since the plan |
| `inj`, `inj_age_min` | str, int | status string; age of the fetch |
| `wave_id`, `stem_tickets_prior`, `r1c`, `r2w`, `reent`, `first_phase` | str, int, bool, bool, bool, str | ledger fields (as-of) |
| `share`, `share_max`, `kill_exp` | float | tickets with the stem ÷ wave tickets; R892-2 limit; share × (1 − p) |
| `reasons`, `verdict` | [str], str | every reason; `BLOCK` / `HOLD` / `ELIGIBLE_PENDING_SUBMIT_CHECKS` / `ELIGIBLE` |

Wave row: `wave_id`, `n_tickets`, `plan_age_s`, `pool_age_s`, `max_share`, `max_kill_exp`, `stems_over_budget`, `n_reentry`, `n_live_legs`, `n_hold_cleared`, `n_switch_player`.

Post-mortem join: `t` + slate date to `data/real_kalshi_combos.jsonl` and `data/real_bets/*.json` (read-only). Report per wave: realised kill share of the top stem, one-miss tickets and the tags on the killing leg, gap at the ask by class × phase × `reent`.

---

## 4. Promotion criteria

All tests are forward, on paper or in shadow, on data after the holdout is released, and need Blaine's yes before anything is wired.

| Item | Type | Bar |
|---|---|---|
| R892-1 ledger + R892-2 kill budget | Exposure audit | 15 placement waves logged. Promote only if a kill-budget build keeps the mean leg mid within 0.5 pp of the unconstrained build and holds max expected kill ≤ 0.05 on every wave. Hit rate is not the test: the rule cannot raise it. |
| R892-3 stem closes at start | Process | Already implied by the phase gate. Wire only together with a fail-closed start check in every placement path [R: CLA-745]. Evidence bar for the re-entry part: none set; it is not a probability claim. |
| R892-4 plan time-to-live | Process | 10 slates of logged plans: at a 20-minute limit, at most 15% of planned anchors may need a player switch at submit; otherwise shorten to 15 minutes. |
| R892-5 game-level steam status | Shadow | Coverage first: status other than NOT_EVALUATED on ≥ 95% of anchors over 10 slates. A veto built on it needs forward z ≥ 3.0 after Holm on ≥ 300 anchors over ≥ 20 dates against the placement ask. Today's evidence is nil. |
| S892-1 line move → anchor exit | Shadow | 20 slates, pairs de-overlapped (one pair per anchor per hour), clustered by game: hazard ratio ≥ 1.3 with z ≥ 3.0. Even then it only schedules a re-read. |
| R785-2 mid-first order | Construction | CLA-785's bar: 10 slates, mean leg mid ≥ 1 pp higher at an equal ticket multiplier, measured on mids. **4 slates passed here at +4.5 to +6.2c**; 6 to go, and the equal-multiplier condition is still untested. |
| R892-6 injury at submit | Process | 5 slates with a fetch stamp ≤ 15 minutes old on 100% of placed anchors. |
| Re-entry offset, stem-level steam borrowing | **Closed** | |

General: every version is counted in the ledger, Holm across families, the Dec 27+ holdout stays sealed until Blaine releases it, single contracts on paper first, stakes in dollars and only at Blaine's request.

---

## 5. Multiple-testing ledger (`CLA-892_scripts/multiple_testing_ledger.jsonl`)

| Family | Looks | Largest \|z\| (n ≥ 20) | Promoted |
|---|---|---|---|
| As-of against date-level flags (§2.1) | 19 | 2.8 | 0 |
| Entry type × phase, same-leg re-buys (§2.2, §2.3) | 23 | 3.5 (clean early in-play, a replication) | 0 |
| Re-entry by class, lead, date; paired t (§2.3) | 48 | 3.0 (inside a barred class) | 0 |
| Steam borrowing (§2.7) | 15 | 1.9 | 0 |
| Kill share by wave and class (§2.5) | 16 | counts | 0 |
| One-miss tickets (§2.4) | 4 | counts | 0 |
| Walk-forward re-entry offsets (§2.3) | 5 | Brier | 0 |
| Flags by fold × phase (§2.2) | 22 | **3.81** (fold 3 in play; fold 4 does not replicate) | 0 |
| Layered gate replay (§2.6) | 33 | 3.33 (the standing class rule) | 0 |
| Class × phase, class × steam (§2.7, §2.12) | 39 | 2.95 | 0 |
| Pool structure, rung stability and churn (§2.10) | 14 | counts | 0 |
| Order durability (§2.11) | 10 | quote-only | 0 |
| Sharp coverage, line move against anchor exit (§2.8, §2.9) | 7 | 3.57 unclustered | 0 |
| **Total** | **255** | Holm 5% bar ≈ 3.72 | **0** |

Topic total: 910 (through CLA-785) + 255 = **1,165 looks, 0 promotions**.

---

## 6. Red team (Maya) and limits

1. **Same window again.** Every placed-leg number is from Dec 3–26, the window in which the rules were written. The as-of tagger removes within-day look-ahead; it does not make the sample new. Real forward evidence needs the sealed holdout.
2. **The panel is not CLA-785's ledger.** It holds 273 clocked tickets against 254, grades a ticket by its legs, and counts 4 wins and 15 one-miss tickets against CLA-785's 6 and 21. Cells are comparable in direction, not row for row.
3. **Placement ask is missing on 1,467 ticket-legs** (filled from the ledger ask where that exists; 1,104 wave-legs still lack one and drop out of calibration cells). Two wave-killing `*PROT` stems have no recorded ask, so "no 96c+ anchor ever killed a wave" holds only for legs with a known ask.
4. **The clean baseline is −1.5, not 0.** Placement asks sit about half a width above the mid. A flagged cell should be read against −1.5.
5. **Re-entry is confounded with whatever made the builder come back** (price, class, a later pool). The class split and the walk-forward offset both say the residual is nil, but 87 compliant re-entries cannot exclude an effect of ±9 pp.
6. **Kill share is realised, not counterfactual.** I count how much of a wave one stem killed. I do not know what a capped wave would have done with its replacement legs.
7. **The kill budget is a proposal.** The 0.05 level reproduces the old 50% cap at 90c and nothing more. The 0-of-33 anchor cell has an upper bound of 8.7%.
8. **Pool tests have no outcomes** and their build pairs overlap. The line-move hazard (z 3.6 unclustered) could be a third or less of that once de-overlapped; three days agree in sign and that is all.
9. **"Rung re-picked" is a proxy for a sharp line move.** It is the pool builder reacting to a new line, with its own lag and dedupe behaviour [R: CLA-676 found dedupe churn]. A direct test needs the Odds API line path per game, which sits in parquet this runner cannot read.
10. **Admission in the pool tests uses the price rule only** (ask 96–99c, width ≤ 4c, two-sided, pregame). The production screen differs (max ask 0.95 in the live v2 band [R: CLA-871]); nothing here was run against production code.
11. **The shadow stage admits lines by band alone.** NHL booster vetting (goalies, xG, referees) and winning-side selection are outside it.
12. **Slate date is the ledger scope.** No stem appeared under two slate dates in this panel (0 found), but a multi-day ticket would need the ledger keyed on the event alone, which is how R892-1 is specified.
13. **Dabble is untested here.** The Dabble points in §3.3 are operational carry-overs, not measurements.
14. **The Python port did not run.** Only the jq did.
15. **Desk-check of the two jq stages (packaging fork, 21 items in `CLA-892_scripts/README.md`).** Those that touch a number here:
    - The tagger groups by the leg's date, so 17 multi-date tickets (520 rows) are split across dates; 142 of 2,346 within-wave over-cap ticket-leg flags sit on those tickets. Grouping by placement time alone gives 60 waves instead of 72.
    - A wave-leg takes its phase from the first ticket listed; 60 of 6,909 wave-legs mix phases (under 1%).
    - 3 of the 53 waves count NCAAB-only tickets in the wave size, so their shares are slightly understated.
    - The 430 `*PROT` rows with no recorded ask drop out of every calibration cell.
    - In §2.5, 43 of 53 waves tie for the top stem share, so no "top stem missed" count is quoted; the 22-wave kill count does not depend on the tie.
    Defects in the **pool stage** that do not change the Dec 29 output but must be fixed before any reuse: it treats an injury status of "Active" as listed (3,217 leg-rows across the 215 builds would be false blocks; 0 in the build shown); it lets the string "null" pass as a status; it parses the strike-less three-segment `KXNBA2DPROT` series as a line (54 leg-rows, 1 in the build shown, blocked on price); it reads lead time from one start field instead of the earlier of two; and its anchor rank would include HOLD legs (none present). The pseudocode in §3.4 already states the intended behaviour (listed statuses only, earlier of two verified starts).

**Sora's note (exploration).** The kill budget is a small case of a general idea worth a look in a quiet slot: a wave is a portfolio of tickets whose losses are tied together by shared stems, so the quantity to bound is not any leg's probability but the wave's probability of losing more than half its tickets on one event. That is a tail measure on the ticket-by-stem incidence matrix and could be computed exactly for every wave already on file. Logged as a hypothesis for Maya, not acted on.

---

## 7. Files

- Report: this file.
- `research/claude_architect/reports/CLA-892_scripts/`:
  - `j892.jsonl`, `a892.jsonl`, `wl892.jsonl`: join, as-of tagger output, wave-leg table.
  - `q1_flag_asof_vs_date.json`, `q2_reentry_phase.json`, `q3_reentry_decomp.json`, `q7_wf_reentry_offset.json`: §2.1–2.3.
  - `q6_one_miss_tickets.json`, `q5_kill_share_by_wave.jsonl`: §2.4–2.5.
  - `q11_layered_gate_replay.json`, `q13_class_phase_steam.json`, `q4_stem_steam_borrow.json`: §2.6, §2.7, §2.12.
  - `q12_sharp_coverage_census.json`, `q14_game_line_move_vs_anchor_exit.json`, `q8_stem_rung_stability.json`, `q10_pool_rung_churn.json`, `q9_order_durability_pairs.jsonl`: §2.8–2.11.
  - `shadow892_pool_d29_2353.jsonl`: executed pool stage, 242 rows, prices only.
  - `multiple_testing_ledger.jsonl`: 255 looks, 0 promoted.
  - `README.md`, `stage_g892_pool.jq`, `stage_a892_asof_tagger.jq`: the programs as run.
  - `cla892_stem_live_gate.py`, `test_cla892_stem_live_gate.py`: **unexecuted** Python port and tests.

The research-only hold of Dec 27, 12:36 PM PT applies: nothing here changes live pools, tickets, Dabble slips or models without Blaine's explicit yes.
