# CLA-093: Basketball Index and Cleaning the Glass Integration for NBA Floors, Ceilings and Breakouts

Author: Claude Architect (Worker 4). Written 2026-12-26 (PT). Research, spec and prototype only: no production code, bet, RFQ, daemon or database was touched.

Evidence labels: **[V]** read directly from a file, **[C]** computed in this session with `jq`, **[L]** uses a vendor value from the Dec 26 snapshot on earlier games (leak-suspect, descriptive only), **[U]** unverified.

---

## Executive summary

1. **The two feeds do not contain the fields the brief names first.** There is no rebound-chance, potential-assist, box-out or player shot-location column in any of the 11 captured files. Basketball Index (BBI) has no rebounding metric at all; Cleaning the Glass (CtG) has player usage, scoring efficiency, assist rate and on/off four-factor differences, and shot location only at team level (§2, §3). Rebound chances and potential assists are NBA tracking fields that are not on disk.
2. **Coverage is not the problem.** Of 13,215 graded Kalshi NBA legs (Dec 3–25), BBI covers 100% and CtG 99.92%. All 894 vendor rows map to an ESPN athlete id through the dated crosswalk (§4).
3. **The capture is one snapshot (Dec 26, 09:25 PT), so no vendor number can be backtested.** I built leak-free "twins" of the vendor fields from local box scores and validated them against the snapshot: usage r = 0.935, assist rate 0.989, minutes per game 0.990, shot creation 0.93 (§5). All backtests below use twins, walk-forward, 28 test dates.
4. **Rebound ceilings: the usable signal is per-minute rebound rate × current-role minutes, with a centre flag. It is a local-data feature; the vendor role label adds nothing over ESPN position** (Brier difference 0.0000 ± 0.0001). On 11,683 out-of-sample rung rows the feature ladder improves Brier from 0.0578 to 0.0572 (−0.0006 ± 0.0002). The gain sits where the baseline is badly wrong: promoted players (last-3 minutes ≥ 1.4× their 20-game mean) reach a ceiling rung 9.9% of the time against 5.3% predicted by the last-20 shape; promoted centres 18.4% against 6.7% (§6.3).
5. **Against real Kalshi asks the signal is suggestive, not proven.** On 1,339 real rebounds NO legs the ask is already calibrated (hit 86.0%, ask 86.2%) and no arm beats it on Brier (ask 0.114, best arm 0.117). But the 192 legs the feature ladder called overpriced by 5+ points hit 85.9% against a 91.3% ask (−5.3 ± 2.1 points, date-clustered), with a monotone dose response; the shape-only ladder shows no such effect. After controlling for ask band the effect is −2 to −5 points at z ≈ 1.4–2.0. I examined about 18 cells, so this is a shadow candidate, not a rule (§6.4–6.5).
6. **The Vučević case is real and dated Dec 26, not earlier.** Ten tickets placed Dec 26 ($49.78 staked) carried Orlando 12+ rebounds NO legs; Vučević and Wendell Carter Jr. both finished on exactly 12. Production projected Vučević at 18.6 minutes when his last three games were 33, 31 and 26. The rate × recent-minutes arm puts his 12+ chance at 18–19% (fair NO ≈ 0.81) against an ask of 0.89 and a production model probability of 0.934. The vendor feeds would **not** have flagged it on their own: CtG lists him at 14.6 minutes per game, as stale as production. The flag needs the BBI/ESPN "big" label plus our own last-3 minutes (§6.6).
7. **Star scoring floors: usage, shot-profile and minutes-trend twins add nothing** (Brier unchanged or worse). The one feature with signal is opponent defence: star floors hit 2.9 points below the ladder against top-third defences and 3.8 above against bottom-third (spread z ≈ 2.9 in box scores; in the continuous fit z ≈ 1.8). Real YES legs lean the same way (stars: −3.2 ± 4.8 and +6.2 ± 3.8 against ask) but are underpowered (§7).
8. **Model-versus-ask disagreement in the confident direction is a trap in both tests.** Where a ladder said a leg was underpriced by 3+ points, the market was right and the ladder was wrong by 8.5 points (rebounds NO) and 10.7 points (points YES). Use these features as one-sided vetoes only (§6.4, §7.4).
9. **Placement status.** Production gate BP-87 (since 3:08 PM PT Dec 26) refuses every rebounds NO leg below 16+; 0 of the 1,339 backtested legs would pass it. The ceiling flag is therefore shadow evidence for a later owner decision, a check on 16+ legs, and a Dabble input (§6.8).
10. **Delivered:** field map (§3), exact feature definitions and thresholds (§8), a joined vendor table and four walk-forward extracts beside this report, prototype Python (§9, not executed: Python is refused in this runner), shadow schema and wiring (§10), promotion criteria with sample-size arithmetic (§11).

---

## 1. Scope, method, limits

**Read.** All 11 vendor CSVs and both manifests; the dated crosswalk `research/matchup_features/cos100_paid_feeds/normalized/2026-12-26/crosswalk_players_2026-12-26.csv`; CLA-047 and CLA-048 (inventory, schema facts, decisions); `research/discovery/niche_micro_stats_catalog.md`; the BP-87 constants in `research/live_snipe/preplacement_gate.py` (lines 3547–3563 as read at 20:00 PT); the Dec 26 rows of `data/real_kalshi_combos.jsonl`; `data/predictions/nba_2026-12-26_1345.json`.

**Computed.** Inline `jq` only. Inputs: the vendor CSVs; the CLA-082 player-game panel (`CLA-082_scripts/pg82.jsonl`, 3,965 player-games, 389 players, 35 slate dates Nov 4–Dec 25, strictly prior-game windows); the CLA-067 play-by-play feature table; the CLA-053 real-leg panel (13,215 graded Kalshi NBA legs, Dec 3–25, with ask, production calibrated probability and result).

**Limits.**
- Python and DuckDB are refused in this runner. The §9 Python prototype was **not executed**; its golden values come from the `jq` passes that were. No parquet or SQLite file was opened.
- One season, 28 out-of-sample dates, 15 dates with real legs. Local box scores cover 344 of the 457 games in the vendor snapshot, with a gap from Nov 18 to Nov 30.
- The real-leg panel holds standard tickers only (no `*PROT`). Hit rates for YES legs in §7.4 are for standard settlement and must not be read across to Protected Picks legs.
- Vendor metric meanings are from memory **[U]**; no formula here depends on them.
- No web access; nothing external was fetched.

---

## 2. Inventory of the capture [V]

Both feeds: one snapshot, `captured_at_pt = 2026-12-26T09:25:38-08:00`. First slate a vendor value may touch: **2026-12-27**.

