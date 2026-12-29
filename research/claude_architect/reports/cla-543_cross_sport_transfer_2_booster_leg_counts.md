# CLA-543 — Cross-Sport Transfer: 2. Booster-leg counts

**Run:** 2026-12-28, about 1:30–2:00 AM PT. Claude Architect worker, research only. **Status:** spec and prototype, shadow only. No promotion.
**Reference input:** `research/discovery/all_sport_booster_universe.md` §2 (GB-145). **Lineage:** CLA-172 → CLA-214 → CLA-262 → CLA-305 (booster-leg counts), CLA-298 (booster engine).
**Code and outputs:** `research/claude_architect/reports/CLA-543_scripts/`. Every number below came from the three Python scripts there, run in this session (`python3 -I`) over JSONL extracts that earlier briefs wrote. No database, network call, RFQ, order, production edit or git command. Games dated 2026-12-27 or later are dropped on load (`HOLDOUT`, `cla543_cross_sport_counts.py:18`).

---

## Executive summary

1. **The counting mechanics carry over to all six sports.** I rebuilt one walk-forward booster table per sport from closing lines and finals: 242,121 rung-legs, 21,277 games. The classes are tail total NO, total floor YES, favourite-margin NO and underdog NO; NHL uses absolute rungs. In the 85–98% band the as-of class rate is calibrated in every sport: hit minus p is between −0.35 and +1.59 pp, and every gap is within 1.7 slate-clustered SE (NFL 58,624 legs +0.38; MLB 38,573 +0.33; NHL 28,248 +0.06; NCAAB 19,078 −0.35; NBA 1,791 +1.14; NCAAF 2,164 +1.59).
2. **Booster misses on different games are independent in every sport, and across sports.** The mean within-slate correlation between games is |ρ| ≤ 0.017 for every sport and class except one thin NBA cell. Slate dispersion is 0.75–1.12 everywhere except NCAAF, the thinnest sport (1.87 over 24 slates). Across sports on the same date (858,752 pairs, 230 dates), ρ = −0.0005. So the capacity of a combined board is the sum of each sport's units.
3. **A total and a margin on one game are two independent units only in NCAAB, NBA and, roughly, NFL. In MLB and NHL they are not.** A tail-total NO plus a blowout-margin NO on one game missed together **2.4×** as often as independence predicts in MLB (118 against 48.8; ρ +0.158, SE 0.021) and **1.8–2.1×** in NHL (46 against 25.3 and 39 against 18.7; ρ ≈ +0.08, SE 0.02). The opposite pair, a total floor YES with a blowout NO, almost never missed together (0 against 38.1 in MLB, 0 against 11.8 in NHL, 6 against 38.6 in NFL). CLA-262 §7.9 had found independence on NCAAB only; it does not hold in all sports.
4. **At ticket level the coupling is second-order.** Even with three forced same-game pairs on a six-leg ticket, the walk-forward ρ moves P(at most one miss) by 0.5–0.7 pp. Brier does not separate: MLB +0.00012 (SE 0.00011), NHL −0.00004 (SE 0.00010). It stays an advisory flag plus a "one team-level booster per game in MLB and NHL" preference. That preference is nearly free where slates are deep (NHL Dec: 91% of slates have 4+ games) and agrees with GB-145's same-game RFQ haircut.
5. **The `*PROT` 96c rule transfers to NFL directionally.** Placed NFL `*PROT` YES floors hit 8 of 8 at 96c+, 14 of 17 at 90–95c (ask 92.0c) and 33 of 49 at 80–89c (67% at an 84.6c ask). That is worse than NBA's 81.2% at 85.2c, but it rests on 4 dates. NHL, NCAAB, NCAAF and MLB have **no `*PROT` series**, so they supply no YES player-prop boosters at all.
6. **Supply, not accuracy, is what differs by sport.** In December, NFL slates (one game on most weekdays) and NCAAF bowls (median 3 games, 0% of slates with 6+) cannot fill a game-capped booster block alone. NBA has 4+ games on only 62% of slates, NHL on 91%, NCAAB on 100%. MLB is off-season until late March 2027. The switch-player rule becomes "switch game, then switch sport, then shorten the ticket", never a tighter rung.
7. **No research change is proposed for live tickets.** I wrote two shadow schemas, an exact coupled-pair ticket budget (selftest passes) and promotion criteria (§9). Nothing here reaches the forward t ≥ 3.0 bar.

---

## 1. Scope, standing rules and what ran

| Rule | How this brief handles it |
|---|---|
| Six core sports only | Loaders exist for NBA, NFL, NHL, NCAAB, NCAAF and MLB only. The prototype flags anything else `non_core_sport` (`cla543_xsport_booster_budget.py:68`, selftest group 7) |
| Protected Picks on; `*PROT` mandatory on YES player props | Player-prop evidence comes only from placed `*PROT` YES and NO ceilings. Team-level boosters are lines, not props. Sports without a `*PROT` series contribute zero YES-prop boosters (§5.7) |
| NCAAB | Counted for research. GB-145 and the gate still keep NCAAB off live Kalshi parlays, and nothing here changes that |
| Dabble exactly 16 legs | §5.9 only reads 16-leg slips. Nothing proposes a different count |
| Capped safer rung: switch player, never a tighter rung | Extended to team ladders: switch game, then sport, then shorten (§6.4) |
| Hit probability and calibration over quote EV | Every test scores hit rate, calibration and Brier. Payout appears only as a capacity fact |
| Dollars | Stakes quoted in $ (§8 schema field `stake_usd`) |
| No look-ahead | Each slate's p uses only games on strictly earlier dates (`build_legs`, `cla543_cross_sport_counts.py:123`). The coupling ρ in the walk-forward check is fitted on earlier seasons only |

**Executed:**
- `cla543_cross_sport_counts.py` wrote `legs_<sport>.jsonl` and `results.json`.
- `cla543_extra_cuts.py` wrote `results_extra.json`.
- `cla543_xsport_booster_budget.py --selftest --wf-check`: 8 test groups passed; it wrote `results_wf_coupling.json`.

