# CLA-601 — Live and sharp-market integration: receiver drops, contested targets and route role (NFL-11)

Claude Architect, Worker 6. Written 2026-12-28 (PT). Research, spec and prototype only. No bets, RFQs, production edits, daemon restarts or commits. No SQLite file was opened. No game dated 2026-12-27 or later was read for results.

Catalog item: `research/discovery/niche_micro_stats_catalog.md:49` (NFL-11). This is the seventh brief on NFL-11, after CLA-137 (twins), CLA-227 (prototype), CLA-322, CLA-416 (post-mortem), CLA-508 (cross-sport) and the CLA-591 sharp-line work on NFL-01. Read those first. Every number below marked [M] was measured in this session with inline `jq`; Python was refused (`python3 -c "print(1)"` needed approval). Programs are in `CLA-601_scripts/README.md`, and the fork-built halftime extract is documented in `README_half.md`.

---

## 0. Bottom line

1. **Receiver-role micro-stats add nothing to the live and sharp layer that the line, the injury report and the quote do not already carry.** Across about 370 looks, no cell clears the Holm bar (|z| ≈ 3.8). The largest is |z| = 3.1, on a split chosen after seeing the data. Nothing here goes live.
2. **The one pre-game signal that repeats is not a role stat. It is injury news: a fresh teammate absence.** WR NO receptions ceilings rated 93.9% hit **92.1%** when a teammate with ≥ 8% of the last-4 target share had just gone out (1,400 legs; 3 of 4 seasons negative). NO receiving-yards ceilings went 91.9% vs 93.9% (1,340 legs; 4 of 4 seasons). The comparable no-vacancy legs hit at or above their rating [M]. This happens even though the M2 model already includes vacancy terms. A walk-forward logit offset **does not** improve Brier (pooled +1.1 ± 2.7 ×10⁻⁴, slightly worse) [M]. Status: **shadow tag and tie-break only**, `NFL11_FRESH_VAC_WR_NO`.
3. **On its own, sharp-book steam acts as an identity alarm, not a probability shift** (this confirms CLA-591 and CLA-594 on the receiver side). I used 2023 Odds API open-to-close moves (9,054 legs) and CLA-594's 2024–26 T-40h-to-close moves (25,321 legs). The move alone and the move × role cells are null. The starter-change cell flipped sign out of sample (2023 −2.3, 2024–26 +1.0 to +1.2) [M]. The rule: when the implied team total (ITT) drops ≥ 2.5, or the QB changes, **re-quote**. Do not haircut.
4. **The one cell that survived pre-registration combines injury news with steam.** I specified it on 2023 and tested it on 2024–26: a fresh teammate absence **and** an ITT drop of 1 point or more between T-40h and the close. NO yardage ceilings in this cell hit **89.9% against 93.8% rated** out of sample (168 legs, 60 team-games, −3.9 ± 2.1). All three seasons were negative (−3.8, −3.3, −4.6) [M]. Pooled 2023–26 it is 88.9% vs 93.8% (−4.9 ± 1.7, z −2.9), and for WR only 87.1% vs 93.8% (−6.8 ± 2.2). That WR split was chosen after seeing the data. My reading: the M2 model applies a lower team total to every receiver, while the absence that caused the drop sends extra targets to the remaining WRs. A frozen 2023 offset still **fails** out-of-sample Brier (+11.9 ± 30.9 ×10⁻⁴; the 2023 magnitude was too large). Status: **pre-registered shadow lead `NFL11_FRESH_VAC_ITT_DROP`**, a ranking tie-break only.
5. **Halftime state overwhelms every pre-game role stat** (2026, 95 games). Applying a frozen halftime table cut test-week Brier on NO receptions ceilings from 0.0641 to 0.0584, and on YES receptions floors from 0.0732 to 0.0606 [M]. A NO ceiling with the player already at ≥ 50% of the rung at half hits only 65–69%, against 96–97% when cold [M, fork]. That matters only for in-game legs and post-mortems, because auto cash-out stays locked off.
6. **What to build:** a fail-closed staleness and identity gate (rules R0 to R3) plus shadow tags (R4 to R5). Each pre-bet snapshot records the sharp line, injury and halftime fields so the next post-mortem can attribute misses. Promotion needs a forward test against the **Kalshi mid** (the mid is the leg probability) with t ≥ 3.0.

---

## 1. Question and scope

How should NFL-11 (receiver drops, contested targets, route role) combine with three things before a receiving leg goes on a Kalshi parlay or a Dabble slip?

- (a) live sharp-book steam from The Odds API 5M feed;
- (b) injury news;
- (c) live in-game state.

The brief also asks for the timing, the staleness checks, and whether each one gates a leg (blocks it) or boosts it (raises its rank).

Scope is NFL receiving only (WR/TE receptions and receiving-yards ladders, `KXNFLREC*`, `KXNFLRECYDS*`, `*PROT` variants). The other five core sports appear only where a rule transfers (§7.3). Standing rules apply throughout:

- Protected Picks on every Kalshi parlay, and `*PROT` on every YES player prop.
- Dabble slips are exactly 16 legs.
- If a safer rung is at its exposure cap, switch players rather than drop to a tighter rung.
- Hit probability and calibration come before quote EV.