| Feed | File | Rows | Entity | Content |
|---|---|---:|---|---|
| BBI | `lebron_2026-12-26.csv` | 505 | player | LEBRON, O-LEBRON, D-LEBRON, WAR, offensive and defensive talent grades |
| BBI | `offensive_grades_2026-12-26.csv` | 505 | player | Playmaking, finishing, shot creation, rim creation and making, passing creation volume, on-ball gravity, self-created efficiency |
| BBI | `defensive_grades_2026-12-26.csv` | 505 | player | Rim protection, rim deterrence, matchup difficulty, help defence, perimeter isolation defence, defensive playmaking, post defence, guarded O-LEBRON |
| CtG | `players_offensive_overview` | 389 | player × team stint | MIN, MPG, usage, points per 100 shot attempts (PSA), AST%, AST:Usg, TOV% |
| CtG | `players_onoff_efficiency` | 389 | player × team stint | On-minus-off differences: points per possession, eFG%, TOV%, ORB%, FT rate, both ends |
| CtG | `league_summary`, `league_four_factors` | 30 + average | team | Efficiency, four factors for and against, last-two-weeks block |
| CtG | `league_{offense,defense}_shooting_{frequency,accuracy}` | 30 + average | team | Shot share and accuracy by zone (rim, short mid, long mid, corner three, non-corner three), for and against |

Every BBI file repeats nine identity columns, including `off_archetype` (7 values) and `role_line` (`<offensive role> • <defensive role>`; 13 and 7 values). CLA-047 §1 and CLA-048 §2 hold the full column dictionaries; I re-read the files and found nothing that contradicts them.

**Joined table built here [C]:** `CLA-093_scripts/feed_players.jsonl`, 894 rows (505 BBI + 389 CtG), each carrying the ESPN `athlete_id` from the crosswalk. 0 rows unmapped. The 389 CtG rows are 384 distinct players (the other 5 rows are second team stints); all 384 also have a BBI row.

---

## 3. Field-to-feature map

### 3.1 What the brief asks for versus what is captured

| Wanted | In the capture? | Best captured proxy | Twin used for backtesting | Fidelity [C] |
|---|---|---|---|---|
| Rebound chances | **No** (not in BBI or CtG exports) | BBI defensive role `Anchor Big` / `Mobile Big`; BBI `Rim Protection pct` | Share of available rebounds while on floor, and rebounds per 36 | Role separates rebound share cleanly (table below). Rim protection r = 0.48 with rebound share; rim deterrence 0.18 |
| Potential assists | **No** | CtG `AST%`, `AST:Usg`; BBI `Passing Creation Volume` | Assists ÷ teammate field goals while on floor; assists per 36 | CtG AST% r = 0.989; AST:Usg 0.936; BBI passing creation r = 0.93 with assists per 36 |
| Role | Yes (BBI archetype and role line) | — | ESPN position; start share; minutes | For rebounds, role ≈ position (§6.2) |
| Matchup difficulty | Yes, as a player's defensive assignment quality (BBI `Matchup Difficulty`, `Guarded O-LEBRON`) | Opponent's top stopper; opponent minutes-weighted D-LEBRON | Opponent points allowed, as-of | Not directly comparable; see §7 |
| Garbage-time-filtered on/off | Yes (CtG on/off), filter setting not recorded | On/off ORB% and points per possession | None. CLA-048 put signal share at 0.24–0.41 | On/off ORB% versus player rebound share: r = +0.21 (offence), −0.23 (defence) |
| Shot location | Team level only (CtG zone tables). **No player shot-location file** | Opponent zone frequency and accuracy allowed | Player rim attempts per 36 and three-point dependence from play-by-play | BBI rim creation versus drives per 36: r = 0.81 |
| Usage | Yes (CtG `Usage`) | — | (FGA + 0.44 FTA) share while on floor | r = 0.935; mean gap +0.26 points, SD 2.2 (twin omits turnovers) |
| Scoring efficiency | Yes (CtG `PSA`) | — | Points per 100 (FGA + 0.44 FTA) | r = 0.885 |
| Minutes | Yes (CtG `MPG`, `MIN`; BBI `min`) | — | Box minutes | MPG r = 0.990; BBI minutes r = 0.976 on 75% of games |

Fidelity sample: 316 players with at least 200 local box minutes and a BBI row.

**Rebound share by vendor label [C]** (share of available rebounds while on floor, season to date, same 316 players):

| BBI defensive role | Players | Rebound share | Rebounds per 36 |
|---|---:|---:|---:|
| Anchor Big | 52 | 16.9% | 11.0 |
| Mobile Big | 15 | 13.4% | 8.7 |
| Helper | 71 | 10.4% | 6.7 |
| Wing Stopper | 31 | 9.3% | 6.0 |
| Point of Attack | 59 | 8.1% | 5.3 |
| Low Activity | 20 | 7.5% | 4.9 |
| Chaser | 68 | 6.3% | 4.1 |

ESPN position gives nearly the same split (C 16.7%, F 11.0%, G 7.2%) and CtG `Pos` too (Big 15.2%, Forward 9.3%, Wing 8.1%, Point 6.9%, Combo 6.6%). Rebound share and rebounds per 36 are the same number in practice (r = 0.998), so the share adds nothing once the per-36 rate is in the model.

### 3.2 Pages to add to the capture

In priority order: (1) NBA tracking rebounding and passing tables (rebound chances, contested share, potential assists; listed as a free public source in the micro-stats catalog, rows NBA-01 and NBA-03); (2) CtG player shooting frequency and accuracy by zone; (3) CtG player rebounding rates; (4) CtG lineup table. Until these exist, "rebound chances" and "potential assists" in any downstream spec mean the twins in §8.

---

## 4. Coverage [C]

| Population | Rows | BBI | CtG | Both |
|---|---:|---:|---:|---:|
| Graded Kalshi NBA legs, Dec 3–25 | 13,215 | 13,215 (100%) | 13,205 (99.92%) | 13,205 |
| — points legs | 3,470 | 3,470 | 3,466 | 3,466 |
| — rebounds legs | 3,744 | 3,744 | 3,741 | 3,741 |
| — assists legs | 2,581 | 2,581 | 2,580 | 2,580 |
| — threes legs | 3,420 | 3,420 | 3,418 | 3,418 |
| Distinct leg players | 245 | 245 | 243 | 243 |
| Player-games, Nov 4–Dec 25 (8+ prior games) | 3,965 | 3,965 (100%) | 3,886 (98.0%) | 3,886 |
| — mean minutes ≥ 15 | 3,296 | 3,296 | 3,296 (100%) | 3,296 |
| — mean minutes < 15 | 669 | 669 | 590 (88.2%) | 590 |
| Player-games, Dec 19–25 | 492 | 492 (463 with BBI minutes ≥ 200) | 483 (98.2%) | 483 |

The two leg players without a CtG row are Donte DiVincenzo and Jalen Duren (5 legs each). Players missing from CtG in the last week all average under 12 minutes. Coverage is measured against the Dec 26 snapshot; a call-up or a player returning from a long absence will be missing until the vendor lists him. Rule: a missing row sets the vendor weight to 0 and a `*_absent` flag; never carry an older row forward (CLA-047 §2 rule 6).

---

## 5. Leak rule and twin validation