Seeds are fixed: 543, 5431 and L per ticket size.

---

## 2. What "booster-leg counts" means and what is being transferred

GB-145 §2 counted market-sides at 80–98c, with displayed size of at least 5 and a spread of 5c or less, by sport and series. Later briefs reduced that count to claims that survived testing:

| # | Claim from earlier briefs (NBA, NHL, NCAAB evidence) | Transfer question here |
|---|---|---|
| C1 | The counting probability is the mid, and it is calibrated (CLA-262 §7.1: 16,267 sides, +0.11 pp) | Is a class-level booster probability calibrated in each sport, including NFL, NCAAF and MLB? |
| C2 | Count units, not sides. Unit misses match expected with dispersion near 1 (NBA 0.70, NHL 1.55) | Is dispersion near 1 in every sport, i.e. are boosters on different games independent? |
| C3 | Moneyline and spread on one game are one `margin` unit; total and spread are independent (CLA-262 §7.9, CLA-305, NCAAB only) | Does total ⟂ margin hold in all sports? |
| C4 | Switch player, never drop a rung: +13.2 pp per swapped leg (CLA-262 §7.3), +14.6 pp on real tickets (CLA-305) | What is the team-ladder analog, and is there enough depth by sport? |
| C5 | `*PROT` YES floors split at 96c (CLA-262 §7.4, CLA-210) | Does it hold outside NBA? Which sports even have `*PROT`? |
| C6 | Ticket count budget `exp_miss`, P(at most one miss) separates tickets (CLA-214 / CLA-262 §7.6) | Is the Poisson-binomial budget calibrated per sport, and does it need same-game coupling? |
| C7 | Dabble: booster-grade legs are rare (0.98 per slip at 80%+) | Which sports supply them? |

---

## 3. Data used, per sport

All paths are relative to `research/claude_architect/reports/`. All are JSONL extracts. None is a database.

| Sport | Game table (closing line + final) | Games used | Slates | Window | Scored after | Kalshi placed legs (CLA-305 `ticket_legs_rung.jsonl`, unique, ≤ Dec 26) |
|---|---|---:|---:|---|---|---:|
| NBA | `CLA-085_scripts/nba_feat.jsonl` (DraftKings close `ou`, `fs`, `fm`) | 344 | 49 | 2026-10-20 → 12-25 | 100 games | 5,771 |
| NCAAB | `CLA-061_scripts/feat.jsonl` (`ou`, `sp` = favourite line, `fm`) | 2,233 | 53 | 2026-11-01 → 12-23 | 300 | 709 |
| NFL | `CLA-086_scripts/nfl_raw.jsonl` (`sp` > 0 home favoured, `tl`) | 7,504 | 1,473 | 1999-09-12 → 2026-12-25 | 500 | 1,453 |
| NCAAF | `CLA-062_scripts/gx.jsonl` (`s` home spread, `t`, `tp`, `hm`) | 311 | 36 | 2026-10-27 → 12-26 | 80 | 351 (55 priced and graded) |
| MLB | `CLA-086_scripts/mlb_wx_clean.jsonl` (`tl`, `mlc` home no-vig, `m`) | 6,352 | 506 | 2023-03-30 → 2025-08-16 | 1,000 | 9 (moneylines, unpriced) |
| NHL | `CLA-084_scripts/feat.jsonl` (finals only; no closing line) | 4,535 | 611 | 2023-10-10 → 2026-12-22 | 1,000 | 1,904 |

Also used: `CLA-111_scripts/wf_slips.jsonl` (Dabble 16-leg slips with a walk-forward engine probability), and the CLA-262 and CLA-298 published Kalshi-quote results, cited rather than recomputed.

**Gaps:**
- NHL has no closing totals or moneylines on disk (163 ESPN rows only), so NHL rungs are absolute (NO Over 8.5/9.5/10.5, YES Over 2.5/3.5, NO home/away wins by 3+/4+/5+). That is how Kalshi lists NHL totals anyway.
- MLB has no 2026 data and no Kalshi quotes.
- NCAAF Kalshi legs are mostly unpriced.
- Displayed size is not on disk for any sport.

---

## 4. Per-sport transfer table (the brief's core deliverable)

"Expected effect" means the effect on true leg hit probability or ticket survival, not on edge.

