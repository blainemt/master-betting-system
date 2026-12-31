# CLA-889 — Live and sharp-market integration: follow-through on CLA-792 (walk-forward of CLA-747, Cross-Sport Transfer of the Dec 26 "Findings"), pass 3

**Run:** Claude Architect, Worker 3, 2026-12-30, analysis 2:50–3:10 AM PT. **Type:** research, spec and prototype only.

**What I did not do:** place a bet, send or accept an RFQ, open any SQLite database or `-wal`/`-shm` file, edit production code, touch a daemon, commit or push. I read or printed no secrets. The Dec 27 research-only hold applies.

**Holdout:** every graded row is a game on Dec 3–26, 2026. Nothing dated Dec 27 or later was read.

**Tooling:** `python3` needs approval in this runner, so every number comes from inline `jq`. Programs, extracts and outputs are in `CLA-889_scripts/`. The Python gate in that folder is a specification and **was not executed**. Every pass ran locally in seconds, so nothing was sent to Runpod.

**Evidence tags:** [M] measured here · [R] taken from a named earlier report · [P] proposed, not tested.

**Roles:** Devon builds (§2–§8), Maya red-teams (§9), Sora adds one exploration note (§10).

---

## 0. Bottom line

CLA-792 closed with one confirmed rule and one caveat it could not test. The rule (S792-A) was "the mid, not the ask, tells you whether a leg clears the floor". Its headline was NBA `*PROT` YES legs at ask ≥ 0.90: 90.4% when the mid was ≥ 0.90 and 82.5% when it was lower (z 3.5), "worth about +6.5% of ticket EV per swap". The caveat was timing: that mid was the **last quote before tip**, compared against legs placed hours earlier or in play, counted once per ticket.

This pass adds the clock and the live inputs. I joined 10,953 placed ticket-legs to their full Kalshi quote paths, a repaired placement clock, the placer's own bid and ask at placement, DraftKings spread moves and teammate injury-news flags. Then I re-ran S792-A the way a gate would see it: **one row per leg, first placement, pre-game, with the mid as of that moment**.