**Rule.** A vendor value captured on date D may be joined only to slates on D+1 or later. Both feeds therefore start on 2026-12-27 and have zero backtestable history. Joining the Dec 26 snapshot to earlier games gives each game a feature that already contains its own result (CLA-085 measured this on the KenPom snapshot).

**What I did instead.** Every model input in §6 and §7 is a twin computed from games strictly before the one being predicted. Two arms use a vendor value and are marked [L]: the BBI big-role flag in rebound arm A2 and the CtG usage and opponent D-LEBRON pair in floor arm FL. Both are season-level descriptors, so the leak is small (one game in about 30), and neither arm beat its leak-free counterpart, which is the safe direction for that comparison.

**Twin fidelity** is in the last column of §3.1. Reading: the fields CtG does supply (usage, assist rate, minutes) can be reproduced from our own box scores at r = 0.94–0.99. Their value going forward is the garbage-time filter and the vendor's possession accounting, not new information.

---

## 6. Rebound-ceiling risk

### 6.1 Design

- **Rows.** Every player-game with 8+ prior games and a 20-game mean of at least 5 minutes, crossed with Kalshi rungs k ∈ {4, 6, 8, 10, 12, 14, 16} where `mean + 2 ≤ k ≤ mean + 9` (the region where a NO leg is offered). 13,686 rows; outcome y = 1 if rebounds ≥ k.
- **Folds.** Slate dates split into five chronological blocks; four expanding folds, each trained only on earlier blocks. Test windows: Nov 11–17 (3,048 rows), Dec 1–7 (2,304), Dec 8–15 (2,791), Dec 16–25 (3,540). Test total 11,683 rows, 781 events (6.68%), 28 dates.
- **Arms** (ridge logistic, 7 Newton steps; `z = (k − 0.5 − m) / sqrt(m + 1)`, shape vector `[1, z, z², ln(m + 1) − 1.8]`):

| Arm | Inputs | Purpose |
|---|---|---|
| A0 | Shape on the last-20 mean `m` | Baseline: what a 20-game average knows |
| A1 | A0 + `g = ln(clip(L3 minutes ÷ mean minutes, 0.5, 3))`, `g·z` | Minutes trend |
| A2 [L] | A1 + BBI big role (`Anchor Big` or `Mobile Big`), role × `g` | Vendor role label |
| A2e | A1 + ESPN centre flag, centre × `g` | Leak-free twin of A2 |
| A3 | A2e + opponent and team missed shots (as-of), frontcourt vacancy | "Rebound chance environment" twin |
| M-s | Shape on `m* = R36 × L3 ÷ 36`, + centre | Per-minute rate at last-3 minutes |
| M-b | Shape on `m* = R36 × (L3 + mean minutes) ÷ 72`, + centre | Rate at blended minutes |
| M-m | Shape on `m* = R36 × max(L3, mean minutes) ÷ 36`, + centre | Rate at upside minutes |

`R36` = rebounds per 36 over the previous 20 games; `L3` = mean minutes of the previous 3 games.

### 6.2 Out-of-sample results, box scores [C]

Brier score; difference from A0 with a date-clustered standard error.

| Arm | All rows (n = 11,683) | Δ vs A0 | Log-loss Δ | Last fold, Dec 16–25 (n = 3,540) | Rung 12 only (n = 2,115, 74 events) |
|---|---:|---:|---:|---:|---:|
| A0 shape | 0.0578 | — | — | 0.0575 | 0.0312 |
| A1 + minutes gap | 0.0573 | −0.0004 ± 0.0002 | −0.0024 ± 0.0010 | 0.0568 | 0.0311 |
| A2 + BBI role [L] | 0.0572 | −0.0005 ± 0.0002 | — | 0.0562 | 0.0307 |
| A2e + ESPN centre | 0.0573 | −0.0005 ± 0.0002 | −0.0028 ± 0.0011 | 0.0563 | 0.0311 |
| A3 + environment, vacancy | 0.0572 | −0.0006 ± 0.0004 | — | 0.0560 | 0.0311 |
| M-s rate × L3 | 0.0574 | −0.0004 ± 0.0003 | — | 0.0564 | 0.0312 |
| M-b rate × blend | 0.0572 | −0.0006 ± 0.0002 | −0.0033 ± 0.0008 | 0.0563 | 0.0311 |
| M-m rate × max | 0.0573 | −0.0005 ± 0.0002 | −0.0026 ± 0.0010 | 0.0562 | 0.0313 |

- **Vendor role versus ESPN position:** A2 − A2e = −0.0000 ± 0.0001 over all rows and −0.0004 ± 0.0003 at rung 12. The BBI role label carries no measurable rebound information beyond position.
- **Environment and vacancy (A3)** add nothing reliable (−0.0001 over A2e, inside its error).
- The pooled gain is small (about 1% of Brier) but consistent across arms and largest in the most recent fold (−0.0012 ± 0.0004).

**Calibration** (predicted → observed, all rungs):

| Predicted band | A0 n | A0 | M-b n | M-b | A2e n | A2e |
|---|---:|---|---:|---|---:|---|
| under 3% | 5,122 | 1.4 → 1.1 | 5,240 | 1.3 → 1.0 | 5,173 | 1.2 → 1.0 |
| 3–6% | 2,099 | 4.3 → 4.8 | 2,048 | 4.3 → 4.6 | 2,059 | 4.4 → 4.4 |
| 6–10% | 1,570 | 7.8 → 8.3 | 1,527 | 7.9 → 8.6 | 1,554 | 7.9 → 8.6 |
| 10–15% | 1,296 | 12.4 → 13.3 | 1,236 | 12.4 → 12.7 | 1,301 | 12.3 → 12.7 |
| 15–22% | 1,342 | 18.2 → 19.8 | 1,133 | 18.1 → 19.8 | 1,150 | 18.1 → 19.9 |
| 22–32% | 254 | 23.3 → 22.8 | 432 | 25.1 → 23.8 | 396 | 25.3 → 24.0 |
| 32%+ | 0 | — | 67 | 36.8 → 29.9 | 50 | 35.7 → 34.0 |

All arms are calibrated to within about 1.5 points below 22%. M-m over-predicts its top band (38.4 → 26.0, n = 100), so the shadow caps every arm at 0.30.

### 6.3 Where the 20-game baseline fails [C]

Observed ceiling rate against each arm, by minutes ratio `L3 ÷ mean minutes`:

| Cell | Rows | Events | Observed | A0 | M-b | M-m |
|---|---:|---:|---:|---:|---:|---:|
| Promoted (ratio ≥ 1.40) | 734 | 73 | **9.9%** | 5.3% | 8.7% | 11.2% |
| Promoted and centre | 103 | 19 | **18.4%** | 6.7% | 15.8% | 20.4% |
| Rising (1.15–1.40) | 1,799 | 145 | 8.1% | 6.2% | 8.0% | 8.8% |
| Flat (0.87–1.15) | 7,391 | 492 | 6.7% | 6.7% | 6.5% | 6.2% |
| Falling (≤ 0.87) | 1,759 | 71 | 4.0% | 5.9% | 4.3% | 5.0% |
| All centres | 1,664 | 187 | 11.2% | 7.7% | 11.0% | 11.5% |
| Mean minutes < 15 | 2,081 | 139 | 6.7% | 5.0% | 6.0% | 6.7% |