| Sport | Analog of the booster count | Data availability | Expected effect on leg hit probability | Test plan (§9 bars) |
|---|---|---|---|---|
| **NBA** | Units = game total + margin per game, plus player NO ceilings (CLA-262: 77 players per slate median) and `*PROT` YES floors at 96c+ | Kalshi NBA quotes in tracker (props), placed team tails (CLA-298), 237 scored games here | Count probability = mid, calibrated (+1.14 pp book-table, SE 0.72). Total ⟂ margin: 1 against 1.5 joint misses (n 237), so two units per game | Forward: log `cla543_xsport_capacity_v1` per slate. Grade unit z and dispersion on 20 slates. Re-test total~margin on Kalshi team-tail quotes once ≥ 500 same-game pairs exist |
| **NFL** | Same two families per game, plus `*PROT` YES floors (PASSYDS, REC, RECYDS, RSHYDS, TD) and yardage NO ceilings | 7,504 games 1999–2026 (book lines), 1,453 placed legs, 73 placed `*PROT` YES | Book table calibrated (+0.38, SE 0.15, 58,624 legs). Recent seasons hit **above** the expanding table (+0.6 to +1.7 pp, 2020–2026), so tails thinned. Floor YES + blowout NO is a hedge pair (6 against 38.6). Tail NO + blowout NO is mildly coupled (1.28×, ρ +0.026, SE 0.013) | (a) `*PROT` floors by band on 15+ dates. (b) Recency-weighted fallback table vs expanding, walk-forward by season. (c) Weekday slates of 1–2 games: mixed-sport fill only |
| **NHL** | Absolute total rungs + team margin rungs per game (one unit after coupling), player NO ceilings (points/goals/assists/SOG). **No `*PROT` series**, so no YES player-prop boosters | 4,535 games 2023–26, 1,904 placed legs, CLA-262 NHL NO panel | Calibrated (+0.06, SE 0.16). Total NO + blowout NO coupled 1.8–2.1×. YES Over 2.5 + blowout NO exclusive (0 against 11.8) | Advisory `coupled_same_game_pair` on every NHL ticket. Forward: count tickets holding a coupled pair and compare realised P(at most one miss) to coupled vs independent forecasts (bar §9) |
| **NCAAB** | Two independent families per game; largest supply (median 34–38 games per slate) | 2,233 games, CLA-262 Kalshi quotes (14,626 sides) | Calibrated (−0.35, SE 0.29). Total ⟂ margin confirmed again (ratios 0.99–1.20). **Not a live-parlay sport** (gate refuses NCAAB) | Research only: the reference sport for unit algebra. No live test |
| **NCAAF** | Two families per game; bowl season gives 1–4 games per date | 311 games (one season), 55 priced placed legs | Calibrated within noise (+1.59, SE 0.97). Dispersion 1.87 on 24 slates (thin). Coupling unknown (231 pairs) | Treat ρ = 0 with a `coupling_unknown` flag. Re-run within-game and dispersion after the 2027 season (≥ 1,000 games). Bowls: never fill a block from NCAAF alone |
| **MLB** | Total rungs over the line + absolute favourite/underdog run-margin rungs; deepest regular-season slates (median 13–14 games) | 6,352 games 2023–25 (book lines), no Kalshi quotes, no `*PROT` | Calibrated (+0.33, SE 0.20, 38,573 legs). **Strongest coupling:** total NO + favourite-by-5/6/7 NO 2.4× joint misses (ρ +0.16). Total NO + underdog NO 1.86×. Floor YES + blowout NO exclusive (0 against 38.1) | Spec-only until April 2027. Opening week: count Kalshi MLB combo-eligible series, log capacity, then run the §9 coupled-budget test on the first 30 slates |

---

## 5. Results

### 5.1 Is a class-level booster probability calibrated in each sport? (C1)

Rows are rung-legs whose walk-forward p is in [0.85, 0.98]. SE is clustered by slate date.

| Sport | Legs | Slates | Games | Hit | Mean p | Hit − p (SE) | Brier |
|---|---:|---:|---:|---:|---:|---:|---:|
| NBA | 1,791 | 35 | 237 | 90.51% | 89.37% | +1.14 (0.72) | 0.0859 |
| NCAAB | 19,078 | 46 | 1,933 | 91.35% | 91.69% | −0.35 (0.29) | 0.0781 |
| NFL | 58,624 | 1,388 | 6,998 | 90.23% | 89.85% | +0.38 (0.15) | 0.0875 |
| NCAAF | 2,164 | 24 | 231 | 91.31% | 89.72% | +1.59 (0.97) | 0.0795 |
| MLB | 38,573 | 429 | 5,348 | 89.86% | 89.53% | +0.33 (0.20) | 0.0905 |
| NHL | 28,248 | 470 | 3,531 | 93.63% | 93.57% | +0.06 (0.16) | 0.0585 |

By band:

| Sport | 85–90% hit / p (n) | 90–95% hit / p (n) | 95–98% hit / p (n) |
|---|---|---|---|
| NBA | 89.0 / 87.5 (931) | 92.1 / 91.4 (860) | — |
| NCAAB | 87.8 / 88.2 (7,608) | 92.7 / 92.9 (7,740) | 95.9 / 96.2 (3,730) |
| NFL | 88.1 / 87.6 (30,676) | 92.6 / 92.3 (27,948) | — |
| NCAAF | 90.3 / 87.8 (1,246) | 92.8 / 92.4 (915) | 3 legs |
| MLB | 88.5 / 88.2 (27,024) | 92.9 / 92.6 (11,549) | — |
| NHL | 87.0 / 86.6 (3,558) | 92.0 / 92.1 (10,923) | 96.7 / 96.6 (13,767) |

By season:
- NHL: −0.48 (2023 partial), +0.04, +0.22, +0.01.
- MLB: −0.08, +0.68, +0.20.
- NFL: drifts. 2016–2026 is positive in 9 of 11 seasons (+2.28 in 2016, +1.67 in 2020, +1.54 in 2026). An expanding all-history table under-states NFL boosters by about 1 pp now. A recency-weighted table is a fallback item (§9), not a live change. Live legs use the Kalshi mid (CLA-262 C1).

**Reading.** The class-level rate is calibrated, but it is not game-specific. These tables establish structure: supply, independence and coupling. They do not supply a live leg probability, which stays the Kalshi mid (CLA-184, CLA-262, CLA-274).

Last-train rung rates, for the spec's fallback lookup (`results.json` → `rung_rates`):

| Sport | Total NO (line + k) | Floor YES (line − k) | Favourite-margin NO (spread + k, or absolute) | Underdog NO (wins by k+) |
|---|---|---|---|---|
| NBA | +16 0.814, +20 0.881, +24 0.919 | −20 0.892, −24 0.919 | +18 0.884, +22 0.927 | 10 0.849, 14 0.907 |
| NCAAB | +20 0.889, +24 0.924 | −20 0.888, −24 0.934 | +14 0.883, +18 0.933, +22 0.964 | 6 0.859, 10 0.923, 14 0.961 |
| NFL | +14 0.846, +17 0.888, +21 0.929 | −14 0.866, −17 0.916 | +14 0.855, +17 0.896, +21 0.942 | 7 0.825, 10 0.878, 14 0.918 |
| NCAAF | +17 0.849, +21 0.894, +24 0.945 | −17 0.881, −21 0.936 | +17 0.881, +21 0.907, +24 0.923 | 14 0.894, 17 0.920 |
| MLB | +5 0.863, +6 0.897 runs | −5 0.898, −6 0.947 | fav by 6+ 0.881, 7+ 0.917 (absolute) | 4+ 0.842, 5+ 0.893 |
| NHL | NO Over 8.5 0.824, 9.5 0.926, 10.5 0.952 | YES Over 2.5 0.970, 3.5 0.869 | home by 4+ 0.906, 5+ 0.965 | away by 4+ 0.926, 5+ 0.976 |