## 2. What earlier briefs established (not re-derived)

| Source | Finding used here |
|---|---|
| CLA-137 / CLA-227 | As-of role twins (`adot`, snap share `snsh`, relative catch rate `crel`, YAC over expected). Null on 90%+ YES floors (0 of 36 tests). Three NO-ceiling shadow leads (deep role, part-time, low relative catch) hold in 4 of 4 seasons as hit gaps of 1.4 to 2.0 points, but none gains Brier as an offset. "Skip flagged, take next" does not raise top-16 hit rate. |
| CLA-416 | Real Dec 14–26 tickets: 37 of 46 YES receiving misses were target volume and 2 were catch. Pre-game YES legs under 0.90 ran −20 pp. Only 6 of 2,210 quoted receiving rungs had a YES ask ≥ 0.96. |
| CLA-508 | Volume and role are reliable (split-half r ≈ 0.78). Conversion is not (0.3–0.5). Treat "contested" as retired without pre-game tracking data. |
| CLA-591 | Odds API NFL open/close JSON for 2020–2024. Accuracy is priced by the open. An ITT drop ≥ 2.5 was a starter change 22 of 32 times. Pricing at the open or at the close gives the same Brier. Pinnacle `market_last_update` is a median 9–10 minutes old at the close. |
| CLA-594 (finished during this run) | First NFL pass-through test, from 800 games of Odds API snapshots (Sep 2024 – Dec 26 2026, read with Python). Early moves (T-40h → close) pass through about one for one. Late moves (build at a median T-17h → close) do not. A QB change moves the final-week ITT 1.50 points vs 0.96. **Trap:** 85% of injury items in ESPN NFL summary files are stamped after kickoff, so they are fetch-time status. Never build NFL injury inputs from those files. |
| CLA-113 / CLA-114 | A game-line move does not predict prop legs beyond the re-priced line. After injury news, re-quote rather than shift. Kalshi prop mids finish moving 10–20 minutes after an ESPN stamp (NBA). |

## 3. Data

| Input | Rows | Window | Role |
|---|---:|---|---|
| `CLA-227_scripts/wf_legs.jsonl` | 34,428 | 2023–2026 wk 16 | Walk-forward legs; `p` = CLA-081 M2 rung probability (uses closing spread, total and vacancy); role flags from earlier-season cuts |
| `CLA-081_scripts/feat.jsonl` | 20,425 | 2020–2026 | `vac`, `vacf` (fresh), last-4 share `sh4` |
| `CLA-591_scripts/glx.jsonl` | 1,678 team-games | 2021–2023 | Consensus and Pinnacle open→close ITT move, total move, starter-change flag, line ages |
| `CLA-601_scripts/half_legs.jsonl` (fork) | 7,645 (3,073 with halftime) | 2026 wk 7–16, 95 games, Oct 22 – Dec 26 | First-half and Q1 targets, receptions, yards; halftime score |
| `CLA-416_scripts/rec_legs_l8.jsonl` | 479 | Dec 14–26, 2026 | Real Kalshi receiving ticket-legs with ask and outcome |

Joins [M]:

- All 34,428 legs matched `feat` on game + player.
- 9,054 of 9,107 legs from 2023 matched a sharp-line move. There are no Odds API opens after Feb 2024, so the steam test is one season.
- The halftime play text matches the box on 97.1% of receptions and 95.4% of yards. 3,073 of 3,101 legs in covered games joined.

Hit rates are upper bounds. The weekly file omits dressed players with no stat row (CLA-118), and the CLA-227 leg set keeps only player-games with a target.

No Kalshi NFL receiving prices exist for the backtest seasons. Every backtest residual below is against the **model** (`p`), not the market. That is the main reason nothing here can be promoted without a forward test against the mid.

## 4. Results

Throughout, *d* is hit rate minus mean `p`, in points, with standard errors clustered by team-game.

### 4.1 Injury news × role: the fresh-vacancy residual

Vacancy bins:

- **none**: no ≥ 8%-share teammate absent;
- **OLD**: absent, but also absent last game;
- **F0**: fresh vacated share between 0 and 0.15;
- **F15**: fresh vacated share ≥ 0.15.

**Table 1. Tightest 0.90+ NO ceiling, all WR/TE, 2023–2026** [M] (`a3_vac_role.json`)

| Class | none | OLD | F0 | F15 |
|---|---|---|---|---|
| NO_tight_rec | n 4,239, hit 94.3, d **+0.4** ± 0.4 | 712, 93.5, −0.5 ± 0.9 | 1,170, 93.5, −0.4 ± 0.7 | 827, 91.3, **−2.7 ± 0.9** |
| NO_tight_recy | 4,177, 94.1, **+0.2** ± 0.4 | 711, 93.5, −0.3 ± 0.9 | 1,143, 92.7, −1.3 ± 0.7 | 803, 92.9, −1.2 ± 0.9 |

**Table 2. Fresh vacancy (vacf > 0) by position and season, NO_tight** [M]