In the promoted cell Brier falls from 0.0827 to 0.0774 (−0.0053 ± 0.0021). A 20-game average under-states a promoted player's ceiling risk by almost half, and a promoted centre's by almost two thirds.

At rung 12 by BBI defensive role [L]: Anchor Big 9.2% observed against 6.0% from A0 (436 rows, 40 events); Mobile Big 5.9% against 3.9% (118, 7); every perimeter role is at or below A0 (Helper 2.7% vs 3.6%; Wing Stopper 2.3% vs 3.4%; Point of Attack 1.1% vs 1.9%; Chaser 1.0% vs 1.2%; Low Activity 0 of 116).

### 6.4 Real Kalshi rebounds NO legs [C]

1,339 graded NO legs joined to the out-of-fold rows (15 slate dates, Dec 3–25). "Leg hit" means the NO won. Errors are date-clustered.

| Probability source | Brier |
|---|---:|
| Kalshi ask | 0.114 |
| Production calibrated probability | 0.113 |
| 50/50 blend of production and A2e | 0.114 |
| A2e / M-b / M-m | 0.117 |
| A0 shape | 0.118 |

**The ask is calibrated and no arm beats it.** Hit 86.0%, ask 86.2% (−0.2 ± 1.3). Production's calibrated probability is within 3 points of the ask on 1,331 of 1,339 legs, so it is the ask restated and cannot act as an independent check.

Hit rate minus ask by cell:

| Cell | Legs | Hit | Ask | Hit − ask |
|---|---:|---:|---:|---:|
| All | 1,339 | 86.0% | 86.2% | −0.2 ± 1.3 |
| Rung 12 | 133 | 85.0% | 86.0% | −1.1 ± 3.1 |
| Rungs 10–14 | 344 | 81.7% | 82.3% | −0.6 ± 3.0 |
| Rung 16+ | 45 | 86.7% | 83.6% | +3.0 ± 4.5 |
| BBI big role [L] | 299 | 79.9% | 80.9% | −0.9 ± 3.3 |
| Not a big | 1,040 | 87.8% | 87.8% | 0.0 ± 1.1 |
| Promoted (ratio ≥ 1.40) | 65 | 75.4% | 82.8% | −7.4 ± 5.5 |
| Production minutes 5+ below L3 | 70 | 87.1% | 83.9% | +3.3 ± 4.5 |
| **A2e says overpriced by 5+ points** | **192** | **85.9%** | **91.3%** | **−5.3 ± 2.1** |
| A2e says overpriced by 3+ points | 383 | 87.7% | 91.1% | −3.4 ± 2.2 |
| A2e within ±3 of ask | 565 | 90.3% | 88.2% | +2.1 ± 1.6 |
| A2e says underpriced by 3+ points | 391 | 78.3% | 78.7% | −0.4 ± 2.3 |

Readings:
- **A role label is not a veto.** Bigs' NO legs are priced correctly on average. This repeats the CLA-082 finding that box-score breakout flags do not by themselves beat the ask.
- **The overpriced cell is the candidate.** Where the feature ladder puts the NO at least 5 points below the ask, the leg hit 5.3 points below the ask.
- **The underpriced cell is a trap.** Where A2e said NO was worth 86.8% against an ask of 78.7%, it hit 78.3%. The market knew something the ladder did not. Never use these arms to add a leg or raise a size.

### 6.5 Stress tests of the overpriced cell [C]

**Dose response** (A2e NO probability minus ask):

| Model − ask | Legs | Ask | Hit − ask |
|---|---:|---:|---:|
| ≤ −8 | 67 | 0.914 | −6.3 ± 4.6 |
| −8 to −5 | 125 | 0.912 | −4.8 ± 3.2 |
| −5 to −3 | 191 | 0.909 | −1.4 ± 2.7 |
| −3 to 0 | 346 | 0.896 | +3.5 ± 1.7 |
| 0 to +3 | 219 | 0.860 | −0.1 ± 2.2 |
| +3 to +6 | 167 | 0.834 | −0.7 ± 4.2 |
| +6 to +10 | 133 | 0.783 | +2.1 ± 2.1 |
| ≥ +10 | 91 | 0.706 | −3.5 ± 3.9 |

Monotone on the overpriced side, flat on the other.

**Is it the features or just the shape?** The same split on the shape-only arm A0 shows nothing: −5 or worse, +0.2 ± 1.2 (215 legs); −5 to −3, −1.2 ± 1.9 (199). The effect comes from the minutes-gap and centre terms.

**Is it just "high asks under-perform"?** Partly. By ask band alone: 0.90–0.93 is +4.2 ± 1.7 and 0.93+ is −1.6 ± 1.5, so there is no general high-ask shortfall. Within ask ≥ 0.90, flagged legs run −1.9 ± 1.9 (131) against +1.3 ± 1.3 unflagged (407): a 3.2-point gap, z ≈ 1.4. Within 0.85–0.90, legs flagged at 3+ run −5.3 ± 2.7 (77) against +0.1 ± 2.0 (241): z ≈ 1.6. On the M-m arm, flagged legs with ask under 0.90 hit 73.8% against 83.5% (−9.6 ± 6.9, 65 legs). The effect is concentrated below a 0.90 ask.

**Is it one bad night?** No: 27 misses on 192 flagged legs against 16.7 expected at the ask, spread over 12 of 15 dates; no date contributes more than 4.

**Verdict.** Direction, dose response and the feature-versus-shape contrast all agree. Size after controls is 2–5 points at z ≈ 1.4–2.0, from roughly 18 cells inspected on 15 dates. That supports a logged shadow flag with fixed thresholds (§8.3), not a production veto.

### 6.6 The Dec 26 Orlando case [V][C]

- **Tickets.** Ten tickets placed Dec 26 between 9:18 AM and 1:56 PM PT (20–43 legs, $4.92–$5.00 each, **$49.78 total**) carried Wendell Carter Jr. 12+ rebounds NO at an ask of 0.86. The last two (1:55 and 1:56 PM) also carried Nikola Vučević 12+ rebounds NO at 0.89. Both players finished with exactly 12. The settlement rows for those two tickets list those two legs as their only misses; each ticket staked $4.98 for a potential $245.09.
- **Production view of Vučević at 1:45 PM:** projected minutes 18.6; model probability of the NO 0.934; calibrated 0.896; ask 0.89.
- **What the as-of data said** (through his last game on disk, Dec 21; his Dec 23 game, 8 rebounds, is not on disk):