### 5.2 Are booster misses on different games independent? (C2)

One unit row per game × class (rung nearest p = 0.92 inside 0.85–0.98). D is Σ(misses − expected)² / Σ variance over slates. ρ_cross is the mean within-slate residual correlation between different games (slate bootstrap SE).

| Sport | Units | Slates | Misses / expected | z | D | ρ_cross (SE) |
|---|---:|---:|---|---:|---:|---|
| NBA, all classes | 934 | 35 | 67 / 83.2 | −1.87 | 0.75 | −0.003 (0.008) |
| NCAAB | 7,732 | 46 | 573 / 551.9 | +0.93 | 1.02 | 0.000 (0.001) |
| NFL | 27,992 | 1,388 | 2,082 / 2,169.1 | −1.95 | 0.82 | −0.003 (0.001) |
| NCAAF | 924 | 24 | 61 / 77.9 | −2.00 | 1.87 | +0.007 (0.010) |
| MLB | 21,392 | 429 | 1,976 / 2,039.9 | −1.49 | 1.04 | +0.001 (0.001) |
| NHL | 14,124 | 470 | 980 / 975.2 | +0.16 | 0.88 | −0.004 (0.002) |

Single-class cells that break the pattern:
- **NBA TY** (total floor YES): 11 against 22.3 misses, z −2.53, ρ_cross +0.066 (SE 0.028), 34 slates. Early-season and thin.
- **NCAAF TN**: D 2.36, ρ +0.045 (SE 0.027), 24 slates.
- **NCAAB DN**: D 1.59, z +1.83.

None is consistent across sports. The many-games-one-environment worry (a league-wide high-scoring night) does not show up at the booster rungs in any sport. That matches CLA-087's "cross-game zero".

### 5.3 Across sports on the same date

858,752 cross-sport unit pairs on 230 dates: ρ = −0.0005.

| Pair | Pairs | ρ |
|---|---:|---:|
| NBA–NHL | 24,672 | +0.0039 |
| NBA–NFL | 8,976 | +0.0115 |
| NBA–NCAAB | 130,928 | +0.0007 |
| NFL–NHL | 52,688 | +0.0006 |
| MLB–NHL | 65,776 | +0.0009 |
| MLB–NFL | 27,104 | −0.0036 |
| NCAAB–NHL | 239,968 | +0.0008 |
| NCAAB–NCAAF | 202,032 | −0.0041 |

Mixing sports adds capacity at no correlation cost. GB-145 §3 found cross-sport legs paid 99–101% of 1/ask, so mixing does not cost multiplier credit either.

### 5.4 Is a total and a margin on one game two units? (C3)

One pair per game: the total-family rung and the margin-family rung, each nearest p = 0.92. "Ratio" is joint misses ÷ independent expectation. SE is a date-cluster bootstrap.

| Sport | Pair | Pairs | ρ (SE) | Both missed | If independent | Ratio |
|---|---|---:|---|---:|---:|---:|
| **MLB** | total NO + favourite by 7+ NO | 5,348 | **+0.158 (0.021)** | 118 | 48.8 | **2.42** |
| **MLB** | total NO + underdog by 5+ NO | 5,348 | **+0.107 (0.017)** | 112 | 60.3 | **1.86** |
| MLB | floor YES + favourite by 7+ NO | 5,348 | −0.082 (0.006) | 0 | 38.1 | 0.00 |
| **NHL** | NO Over 9.5 + home by 4+ NO | 3,531 | **+0.078 (0.021)** | 46 | 25.3 | **1.82** |
| **NHL** | NO Over 9.5 + away by 4+ NO | 3,531 | **+0.081 (0.024)** | 39 | 18.7 | **2.08** |
| NHL | YES Over 2.5 + home by 4+ NO | 3,531 | −0.055 (0.006) | 0 | 11.8 | 0.00 |
| NFL | total NO + favourite NO | 6,998 | +0.026 (0.013) | 43 | 33.6 | 1.28 |
| NFL | total NO + underdog NO | 6,998 | −0.020 (0.011) | 30 | 44.5 | 0.67 |
| NFL | floor YES + favourite NO | 6,998 | −0.063 (0.007) | 6 | 38.6 | 0.16 |
| NFL | floor YES + underdog NO | 6,998 | −0.021 (0.010) | 36 | 51.1 | 0.70 |
| NBA | total NO + favourite NO | 237 | −0.023 (0.054) | 1 | 1.5 | 0.65 |
| NBA | total NO + underdog NO | 237 | +0.133 (0.096) | 4 | 1.9 | 2.10 |
| NBA | floor YES + favourite / underdog NO | 223 | ≈ 0 (0.05) | 1 / 1 | 1.7 / 2.1 | 0.58 / 0.47 |
| NCAAB | all four pairs | 1,933 | −0.012 to +0.011 (0.02–0.03) | 9–12 | 8.7–11.1 | 0.99–1.20 |
| NCAAF | all four pairs | 231 | −0.061 to +0.059 | 0–2 | 1.5–1.8 | — |

**Mechanism** (hypothesis consistent with the signs, not separately tested): in low-scoring sports a blowout comes from one team scoring a lot, so the big margin and the high total arrive together. In MLB a 7-run win usually means double-digit runs, and in NHL a 4-goal win with 10+ goals is a rout plus empty-net goals. In basketball, blowouts bring garbage time, which slows scoring, so the total and the margin decouple (NBA total NO + favourite NO ratio 0.65; NCAAB about 1). The mirror pair, floor YES + blowout NO, is nearly exclusive in every low-scoring sport: a blowout guarantees the floor.