| # | Question | Result | Verdict |
|---|---|---|---|
| 1 | Does the CLA-792 `*PROT` split survive once it is measured as a gate would see it? | **No.** 8.6 pp (z 2.46 clustered by game) → 6.7 pp without 96¢+ anchors → 4.9 pp pre-game → 3.3 pp on unique legs → **−0.5 pp with the as-of mid** (68 legs at 86.8% vs 63 at 87.3%). | **Retire the "+6.5% per swap" claim for `*PROT` legs.** The 96¢ rule is what works: anchors with a joined mid went 154 of 154 ticket-legs, and all 81 unique anchors hit |
| 2 | Does the mid floor work anywhere as-of placement? | **Yes, on two-sided books.** NBA player legs that are not `*PROT` (ask 90–95¢, pre-game, unique): mid ≥ 0.90 hit **93.5%** (635), mid < 0.90 hit **86.5%** (193). Gap 7.0 pp, z 2.62, same size in both halves (7.3 and 6.3 pp) | **S792-A confirmed for non-`*PROT` legs.** It is a floor-compliance rule, worth +2.2% of ticket EV per NO-ceiling swap |
| 3 | Is it the mid or the width? | The mid. Mid floor: 6.3 pp (z 2.73). Width ≤ 2¢ alone: 3.9 pp (z 1.55). Both: 5.4 pp and 100 fewer legs | Keep the mid floor; do not add a width rule |
| 4 | Does quote staleness matter? | **No.** Legs whose tracker quote was under 30 minutes old at placement ran −2.5 pp against the mid; 90+ minutes old ran +1.9 pp. | Quote age is telemetry, not a gate |
| 5 | Does it matter **when** the floor is checked? | In direction, yes. Inside 180 minutes of tip the floor separates by 7–8 pp. At 180–480 minutes it does not (88.8% vs 88.3%). Legs that passed at placement and fell below the floor by tip hit 25 of 30 | Shadow rule: re-read at T−60 and swap players (L889-2, L889-3) |
| 6 | Does the mid floor absorb a sharp-book move against the team? | **No.** YES legs on a team whose DraftKings spread moved 1+ point against it hit 80.5% against a 0.903 ask (123 legs, z −2.18). Those that also passed the mid floor still hit only 33 of 40 | Keep the CLA-875 hold as a shadow; the two signals do not substitute |
| 7 | In-play | `*PROT` YES placed in the first 20 minutes: 78.1% against a 0.936 ask (32 unique legs, 5 games). If the pre-tip mid was under 0.90: **8 of 15**. If it was 0.90+: 17 of 17 | Supports the proposed early in-play block; adds a post-mortem label (L889-1) |
| 8 | NHL player NO (CLA-792's exception) | Confirmed with the placement-time mid. Pass 93.9% (163), fail 92.2% (90); gap 1.6 pp, z 0.69. Both arms beat the ask | Keep the exception: price NHL player NO at the ask |
| 9 | NFL `*PROT` YES (CLA-792's "largest uncovered leak") | The placer's own mid does not help: pre-game legs hit 24 of 33 against a 0.886 ask. 96¢+ went 8 of 8 | The 96¢ rule is the only screen with evidence |
| 10 | Tail boosters by phase | NBA total and spread NO pre-game: 94.0% against 0.886 (84 legs, 21 games); at 90¢+ 23 of 23. First 20 minutes in play: 7 of 9 | Pre-game only, as now |
| 11 | S792-B, NHL NO Over 9.5 goals | On 139 games with a DraftKings total: 125 hit (89.9%), below the three-season 92.7%. The 5.5 and 6.5 lines had the same mean score (6.32 and 6.35 goals) | Stays shadow; below a 0.90 floor in this sample |

**Nothing is promoted.** One CLA-792 claim is retired (the `*PROT` swap value). One rule is narrowed to where it holds (non-`*PROT` two-sided books). Three timing leads go to shadow. About 650 looks were made; the pass bar is |z| ≈ 3.95 and the best real statistic is z 3.10, which confirms a rule that already exists.

**Clock defect found on the way.** The placement epoch `T` in `CLA-765_scripts/l765.jsonl` is Pacific time mislabelled as UTC on Dec 23, 25 and 26 rows (CLA-873 [R]). A join on it puts in-play Dec 26 legs eight hours before tip. I rebuilt every as-of quantity from CLA-873's repaired lead. One CLA-875 statement changes as a result: 16 of the 81 unique 96¢+ anchors were first placed **in play**, not zero. All 16 hit.

---

## 1. Inputs and method

| Input | Rows | Use |
|---|---:|---|
| `CLA-765_scripts/l765.jsonl` | 10,953 placed ticket-legs, Dec 3–26 | Ask and bid the placer saw at placement, class, outcome, teammate-news flags |
| `CLA-873_scripts/legs873.jsonl` | 10,953 | Repaired lead to tip (`lead2`) and game phase (`ph`) |
| `CLA-675_scripts/paths.jsonl` | 32,356 legs, 218,813 quotes | Every pre-tip Kalshi quote on the standard series. Its clock is Pacific-as-UTC, so I add 28,800 s |
| `CLA-875_scripts/j875g.jsonl` | 1,676 unique NBA legs, Dec 21–26 | DraftKings team spread move (`mv`, positive = against the player's team) |
| `CLA-878_scripts/nhl_g878.jsonl` | 139 NHL games, Nov 27–Dec 21 | DraftKings total and final score |

**The join (`x2.jsonl`).** Each placed leg gets the standard-series quote path. For a `*PROT` leg the series suffix is stripped first, because the `*PROT` mid equals its twin's mid (CLA-303, CLA-808 [R]). The placement time is `tip − lead2·60`. Three mids come out:

- `sma`: the standard mid **as of placement** (last quote at or before the placement time), with its age `sage` in minutes;
- `sml`: the **last pre-tip** standard mid. This is CLA-792's mid;
- `pmid`: the mid of the book the placer actually quoted, from its own bid and ask.

All mids are stored in exact half-cents, so 0.90 comparisons have no float drift (the defect CLA-718 and CLA-877 reported).

**Unit of analysis.** One row per date × ticker × side, at its **first** placement. CLA-792 counted ticket-legs, and a leg was reused on up to 13 tickets. "Pre-game" means repaired lead > 0.

**Errors.** For a pass-versus-fail gap I use the game-clustered sandwich for a difference in means: `var = G/(G−1) · Σ_g (Σ_pass e/n_pass − Σ_fail e/n_fail)²`. Cells with a 100% hit rate print meaningless z values, because their variance collapses; I do not quote those.

**Walk-forward.** S792-A has no fitted parameter: the floor is whatever Blaine requests. The chronological test is therefore the same fixed rule on the first half (Dec 3–18) and the second half (Dec 21–26), plus per-date rows. Nothing is fitted on later data and scored on earlier data.

---

## 2. The CLA-792 `*PROT` split, step by step [M]

NBA `*PROT` YES legs at ask ≥ 0.90 with a standard-series mid. Each step removes one thing a gate cannot use.

| Step | Mid ≥ 0.90: legs, hit (ask) | Mid < 0.90: legs, hit (ask) | Gap | z | Hit/ask pass vs fail |
|---|---|---|---:|---:|---|
| s1. CLA-792 as published: ticket-legs, last pre-tip mid | 590, 91.0% (94.3) | 427, 82.4% (91.6) | **8.6** | 2.46 | 0.965 / 0.900 |
| s2. Remove 96¢+ anchors | 454, 88.3% (93.4) | 409, 81.7% (91.2) | 6.7 | 1.70 | 0.946 / 0.895 |
| s3. Pre-game placements only | 399, 87.7% (93.4) | 367, 82.8% (91.1) | 4.9 | 1.24 | 0.939 / 0.909 |
| s4. One row per leg | 108, 88.9% (93.5) | 111, 85.6% (91.0) | 3.3 | 1.08 | 0.950 / 0.940 |
| s5. Mid **as of placement** | 68, 86.8% (93.5) | 63, 87.3% (90.9) | **−0.5** | −0.14 | 0.928 / 0.961 |

- **s1** reproduces CLA-792 (it had 571 and 417 legs at 90.4% and 82.5%). The leg-level binomial z of 3.5 becomes 2.46 once legs in the same game are treated as one cluster (30–32 games).
- **s2.** The pass arm held all 154 anchor ticket-legs (45 unique legs), which went 154 of 154. Those are covered by the 96¢ rule already, so they do not belong in a test of the mid.
- **s3.** In-play ticket-legs under 96¢ split 96.8% (31) against 67.6% (37). They were being compared with a quote from before the game started.
- **s4.** Missed legs were reused on 3.7 tickets each and hit legs on 3.4.
- **s5.** With the mid a gate would have had, the two arms are the same: about 87%. A second build of the same test (first placement at any ask, twin width present) gives 66 legs at 87.9% against 56 at 87.5%. By date the gap is 0.0 pp on Dec 23, −15.0 pp on Dec 25 and +0.5 pp on Dec 26.

**Reading.** A `*PROT` YES leg asking 90–95¢ is an 87% leg whether its twin's mid at placement is above or below 0.90. Swapping one for another does not raise the ticket's value: the hit/ask ratio is 0.928 for "pass" legs and 0.961 for "fail" legs. CLA-792's +6.5% came from anchors, in-play placements, repeated legs and a quote taken after the bet.

The one thing that does separate `*PROT` YES legs is the standing rule. By ask band, unique legs:

| Ask band | Pre-game | In play, first 20 min | In play, later |
|---|---|---|---|
| 85–89¢ | 166 legs, 83.1% vs 0.870 (−3.8 pp, z −1.71) | 10 of 10 | 8 of 8 |
| 90–95¢ | 236 legs, **87.3% vs 0.923 (−5.0 pp, z −2.04, 34 games)** | 25 legs, **72.0%** vs 0.921 (5 games) | 9 of 10 |
| 96¢+ | **64 of 64** | 7 of 7 | 9 of 9 |

**Verdict.** For `*PROT` YES, the `mid < floor` clause of S792-A adds nothing that `ask < 0.96` does not already block. Keep `ASK_PASSES_MID_FAILS` as a post-mortem label on these legs, not as a selector.

---

## 3. Where the mid floor does work: two-sided books, as-of placement [M]

### 3.1 By class (ask ≥ 0.90, unique legs, first placement)

| Class | Mid used | Pass: legs, hit | Fail: legs, hit | Gap | z |
|---|---|---|---|---:|---:|
| NBA player NO (ceilings) | as-of standard, pre-game | 386, 94.3% | 131, 89.3% | 5.0 | 1.67 |
| NBA player NO | placer's book, pre-game | 596, 94.5% | 150, 89.3% | 5.1 | 1.96 |
| NBA YES, not `*PROT` (research only) | as-of standard, pre-game | 147, 92.5% | 55, 81.8% | 10.7 | 1.92 |
| NBA YES, not `*PROT` | placer's book, pre-game | 161, 92.5% | 58, 82.8% | 9.8 | 1.75 |
| NBA `*PROT` YES (incl. anchors) | as-of standard, pre-game | 94, 90.4% | 63, 87.3% | 3.1 | 0.96 |
| NBA `*PROT` YES (incl. anchors) | placer's `*PROT` book, pre-game | 176, 90.9% | 120, 86.7% | 4.2 | 1.18 |
| NHL player NO | placer's book, pre-game | 146, 93.2% | 86, 91.9% | 1.3 | 0.52 |
| NHL player NO | as-of standard | 45, 97.8% | 34, 91.2% | 6.6 | 1.66 |
| NFL `*PROT` YES | placer's `*PROT` book, all phases | 19, 78.9% | 10, 90.0% | −11.1 | −0.80 |

### 3.2 Pooled NBA player legs (ask ≥ 0.90, pre-game, unique: 1,248 legs)

| Mid used | Pass: legs, hit (ask) | Fail: legs, hit (ask) | Gap | z | Games |
|---|---|---|---:|---:|---:|
| As-of standard mid | 623, 93.6% (92.9) | 227, 86.3% (90.5) | **7.2** | **3.03** | 84 |
| Placer's own mid | 928, 93.5% (93.7) | 305, 86.9% (90.6) | **6.6** | **3.10** | 87 |
| Last pre-tip mid (look-ahead) | 696, 93.2% (92.9) | 253, 86.2% (90.7) | 7.1 | 2.97 | 85 |

Chronological halves, placer's mid: Dec 3–18 gives 464 at 93.8% against 148 at 86.5% (7.3 pp, z 2.42); Dec 21–26 gives 464 at 93.3% against 157 at 87.3% (6.1 pp, z 1.95). By date the gap is positive on 8 of 10 dates with both arms (negative on Dec 12 and Dec 25).

### 3.3 Fixed-rule comparison (ask 90–95¢, pre-game, unique: 950 legs; `*PROT` legs use the twin's as-of quote)

| Rule | Keep: legs, hit (ask) | Drop: legs, hit (ask) | Gap | z |
|---|---|---|---:|---:|
| R1: mid ≥ 0.90 | 701, 93.0% (92.7) | 249, 86.7% (90.5) | 6.3 | 2.73 |
| R2: width ≤ 2¢ | 772, 92.1% (92.1) | 178, 88.2% (92.3) | 3.9 | 1.55 |
| R3: both | 601, 93.3% (92.6) | 349, 88.0% (91.3) | 5.4 | 2.45 |
| **R1, non-`*PROT` only** | **635, 93.5% (92.6)** | **193, 86.5% (90.4)** | **7.0** | **2.62** |
| R1, non-`*PROT`, Dec 3–18 | 457, 93.7% | 147, 86.4% | 7.3 | 2.41 |
| R1, non-`*PROT`, Dec 21–26 | 178, 93.3% | 46, 87.0% | 6.3 | 1.05 |
| R1, `*PROT` 90–95¢ (twin mid) | 66, 87.9% | 56, 87.5% | 0.4 | 0.10 |

### 3.4 Calibration and Brier

Hit rate by the placer's mid, in cents (pre-game unique NBA player legs, ask 88–95¢): 86¢ 82.4% (51); 87¢ 89.3% (178); 88¢ 90.4% (177); 89¢ 87.1% (210); 90¢ 92.9% (198); 91¢ 91.6% (225); 92¢ 93.7% (174); 93¢ 90.6% (139). Every cell from 87¢ up is within about 2.7 pp of its mid, the thin 86¢ cell is about 4 pp under, and no cell differs from its mid at |z| above 1.3. Pooled: mids of 87–89¢ hit 88.8% (565 legs) and mids of 90–93¢ hit 92.3% (736 legs).

By ask band the hit rate is almost flat: 88–89¢ 89.8% (354), 90–91¢ 90.0% (389), 92–93¢ 90.5% (423), 94–95¢ 92.7% (246). The ask carries little information in this range. The reason is width: inside the 90–93¢ ask band, books 1–2¢ wide hit 92.7% (547 legs) and books 3¢ or wider hit 85.3% (265 legs).

Brier on pre-game unique NBA player legs at ask ≥ 0.85 with all three mids (1,440 legs, 87 games, hit 90.3%):

| Set | Ask | Placer mid | As-of standard mid | Last standard mid | As-of vs ask (1e-3, z) |
|---|---:|---:|---:|---:|---|
| All | 0.0867 | 0.0881 | 0.0867 | 0.0866 | −0.01 (−0.05) |
| Dec 3–18 (912) | 0.0823 | 0.0849 | 0.0826 | 0.0825 | +0.26 (0.83) |
| Dec 21–26 (528) | 0.0942 | 0.0937 | 0.0937 | 0.0938 | −0.49 (−1.10) |
| `*PROT` YES (196) | 0.1105 | 0.1088 | 0.1090 | 0.1097 | −1.51 (−1.48) |
| NO ceilings (893) | 0.0750 | 0.0779 | 0.0754 | 0.0752 | +0.46 (1.64) |

**Reading.**
- On legs we actually placed, the mid does **not** beat the ask on Brier. These are selected, mostly tight legs, and on a tight book the two are 0.5–1¢ apart. CLA-792's Brier gap (+2.4e-3 for NBA) was on the full tracker universe, which includes wide books.
- The floor still matters, because a floor is a threshold, not a score. Legs with ask ≥ 0.90 and mid < 0.90 are wide-book legs and they hit 86–87%. That is below the floor the ask claims to clear.
- The mid floor beats a width rule (§3.3). A width rule drops tight 89¢-mid legs too late and keeps wide 91¢-mid legs.
- **Multiplier efficiency.** Non-`*PROT` legs: hit/ask is 1.010 for pass and 0.957 for fail, so the swap is worth +5.5% of ticket EV. For NO ceilings alone (the legal class) it is 1.009 against 0.987, or **+2.2% per swap**, close to CLA-792's +1.9%. For `*PROT` under 96¢ it is nil (§2). For anchors hit/ask is 1.026.

---

## 4. Timing and staleness [M]

Pre-game unique NBA player legs at ask ≥ 0.90 with both an as-of and a last mid: 957 legs, 86 games, hit 91.1%, ask 92.2%, as-of mid 90.9%.

### 4.1 Age of the tracker quote at placement

| Quote age | Legs | Hit | Mid | Hit − mid (z) | Pass arm | Fail arm |
|---|---:|---:|---:|---|---|---|
| Under 30 min | 290 | 88.3% | 90.8 | −2.5 (−1.06) | 197, 89.8% | 93, 84.9% |
| 30–90 min | 344 | 91.9% | 90.9 | +0.9 (0.61) | 242, 93.8% | 102, 87.3% |
| 90+ min | 323 | 92.9% | 91.0 | +1.9 (1.42) | 233, 94.0% | 90, 90.0% |

A stale tracker quote is not a loss source. If anything the freshest quotes did worst, which is noise. This agrees with CLA-801 and CLA-868 [R]. **Quote age is logged, not gated.** The gate needs a quote taken at submit for a different reason, shown next.

### 4.2 What happens between placement and tip

| As-of → last | Legs | Hit | Ask | Meaning |
|---|---:|---:|---:|---|
| Pass → pass | 642 | 93.1% | 93.0 | Stayed above the floor |
| **Pass → fail** | 30 | **83.3%** | 91.7 | Fell below the floor after we placed (20 games) |
| Fail → pass | 45 | 91.1% | 90.9 | Rose above it |
| Fail → fail | 240 | 86.7% | 90.5 | Never cleared |

Moves of 2¢ or more: down, 18 legs at 77.8% (mid 91.6 → 88.6); up, 37 legs at 89.2% (mid 89.7 → 92.8). The cells are small, and each agrees with the standing result that a Kalshi move passes through at weight one (CLA-655 [R]). For `*PROT` legs alone: pass → fail 9 of 13, fail → pass 6 of 6.

### 4.3 Lead time

| Lead to tip | Legs | Hit − mid (z) | Pass arm: legs, hit | Fail arm: legs, hit |
|---|---:|---|---|---|
| Under 60 min | 357 | +2.1 (1.39) | 252, **95.2%** | 105, 87.6% |
| 60–180 min | 358 | 0.0 (−0.02) | 243, 93.0% | 115, 86.1% |
| 180–480 min | 230 | −2.4 (−1.12) | 170, **88.8%** | 60, 88.3% |

The level is flat in lead, as CLA-868 found. The **sorting** is not: inside three hours the floor separates by 7–8 pp, and at three to eight hours it does not separate at all. This is one post hoc cut on 230 legs, so it is a lead, not a rule.

**Shadow leads.**
- **L889-2:** a mid floor checked more than 180 minutes before tip is provisional. Re-read every leg at T−60.
- **L889-3:** a leg that has fallen under the floor at the re-read is swapped for a **different player**. It is never moved to a tighter rung.

---

## 5. Sharp-book steam and injury news against the mid floor [M]

NBA, Dec 21–26, pre-game unique legs at ask ≥ 0.85 on the repaired clock (1,007 legs; 504 YES). Book state is the DraftKings spread move for the player's team from open to the snapshot: AGAINST is 1+ point against, TOWARD is 1+ point in favour.

| YES legs | Legs | Games | Hit | Ask | Hit − ask (z) |
|---|---:|---:|---:|---:|---|
| AGAINST | 123 | 18 | 80.5% | 90.3 | **−9.8 (−2.18)** |
| FLAT | 235 | 18 | 88.5% | 91.4 | −2.9 (−1.26) |
| TOWARD | 122 | 17 | 94.3% | 90.4 | +3.8 (1.55) |

| Book state × mid floor (placer's mid) | Pass: legs, hit (ask) | Fail: legs, hit (ask) |
|---|---|---|
| AGAINST | 40, **82.5%** (94.2) | 82, 79.3% (88.3) |
| FLAT | 97, **94.8%** (95.0) | 113, 81.4% (88.6) |
| TOWARD | 38, 92.1% (94.5) | 84, 95.2% (88.6) |

- CLA-875 measured −13.7 pp on the against side with a Dec 26 clock that was eight hours off. On the repaired clock it is **−9.8 pp (z −2.18)**. By date: −11.1 pp on Dec 21 (76 legs), −2.8 pp on Dec 23 (25), −13.1 pp on Dec 25 (22). The sign holds on all three dates; the size on Dec 23 is small.
- **The mid floor does not absorb it.** Legs that pass the floor on an against team hit 33 of 40. In flat games the floor works cleanly (94.8% against 81.4%). The two checks look at different things, so a gate needs both.
- **TOWARD is not a boost.** Pass legs on a toward team hit 92.1% against a 0.945 ask. The high rate sits in the fail arm (84 legs at 95.2%), which a floor cannot admit.
- **NO ceilings are unaffected:** 92.1% (126), 92.2% (219) and 92.7% (150) for against, flat and toward.
- **Anchors hold in every state:** 9 of 9 against, 41 of 41 flat, 8 of 8 toward.

Teammate injury news, same legs:

| News state | Legs | Games | Hit | Ask | Hit − ask (z) |
|---|---:|---:|---:|---:|---|
| Public but not yet in our snapshot (in flight) | 38 | 8 | 76.3% | 90.6 | −14.2 (−1.65) |
| Already in our snapshot | 118 | 20 | 89.0% | 91.1 | −2.1 (−0.67) |
| None | 348 | 31 | 88.2% | 90.9 | −2.7 (−1.64) |

In-flight legs that pass the mid floor hit 6 of 10. This reproduces CLA-875's cell exactly (38 legs, −14.2 pp), so it is the same evidence, not new evidence. It supports fetching injuries at submit instead of trusting a snapshot.

**Caveat carried from CLA-875.** The spread move is read from one snapshot per slate, and only about half the legs were placed after it. Treat §5 as descriptive until a per-leg as-of line is logged.

---

## 6. In-game state [M]

Unique legs at first placement, ask ≥ 0.85, phase from the repaired clock.

| Class | Pre-game | In play, first 20 min | In play, later |
|---|---|---|---|
| NBA `*PROT` YES | 466, 87.6% vs 0.911 (−3.6, z −2.17) | 42, 83.3% vs 0.920 (5 games) | 27, 96.3% vs 0.933 |
| NBA `*PROT` YES, ask ≥ 0.90 | 300, 90.0% vs 0.934 | **32, 78.1% vs 0.936** (5 games) | 19, 94.7% vs 0.955 |
| NBA player NO | 1,231, 92.0% vs 0.908 (+1.3, z 1.46) | 31, 87.1% vs 0.924 | 66, 86.4% vs 0.910 |
| NBA total / spread NO boosters | 84, **94.0% vs 0.886** (+5.5, z 1.73, 21 games) | 9, 77.8% (2 games) | 17, 94.1% vs 0.889 |
| NHL total / spread NO boosters | 15, 80.0% vs 0.905 (9 games) | none | 23, 95.7% vs 0.910 (16 games) |
| NHL player NO | 418, 90.0% vs 0.901 | none | 13, 92.3% |
| NFL `*PROT` YES | 33, **72.7% vs 0.886** (4 games) | 2 | 7 of 7 |
| NFL player NO | 70, 92.9% vs 0.907 (2 games) | 11, 81.8% vs 0.884 | 9, 77.8% |

- **Early in-play `*PROT` placements are the worst cell in the book**, and the pre-tip mid sorts them. At ask ≥ 0.90 in the first 20 minutes: pre-tip mid ≥ 0.90 went 17 of 17, pre-tip mid < 0.90 went **8 of 15**. On ticket-legs it is 96.7% (30) against 65.5% (29). The sample is five or six games. I record it as **L889-1**: a leg that was under the floor before tip does not become a floor leg because its in-play `*PROT` ask is high.
- **Boosters are a pre-game product.** NBA boosters at 90¢+ pre-game went 23 of 23 in 9 games. NHL pre-game boosters at 90¢+ went 10 of 11.
- **NFL `*PROT` YES.** CLA-792 had no mid for these. The placer's own mid is on disk for 19 of the 33 pre-game legs, and they hit 24.7 pp below it (z −2.21, 4 games). By band: 85–89¢ 17 of 23, 90–95¢ 7 of 10, 96¢+ 8 of 8. A mid floor is no fix here. The sample is four games.

---

## 7. Other lanes

### 7.1 NHL player NO (CLA-792's exception)

CLA-792 found the placement ask beat the stale pre-tip mid (z −2.97) and deferred a ruling until a placement-time mid was joined. It now is. On the placer's own book, pass and fail arms hit 93.9% and 92.2% (gap 1.6 pp, z 0.69), and pre-game legs at ask ≥ 0.90 hit 92.6% against a 0.923 ask and 6.3 pp above their mid. NHL points books are wide, so the mid understates the leg. **The exception stands: price NHL player NO at the ask and apply no mid floor.**

### 7.2 S792-B, NHL NO Over 9.5 goals, against a sharp total

| DraftKings total | Games | Mean goals | Over 8.5 | Over 9.5 | NO Over 9.5 hit |
|---|---:|---:|---:|---:|---:|
| 5.5 | 38 | 6.32 | 9 | 5 | 86.8% |
| 6.5 | 101 | 6.35 | 18 | 9 | 91.1% |
| All | 139 | | 27 | 14 | **89.9%** |

This is the 2026-27 subsample with a DraftKings line (Nov 27–Dec 21), a subset of what S792-B was fitted on, not new games. NO Over 9.5 hit 89.9%, against 92.7% over three seasons (z −1.26) and 91.2% after S792-B's shift (z −0.54). The sample does not reject S792-B. It also does not support a 0.90 floor on this leg this season. The closing total did not sort scoring here (6.32 goals at 5.5, 6.35 at 6.5), so a line-aware version has nothing to gain yet. **S792-B stays shadow.** Its price is capped at the Kalshi mid of the same rung, and the shadow row gains `book_total` and `goalie_confirmed`. MLB has no games until 2027.

### 7.3 Dabble 16-leg slips

No graded Dabble legs newer than those CLA-664 and CLA-875 used are on disk. What transfers is §3: where a Dabble leg has a **tight, two-sided Kalshi twin**, rank by that twin's mid (CLA-664 measured +1.05 hits per slip [R]). §2 says a `*PROT` twin's quote is not a usable rank for legs under 96¢. Slips stay at exactly 16 legs; re-reads swap players, never rungs.

### 7.4 Tickets (232 graded tickets, 9,481 priced legs, 1,374 misses, 1 win against 5.83 expected at asks)

| Flag | Legs | Misses (rate) | Tickets carrying it | Losing tickets where it is the only cause |
|---|---:|---|---:|---:|
| Ask ≥ 0.90, placer mid < 0.90 | 1,216 | 154 (12.7%) | 153 | 5 |
| Placed in the first 20 min of play | 237 | 46 (19.4%) | 19 | 0 |
| `*PROT` YES under 96¢ | 1,877 | 337 (18.0%) | 85 | 26 |
| Any of those, or NCAAB | 3,724 | 602 (16.2%) | 211 | 42 |

Of 13 one-miss tickets, the lone miss was a mid-floor failure on 5. Tickets with no flagged leg: 21, none won. The mid floor rescues few tickets by itself; the 96¢ rule rescues five times as many. Ticket length still decides the outcome (5.5–6.1 misses per ticket at 29–52 legs), as CLA-741 and CLA-738 found [R].

---

## 8. Spec: how S792 combines with the live feeds before placement

### 8.1 Inputs, freshness and what a stale input does

| Input | Source | Fresh when | If stale or missing |
|---|---|---|---|
| Own-book bid and ask | Placer GET at submit | ≤ 60 s old | REQUOTE once |
| Standard twin of a `*PROT` leg | Kalshi GET (pools hold no twins, CLA-808 [R]) | ≤ 15 min | Telemetry is NOT_EVALUATED; verdict unchanged |
| Start time | ESPN and Odds API commence, both present and within 30 min | Read at submit | BLOCK `START_UNVERIFIED` (pool occurrence clock runs 170 min late, CLA-881 [R]) |
| Sharp spread, open and now | Odds API 5-minute feed, timed by our fetch stamp (its `last_update` is the poll stamp) | ≤ 10 min (two polls) | `book_state = NOT_EVALUATED`, never FLAT |
| Injury report | Fetched at submit | ≤ 15 min | `news_state = NOT_EVALUATED`; anchors HOLD |
| Game phase | Trusted clock, elapsed minutes | At submit | Unknown phase fails closed |
| Tracker quote age | Forward tracker | Logged only | No action (§4.1) |

### 8.2 Gate, in order (shadow; `cla889.gate_leg.v1`)

```
gate_leg(leg, floor):                       # floor = Blaine's requested probability floor
  H0  sport not in the six core sports        -> BLOCK SPORT_OUT_OF_SCOPE
  H1  sport == NCAAB                          -> BLOCK NCAAB_EXCLUDED            (standing)
  H2  start unverified                        -> BLOCK START_UNVERIFIED
  H3  in play: elapsed < 20 min               -> BLOCK INPLAY_EARLY              (§6)
      in play on a pre-game ticket            -> BLOCK INPLAY_ON_PREGAME_TICKET
  H4  YES player prop, series not ending PROT -> BLOCK YES_PROP_NOT_PROT         (suffix test; "Protas" trap)
  H5  no ask                                  -> BLOCK NO_ASK
  H6  own quote older than 60 s               -> REQUOTE QUOTE_STALE

  stamp book_state in {AGAINST, FLAT, TOWARD, NOT_EVALUATED}   # team spread move, +1 pt = AGAINST
  stamp news_state in {INFLIGHT, CLEAR, NOT_EVALUATED}

  *PROT YES:
      ask >= 0.96 -> PASS ANCHOR_96
                     HOLD ANCHOR_REFRESH if book_state == AGAINST or news_state != CLEAR
                     (refresh injuries, re-quote, admit if still >= 0.96)
      ask <  0.96 -> BLOCK PROT_LT96                                            (standing 96c rule)
                     label ASK_PASSES_MID_FAILS if ask >= floor > twin mid      (post-mortem only, §2)
  NHL player NO:
      p_ref = ask; PASS NHL_NO_ASK_ANCHOR if ask >= floor else BLOCK            (§7.1)
  every other leg (player NO in NBA/NFL/MLB/NCAAF, all game-line legs):
      bid missing or < 0.30 -> BLOCK ONE_SIDED
      mid = round((ask + bid) * 100) / 200                                      # exact half-cents
      mid <  floor -> REQUOTE once, then BLOCK MID_BELOW_FLOOR_SWITCH_PLAYER    (§3)
      mid >= floor -> PASS MID_FLOOR

  labels (never change a verdict):
      S889_AGAINST    YES leg, book_state == AGAINST                            (§5)
      RECHECK_AT_T60  PASS with lead > 180 min                                  (§4.3)
  TOWARD never upgrades a verdict. No leg is boosted.
  A blocked or capped rung is replaced by a different player, never a tighter rung.
```

Every Kalshi ticket keeps Protected Picks on. Stakes are whatever Blaine requests, in dollars. Dabble slips stay at exactly 16 legs.

### 8.3 Shadow output schema (one row per candidate leg per evaluation)

| Field | Type | Meaning |
|---|---|---|
| `schema` | string | `cla889.gate_leg.v1` |
| `asof_utc`, `slate` | string | Evaluation time (true UTC with offset) and slate date |
| `sport`, `ticker`, `side`, `cls` | string | `cls` from the series suffix |
| `floor` | float | Requested floor for this build |
| `ask`, `bid`, `mid`, `width_c` | float/int/null | Own book at `asof_utc`; `mid` in half-cents |
| `std_mid`, `std_width_c`, `std_quote_age_s` | float/int/null | Standard twin (`*PROT` legs) |
| `p_ref` | float | Probability the verdict used (mid, or ask for anchors and NHL NO) |
| `phase`, `lead_min`, `elapsed_live_min` | enum/int/null | PRE or LIVE from the trusted clock |
| `quote_age_s` | int | Age of the own-book quote |
| `book_state`, `book_mv`, `book_age_s` | enum/float/int | Sharp spread state, move in points, age of our fetch |
| `news_state`, `injury_age_s` | enum/int | Injury state and age of our fetch |
| `verdict`, `reasons`, `labels` | enum/list/list | PASS / HOLD / REQUOTE / BLOCK |
| `prot_required`, `ncaab_excluded` | bool | Standing-rule stamps |
| `y` | int/null | Filled after grading; null for Dec 27+ until the holdout is released |

Prototype: `CLA-889_scripts/cla889_live_gate.py` (pure Python, standard library, **unexecuted**, with a `--selftest`).

### 8.4 Promotion criteria (all required, then Blaine's sign-off)

1. **Mid floor on non-`*PROT` legs (S792-A).** Already a rule, so this is an audit. On ≥ 300 forward unique pre-game legs from January 2027, the pass-minus-fail gap must keep a one-sided 95% lower bound above 3 pp. If it does not, flag the build.
2. **Any mid-based exception to the 96¢ rule.** Needs ≥ 300 unique pre-game `*PROT` legs under 96¢, ≥ 40 games and ≥ 10 dates, with the as-of twin mid; the pass arm must hit at or above the floor (one-sided 95%) and the gap must reach game-clustered t ≥ 3.0. Today the gap is 0.4 pp.
3. **AGAINST hold.** Game-clustered t ≥ 3.0 on ≥ 300 unique YES legs **placed after the line was read**, ≥ 40 team-games, ≥ 10 dates. Placebo: swapping the two teams' labels within a game must lose.
4. **T−60 re-read (L889-2, L889-3).** Paired on the same legs: the set kept at T−60 must hit ≥ 2 pp above the set kept at build, t ≥ 3.0, ≥ 500 legs.
5. **S792-B.** Unchanged from CLA-792: beat the Kalshi mid of the same rung at t ≥ 3.0 over ≥ 300 legs, ≥ 100 games, ≥ 10 dates.
6. **Multiple testing.** About 650 looks here (ledger in the scripts folder). Two-sided 5% Bonferroni bar: |z| ≈ 3.95; with CLA-747 and CLA-792, about 1,070 looks and a bar of 4.07. Best real statistics: z 3.10 and 3.03 (pooled as-of floor), which confirm an existing rule. No discovery clears the bar.
7. **Paper first.** Single-contract paper tests, one untouched holdout, Dec 27+ results sealed.

---

## 9. Caveats (Maya)

- **Selection.** Every leg was chosen by the bot. Hit rates are conditional on that. The universe result (mid beats ask on Brier) and the placed-leg result (no Brier difference) are both true, on different sets.
- **Six `*PROT` dates.** The §2 collapse rests on 131 unique pre-game legs in about 20 games. It shows no support for the swap; it does not prove the twin mid is useless.
- **Two definitions of "first placement".** §2 and §3.1 take the first placement among rows at ask ≥ 0.90; §3.2, §3.3 and §5 take the first placement at any ask and then apply the ask filter. That is why the two builds of s5 differ slightly (68/63 and 66/56 legs) and why class counts differ by a few legs between §3.1 and §3.3. Both s5 gaps are within 0.5 pp of zero.
- **Ordering correction.** A desk-check found that the first build broke ties by file order when a leg had no joined quote path. All ordering-sensitive passes were re-run sorted by the repaired lead (`*_v2` files), and the tables in §3, §5 and §6 quote that re-run. One exception: the two by-half Brier rows in §3.4 are from the first build (the pooled, `*PROT` and NO rows were re-run and did not change at the fourth decimal). No NBA cell moved by more than three legs; NFL cells moved by up to nine legs. No verdict changed. §2's decomposition, §4 and §7.4 do not depend on the ordering.
- **Holdout check.** Checked by ticker date token, not slate date: 0 rows in the panel carry a token after 26DEC26. Dec 27+ results were not opened.
- **Clock.** Placement times come from CLA-873's repair, checked there against Kalshi order times on Dec 23–26. Dec 3–22 uses the stored lead. I did not re-derive either.
- **Book state.** One line snapshot per slate; about half the legs were placed before it. §5 is descriptive.
- **News.** §5's in-flight cell is the same 38 legs as CLA-875's. It is a reproduction, not a second sample.
- **Small cells.** Early in-play (5 games), NFL `*PROT` (4 games), NHL boosters (9 games), pass → fail (30 legs). Cells with a 100% hit rate print inflated z values; none is quoted as evidence.
- **Lead split (§4.3)** is a post hoc cut.
- **Second-half as-of standard mid** is thinner (230 against 94 legs; gap 3.9 pp, z 1.33) than the placer-mid version (6.1 pp, z 1.95), because the tracker covers fewer late-December legs.
- **Prototype.** The Python gate was not run. The jq programs were.

## 10. Exploration note (Sora)

One hypothesis for Maya to audit, logged here and not tested: the `*PROT` book's premium is a spread (CLA-808), so a `*PROT` ask is a noisy copy of the twin's ask. If so, `*PROT` legs under 96¢ may be sorted by the **twin's ask**, which was not in this panel, where the twin's mid sorts nothing. It needs twin quotes captured at submit, which the 300-second listener from CLA-880 now records.

## 11. Files (`research/claude_architect/reports/CLA-889_scripts/`)

- `x2.jsonl`: 10,953 placed ticket-legs with repaired clock, as-of and last standard mids, widths and quote age. `x1.jsonl` is the first build on the faulty clock and is superseded.
- `a1_split.jsonl`, `b1_pooled.json`, `b7_rules.json`, `b8_prot_decomp.json`: floor splits (§2, §3).
- `a3_timing.json`: quote age, drift, lead (§4).
- `b3_steam_news.json`: spread move and news against the floor (§5).
- `b2_phase.json`: phase and band cells (§2, §6).
- `b6_band_width.json`: ask band × width, calibration by mid cent (§3.4).
- `b5_tickets.json`: ticket replay (§7.4).
- `a1_split_v2.jsonl`, `b1_pooled_v2.json`, `b2_phase_v2.json`, `b37_rules_steam_v2.json`, `b6_band_width_v2.json`, `b3_leftover_v2.json`: the corrected-ordering re-runs (§9). **These are the files the report quotes** for §3, §5 and §6; the un-suffixed versions of the same passes are the first build and are kept only for the audit trail.
- `cla889_live_gate.py`: unexecuted gate prototype. `README.md`: every jq program and the golden values, with a closing section on the corrected ordering. `multiple_testing_ledger.jsonl`: look counts.