| Class | Pos | Fresh n / hit / p / Brier | No-fresh n / hit / p / Brier | Fresh d by season 2023 / 24 / 25 / 26 |
|---|---|---|---|---|
| rec | WR | 1,400 / **92.1** / 93.9 / 0.0720 | 3,520 / 94.3 / 93.9 / 0.0529 | −2.3 / −3.5 / +1.0 / −2.4 |
| rec | TE | 597 / 93.6 / 94.0 / 0.0596 | 1,431 / 93.7 / 93.9 / 0.0585 | −0.2 / −1.4 / +0.1 / +0.3 |
| recy | WR | 1,340 / **91.9** / 93.9 / 0.0748 | 3,421 / 93.8 / 93.9 / 0.0578 | −3.8 / −1.9 / −0.6 / −1.9 |
| recy | TE | 606 / 94.7 / 94.1 / 0.0495 | 1,467 / 94.5 / 94.1 / 0.0511 | +0.6 / −0.8 / −0.5 / +3.4 |

Pooled contrasts, all positions [M] (`a5_fresh_contrast.json`):

- NO_tight_rec: fresh −1.4 ± 0.6 vs no-fresh +0.3 ± 0.3 (difference −1.7, z ≈ −2.5).
- NO_tight_recy: −1.2 ± 0.6 vs +0.1 ± 0.3 (z ≈ −2.0).
- The contrast keeps its size at rated p ≥ 0.93: rec −1.5 ± 0.7 vs +0.5 ± 0.4.

Role splits within fresh vacancy [M]:

- deep, recy: −2.7 ± 1.1;
- part-time, rec: −3.2 ± 2.0;
- shallow, rec: −1.8 ± 1.1.

The part-time NO lead from CLA-227 survives in the no-vacancy bin (rec −1.7 ± 1.4, recy −1.8 ± 1.3), so a fresh vacancy does not explain it.

**Mechanism (my reading).** A fresh absence redistributes targets. The M2 vacancy term spreads that redistribution in proportion to last-4 share, but the right tail of the beneficiaries' receptions widens more than their mean rises. The effect sits with WRs who were not the main target: low-share (sh4 < 0.18) NO_tight_rec −1.8 ± 0.7, high-share −0.4 ± 1.0 [M]. That is a *right-tail breakout* channel. It mirrors CLA-591's +4.1 for receivers behind a changed QB.

**Walk-forward offset test** (`a4_wf_fresh_offset.json`) [M]. Logit offset fitted on earlier seasons and applied to the next season:

| Variant | Fold offsets b (2024 / 25 / 26) | Test-fold ΔBrier ×10⁴ (negative = better) | Pooled ΔBrier ×10⁴ |
|---|---|---|---|
| rec, fresh | −0.27 / −0.36 / −0.21 | −4.8 ± 4.3 / +10.8 ± 5.9 / −2.8 ± 3.5 | +1.1 ± 2.7 |
| rec, fresh & low share | −0.43 / −0.46 / −0.30 | −5.9 / +17.8 / −2.2 | +3.2 ± 5.1 |
| recy, fresh | −0.39 / −0.33 / −0.25 | +0.3 / +1.6 / +1.5 | +1.1 ± 3.1 |
| recy, fresh & low share | −0.28 / −0.33 / −0.28 | −3.2 / −0.5 / +1.9 | −0.7 ± 3.2 |

The 2025 season reversed (+1.0 and +0.7 hit over rating), and the offset fitted on 2023–24 hurt it badly. **Verdict:** the residual is a consistent sign (7 of 8 WR position-season cells negative), but it is not a stable price. It stays a tag and a tie-break: at equal mid, prefer a NO ceiling on a different WR. It is never a haircut.

### 4.2 Sharp steam × role (2023, Odds API open→close)

Move bins: consensus ITT move ≤ −1 ("dn"), between, ≥ +1 ("up"). `a1_steam_role_2023.json` [M]:

| Class | dn: all | flat: all | up: all | Notable sub-cells |
|---|---|---|---|---|
| NO_tight_rec | 325, 93.2, −0.7 ± 1.3 | 1,215, 93.0, −0.9 ± 0.7 | 268, 95.1, +1.2 ± 1.3 | fresh × dn 86, 88.4, −5.7 ± 3.2 |
| NO_tight_recy | 327, 93.3, −0.8 ± 1.3 | 1,215, 93.0, −1.2 ± 0.7 | 265, 93.2, −1.2 ± 1.5 | deep × up 98, 87.8, **−6.6 ± 3.2**; fresh × dn 84, 86.9, −7.1 ± 3.1 |
| YES_floor_rec | 75, 92.0, −2.3 ± 3.1 | 291, 94.2, −0.1 ± 1.4 | 79, 89.9, −3.8 ± 3.7 | — |
| YES_floor_recy | 74, 94.6, +0.9 ± 2.7 | 289, 95.5, +1.6 ± 1.2 | 70, 91.4, −2.5 ± 3.3 | total −2 or more: 49, 98.0, +4.2 ± 2.0 |

Starter change (expected QB ≠ listed starter, 2023) [M]:

- NO_tight_rec: 206 legs, 91.7 vs 94.1 (−2.3 ± 2.0);
- NO_tight_recy: −2.1 ± 2.0;
- YES_floor_rec: 41 legs, −6.1 ± 6.1.

Reading:

- Steam in either direction does not predict receiving legs beyond the model, which already uses the closing line. This matches CLA-113 and CLA-591.
- Two cells point the right way for a right-tail story: deep-role NO yardage ceilings when the ITT rises, and fresh-vacancy ceilings when the ITT falls. A falling ITT on a fresh vacancy often *is* the absence being priced. But they come from one season, about 70 team-games each, inside about 72 looks. Neither is a rule.
- The starter-change cells have the sign CLA-591 found (receivers out-produce the model behind a new QB) and stay under 1.2 SE.

### 4.2b Out-of-sample check, 2024–2026 (CLA-594 line moves)

CLA-594 finished during this run and saved `CLA-594_scripts/team_game_moves.jsonl`: 1,596 team-games, 2024 to Dec 26 2026, with the implied team total at T-40h (`itt_e`), at the build snapshot (`itt_b`, median T-17h) and at the close (`itt_c`), plus a listed-starter-change flag `qchg`. All 25,321 legs from 2024–26 in `legs601` joined (`legs_mv2426.jsonl`).

The early move is `mv = itt_c − itt_e`; the late move is `mvl = itt_c − itt_b`. Pre-registered from §4.2 (2023): H1 deep role × ITT up ≥ 1 on NO yardage ceilings; H2 fresh vacancy × ITT down ≥ 1 on NO ceilings; H3 starter change on NO ceilings. `a7_steam_oos_2426.json` and `a8_h2_fresh_itt_drop.json` [M]:

| Test | Class | 2024–26 n (team-games) | Hit | p | d ± SE | By season 2024 / 25 / 26 |
|---|---|---|---:|---:|---|---|
| H2 fresh × ITT dn | NO_tight_recy | 168 (60) | 89.9 | 93.8 | **−3.9 ± 2.1** | −3.8 / −3.3 / −4.6 |
| H2 fresh × ITT dn | NO_tight_rec | 173 (60) | 91.9 | 93.9 | −2.0 ± 2.0 | −5.6 / −3.2 / +2.4 |
| H1 deep × ITT up | NO_tight_recy | 118 (77) | 90.7 | 94.0 | −3.3 ± 2.5 | −6.9 / −0.2 / −0.3 |
| H1 deep × ITT up | NO_tight_rec | 127 (81) | 94.5 | 94.3 | +0.2 ± 2.3 | — |
| H3 starter change | NO_tight_rec | 643 (200) | 95.2 | 94.0 | +1.2 ± 0.9 | — |
| H3 starter change | NO_tight_recy | 648 (200) | 94.9 | 93.9 | +1.0 ± 0.8 | — |
| Move alone, dn / flat / up | NO_tight_recy | 411 / 4,296 / 308 | 92.7 / 94.0 / 93.5 | ≈ 93.9 | −1.2 / +0.2 / −0.2 | — |
| Late move dn / up (build → close) | NO_tight_rec | 190 / 150 | 94.7 / 91.3 | 93.9 / 94.0 | +0.8 / −2.7 ± 2.9 | — |
| Fresh × flat move | NO_tight_recy | 1,240 (425) | 93.5 | 93.9 | −0.4 ± 0.7 | — |

H2 pooled 2023–26 [M]:

| Class | All: n, hit, p, d ± SE | WR only | TE only | Fresh ≥ 0.15 only |
|---|---|---|---|---|
| NO_tight_recy | 252, 88.9, 93.8, **−4.9 ± 1.7** | 178, 87.1, −6.8 ± 2.2 | 74, 93.2, −0.6 ± 3.0 | 129, 90.7, −2.9 ± 2.2 |
| NO_tight_rec | 259, 90.7, 94.0, −3.2 ± 1.7 | 186, 89.8, −4.2 ± 2.1 | 73, 93.2, −0.8 ± 3.0 | 135, 91.1, −2.6 ± 2.3 |

The frozen 2023 offset (b = −0.87 recy, −0.74 rec) applied to 2024–26 changes Brier by +11.9 ± 30.9 and +11.1 ± 25.9 ×10⁻⁴ (pregame Brier 0.093 and 0.074 in the cell). A shift sized from one season over-corrects.

Reading:

- The fresh-vacancy residual of §4.1 is concentrated where the market also cut the team's total. With a flat move it nearly vanishes (−0.4 ± 0.7 on yardage).
- That fits a double count in the M2 model. M2 applies the lower closing total to every receiver, and it applies the vacancy redistribution in proportion to last-4 share. The receivers who actually inherit the targets out-run both.
- This is a selection signal, not a price: do not hold a WR NO yardage ceiling on such a team when another player's ceiling is available at a similar mid.
- Late moves (build to close) carry nothing, as CLA-594 found for tail legs.

### 4.3 Live in-game state (2026, halftime)

Fork tables (`half_tables.jsonl`), 2026 weeks 7–16, all legs [M, fork]:

| Class | All n / p / hit | Rung reached at half | Some, below rung | Zero at half |
|---|---|---|---|---|
| YES_floor_rec | 133 / .941 / .910 | 92 / 1.00 | 28 / .857 | 13 / .385 |
| YES_floor_recy | 132 / .944 / .947 | 102 / 1.00 | 18 / .833 | 12 / .667 |
| YES_star_rec | 67 / .966 / .896 | 48 / 1.00 | 14 / .714 | 5 / .40 |