**Consequence for counting.** CLA-262 §7.9 and CLA-305 key "total" and "margin" as two units per game. That holds in NCAAB (measured twice now) and, within noise, NBA and NFL. In MLB and NHL, the tail-total NO and the blowout-margin NO on one game should be budgeted as one coupled block (§6.3), and the builder should prefer one team-level booster per game.

### 5.5 Ticket budget per sport, and does the coupling matter at ticket level? (C6)

**(a) Random booster-only tickets.** 40 tickets per slate, legs at walk-forward p in 0.88–0.97. The "unit" policy allows one leg per game family, so a total and a margin can share a game. The "game" policy allows one leg per game. Forecast is the Poisson-binomial.

| Sport | L | Policy | Tickets | Forecast P(≤ 1 miss) | Realised | SE | Same-game pairs per ticket |
|---|---:|---|---:|---:|---:|---:|---:|
| NBA | 6 | unit / game | 1,120 / 840 | 0.922 / 0.922 | 0.913 / 0.885 | 0.025 / 0.033 | 1.25 / 0 |
| NBA | 8 | unit / game | 1,040 / 640 | 0.869 / 0.868 | 0.806 / 0.809 | 0.052 / 0.053 | 2.11 / 0 |
| NCAAB | 8 | unit / game | 1,840 / 1,840 | 0.879 / 0.879 | 0.882 / 0.885 | 0.015 | 0.52 / 0 |
| NFL | 8 | unit / game | 17,800 / 17,800 | 0.865 / 0.865 | 0.874 / 0.878 | 0.007 | 1.13 / 0 |
| NCAAF | 6 | unit / game | 520 / 200 | 0.931 / 0.925 | 0.956 / 0.865 | 0.020 / 0.060 | 1.76 / 0 |
| MLB | 8 | unit / game | 16,760 / 15,520 | 0.856 / 0.856 | 0.863 / 0.866 | 0.008 | 1.26 / 0 |
| NHL | 8 | unit / game | 15,440 / 8,960 | 0.889 / 0.889 | 0.872 / 0.878 | 0.012 / 0.011 | 2.12 / 0 |

L = 4 and L = 6 for every sport are in `results.json` → `tickets`; all are within 1.5 SE of forecast except NBA L6 game (−3.7 pp, SE 3.3).

The budget is calibrated per sport within noise. NBA L8 runs 6 pp under forecast on 16–26 slates (SE 5). That is the same direction as CLA-298's "probability rank ran under prediction" and is worth watching, not acting on.

**(b) Forced coupled tickets.** Walk-forward: ρ is fitted on earlier seasons, and every six-leg ticket holds three same-game total + margin pairs (`wf_check`, `cla543_xsport_booster_budget.py:209`).

| Sport | Train → test | ρ fitted (total NO~favourite NO) | Tickets / slates | Realised P(≤ 1) | Forecast, independent | Forecast, coupled | Brier, independent → coupled | Δ (SE) |
|---|---|---|---|---:|---:|---:|---|---|
| MLB | 2023 → 2024–25 | 0.210 | 19,020 / 317 | 0.8957 | 0.8929 | 0.8855 | 0.09320 → 0.09332 | +0.00012 (0.00011) |
| NHL | 2023–24 → 2025–26 | 0.066 | 13,740 / 229 | 0.9204 | 0.9266 | 0.9213 | 0.07332 → 0.07328 | −0.00004 (0.00010) |
| NFL | 1999–2015 → 2016–26 | 0.026 | 12,900 / 215 | 0.9454 | 0.9305 | 0.9330 | 0.05182 → 0.05175 | −0.00007 (0.00003) |

Clean-ticket rate for MLB: realised 0.576, independent forecast 0.545, coupled forecast 0.557. Coupling moves the clean forecast the right way.

**Reading.** The pair coupling is stable out of sample: MLB 0.21 fitted against 0.158 overall, NHL 0.066 against 0.08. But even on tickets built to contain three coupled pairs, it shifts P(at most one miss) by under 1 pp, and Brier cannot separate the two forecasts. In NFL, the forecast miss is dominated by the season drift in §5.1, not by coupling. So the coupling is a construction preference, not a budget correction worth enforcing.

### 5.6 Kalshi placed legs, by sport and class (C1 on real asks)

Unique placed legs (earliest placement), ask 80–98c, graded, dated ≤ Dec 26, from `CLA-305_scripts/ticket_legs_rung.jsonl`. Cells have 20+ legs. These are asks, not mids; CLA-262 shows the ask is about 1 pp above the mid.

| Sport | Class | Legs | Dates | Hit | Ask | Hit − ask (SE) |
|---|---|---:|---:|---:|---:|---|
| NBA | Prop NO ceiling | 1,857 | 23 | 90.2% | 89.9c | +0.3 (0.7) |
| NHL | Prop NO ceiling | 910 | 17 | 90.0% | 88.4c | +1.6 (1.2) |
| NFL | Prop NO ceiling | 384 | 10 | 87.0% | 88.9c | −1.9 (1.9) |
| NBA | `*PROT` YES floor | 642 | 6 | 84.9% | 89.3c | **−4.4 (0.6)** |
| NFL | `*PROT` YES floor | 73 | 4 | 74.0% | 87.5c | **−13.5 (3.2)** |
| NBA | standard YES prop (rule-blocked now) | 1,301 | 32 | 89.2% | 89.0c | +0.2 (0.7) |
| NBA | tail total NO | 78 | 12 | 89.7% | 86.0c | +3.8 (3.0) |
| NBA | total floor YES | 88 | 14 | 86.4% | 86.4c | −0.1 (5.5) |
| NBA | alt spread NO | 135 | 13 | 82.2% | 85.3c | −3.1 (4.4) |
| NBA | team total NO / YES | 38 / 106 | 6 / 11 | 89.5% / 89.6% | 86.8c / 87.7c | +2.6 (6.1) / +1.9 (2.5) |
| NHL | tail total NO | 55 | 13 | 87.3% | 86.6c | +0.7 (5.0) |
| NHL | total floor YES | 44 | 8 | 93.2% | 86.9c | +6.3 (3.1) |
| NHL | alt spread NO | 44 | 14 | 77.3% | 86.7c | −9.4 (10.1) |
| NCAAB | alt spread NO | 190 | 9 | 89.0% | 89.6c | −0.7 (1.9) |
| NCAAB | total floor YES | 167 | 8 | 81.4% | 89.2c | −7.8 (4.3) |
| NCAAB | tail total NO | 85 | 6 | 89.4% | 89.6c | −0.2 (5.4) |