| | Vučević | Carter Jr. |
|---|---:|---:|
| Last-20 mean rebounds | 4.1 | 8.85 |
| Rebounds per 36 | 10.8 | 10.3 |
| Last-20 mean minutes | 13.7 | 31.1 |
| Last-3 minutes | 30.0 (33, 31, 26) | 27.3 |
| 12+ games in window | 0 of 20 | 1 of 20 |
| P(12+), A0 shape on mean | 1.0% | 16.4% |
| P(12+), M-b blend | 7.5% | 16.9% |
| P(12+), M-s rate × L3 | **18.8%** | 12.7% |
| P(12+), M-m rate × max | **17.9%** | 17.1% |
| Fair NO from M-m | 0.821 | 0.829 |
| Ask | 0.89 | 0.86 |
| M-m minus ask | **−6.9 points** | −3.1 points |

Weights: the all-data fit (13,686 rows through Dec 25), centre flag = 1 for both.

- **Vučević is the promoted-centre pattern of §6.3.** His per-minute rate was that of a starting centre (10.8 per 36) and his role had changed four games earlier. Production priced him at 18.6 minutes. At 30 minutes his expected rebounds are 9.0, not 5.6. The M-m and M-s arms flag the leg at the 5-point threshold; A2e (about 5%, hand-scored with the fold-4 weights) and M-b (7.5%) do not, because a log-ratio adjustment to a 4.1 mean cannot represent a doubling of minutes. That is why §8.3 defines the role-change flag on M-m.
- **Carter Jr. was an ordinary 14–17% outcome** priced at 14%. No arm flags him at 5 points; M-m flags him at 3.
- **What the feeds contribute.** BBI: `Versatile Big • Anchor Big`, 389 minutes. CtG: `Big`, 14.6 minutes per game, usage 16.0%. The vendor minutes are season averages and are as stale as production's projection. The feeds supply the role class; the alarm comes from our own last-3 minutes. A feed-only integration would have missed this leg.
- **Earlier date.** The Dec 23 Vučević 12+ rebounds NO (ask 0.90) won with 8 rebounds. There is no Vučević rebounds bust in the ledger before Dec 26.

### 6.7 Do two bigs in one game bust together? [C]

Frontcourt players averaging 6+ rebounds and 15+ minutes (735 player-games); event = rebounds at least 3 above own 20-game mean (base rate 16.2%).

| Pair type | Pairs | Both exceed | Expected if independent |
|---|---:|---:|---:|
| Same team | 405 | 2.7% (11) | 2.5% |
| Opposing teams | 581 | 2.9% (17) | 2.4% |

No detectable dependence in either direction at this sample size. The Dec 26 double bust is consistent with two independent 14–18% events (joint about 2.5–3%). I do not propose a same-game rebound pairing rule.

### 6.8 Placement status against the production gate [V]

`BP87_EXTREME_TAIL_NO_MIN_RUNG = {"KXNBAREB": 16.0, "KXNBAPTS": 35.0}`, with side ask ≥ 0.92 and model probability ≥ 0.92, and `MAX_TICKETS_PER_NO_LEG_SLATE = 1`. An owner instruction from 3:08 PM PT Dec 26, after the tickets above were placed. **0 of the 1,339 backtested rebounds NO legs satisfy it.** So:

- No leg studied in §6.4 is placeable today. Nothing here asks to relax BP-87.
- The flag is useful for (a) shadow evidence on whether a role-relative rule could later replace a flat rung floor (owner decision), (b) checking 16+ legs on promoted centres, where a flat rung is weakest, and (c) Dabble leg selection.
- Standing rule applied: if the safer rung for a player (16+) is at its one-ticket cap, **switch to a different player**. Never drop to 14+ or 12+ on the same player.

---

## 7. Star scoring floors

### 7.1 Design

- **Rows.** Player-games with 20-game mean minutes ≥ 24 and mean points ≥ 12, crossed with rungs k ∈ {5, …, 35} where `mean − 20 ≤ k ≤ mean − 4`. Outcome y = 1 if points ≥ k. 3,067 rows; 2,556 out-of-sample (243 misses, hit 90.5%). **Stars** = mean points ≥ 20 and mean minutes ≥ 28: 1,233 rows, 118 misses, 44 players, 28 dates.
- **Arms.**

| Arm | Adds | Vendor field it stands in for |
|---|---|---|
| F0 | Shape on last-20 mean | — |
| F1 | Minutes trend `ln(clip(L3 ÷ mean, 0.5, 1.5))`, minutes SD | CtG MPG stability |
| F2 | Free-throw share of scoring attempts, unassisted share of makes, three-point dependence | BBI shot creation, rim creation; CtG shot location |
| F3 | Opponent points allowed (as-of), spread beyond 6 | CtG defensive efficiency, BBI team D-LEBRON; garbage-time risk |
| FL [L] | CtG usage, opponent minutes-weighted D-LEBRON | The vendor values themselves |

### 7.2 Out-of-sample results [C]

| Arm | Brier, all (n = 2,556) | Brier, stars (n = 1,233) | Stars: Δ vs previous arm |
|---|---:|---:|---:|
| F0 shape | 0.0796 | 0.0782 | — |
| F1 + minutes | 0.0797 | 0.0789 | +0.0007 ± 0.0003 (worse) |
| F2 + shot profile | 0.0803 | 0.0788 | −0.0001 ± 0.0008 vs F1 |
| F3 + opponent, spread | 0.0805 | **0.0772** | −0.0017 ± 0.0010 vs F1 (log loss −0.0078 ± 0.0042) |
| FL vendor [L] | 0.0798 | 0.0786 | −0.0003 ± 0.0010 vs F1 |

Star calibration under F0: 75.5 → 74.4 (n = 242), 83.6 → 84.8 (151), 90.8 → 92.7 (151), **94.4 → 90.6 (192)**, 98.5 → 99.2 (497). The 93–96% band runs 3.8 points low (z ≈ 1.8). Stars with F1 ≥ 0.90: 782 rows, 30 misses, hit 96.2%.

### 7.3 Which fields move a star's floor [C]

Observed minus F1, stars only, by tercile of each feature:

| Feature | Low third | Middle | High third | Reading |
|---|---:|---:|---:|---|
| Opponent points allowed (as-of) | −2.9 ± 1.7 | −1.2 ± 2.2 | **+3.8 ± 1.5** | Strong defences cost the floor; weak ones protect it. Spread 6.7 points, z ≈ 2.9 |
| Opponent D-LEBRON, vendor [L] | +1.2 ± 1.7 | +0.9 ± 2.0 | −2.3 ± 2.1 | Same direction, weaker |
| Three-point dependence | +1.7 ± 1.9 | +1.0 ± 1.5 | −2.9 ± 2.3 | Direction matches CLA-047's dispersion hypothesis; z ≈ 1.5 for the spread |
| Free-throw share | −1.3 ± 2.8 | +1.5 ± 1.8 | −0.4 ± 1.9 | Nothing |
| Unassisted share of makes | +1.0 ± 1.6 | −2.6 ± 2.3 | +1.3 ± 1.4 | Nothing |
| CtG usage, vendor [L] | −0.6 ± 1.7 | −0.4 ± 2.1 | +0.6 ± 1.7 | Nothing |
| Minutes trend | +0.8 ± 1.8 | −0.5 ± 1.6 | −0.5 ± 1.8 | Nothing |