| Class | All n / p / hit | Cold at half (< 50% of rung) | Hot (≥ 50%) |
|---|---|---|---|
| NO_tight_rec | 624 / .939 / .934 | 546 / .974 | 78 / .654 |
| NO_tight_recy | 607 / .938 / .936 | 546 / .963 | 61 / .689 |

Walk-forward live update (`a6_live_half.json`) [M]. Train weeks ≤ 11 (687 legs), test weeks ≥ 12 (809 legs, 50 games). The live probability `q` is the train cell's hit rate, shrunk toward pregame `p` with weight n/(n+20).

| Class | Test n | Hit | Pregame p | Live q | Brier pregame | Brier live |
|---|---:|---:|---:|---:|---:|---:|
| NO_tight_rec | 341 | 93.0 | 93.8 | 95.1 | 0.0641 | **0.0584** |
| NO_tight_recy | 331 | 92.4 | 93.7 | 96.3 | 0.0697 | **0.0664** |
| YES_floor_rec | 66 | 92.4 | 94.1 | 95.8 | 0.0732 | **0.0606** |
| YES_floor_recy | 71 | 97.2 | 94.3 | 96.4 | 0.0291 | **0.0248** |

The live table discriminates well but runs 1.3 to 3.9 points too high on the later weeks. The train weeks hit above their rating, so a live price needs the pregame residual removed before use.

Game script at half, NO legs [M]:

- cold NO legs hit 98.7% when the team leads by 7+, 97.1% when close, and 95.3% when trailing by 7+;
- hot NO legs hit 64–69% in every script.

Role in-game [M, fork]:

- Deep-role NO yardage ceilings hit .910 vs .951 for non-deep at the same rating (222 legs, one season). Cold .940 vs .977, hot .636 vs .718.
- In the test weeks, deep hot legs were not worse relative to `q` (74.1 vs q 88.1; non-deep 72.3 vs q 84.5).

Reading:

- The CLA-137/227 deep-role NO lead reappears in 2026 at roughly double its size. It shows up as a *cold-at-half* failure (big second halves), which fits "deep receivers are high-variance."
- Halftime state is the dominant live feature. Role adds a second-order variance term at most.

### 4.4 Real December tickets (descriptive only)

CLA-416's 479 real receiving ticket-legs (Dec 14–26), joined to fresh vacancy [M]:

| Side | Vacancy | n | Games | Mean ask | Hit |
|---|---|---:|---:|---:|---:|
| NO | fresh | 26 | 3 | 83.6 | 80.8 |
| NO | none | 66 | 5 | 86.3 | 89.4 |
| YES | fresh | 44 | 8 | 79.7 | 86.4 |
| YES | none | 146 | 16 | 84.2 | 70.5 |

The direction matches §4.1 (fresh-vacancy NO ceilings below their ask, fresh-vacancy YES above). But three to eight games cannot support any claim. The cell is recorded so the forward test can pool with it. These NO legs mostly priced under 0.90, which CLA-416 already showed is the larger failure.

## 5. Multiple testing

| Block | Looks |
|---|---:|
| A3 vacancy × role cells | 96 |
| A3b season / share | 60 |
| A1 steam × role | 72 |
| A4 walk-forward offset (folds and pooled) | 16 |
| A5 contrasts | 18 |
| A6 live (classes, script, role) | 12 |
| Real-leg cells | 6 |
| Position × season | 16 |
| A7 out-of-sample steam grid, 2024–26 (4 classes × 17 cells) | 68 |
| A8 H2 pooled, position, frozen offset | 10 |
| **Total** | **≈ 374** |

The Holm–Bonferroni bar at α = 0.05 is |z| ≈ 3.8.

- The largest observed is |z| = 3.1: H2 on WRs only, a split chosen after seeing the data.
- The largest pre-specified cell is |z| = 3.0 (F15 NO_tight_rec).
- The one pre-registered out-of-sample cell (H2, NO yardage) has one-sided p ≈ 0.03 (z −1.86).

Including CLA-137, CLA-227, CLA-416 and CLA-508, NFL-11 now carries well over 600 looks. Record this brief as **374 tested versions, 0 promotions** in the multiple-testing ledger.

## 6. Specification: live, sharp and injury integration for NFL receiving legs

### 6.1 Feature definitions (exact)