NCAAF had 55 priced and graded legs (team total YES 18 of 20 at 86.4c, total YES 13 of 13 at 91.6c, spread NO 10 of 13 at 89.7c). MLB had 9 unpriced moneylines (Sep 23). Neither supports a cell.

**Reading.** Player NO ceilings sit at their asks in NBA and NHL, and NFL is a little under (n 384). Team-level boosters are thin everywhere (44–190 legs per cell) and none of the gaps is significant except the already-known `*PROT` shortfall. This matches CLA-298: placed tail-total NO outside NCAAB ran 121 of 129 at 87.2c, z 1.9, selected by the builder.

### 5.7 `*PROT` YES floors by sport (C5)

| Sport | 96c+ | 90–95c | 80–89c | Below 80c |
|---|---|---|---|---|
| NBA | 81 / 81 at 97.6c (4 dates) | 230 / 268 = 85.8% at 92.3c | 255 / 314 = 81.2% at 85.2c | 24 / 37 at 75.0c |
| NFL | 8 / 8 at 97.2c (2 dates) | 14 / 17 = 82.4% at 92.0c | 33 / 49 = 67.3% at 84.6c | 4 / 10 at 74.2c |
| NHL, NCAAB, NCAAF, MLB | no `*PROT` series exists (GB-145 §1) | — | — | — |

NFL by series at 80c+:
- RECPROT: 21 of 24 at 89.0c.
- RECYDSPROT: 18 of 28 at 85.4c.
- PASSYDSPROT: 9 of 13 at 88.8c.
- RSHYDSPROT: 6 of 6.
- PASSTDSPROT: 1 of 3.

The NFL dates are Dec 20, 21, 23, 25 and 26.

**Reading.** The 96c split transfers to NFL in direction. Below 96c, NFL floors fall further short than NBA's (−17 pp at 80–89c against −4 pp). Yardage floors account for most of it, which agrees with CLA-105 ("NFL floors fail late"). The evidence is four dates and 66 legs below 96c, so it stays a flag.

The structural fact matters more for counting: in four of the six sports, YES player-prop boosters do not exist on Kalshi combos. Those sports' booster supply is team-level lines plus player NO ceilings only.

### 5.8 Depth for the switch rule (C4)

Games per slate in the scored windows:

| Sport | Window | Slates | Median games | Slates with 4+ | 6+ | 8+ |
|---|---|---:|---:|---:|---:|---:|
| NBA | Dec 2026 | 21 | 6 | 62% | 52% | 43% |
| NHL | Dec 2026 | 22 | 8 | 91% | 59% | 55% |
| NCAAB | Dec 2026 | 23 | 34 | 100% | 100% | 100% |
| NFL | Dec 2026 | 12 | 1 | 25% | 25% | 25% |
| NCAAF | Dec 2026 | 12 | 3 | 25% | 0% | 0% |
| MLB | 2025 (last season on disk) | 140 | 13 | 96% | 94% | 88% |

The switch-player rule (CLA-262: +13.2 pp per swapped leg; CLA-305: +14.6 pp on real tickets) has a team-ladder analog. When a game's safest tail rung is at its cap, the next tighter rung on the same game loses a fixed amount of probability. From the §5.1 rung table:

| Sport | Safer rung → tighter rung | Loss per leg |
|---|---|---:|
| NFL | favourite +21 (0.942) → +17 (0.896) | 4.6 pp |
| NHL | NO Over 10.5 (0.952) → 9.5 (0.926) → 8.5 (0.824) | 2.6, then 10.2 pp |
| MLB | total +6 (0.897) → +5 (0.863) | 3.4 pp |
| NBA | total +24 (0.919) → +20 (0.881) | 3.8 pp |

The two rungs are also nested: the tighter rung misses whenever the safer one does, so the pair gives no diversification.

Swapping to another game's safest rung keeps the probability, but only when another game exists. NFL weekday slates and NCAAF bowls usually have none. The rule therefore becomes: switch game, then switch sport (§5.3: no correlation cost), then shorten the ticket.

### 5.9 Dabble 16-leg slips (C7)

Legs in graded 16-leg slips (`CLA-111_scripts/wf_slips.jsonl`), with the walk-forward engine probability `pl`.

| League | Legs | Dates | Hit | Engine p | Hit − p (SE) | Brier | Legs at p ≥ 0.80 | Legs at p ≥ 0.70 (hit) |
|---|---:|---:|---:|---:|---|---:|---:|---|
| NBA | 532 | 29 | 61.5% | 64.3% | −2.8 (4.4) | 0.229 | 46 | 85 (78.8%) |
| NHL | 422 | 30 | 71.8% | 69.1% | +2.7 (3.5) | 0.199 | 59 | 185 (79.5%) |
| NFL | 38 | 1 | 71.1% | 72.9% | — | 0.196 | 16 | 18 |

There are no NCAAB, NCAAF or MLB slips on disk.

NHL supplies booster-grade Dabble legs about three times as often as NBA: 44% of NHL legs are at p ≥ 0.70, against 16% for NBA. Raising the 0.70+ count on a 16-leg slip is how 13+ hits happened (CLA-262 §7.7: 8 of 9 slips with 8+ such legs). The cross-sport transfer is therefore to fill Dabble's 16 legs from NHL on NHL slates, after the 2:30 PM goalie reports, before NBA. This is a supply observation, not a tested selection rule.

---

## 6. Feature definitions (exact)

### 6.1 Classes (team-level boosters), per sport