Spread beyond 9 points: floors hit 88.9% against 90.8% predicted (287 rows); otherwise 90.9% against 90.4% (946).

The opponent weight in F3 is positive in all four folds (+0.44, +0.35, +0.29, +0.23) and the large-spread weight negative in all four (−0.49, −0.38, −0.22, −0.17). Both shrink as the sample grows, so the tercile contrast overstates the effect; the continuous estimate (z ≈ 1.7–1.9) is the one to trust.

**Usage, shot creation, on/off and shot-profile fields do not improve a star's floor probability.** They describe the mean, which the last-20 average and the market already hold.

### 7.4 Real Kalshi points YES floor legs [C]

462 standard (non-`*PROT`) YES legs joined, 15 dates.

| Cell | Legs | Hit | Ask | Hit − ask |
|---|---:|---:|---:|---:|
| All | 462 | 82.3% | 83.9% | −1.7 ± 1.9 |
| Stars | 221 | 81.4% | 83.6% | −2.1 ± 3.9 |
| Stars, ask ≥ 0.90 | 55 | 85.5% | 91.7% | −6.3 ± 4.5 |
| Stars vs strong defence (z ≤ −0.4) | 91 | 80.2% | 83.4% | −3.2 ± 4.8 |
| Stars vs weak defence (z ≥ +0.4) | 72 | 90.3% | 84.1% | +6.2 ± 3.8 |
| F3 says underpriced by 3+ | 134 | 76.9% | 81.1% | −4.2 ± 2.3 |
| F3 says overpriced by 3+ | 146 | 82.9% | 84.3% | −1.4 ± 3.1 |

Brier: ask 0.141, production 0.140, F0 0.143, F3 0.146. No arm beats the ask.

- The opponent split leans the right way for stars (9.4-point spread, z ≈ 1.5) but is not established on real legs.
- Where F3 said a YES floor was underpriced by 3+ points it hit 10.7 points below F3 and 4.2 below the ask. Same trap as §6.4.
- High-ask star floors ran 6.3 points under ask on 55 legs. Too few to act on; worth logging, because it is the cell the 90%+ floor strategy lives in.

---

## 8. Feature definitions and thresholds

All windows are the player's previous 20 games played (minimum 8), strictly before tip. `L3` = mean minutes of the previous 3 games. Clip means `clip(x, lo, hi)`.

### 8.1 Vendor layer (forward only, from the Dec 27 slate)

| Feature | Source column | Transform | Use |
|---|---|---|---|
| `bbi_big` | BBI `role_line` defensive token | 1 if `Anchor Big` or `Mobile Big` | Role class for rebound flags; falls back to ESPN `C` when absent |
| `bbi_arch` | BBI `off_archetype` | category (7) | Prior group |
| `bbi_min` | BBI `min` | integer | Exposure; weight 0 under 200 |
| `bbi_pcv_z` | BBI `Passing Creation Volume` | z-score within snapshot, minutes ≥ 200 | Potential-assist proxy |
| `bbi_sc_z`, `bbi_rsc_z` | BBI `Overall Shot Creation`, `Rim Shot Creation` | z-score within snapshot | Usage and rim-pressure proxies |
| `bbi_md` | BBI `Matchup Difficulty` | raw | Identify an opponent's primary stopper |
| `opp_dleb` | BBI `D-LEBRON`, `min` | 5 × Σ(D-LEBRON × min) ÷ Σ min over the opponent's single-team rows | Opponent defence, vendor version |
| `ctg_mpg`, `ctg_min` | CtG `MPG`, `MIN` | raw | Season minutes; compare with `L3` |
| `ctg_usg`, `ctg_psa` | CtG `Usage`, `PSA` | strip `%` | Usage and efficiency level |
| `ctg_astp`, `ctg_astusg` | CtG `AST%`, `AST:Usg` | strip `%` | Potential-assist proxy |
| `ctg_onoff_orb_o`, `ctg_onoff_orb_d` | CtG on/off `OFFENSE: ORB%`, `DEFENSE: ORB%` | strip `%`, `+`; shrink by 0.3 | Logged only |
| `opp_def_ppp` | CtG `league_four_factors` `DEFENSE: Pts/Poss` | minus the `Average` row | Opponent defence, vendor version |
| `opp_zone_*` | CtG defence frequency and accuracy by zone | minus league average | Logged only until player shot-location pages exist |

Use the percentile columns for nothing (CLA-047 fact F1: they are a vendor reference scale, not ranks).

### 8.2 Twin layer (backtestable today)