| Field | Definition | Source and timing |
|---|---|---|
| `itt_open` | Consensus median (≥ 5 books) implied team total from the first Odds API snapshot 2–8 days before kickoff: `total/2 − sg·home_spread/2`, `sg` = +1 home / −1 away. Odds API home spread is negative for a home favourite. | Odds API `/v4/sports/americanfootball_nfl/odds`, markets `spreads,totals` |
| `itt_t40h` | Same formula on the last snapshot at least 40 h before kickoff (CLA-594's "early" horizon; preferred over the Tuesday open, which CLA-594 found is often a stale preseason number in sparse archives) | Odds API, Fri/Sat capture |
| `itt_now` | Same formula on the latest snapshot | Poll schedule in §6.2 |
| `itt_at_pool` | `itt_now` stamped when the candidate pool was built | `prewarm_pool.py` run time |
| `itt_move_open` | `itt_now − itt_open` | — |
| `itt_move_pool` | `itt_now − itt_at_pool` | — |
| `pin_age_min` | now − Pinnacle `market_last_update` for that event | Same call (`bookmakers` incl. `pinnacle`) |
| `qb_changed` | Expected starter (the QB with the most attempts over the last 3 games) ≠ projected starter on the latest injury or depth report | ESPN injuries, team report |
| `vac_fresh` | Σ last-4 target share of teammates with share ≥ 0.08 who played the previous game and are OUT, DOUBTFUL or INACTIVE | NFL injury report (Wed–Fri, Sat for Mon games); T-90 inactives |
| `vac_old` | Same, for teammates who also missed the previous game | Same |
| `vac_q` | Same sum, for teammates listed QUESTIONABLE | Same |
| `inactives_out` | The T-90 inactives list for the game has been published | ESPN game summary `injuries` / team posts |
| `role_deep` | as-of last-8 aDOT ≥ season cut `adot_p67` (WR ≈ 12.1, TE ≈ 7.4 for 2026-27) | `CLA-227_scripts/thresholds_wf.jsonl` row 2027 |
| `role_part` | as-of last-8 snap share < `snsh_p10` (WR ≈ 0.50, TE ≈ 0.47) | Same |
| `role_lowrel` | as-of relative catch rate < `crel_p10` | Same |
| `x1`, `x1_frac` | First-half receptions (or yards) and `x1 / rung` | ESPN play text at end of Q2 (`ht_wall`) |
| `ht_margin` | Team score minus opponent score at half | ESPN |
| `quote_age_s` | now − Kalshi orderbook fetch time for the leg | `kq.req` GET |

### 6.2 Timing and polling (Odds API 5M plan)

The cost model is from `research/FREE_ODDS_SOURCES.md:225-243`: markets × region groups per call, with one group per ten named books. Not re-verified here.

| Window (PT) | Featured lines (spreads, totals) | Receiving props (`player_receptions`, `player_reception_yds`: key names unverified) | Credits per NFL Sunday (16 games) |
|---|---|---|---|
| Tue–Sat | Every 6 h (open capture Tue 07:00) | none | ≈ 2 × 4/day × 5 days = 40 (whole-slate call) |
| Kickoff −6 h to −2 h | Every 30 min | Each event at −6 h and −2 h | 16 + 16 × 2 × 2 = 80 |
| −2 h to −90 min | Every 10 min | Each event at −100 min | 12 × 2 + 32 = 56 |
| −90 min to kickoff (after inactives) | Every 5 min | Each event at −75 and −30 min | 18 × 2 + 64 = 100 |
| In game | Every 5 min, featured only (live lines) | none (Kalshi tape is the live source) | ≈ 40 × 2 = 80 |

The total is under 400 credits per NFL Sunday, a negligible share of 5,000,000 a month, so cost is not a constraint. The constraint is freshness. Pinnacle's last update is a median 9–10 minutes old at the close (CLA-591), so a 5-minute poll is at the book's own refresh rate.

Injury timing:

- Friday's final designations settle most NFL vacancies 2–3 days early.
- The T-90 inactives list resolves QUESTIONABLE players.
- The existing BP-85 late-news gate (`preplacement_gate.py:3343`, `LATE_NEWS_WINDOW_MIN = 90`, `LATE_NEWS_MAX_REPORT_AGE_MIN = 120`, read 2026-12-28) already requires NFL placement inside T-90 with a fresh report. These rules sit on top of it.

### 6.3 Gate rules (fail-closed; pre-registered)

| Rule | Trigger | Action | Why |
|---|---|---|---|
| R0 staleness | Kalshi quote > 60 s old, OR Pinnacle `market_last_update` > 20 min old, OR consensus snapshot > 30 min old, OR injury snapshot > 90 min old (pre-game) | HOLD the leg | The mid is the leg probability only when fresh. 2 of 1,674 Pinnacle closes were over 20 min old. The 30 and 90 min values match `SHARP_STALE_MIN` and `INJURY_STALE_MIN` in `research/preflight/prebet_audit.py:67,70` (read 2026-12-28), which is stricter than BP-85's 120-min report age. CLA-594's G0 uses 10 min for the sharp book. Either value is defensible; pick one in a single shared constant rather than per-topic. |
| R1 unresolved Questionable | `vac_q ≥ 0.08` AND NOT `inactives_out` | HOLD until inactives are out, then re-evaluate | A Questionable teammate turns a leg into either the no-vacancy cell or the fresh-vacancy cell. §4.1 says those differ by about 2 points on WR NO ceilings. |
| R2 starter alarm | `itt_move_open ≤ −2.5` OR `qb_changed` | REQUOTE every same-team receiving leg; place only on a post-change quote | CLA-591: 69% precision for a starter change. Same-team receivers move +4 (shadow). |
| R3 steam since pool | `abs(itt_move_pool) ≥ 1.5` | REQUOTE the leg (no shift) | The line passes through to legs about one for one (CLA-113). A re-quoted mid is calibrated. |
| R4 fresh-vacancy tag | WR, NO receiving ceiling, `vac_fresh ≥ 0.05` | TAG `NFL11_FRESH_VAC_WR_NO`; at equal mid (± 1c) pick another player's ceiling | §4.1: −1.8 to −2.1 points, 7 of 8 position-seasons, offset fails walk-forward |
| R4b fresh vacancy × ITT drop | NO receiving ceiling (WR or TE), `vac_fresh > 0` AND `itt_now − itt_t40h ≤ −1.0` | TAG `NFL11_FRESH_VAC_ITT_DROP`. In shadow ranking, prefer any other player's ceiling whose mid is within 2c; never raise that player to a tighter rung | §4.2b: −3.9 ± 2.1 out of sample on yardage, 3 of 3 seasons; offset fails |
| R5 role tags | NO ceiling with `role_deep` / `role_part` / `role_lowrel` | TAG only | CLA-227 plus §4.3 (2026 deep NO −4.1 points vs non-deep, one season) |
| R6 live state | In-game leg only | Price from the halftime table shrunk to pregame, then remove the pregame residual; never auto cash-out | §4.3 Brier gains. Cash-out lock stays (`LIVE_ENABLED` is never created). |

No rule raises a leg's probability. "Boosts" here only reorder legs at equal mid. That follows the standing priority on true hit probability over quote EV, and the repeated finding that the mid is the leg probability.

### 6.4 Pseudocode

```
for leg in pool where series startswith KXNFLREC:            # includes *PROT series
    ctx = sharp_ctx[game]; inj = injury_ctx[team]
    if stale(leg.quote, 60s) or stale(ctx.pinnacle_lu, 20m) or (pregame and stale(inj, 120m)):
        HOLD; continue
    v = vacancy(inj.status, l4_share, played_last, leg.player)  # fresh / old / questionable
    if pregame and v.q >= 0.08 and not inj.inactives_out: HOLD; continue
    if ctx.itt_now - ctx.itt_open <= -2.5 or ctx.qb_changed: REQUOTE(team legs)
    if abs(ctx.itt_now - ctx.itt_at_pool) >= 1.5: REQUOTE(leg)
    tags = []
    if leg.side == NO and leg.pos == WR and v.fresh >= 0.05: tags += FRESH_VAC_WR_NO
    if leg.side == NO and v.fresh > 0 and ctx.itt_now - ctx.itt_t40h <= -1.0: tags += FRESH_VAC_ITT_DROP
    if leg.side == NO and role_deep/part/lowrel: tags += role tags
    rank key = (-mid, len(tags))                              # tags only break ties
    if in_game: p_live = shrink(half_table[cls, x1_frac bucket], p_pre, 20) - pre_residual
    write shadow row (schema cla601.nfl11_live.v1)
```

The prototype is in `CLA-601_scripts/receiver_live_gate.py`. **It has not been executed**: Python was refused in this runner. Its first run must be a unit test against the jq tables in `a3_vac_role.json` and `a6_live_half.json`.

### 6.5 Shadow-output schema `cla601.nfl11_live.v1` (one JSON line per NFL receiving leg evaluated)

| Field | Type | Note |
|---|---|---|
| `schema`, `ts_utc` | str | — |
| `ticker`, `side`, `player_id` (GSIS), `team`, `pos`, `market` (`rec`/`recy`), `rung` | — | Join on GSIS id, not name (CLA-118 trap) |
| `mid`, `ask`, `quote_age_s` | float | Kalshi GET only |
| `sharp_age_min`, `injury_age_min` | float | R0 |
| `itt_open`, `itt_t40h`, `itt_now`, `itt_at_pool`, `itt_move_open`, `itt_move_t40h`, `itt_move_pool`, `qb_changed` | float/bool | R2, R3, R4b |
| `vac_fresh`, `vac_old`, `vac_questionable`, `inactives_out` | float/bool | R1, R4 |
| `role_deep`, `role_part`, `role_lowrel` | bool/null | R5 |
| `in_game`, `x1`, `x1_frac`, `ht_margin`, `p_live` | — | R6 |
| `action` | `PASS`/`TAG`/`REQUOTE`/`HOLD` | — |
| `reasons`, `tags` | list[str] | — |
| post-game: `y`, `final_stat`, `targets`, `miss_cause` (`volume`/`catch`/`ypc`/`spike`) | — | Filled by the grader for the post-mortem |

Write to `research/claude_architect/reports/CLA-601_scripts/shadow/` (or a path Blaine approves). Never write to the live pool.

## 7. Impact by objective

### 7.1 Kalshi parlays (Protected Picks on, `*PROT` on every YES prop)

- **Protected star floors.** No role, vacancy or steam signal moves YES floors at 0.90+ or 0.95+ (Tables 1–2: YES_floor and YES_star cells within ± 2 points, SE 1–2.5). Supply is the binding fact: only 6 of 2,210 quoted receiving rungs had a YES ask ≥ 0.96 (CLA-416), and `*PROT` YES below 96c failed by 6 to 25 points in earlier briefs. Receiving YES legs will rarely qualify. When they do, R0 to R2 still apply.
- **Right-tail breakouts.** A fresh WR vacancy is the breakout channel, strongest when the market has also cut the team total (R4b, §4.2b). It shows up as NO-ceiling failures, which is the mirror of a YES breakout. YES breakout rungs would need `*PROT` and price far below 85%, so they do not fit the ticket recipe. Tag them only, for Sora's contrarian backlog.
- **Independent tail-total and spread boosters.** Receiver role has no tail-total signal (CLA-137: 16 tests null). The R2 starter alarm should also gate NFL total boosters (`tail_total_boosters.py`) on that game. That is a cross-reference, not a change.
- **Combo multiplier efficiency.** Keep one receiving leg per player. Keep same-team receiver stacks below the real co-miss rate (CLA-416 phi 0.28 on real tickets). On an R4 tie-break, switch players, consistent with the rung-cap rule.

### 7.2 Dabble (exactly 16 legs)

Under picks on WR receptions or yards for a team with a fresh vacancy carry the same right-tail risk. Use R4 as a tie-break when filling the 16. Never drop below 16 or pad it. On NFL slates, finalize after inactives (R1), the same discipline as the NHL goalie wait.

### 7.3 Transfer to other core sports

- R0, R1 and R3 transfer directly: NBA official report editions, NHL goalie confirmation, MLB lineups.
- The fresh-vacancy right-tail pattern is the NBA "creator-out teammate" lead (CLA-330) and CLA-114's re-quote-after-news finding. It is not new.
- Nothing NFL-11-specific transfers (CLA-508).

### 7.4 Pre-bet and post-mortem auditing

The pre-bet snapshot should store:

- `itt_open`, `itt_now`, `pin_age_min`;
- `vac_*`, `inactives_out`;
- role flags and R0 to R5 actions.

The post-mortem fills `x1`, `x1_frac`, `ht_margin` and `miss_cause`. CLA-416 showed volume causes about 80% of YES misses. The halftime split separates "volume never came" (zero at half) from "late collapse" (some at half) without play-by-play guesswork. Every audit must use the immutable pre-bet snapshot and never `--skip-audit`.

## 8. Promotion criteria (all required; Maya's gates)

1. **Forward only, against the market.** Count graded Kalshi WR NO receiving ceilings with mid ≥ 0.90 at placement or at a shadow timestamp after T-90. Dates must be after 2026-12-27, after Blaine lifts the research-only hold, and outside the sealed holdout set. Need ≥ 150 fresh-vacancy legs across ≥ 40 team-games.
2. Effect: fresh-vacancy hit minus mid ≤ −1.5 points, team-game clustered **t ≥ 3.0**, with the no-fresh control within ± 1 point of its mid.
3. Paper-tested on single contracts first. No parlay use before Blaine says yes.
4. Logged as a new version in the multiple-testing ledger (this brief's 296 looks already count).
5. **For R4b specifically:** ≥ 60 forward team-games in the fresh-vacancy × ITT-drop cell, NO ceiling hit minus mid ≤ −2.0 points at t ≥ 3.0, and the fresh × flat-move control within ± 1 point of its mid. At about 20 such team-games per season, that will take more than one season. Plan to pool NFL with the NBA creator-out analogue only if Maya signs off on the pooling.
6. Sunset: if criterion 1 is not met by 2027-02-28 (end of the NFL season), retire R4. R0 to R3 are safety rules. They can go to Blaine as gate hardening without the edge bar, because they hold or re-quote and never re-price.

## 9. Limitations

- Two different steam sources are used. 2023 uses CLA-591's Tuesday open → close. 2024–26 uses CLA-594's T-40h → close, built by that worker in Python; I did not re-derive it. The horizons differ, so the 2023 and out-of-sample cells are not the same measurement.
- All backtest residuals are against the CLA-081 M2 model, not Kalshi prices. The market may already price fresh vacancies (Friday reports are public for days), in which case R4 is worth zero against the mid.
- The halftime analysis covers one season (95 games) and inherits the "at least one target" selection.
- The fork's tables are its own work; I re-used its leg join and did not re-derive its cells.
- PFF drop rate, contested-target share and route participation could not be used pre-game without the snapshot leak (CLA-118/137), so "drops" and "contested" do not appear in the gate.
- Python was refused, so the prototype is unexecuted.

## 10. Files

- `CLA-601_scripts/README.md`: programs as run, inputs, outputs, traps.
- `CLA-601_scripts/legs601.jsonl`: 34,428 legs with vacancy, share and 2023 steam fields.
- `CLA-601_scripts/legs_mv2426.jsonl`: 25,321 legs from 2024–26 with CLA-594 early and late ITT moves and the starter-change flag.
- `CLA-601_scripts/a1_steam_role_2023.json`, `a3_vac_role.json`, `a3b_fresh_by_season.json`, `a4_wf_fresh_offset.json`, `a5_fresh_contrast.json`, `a6_live_half.json`, `a7_steam_oos_2426.json`, `a8_h2_fresh_itt_drop.json`: result tables.
- `CLA-601_scripts/half_raw.jsonl`, `half_all.jsonl`, `half.jsonl`, `half_legs.jsonl`, `half_tables.jsonl`, `README_half.md`: halftime extract (fork).
- `CLA-601_scripts/receiver_live_gate.py`: prototype gate, not executed.

Reference state: `research/live_snipe/preplacement_gate.py` (4,219 lines) as read at about 04:50 PT on 2026-12-28.