| Code | Class | Hit rule (Kalshi X.5 convention; `outcome`, `cla543_cross_sport_counts.py:97`) |
|---|---|---|
| TN | `TOTAL_NO` | total ≤ ⌊line + k⌋ |
| TY | `TOTAL_YES` | total > ⌊line − k⌋ |
| FN | `FAV_MARGIN_NO` | favourite margin ≤ ⌊|spread| + k⌋ |
| DN | `DOG_MARGIN_NO` | underdog margin < k |
| FA (MLB) | `FAV_MARGIN_NO` | favourite margin < k (absolute) |
| TA / YA (NHL) | `TOTAL_NO` / `TOTAL_YES` | total ≤ k / total > k (absolute) |
| HN / AN (NHL) | `FAV_MARGIN_NO` / `DOG_MARGIN_NO` | home margin < k / away margin < k |

Favourite:
- NFL: `sp ≥ 0` means home.
- NCAAF: `s ≤ 0` means home.
- MLB: `mlc ≥ 0.5` means home.
- NBA, NCAAB: from the extract's `fm`.

On Kalshi tickers, `TOTAL`/`TOTALPRECISE`/period totals map to the total family. `SPREAD`/`WINMARGIN`/`GAME` map to the margin family (moneyline and spread are one unit, CLA-305).

### 6.2 Unit keys v2

- `unit_key = sport | game_code | family`, with family ∈ {`T`, `M`} for lines; player props keep `game_code | player_token`.
- `coupled_game_key = sport | game_code` when sport ∈ {MLB, NHL} and the ticket holds a T-family NO and an M-family NO on that game.

### 6.3 Coupled ticket budget

For each game holding a total-family leg a and a margin-family leg b, with ρ = `COUPLING[sport][(cls_a, cls_b)]`:

```
c = ρ · sqrt(p_a q_a p_b q_b);  both = clamp(q_a q_b + c, max(0, q_a + q_b − 1), min(q_a, q_b))
block = [1 − (q_a + q_b − both), q_a + q_b − 2·both, both]      # P(0, 1, 2 misses)
dist  = convolve(blocks ∪ {[p_i, q_i] for every other leg})
p_le1_coupled = dist[0] + dist[1]
```

Marginals are preserved exactly (selftest group 1–3). The ρ table is `cla543_xsport_booster_budget.py:25`:

| Sport | total NO + favourite NO | total NO + underdog NO | floor YES + favourite NO | floor YES + underdog NO |
|---|---:|---:|---:|---:|
| MLB | +0.158 | +0.107 | −0.082 | — |
| NHL | +0.08 | +0.08 | −0.055 | −0.055 |
| NFL | +0.026 | −0.020 | −0.063 | −0.021 |
| NBA, NCAAB, NCAAF | 0 | 0 | 0 | 0 |

### 6.4 Builder preference (advisory)

```
on cap of a team ladder's safest rung (game G, sport S):
    candidates = safest rungs of other games in S with |p − p_capped| ≤ 0.02, not on ticket
    if S in {MLB, NHL}: drop candidates whose game already has a team-level NO on this ticket
    if candidates empty: candidates = safest rungs in other core sports on the same date (excluding NCAAB for live)
    if candidates empty: shorten the ticket            # never take a tighter rung on G
```

### 6.5 Capacity

`units = games × (1 if sport ∈ {MLB, NHL} and coupled_game_cap else 2)`.