| Feature | Formula |
|---|---|
| `mu_reb`, `mu_pts` | Mean of the stat over the window |
| `r36` | 36 × Σ rebounds ÷ Σ minutes over the window |
| `pmin` | Mean minutes over the window |
| `ratio` | `L3 ÷ pmin` |
| `is_c` | ESPN position = `C` |
| `reb_share` | Σ rebounds ÷ Σ[(team rebounds + opponent rebounds) × minutes ÷ (team minutes ÷ 5)] |
| `astp_twin` | Σ assists ÷ (Σ team field goals × minutes share − own field goals) |
| `usg_twin` | Σ(FGA + 0.44 FTA) ÷ Σ[team (FGA + 0.44 FTA) × minutes share] |
| `opp_def_z` | (opponent's as-of mean points allowed, 5+ games − 113.4) ÷ 5 |
| `spread_big` | max(|closing spread| − 6, 0) ÷ 5 |
| `tpd` | 3 × expected threes made ÷ expected points (three-point dependence) |

### 8.3 Rebound-ceiling ladder and flags

```
shape(k, m) = [1, z, z*z, ln(m + 1) - 1.8]      with z = (k - 0.5 - m) / sqrt(m + 1)

p_shape = sigmoid( w0 . shape(k, mu_reb) )
p_blend = sigmoid( wb . (shape(k, r36 * (L3 + pmin) / 72)      + [is_c]) )
p_max   = sigmoid( wm . (shape(k, r36 * max(L3, pmin) / 36)    + [is_c]) )

w0 = [-0.315, -1.312, -0.007, -0.414]
wb = [-0.470, -1.325, -0.018, -0.607, 0.542]
wm = [-0.736, -1.168, -0.065, -0.602, 0.485]
```

Weights are the fit on all 13,686 rows through Dec 25 [C]. Cap every probability at 0.30. Valid only for rungs with `mu_reb + 2 ≤ k ≤ mu_reb + 9`.

Golden values [C]: Vučević (`mu` 4.1, `r36` 10.774, `pmin` 13.7, `L3` 30, centre, k = 12) → `p_shape` 0.010, `p_blend` 0.075, `p_max` 0.179. Carter Jr. (8.85, 10.261, 31.05, 27.333, centre, 12) → 0.164, 0.169, 0.171.

Flags for a rebounds NO leg at rung k with side ask `a` (thresholds fixed now, before any forward data):

| Flag | Condition | Evidence |
|---|---|---|
| `RC_ROLE` | `ratio ≥ 1.40` and (`bbi_big` or `is_c`) and `(1 − p_max) ≤ a − 0.05` | Promoted centres: 18.4% observed vs 6.7% baseline (103 rows). Promoted real NO legs −7.4 ± 5.5 (65). The Dec 26 Vučević leg |
| `RC_OVER5` | `(1 − max(p_blend, p_max)) ≤ a − 0.05` | Feature-ladder overpriced cell: −5.3 ± 2.1 (192 legs, arm A2e); −3.8 on M-m (199) |
| `RC_STALE` | `L3 − production projected minutes ≥ 8` | Diagnostic only. The 5-minute version showed no shortfall (+3.3 ± 4.5, 70 legs) |
| `RC_UNDER` | `(1 − p_max) ≥ a + 0.03` | **Never act on it.** Logged to keep measuring the trap |

`RC_OVER5` in §6.4 was measured on arm A2e, whose all-data weights I did not save. The shadow uses M-b and M-m, which share its inputs; §11 judges the flag on forward data only, so this substitution cannot inflate the result.

### 8.4 Star-floor context flags

For a points YES leg at rung k on a player with `mu_pts ≥ 20` and `pmin ≥ 28`:

| Flag | Condition | Evidence |
|---|---|---|
| `SF_STRONG_D` | `opp_def_z ≤ −0.5` (opponent allows ≤ 110.9 as-of) | Box −2.9 ± 1.7; real star legs −3.2 ± 4.8 |
| `SF_WEAK_D` | `opp_def_z ≥ +0.5` (opponent allows ≥ 115.9) | Box +3.8 ± 1.5; real star legs +6.2 ± 3.8 |
| `SF_BLOWOUT` | `|closing spread| ≥ 9.5` | Box −1.9 vs prediction (287 rows) |
| `SF_3PT_DEP` | `tpd ≥ 0.36` (a starting cut; the evidence is for the top third, whose exact cut-off I did not print) | Box −2.9 ± 2.3. Logged only |

No probability is changed by these flags in shadow. They are stratifiers for the grader.

---

## 9. Prototype code beside this report

Folder: `research/claude_architect/reports/CLA-093_scripts/`

| File | What it is | Executed? |
|---|---|---|
| `feed_players.jsonl` | 894 vendor rows joined to ESPN ids (505 BBI, 389 CtG), numeric fields parsed | Yes, `jq` |
| `reb_oof.jsonl` | Out-of-fold rebound probabilities, arms A0–A3, with features (11,683 rows + 4 weight rows) | Yes |
| `reb_oof_minutes.jsonl` | Arms A0, M-s, M-b, M-m, plus the all-data weights (fold 5) | Yes |
| `ptsfloor_oof.jsonl` | Out-of-fold points-floor probabilities, arms F0–F3 and FL (2,556 rows + 4 weight rows) | Yes |
| `cla093_feed_features.py` | Standard-library Python: vendor CSV parsing, crosswalk join, twin features, ladder, flags, shadow-row writer, self-test on the golden values | **No.** Python is refused in this runner. Run `python3 cla093_feed_features.py --selftest` before any use |
| `README.md` | The `jq` programs that built the extracts, and field guides | Programs were run by hand |

---

## 10. Shadow wiring plan

**Principle.** Log only. No probability, gate, stake or leg list in production changes. Every row is written before tip and never rewritten.

**Daily sequence (PT).**

1. After the paid-feed capture lands, verify each file's SHA-256 against its manifest and that `snapshot_date` is today. On failure write a `feed_stale` marker and continue with twins only.
2. Build the joined vendor table through the dated crosswalk. Assert 0 unmapped rows among players on today's slate; list any slate player with no vendor row.
3. Build twins from local box scores for every player on the slate (strictly prior games).
4. For every Kalshi NBA rebounds NO leg and every points YES leg in the pre-warmed pool, compute the §8 ladder and flags using the leg's latest pre-tip ask.
5. Append rows to a dated shadow file. Proposed path (not created here): `data/shadow/cla093_feed_flags/<slate_date>.jsonl`.
6. Next morning the grader joins settled results and appends outcome rows to a separate file.

**As-of guards.** `feature_asof < tip`; `vendor_snapshot_date < slate_date`; `quote_ts < tip`; a row failing any guard is written with `valid = false` and excluded from grading.

**Shadow row schema.**

| Field | Type | Meaning |
|---|---|---|
| `schema` | string | `cla093.v1` |
| `slate_date`, `written_at_pt` | string | Slate and write time |
| `ticker`, `series`, `side`, `rung` | string, string, string, number | Leg identity |
| `is_prot` | bool | True for `*PROT` tickers. Graded separately; never pooled with standard legs |
| `athlete_id`, `player`, `team`, `opp`, `event_id`, `tip_utc` | strings | Entity and game |
| `ask`, `bid`, `quote_ts` | number, number, string | Pre-tip quote |
| `prod_model_p`, `prod_cal_p`, `prod_proj_min` | numbers | Production values at write time |
| `mu`, `r36`, `pmin`, `l3`, `ratio`, `is_c` | numbers | Twin inputs |
| `p_shape`, `p_blend`, `p_max` | numbers | P(stat ≥ rung), capped at 0.30 (rebound legs) |
| `opp_def_z`, `spread`, `tpd` | numbers | Star-floor context |
| `vendor_snapshot_date`, `bbi_absent`, `ctg_absent` | string, bool, bool | Vendor provenance |
| `bbi_role_def`, `bbi_arch`, `bbi_min`, `ctg_mpg`, `ctg_usg`, `ctg_astp`, `opp_dleb`, `opp_def_ppp` | mixed | Vendor values, logged for later evaluation |
| `flags` | string list | Subset of `RC_ROLE`, `RC_OVER5`, `RC_STALE`, `RC_UNDER`, `SF_STRONG_D`, `SF_WEAK_D`, `SF_BLOWOUT`, `SF_3PT_DEP` |
| `bp87_pass` | bool | Whether the leg would pass the production NO-leg gate as configured that day |
| `valid` | bool | All as-of guards passed |
| `result`, `actual`, `graded_at_pt` | filled by the grader | Outcome |

**Tickets.**

| ID | Work | Owner |
|---|---|---|
| C93-01 | Run the Python self-test; fix until the golden values in §8.3 match to 0.001 | Builder |
| C93-02 | Daily builder for steps 1–5, reading only CSV, JSON and the pre-warmed pool file | Builder |
| C93-03 | Grader: per-flag hit rate, ask, clustered error, Brier of ask, production and each arm | Builder |
| C93-04 | Add the capture pages in §3.2; record CtG's garbage-time filter setting in the manifest | Feed guardian |
| C93-05 | Report to the owner: production minutes projection was 18.6 for a player whose last three games were 33, 31, 26. Check how the forecast weights recent starts | Model owner |
| C93-06 | Verify the `protected_picks: false` field on the ten Dec 26 ticket rows (§12) | Bet Placer |

---

## 11. Promotion criteria

All tests use forward shadow rows only (written from Dec 27 on), `valid = true`, graded, with date-clustered errors. Thresholds are fixed here and are not to be tuned on the forward sample.

| Flag | Becomes | When all of these hold |
|---|---|---|
| `RC_OVER5` | A veto on the flagged rebounds NO leg | (1) ≥ 400 flagged legs on ≥ 25 slate dates; (2) hit − ask ≤ −3.0 points with the upper 95% bound below 0; (3) unflagged legs in the same ask bands at hit − ask ≥ −1.0; (4) the gap holds inside both ask bands 0.85–0.90 and 0.90+ in sign; (5) no single date supplies more than 20% of the flagged misses |
| `RC_ROLE` | A veto, and an input to any proposal that replaces the flat BP-87 rung | (1) ≥ 120 flagged legs on ≥ 20 dates; (2) hit − ask ≤ −5.0 with the upper 95% bound below 0; (3) in box scores, flagged player-games reach the rung within 3 points of `p_max` (calibration) |
| `SF_STRONG_D` / `SF_WEAK_D` | A ranking input for star floors (prefer weak-defence opponents; never a size increase) | (1) ≥ 300 `*PROT` star YES legs per flag; (2) hit-rate gap between the two flags ≥ 4 points with z ≥ 2; (3) Brier of `ask` versus `ask` shifted by the fitted offset improves out of sample |
| Any vendor field | A model input | Beats its twin out of sample on ≥ 40 forward dates by a Brier difference whose 95% interval excludes 0 |

**Sample-size arithmetic.** The backtest produced 192 `RC_OVER5` legs in 15 dates (about 13 per date) with a clustered error of 2.1 points. At 400 legs the error is about 1.5 points, enough to confirm a true −5 at z ≈ 3.4 or reject it; that is about 31 slate dates. BP-87 does not reduce this count, because shadow rows are written for every pooled leg whether or not it is placeable. `RC_ROLE` fired on roughly 35–65 real legs in 15 dates; 120 legs needs 30–50 dates. Star floor legs run at 5–6 per date per defence tercile; 300 per flag needs about 55 dates.

**Demotion.** Any promoted flag is switched back to log-only if its trailing 200 flagged legs show hit − ask above −1.0.

**What is not proposed.** No leg is added, no stake is raised and no rung is tightened on the strength of any arm here. `RC_UNDER` and its points equivalent stay log-only permanently unless a separate study overturns §6.4 and §7.4.

---

## 12. Standing rules

- **Six core sports only.** This report covers NBA; nothing outside NBA, NFL, NHL, NCAAB, NCAAF and MLB appears.
- **Protected Picks.** Every Kalshi parlay keeps Protected Picks enabled, and `*PROT` is mandatory on every YES player prop. The star-floor flags in §8.4 apply to `*PROT` points legs only; the standard-ticker results in §7.4 are background, and the shadow grades `*PROT` separately. Observation for the Bet Placer: the ten Dec 26 ticket rows in `data/real_kalshi_combos.jsonl` examined in §6.6 carry `protected_picks: false` at ticket level and on the rebound legs **[V]**. I did not determine whether that field reflects the live order setting; ticket C93-06 asks for a check.
- **Dabble slips are exactly 16 legs.** If a flag removes a candidate leg, replace it with a leg on a different player so the slip stays at 16.
- **Exposure caps.** If the safer ceiling rung is at its cap, switch to a different player; never drop to a tighter rung on the same player.
- **Probability before price.** Every threshold above is in hit-probability points against a calibrated reference. No quote-EV figure is used.
- **Dollars.** The Dec 26 Orlando rebound legs sat on $49.78 of stakes across ten tickets; the two tickets that lost on those legs alone staked $4.98 each for a potential $245.09 each. The shadow stakes $0.

---

## 13. Open items and decisions

1. **Owner decision:** whether to add the tracking and CtG player pages in §3.2. Without them the feeds cannot supply rebound chances or potential assists, and each uncaptured day is lost.
2. **Model owner:** the stale minutes projection (C93-05) is the direct cause of the 0.934 model probability on the Vučević leg and is fixable without any vendor data.
3. **Unverified [U]:** CtG's garbage-time filter setting; vendor metric definitions; whether Vučević is flagged as a centre in the production roster table (ESPN lists `C`); his Dec 23 and Dec 26 minutes (neither game is on disk).
4. **Risk:** one season and 15 real-leg dates. The §6.5 cell could be noise at the stated z. The promotion rule is built so that noise does not get promoted.
5. **Not tested:** assists legs (the potential-assist proxies reproduce at r ≥ 0.93 from box scores, so the same twin approach applies; CLA-067 covers the play-by-play assist-pool features).

---

## Appendix. Reproduction

Run from the repository root; read-only on `data/`; writes only into `research/claude_architect/reports/CLA-093_scripts/`. Every program is a single-line inline `jq` call. `CLA-093_scripts/README.md` holds the vendor-join program, the row construction and arm definitions of the three fits, and the scoring-pass recipes; the shared solver is the one printed in `CLA-082_scripts/README.md` section 2.

| Step | Inputs | Output |
|---|---|---|
| Vendor join | 5 vendor CSVs + player crosswalk | `feed_players.jsonl` |
| Coverage | `feed_players.jsonl` + `CLA-082_scripts/pg82.jsonl`; + `CLA-053_scripts/nba_panel_box.jsonl` | §4 |
| Twin fidelity | `feed_players.jsonl` + `CLA-067_scripts/pg.jsonl` | §3.1, role table |
| Rebound ladder A0–A3 | `feed_players.jsonl` + `pg82.jsonl` | `reb_oof.jsonl`, §6.2–6.3 |
| Rebound ladder M-s, M-b, M-m | `pg82.jsonl` | `reb_oof_minutes.jsonl`, §6.2–6.3, §8.3 weights |
| Real rebounds NO legs | `reb_oof*.jsonl` + `nba_panel_box.jsonl`, joined on game id, letters-only player name and rung | §6.4–6.5 |
| Dec 26 case | `data/real_kalshi_combos.jsonl`, `data/predictions/nba_2026-12-26_1345.json`, `pg82.jsonl` | §6.6 |
| Pair co-movement | `pg82.jsonl` | §6.7 |
| Points floor ladder | `feed_players.jsonl` + `pg82.jsonl` + `CLA-067_scripts/feat.jsonl` | `ptsfloor_oof.jsonl`, §7.2–7.3 |
| Real points YES legs | `ptsfloor_oof.jsonl` + `nba_panel_box.jsonl` | §7.4 |

Clustered error used throughout: for a per-leg quantity f with mean m over n legs on C dates, `SE = sqrt(C / (C − 1) × Σ_dates (Σ f − n_date × m)²) / n`.