`slots = units × cap_per_unit` (2, the gate's wave cap). A wave fits if `legs_per_ticket × tickets ≤ slots`; sum across sports when filling a wave (§5.3). Player-prop units add on top exactly as in CLA-262 (`wave_slots_cap2_units_90`).

---

## 7. Prototype

`CLA-543_scripts/cla543_xsport_booster_budget.py` uses the standard library only and was executed:
- `coupling()` — `:41`
- `pair_block()` — `:46`
- `convolve()` — `:57`
- `ticket_budget()` — `:68`, returns `cla543_xsport_ticket_budget_v1`
- `slate_capacity()` — `:113`, returns `cla543_xsport_capacity_v1`
- `selftest()` — `:137`, 8 groups. It checks: independence at ρ = 0; preserved marginals; the feasibility clamp; convolution against brute-force enumeration; MLB coupled block plus flag; NCAAB coupled = independent; the non-core sport flag; capacity arithmetic.
- `wf_check()` — `:209`

Example (selftest group 5): one MLB total NO at 0.90 and a favourite-margin NO at 0.92 on the same game, plus an NBA total NO at 0.93. Result: one block with ρ 0.158, flag `coupled_same_game_pair:MLB:g1`. `p_le1_coupled` is below `p_le1_indep` and `p_clean_coupled` is above `p_clean_indep`.

Integration (read-only description; nothing was edited): the pre-bet audit would print `cla543_xsport_ticket_budget_v1` beside the CLA-262 ticket row, and the builder would read `cla543_xsport_capacity_v1` before a wave. Same-direction game-line stacks are already hard-blocked by the production gate (CLA-305 note: `validate_same_side_game_line_stacking`). The pairs here are total-versus-margin, which that gate does not cover.

---

## 8. Shadow-output schemas

**`cla543_xsport_ticket_budget_v1`** (one row per ticket):

```
{schema, ticket_id, slate, stake_usd, n_legs, n_games, n_sports,
 exp_miss, p_clean_indep, p_le1_indep, p_clean_coupled, p_le1_coupled, var_ratio,
 coupled_blocks: [{sport, game, a, b, rho}],
 flags: [coupled_same_game_pair:<sport>:<game>, extra_same_game_legs:..., non_core_sport,
         coupling_unknown (NCAAF), prot_floor_below_96c (from CLA-262 row)],
 graded fields after settlement: misses, clean, le1}
```

**`cla543_xsport_capacity_v1`** (one row per slate × sport):

```
{schema, slate, sport, games, families_per_game, units, slots_cap, slots_needed, fits,
 max_tickets_at_cap, max_legs_per_ticket_one_per_unit, prot_series_exists (bool),
 kalshi_parlay_eligible (false for NCAAB), snapshot_pt}
```

---

## 9. Promotion criteria

Nothing is promoted. Every tested version is listed in `CLA-543_scripts/ledger_entry_cla543.json`. The Dec 27+ holdout stays sealed.

| Output | Shadow log | Audit display / builder input | Enforced rule |
|---|---|---|---|
| Coupled ticket budget (MLB/NHL ρ) | Ready | 300+ forward Kalshi tickets that hold at least one coupled pair, on 15+ slates. Coupled P(≤ 1) must beat independent on Brier by 2 SE. The book-line replay gave 0.4 SE (MLB, wrong sign) and 0.4 SE (NHL) | Not proposed: the effect is under 1 pp |
| One team-level booster per game in MLB/NHL | Ready (advisory) | 10 forward waves in which the preference never forced a tighter rung or a shorter ticket (check with capacity rows) | Only as a builder preference; it costs nothing when depth exists, and the RFQ same-game haircut (GB-145) points the same way |
| Floor YES + blowout NO hedge pair | Logged | Forward t ≥ 3.0 on P(≤ 1 miss) against independent, on Kalshi quotes | Not proposed; Protected Picks already absorbs one miss |
| Cross-sport fill of waves | Ready | Already supported by ρ ≈ 0 (858,752 pairs). Log the share of each wave filled cross-sport | Not a rule |
| NFL `*PROT` floor flag below 96c | Ready (same as CLA-262 flag) | 15+ NFL dates and 300+ floors at 80–95c with the band ≥ 3 pp under ask. Today: 4 dates, 66 legs, −15 pp | Same bar as CLA-262 §9 for a 96c floor minimum |
| Recency-weighted fallback rung table (NFL drift) | Spec only | Walk-forward by season: Brier gain ≥ 2 SE over the expanding table on 2020–2026 | Fallback only; live probability stays the Kalshi mid |
| NCAAF coupling and dispersion | Re-run after 2027 season (≥ 1,000 games) | — | — |
| MLB | Re-run on first 30 slates of 2027 with Kalshi quotes | — | — |

---

## 10. Verdicts against the brief's priorities

| Priority | Finding | Action |
|---|---|---|
| Protected star floors | `*PROT` exists only in NBA and NFL. The 96c split holds in both (NBA 81/81, NFL 8/8 at 96c+). NFL below 96c is worse: 67% at 84.6c | Keep `*PROT` mandatory; the flag below 96c applies to NFL too; there are no YES-prop boosters in NHL, NCAAB, NCAAF or MLB |
| Right-tail breakouts (NO ceilings) | Placed NO ceilings at ask: NBA +0.3, NHL +1.6, NFL −1.9 pp | Safest rung only. On cap: switch player, then game, then sport |
| Independent extreme tail-total/spread boosters | Calibrated as a class in all six sports. Independent across games and sports. **Not independent of the same game's margin in MLB and NHL** (2× joint misses) | One team-level booster per game in MLB/NHL (advisory); total + margin stays two units in NBA/NCAAB/NFL |
| Dabble 16-leg accuracy | NHL supplies 44% of legs at p ≥ 0.70 against NBA's 16% | Fill NHL first on NHL slates after goalie reports (supply note, untested as a rule) |
| Combo multiplier efficiency | Cross-sport legs are uncorrelated (ρ −0.0005) and paid at full 1/ask (GB-145). Same-game legs are haircut 4–8% and, in MLB and NHL, coupled | Fill capacity cross-sport before stacking a second team-level leg on one game |
| Pre-bet / post-mortem audit | The per-sport Poisson-binomial budget is calibrated within noise. The coupled form is exact arithmetic but adds under 1 pp | Add the `cla543` row beside the CLA-262 row in shadow; grade unit z and dispersion per sport in post-mortems |

---

## 11. Not verified, and limits

- **Book lines, not Kalshi quotes.** §5.1–5.5 use closing sportsbook lines and class-level rates. They establish structure (independence, coupling, capacity), not live leg probabilities. Kalshi tail rungs and their asks may sit at different offsets than these.
- **NHL absolute rungs** ignore game-specific totals and favourites. The total ~ home/away margin coupling is measured without knowing which team was favoured. Whether the shootout goal counts in the Kalshi total was not checked; the extract's `tot` is goals scored by both teams.
- **NBA and NCAAF** have one partial season (237 and 231 scored games). Their within-game cells have 1–4 joint misses.
- **The NFL table drifts** (§5.1): about +1 pp in recent seasons.
- **Kalshi placed legs** are builder-selected, at asks, earliest placement. Team-level cells have 38–190 legs.
- **Dabble** has engine probabilities, not market prices, and only NBA, NHL and one NFL date.
- **Displayed size** is not on disk for any sport.
- **Coupling.** ρ uses the rung nearest p = 0.92. Other rung pairs may couple more or less; MLB at total +6 with favourite by 7+ gave the 2.4× ratio.
- Production code was read only through earlier briefs' citations; I opened no production file in this session.

---

## 12. Files (`research/claude_architect/reports/CLA-543_scripts/`)

| File | What |
|---|---|
| `cla543_cross_sport_counts.py` | Builds per-sport walk-forward booster legs; calibration, dispersion, cross-sport, within-game, ticket simulations, Kalshi placed legs, Dabble |
| `cla543_extra_cuts.py` | `*PROT` by sport and band, NCAAF/MLB placed legs, slate depth |
| `cla543_xsport_booster_budget.py` | Prototype: coupling table, coupled ticket budget, capacity, selftest, walk-forward check |
| `legs_{nba,ncaab,nfl,ncaaf,mlb,nhl}.jsonl` | 242,121 rung-legs: `sp, d, g, s, c, f, k, p, y, ntr` |
| `results.json`, `results_extra.json`, `results_wf_coupling.json` | Every table above |
| `ledger_entry_cla543.json` | Multiple-testing ledger entry (tested versions, no promotions) |
| `README.md` | Run order and commands |
