# CLA-906 — Walk-Forward Validation: Potential assists and assist-to-pass % (pass 4)

**Worker:** Claude Architect (Worker 8) · **Run:** 2026-12-30, 04:03–04:23 PT · **Catalog item:** NBA-03 (`research/discovery/niche_micro_stats_catalog.md:57`)
**Scope:** NBA only; the statistic has no counterpart in the other five core sports beyond what CLA-511 already covered. No soccer, tennis, UFC or other sport appears here.
**Status:** research and shadow specification only. No production file was edited, no SQLite database or parquet file was opened, no bet, RFQ, commit or push was made. Every input ends on or before 2026-12-25; nothing from December 27 onward was read.
**Earlier reports on this topic (not repeated here):** CLA-140 (walk-forward of the play-by-play twins), CLA-230 (prototype), CLA-325 (leg rules), CLA-419 (post-mortem), CLA-511 (cross-sport), CLA-604 (live and sharp-market).

---

## 1. Verdict

**Reject for promotion. Keep one new shadow field.**

This pass tested the two parts of the potential-assist mechanism that the six earlier reports left open: the **opponent side** (how many assists, makes and assisted makes a defence allows) and **same-team dependence** (whether two passers on one team share their luck or compete for it).

| Question | Result | Decision |
|---|---|---|
| Does opponent assists-allowed improve a box-only assists model? | Yes. Floors with base probability 90%+ (598 legs, 28 dates) hit 93.0% / 96.5% / 98.0% across opponent terciles at the same base of 94.9%. Slope +2.4 ± 0.9 points per SD. Brier 0.03910 → 0.03888 at a fixed elasticity of 0.5 (difference −0.00022 ± 0.00007) | Real against the box model |
| Does it improve on the Kalshi mid at 90%+? | No. 592 real legs with mid ≥ 0.90: slope of (hit − mid) is −1.2 ± 0.9 points per SD, the wrong sign. All 1,856 joined legs: −0.7 ± 0.5 | Reject |
| Why the difference? | The mid already moves with it: +0.76 ± 0.24 points of P(yes) per SD in the ceiling zone, against +0.77 ± 0.24 for realised outcomes in the box-model ladder | Priced in full |
| Placed *PROT assists floors | 51 graded legs joined: 10 of 15 hit against low-allowance opponents, 31 of 36 otherwise. 48 of the 51 are one slate (Dec 21) | Shadow tag only |
| Are two same-team assists legs dependent? | Barely. Residual correlation −0.034 ± 0.012 (3,145 pairs). Joint hit rate of a pair moves by under 0.2 points; Kalshi pairs agree | No haircut, no boost |
| Tail-total boosters, Dabble 16-leg slips | Not tested in this pass (section 8) | No change |

"±" is one standard error clustered by slate date. "Points" on a hit rate means percentage points. "SD" is one standard deviation of the opponent feature (4.3% of league assists allowed after shrinkage).

Three facts carry the verdict:

1. **Opponent allowance is the first part of this topic that beats a model.** It persists at team level (team assists against own prior mean rise 0.57 ± 0.17 log points per log point of opponent allowance) and it sorts box-model floors by five points of hit rate between the bottom and top tercile.
2. **The market has it already.** Kalshi assists mids shift with the opponent by the same amount outcomes do, and what is left after the mid is zero or slightly negative. This repeats the standing result from the earlier briefs: a tight mid is the leg probability.
3. **Same-team assists legs can be multiplied.** Share competition is detectable (correlation −0.03) but too small to matter on a ticket.

The one thing to keep: log `opp_allow_z` beside every assists leg (section 9). It costs nothing, it corrects the box-model fallback when no tight quote exists, and it gives the loss autopsy an "opponent" line. It changes no live probability, gate or ticket.

---

## 2. What is new in this pass

| Earlier result | This pass |
|---|---|
| CLA-140: teammate conversion luck, assist-to-pass twin and assist mix are null on floors, ceilings and real legs | Not re-run. The **opponent-allowed** mirror of the same quantities is tested for the first time |
| CLA-140 §7: team shooting luck does not move totals | Not re-run |
| CLA-325: two passers on one team, floors only, +0.046 ± 0.049 (813 pairs) | Extended to 3,145 pairs on continuous residuals, to ceiling pairs and floor-with-ceiling pairs, and to 424–1,914 real Kalshi pairs. The sign resolves to slightly negative |
| CLA-604: assists mids pass news through one for one | Adds a direct test that mids carry the opponent effect |
| CLA-140 §2.1: the tracked NBA Stats statistic is not on disk | Still true: `data/raw/nba_tracking/` holds only the archive notice. This brief is restricted to files on disk, so nothing was fetched |

Several extracts named in the earlier reports are gone (`ev140`, `pg140`, `feat140`, `legs140`, the CLA-053 real-leg panel, the CLA-088 Dabble table). This pass rebuilt what it needed from the two surviving player-game files, `CLA-604_scripts/ph604.jsonl` and `f604.jsonl`, and from `CLA-604_scripts/ast_fl.jsonl` for real Kalshi legs.

---

## 3. Data and method

| Source | Rows | Dates | Used for |
|---|---:|---|---|
| `CLA-604_scripts/ph604.jsonl` | 7,578 player-games, 344 games | Oct 20 – Dec 25 | Team-game assists and lineup-derived makes |
| `CLA-604_scripts/f604.jsonl` | 3,965 player-games with strictly-prior `m20`, `mn20` | Nov 4 – Dec 25 | Box-model rung legs, pair residuals |
| `CLA-604_scripts/ast_fl.jsonl` | 2,304 real Kalshi assists legs, first and last pregame mid (quote ≤ 5c wide), result | Dec 3 – 25 | Test against the market |
| `CLA-140_scripts/prot140.jsonl` | 87 placed assists *PROT legs | Dec 21, 22, 23, 25 | Placed protected floors |

Rules followed:

- **As-of only.** A feature for a game uses only team-games on earlier Pacific dates. Tonight's assists and makes are stored in the extract for scoring and are never features.
- **Walk-forward.** The 35 feature dates are cut into five blocks of seven. Block 0 (Nov 4–10) only trains. Each later block is scored by a model fit on all earlier blocks. Test blocks start Nov 11, Dec 1, Dec 8 and Dec 16 (28 test dates).
- **Clustering.** Standard errors cluster by slate date (28 clusters for the model ladder, 15–17 for real legs). Rungs of one player and players of one team share a date cluster.
- **Tools.** `python3` is held for approval in this runner, so every number is from inline `jq`. Programs are in `CLA-906_scripts/README.md`. The Python in section 9 was not executed.

**Coverage gaps to know about.** The source extract has no games for Nov 18–30 and Dec 22–24, and partial slates on some dates. As-of windows are therefore stale across the gaps. This weakens the feature; it does not leak. It also means the Dec 22 and Dec 23 *PROT legs could not be joined.

Team makes are rebuilt as on-floor teammate makes ÷ 4 (each make is credited to the shooter's four on-floor teammates), giving 40.29 per team-game. They are used only in ratios.

---

## 4. Test A: opponent allowance against a box model

### 4.1 Feature definitions

For a team-game of team T against opponent O on date d, let D be O's earlier games (at least 8) and L every earlier team-game in the league:

```
da  = mean assists allowed by O over D          la = mean assists per team-game over L
dm  = mean makes allowed by O over D            lm = mean makes per team-game over L
oa  = ln( ((sum_D assists + 8*la) / (n_D + 8)) / la )                     assists allowed
ov  = ln( ((sum_D makes   + 8*lm) / (n_D + 8)) / lm )                     volume allowed
os  = ln( ((sum_D assists + 8*la) / (sum_D makes + 8*lm)) / (la / lm) )   assisted share allowed
opp_allow_z = oa / 0.043
```

`oa ≈ ov + os`. Volume is the defence-and-pace part. Assisted share allowed is the opponent-side twin of assist-to-pass %: the fraction of a defence's conceded makes that come off a pass. Eight league-average pseudo-games shrink early-season values.

### 4.2 Does it persist at team level?

440 team-games, 35 dates. Outcome is the log of tonight's value over the team's own prior mean.

| Outcome | Feature | Slope ± SE | t |
|---|---|---:|---:|
| Team assists | `oa` | 0.57 ± 0.17 | 3.3 |
| Team assists | `ov` | 0.77 ± 0.30 | 2.6 |
| Team assists | `os` | 0.30 ± 0.28 | 1.1 |
| Team makes | `ov` | 0.80 ± 0.19 | 4.2 |
| Team assisted share | `os` | 0.58 ± 0.20 | 2.9 |

A defence that has allowed more assists keeps allowing more. Both components persist in their own outcome. One SD of `oa` is worth about 2.5% of team assists, or 0.65 assists spread over the whole team.

### 4.3 Walk-forward rung results

Player-games with `mn20 ≥ 20` and `m20 ≥ 1`. Rungs k ∈ {2, 4, …, 14}. Floors are k ≤ m20 − 1 (YES side); ceilings are m20 + 2 ≤ k ≤ m20 + 9 (NO side). Base model: logit P(assists ≥ k) = w0 + w1·z + w2·z² with z = (k − 0.5 − m20) / √(m20 + 1). Opponent arm: the same model with m20 replaced by m20·exp(β·oa), β ∈ {0.5, 1, 2}; "selected" is the β with the lowest training log-loss in each fold.

| Kind | Base band | Legs | Hit | Base p | Brier base | β 0.5 | β 1 | Selected | Δ Brier β 0.5 | Slope (points per SD) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Floor | all | 1,520 | 88.1% | 88.4% | 0.09911 | 0.09884 | 0.09870 | 0.09874 | −0.00026 ± 0.00010 | +1.9 ± 0.6 |
| Floor | ≥ 0.90 | 598 | 95.8% | 94.9% | 0.03910 | 0.03888 | 0.03871 | 0.03851 | −0.00022 ± 0.00007 | +2.4 ± 0.9 |
| Floor | 0.90–0.97 | 451 | 94.7% | 93.8% | 0.04955 | 0.04929 | 0.04908 | 0.04883 | −0.00026 ± 0.00009 | +2.8 ± 0.9 |
| Floor | 0.80–0.90 | 796 | 84.5% | 85.1% | 0.12889 | 0.12854 | 0.12832 | 0.12827 | −0.00035 ± 0.00015 | +2.2 ± 0.8 |
| Ceiling | all | 7,443 | 95.3% | 95.1% | 0.04047 | 0.04033 | 0.04025 | 0.04026 | −0.00014 ± 0.00004 | +0.8 ± 0.2 |
| Ceiling | ≥ 0.90 | 6,039 | 98.0% | 97.7% | 0.01919 | 0.01915 | 0.01913 | 0.01915 | −0.00004 ± 0.00001 | +0.3 ± 0.2 |
| Ceiling | 0.90–0.97 | 1,743 | 94.4% | 93.9% | 0.05284 | 0.05270 | 0.05261 | 0.05268 | −0.00014 ± 0.00004 | +1.3 ± 0.4 |
| Ceiling | 0.80–0.90 | 1,179 | 85.8% | 85.5% | 0.12037 | 0.12005 | 0.11990 | 0.11999 | −0.00032 ± 0.00020 | +1.7 ± 1.1 |

The slope is of (hit − base p) on the allowance signed for the leg's side: positive means an opponent that allows more assists helps YES floors and hurts NO ceilings. It is positive in all eight rows. Every β lowers Brier in every row.

Hit rate by tercile of the signed allowance (base p is flat across terciles by construction):

| Kind, band | Low tercile | Middle | High tercile | Base p |
|---|---:|---:|---:|---:|
| Floor ≥ 0.90 (199 / 199 / 200) | 93.0% | 96.5% | 98.0% | 94.9% |
| Floor 0.90–0.97 (150 / 150 / 151) | 91.3% | 95.3% | 97.4% | 93.8% |
| Floor 0.80–0.90 (265 / 265 / 266) | 83.0% | 84.2% | 86.5% | 85.1% |
| Ceiling ≥ 0.90 (2,013 each) | 97.3% | 98.3% | 98.4% | 97.7% |
| Ceiling 0.90–0.97 (581 each) | 92.1% | 95.2% | 95.9% | 93.9% |
| Ceiling 0.80–0.90 (393 each) | 83.0% | 86.0% | 88.3% | 85.5% |

For ceilings the "low" tercile is the unfavourable one: an opponent that allows many assists.

### 4.4 Stability and a simple veto

Slope in the 0.90–0.97 band by test fold:

| Fold (first date) | Floor legs | Floor slope | Ceiling legs | Ceiling slope |
|---|---:|---:|---:|---:|
| 1 (Nov 11) | 134 | +1.4 ± 1.8 | 512 | +0.3 ± 0.6 |
| 2 (Dec 1) | 94 | +5.7 ± 1.7 | 350 | +1.4 ± 0.8 |
| 3 (Dec 8) | 105 | +4.2 ± 2.5 | 397 | +1.3 ± 0.7 |
| 4 (Dec 16) | 118 | +0.6 ± 0.7 | 484 | +2.3 ± 0.7 |

Same sign in all eight cells. The size is unstable: floors run from +0.6 to +5.7 and ceilings from +0.3 to +2.3.

Veto "skip the leg when signed `opp_allow_z` < −1", 0.90–0.97 band:

| Kind | Vetoed legs | Vetoed hit | Hit − base | Kept legs | Kept hit | Hit − base |
|---|---:|---:|---:|---:|---:|---:|
| Floor | 74 (44 players, 51 team-games) | 87.8% | −5.9 ± 3.0 | 377 | 96.0% | +2.2 ± 1.1 |
| Ceiling | 351 (167 players, 73 team-games) | 92.9% | −1.1 ± 0.9 | 1,392 | 94.8% | +0.8 ± 0.5 |

### 4.5 Reading

Against a model that knows only the player's 20-game mean, opponent allowance is worth up to 0.0006 of Brier depending on the band and separates 90%+ floors by five points between the outer terciles. This clears t = 3 on the backtest for the fixed-elasticity arms in several rows (floors ≥ 0.90: 3.1 at β 0.5; all ceilings: 3.5).

Two cautions. The selected elasticity for floors is 2 in every fold, the edge of the grid, and well above the team-level 0.57; the search did not bound it, so the fixed β 0.5 column is the one to trust. And the base here is deliberately thin. It is not the production model, which was not available to this pass and may already carry an opponent term.

---

## 5. Test A against the Kalshi mid

### 5.1 Real legs

1,856 of the 2,304 legs join an opponent row (15 dates, 168 team-games). Outcome is hit minus the last pregame mid; the slope is per SD of the signed allowance, so the box-model result predicts a **positive** number.

| Subset | Legs | Hit | Mid | Hit − mid | Slope (points per SD) | Low / mid / high tercile, hit − mid |
|---|---:|---:|---:|---:|---:|---|
| YES, mid ≥ 0.90 | 173 | 91.9% | 93.4% | −1.5 ± 1.5 | +0.7 ± 1.5 | −2.3 / −2.2 / 0.0 |
| YES, mid 0.80–0.90 | 227 | 82.8% | 85.5% | −2.7 ± 2.0 | −0.4 ± 2.2 | −3.0 / −5.0 / −0.1 |
| YES, all | 624 | 83.7% | 83.2% | +0.5 ± 1.1 | −0.7 ± 0.8 | −0.4 / +0.7 / +1.2 |
| NO, mid ≥ 0.90 | 419 | 93.6% | 93.8% | −0.2 ± 1.1 | −2.0 ± 1.1 | +2.0 / −0.8 / −1.8 |
| NO, mid 0.80–0.90 | 452 | 83.4% | 85.1% | −1.7 ± 1.3 | −0.6 ± 1.0 | −2.4 / +1.7 / −4.4 |
| NO, all | 1,232 | 84.3% | 84.1% | +0.3 ± 1.1 | −0.7 ± 0.8 | +0.3 / +2.1 / −1.6 |
| Both, mid ≥ 0.90 | 592 | 93.1% | 93.7% | −0.6 ± 0.9 | −1.2 ± 0.9 | +0.8 / −1.3 / −1.3 |
| Both, mid ≥ 0.80 | 1,271 | 87.8% | 89.2% | −1.4 ± 0.7 | −0.8 ± 0.4 | −1.3 / −1.1 / −1.7 |
| Both, all | 1,856 | 84.1% | 83.8% | +0.3 ± 0.8 | −0.7 ± 0.5 | −0.1 / +1.8 / −0.8 |

Brier of the mid at 90%+ is 0.0638. No subset shows a significant positive slope, and eight of the nine point estimates are negative. The pooled 80%+ row (t = −2.0) and the NO ceilings at 90%+ (t = −1.8) come closest to significance, both in the wrong direction. That would mean the market slightly over-adjusts for the opponent. These are post hoc cells on 15 dates and are not a rule.

### 5.2 Does the mid carry the effect?

1,751 unique tickers joined to a player's as-of mean. Each is put in YES space. Mid, outcome and logit of the mid are regressed on [1, z, z²], and the residual is regressed on `opp_allow_z`.

| Zone | Tickers | Mid P(yes), points per SD | Mid, logit per SD | Outcome, points per SD | Outcome − mid |
|---|---:|---:|---:|---:|---:|
| All | 1,751 | +0.94 ± 0.47 | +0.065 ± 0.030 | +0.34 ± 0.59 | −0.61 ± 0.66 |
| Floor zone, z −2.5 to −0.5 | 506 | +0.49 ± 0.53 | +0.039 ± 0.044 | −0.85 ± 1.21 | −1.19 ± 0.98 |
| Ceiling zone, z 0.5 to 3 | 1,044 | +0.76 ± 0.24 | +0.069 ± 0.021 | +0.05 ± 0.71 | −0.73 ± 0.85 |

The mid rises with the opponent's allowance at t = 3.2 in the ceiling zone. Its size there, +0.76 points per SD, matches the +0.77 ± 0.24 that realised outcomes show across all ceilings in the box-model ladder (section 4.3). The two panels have different rung mixes, so the match is approximate. On this evidence the market prices the opponent in full. On this 15-date panel the outcomes themselves show less than the mid assumed, which is why the leftover is slightly negative.

---

## 6. Placed *PROT assists floors

87 placed legs; 51 are graded and joinable (48 on Dec 21, 3 on Dec 25; Dec 22–23 fall in the coverage gap).

| Opponent allowance | Legs | Hits | Hit rate | Mean ask |
|---|---:|---:|---:|---:|
| `opp_allow_z` < −0.5 | 15 | 10 | 66.7% | 0.904 |
| −0.5 to 0.5 | 16 | 14 | 87.5% | 0.849 |
| ≥ 0.5 | 20 | 17 | 85.0% | 0.880 |

The low group misses more (10 of 15 against 31 of 36, z ≈ 1.4), in the direction the box model predicts. It is effectively one slate, the same Dec 21 slate that holds 10 of the 13 misses in CLA-140, and section 5 says the mid already carries the effect. Treat it as a shadow tag, not evidence.

---

## 7. Test B: same-team dependence

The mechanism could go either way. Shared teammate shooting should lift both passers together. Competing for the same makes should push them apart. CLA-419 found that floor misses are 72% share, which predicts the second.

### 7.1 Continuous residuals

1,805 player-games (`mn20 ≥ 20`, `m20 ≥ 2`, 35 dates). Residual e = (assists − m20) / √(m20 + 1), standardised.

| Pair type | Pairs | Correlation |
|---|---:|---:|
| Same team, all | 3,145 | −0.034 ± 0.012 |
| Same team, both m20 ≥ 4 | 459 | −0.027 ± 0.059 |
| Same team, one m20 ≥ 4 | 1,640 | −0.044 ± 0.020 |
| Same team, neither | 1,046 | −0.021 ± 0.031 |
| Opposing teams, all | 3,562 | −0.020 ± 0.016 |

Teammates are slightly anti-correlated (t = −2.9): share competition outweighs shared shooting. Both teammates landing in their low tail (e < −0.8) happens 4.23% of the time against 4.54% under independence. CLA-325's +0.046 ± 0.049 on 813 floor pairs was inside its own error of this value.

### 7.2 Leg pairs

One floor leg and one ceiling leg per player, the one nearest 0.90 among those at 0.80 or above; pairs are different players on the same team in the same game. Covariance is the mean of (hit − p)(hit − p) across the pair.

| Panel | Pair | Pairs | Joint hit | Product of p | Covariance |
|---|---|---:|---:|---:|---:|
| Box model, 28 dates | Floor + floor | 925 | 76.8% | 77.8% | −0.0011 ± 0.0034 |
| Box model | Ceiling + ceiling | 5,279 | 85.2% | 82.9% | −0.0015 ± 0.0007 |
| Box model | Floor + ceiling | 4,705 | 82.2% | 80.6% | +0.0003 ± 0.0010 |
| Kalshi mids, 17 dates | Floor + floor | 424 | 79.5% | 78.6% | +0.0006 ± 0.0054 |
| Kalshi mids | Ceiling + ceiling | 1,914 | 79.6% | 79.8% | −0.0019 ± 0.0013 |
| Kalshi mids | Floor + ceiling | 1,900 | 79.8% | 79.6% | +0.0002 ± 0.0020 |

(The box-model ceiling row shows joint above product because the base under-states ceiling hits in that selection; covariance is the dependence measure.)

The largest covariance is −0.0019: a pair priced at 0.800 jointly is really 0.798. Two same-team assists legs multiply. There is no stack to exploit and no haircut to add.

---

## 8. What this means for each use

| Use | Finding | Action |
|---|---|---|
| Protected star floors (*PROT YES assists) | Opponent allowance adds nothing to a tight mid. The 96c+ protected-floor finding from earlier briefs is untouched | None. *PROT stays mandatory on every YES player prop |
| Right-tail breakouts / NO ceilings | Nothing against the mid; the one near-significant cell points the wrong way | None. The standing "no player NO ceiling traps" rule is unaffected. If a safer rung is capped, switch player rather than take a tighter rung |
| Tail-total and spread boosters | Not tested. `ov` is makes allowed, which is defensive rating and pace, and a game total is built from exactly that | None |
| Dabble 16-leg slips | Not tested: the CLA-088 graded table is no longer on disk, and CLA-140 had only 36 joined assists legs. Dabble lines come from book lines that already move with the opponent | None. Slips stay at exactly 16 legs |
| Combo multiplier efficiency | Same-team assists legs are independent to within 0.2 points of joint probability | None beyond existing entity and game caps |
| Pre-bet audit | When an assists leg has no quote ≤ 5c wide and falls back to a box probability, the fallback is biased by up to ±3 points at the opponent extremes | Shadow: log `q_box_opp` beside `q_box` |
| Post-mortem audit | An assists miss can now be tagged "opponent" before the CLA-140 volume / conversion / share split | Shadow: log `opp_allow_z` |

---

## 9. Shadow specification

### 9.1 Thresholds

| Name | Value | Source |
|---|---|---|
| Minimum earlier games, opponent and team | 8 | §4.1 |
| Shrinkage | 8 league-average pseudo-games | §4.1 |
| z scale | `oa / 0.043` | SD of `oa` on 440 team-games |
| Fallback elasticity β | 0.5 | Fixed arm, §4.3; team-level slope 0.57 |
| Tag `OPP_LOW` | signed `opp_allow_z` < −1 | §4.4 |
| Stale flag | opponent's last game in the feed more than 7 days before the slate | §3 coverage gaps |

### 9.2 Prototype (Python, **not executed** in this runner)

```python
import math

def opp_allowance(team_games, slate_date, opp, min_games=8, k=8):
    """team_games: dicts {d, t, o, ast, fgm}; one row per team per game, d = Pacific date.
    Uses rows with d < slate_date only."""
    prior = [r for r in team_games if r["d"] < slate_date]
    allowed = [r for r in prior if r["o"] == opp]       # teams that played against opp
    if len(allowed) < min_games or not prior:
        return None
    la = sum(r["ast"] for r in prior) / len(prior)
    lm = sum(r["fgm"] for r in prior) / len(prior)
    sa = sum(r["ast"] for r in allowed)
    sm = sum(r["fgm"] for r in allowed)
    n = len(allowed)
    oa = math.log((sa + k * la) / (n + k) / la)
    ov = math.log((sm + k * lm) / (n + k) / lm)
    os_ = math.log((sa + k * la) / (sm + k * lm) / (la / lm))
    return {"n": n, "oa": oa, "ov": ov, "os": os_, "z": oa / 0.043,
            "last_game": max(r["d"] for r in allowed)}

def box_p_ge(k_rung, m20, w, oa=0.0, beta=0.0):
    """P(assists >= k_rung). w = (w0, w1, w2) from the walk-forward fit for the leg kind."""
    m = m20 * math.exp(beta * oa)
    z = (k_rung - 0.5 - m) / math.sqrt(m + 1.0)
    x = max(-30.0, min(30.0, w[0] + w[1] * z + w[2] * z * z))
    return 1.0 / (1.0 + math.exp(-x))

def shadow_row(leg, feat, w):
    """leg: {ticker, side ('yes'|'no'), k, m20, mid}. Returns a log row; changes nothing live."""
    sign = 1.0 if leg["side"] == "yes" else -1.0
    p0 = box_p_ge(leg["k"], leg["m20"], w)
    p1 = box_p_ge(leg["k"], leg["m20"], w, feat["oa"], 0.5)
    q0, q1 = (p0, p1) if leg["side"] == "yes" else (1 - p0, 1 - p1)
    sz = sign * feat["z"]
    return {"ticker": leg["ticker"], "side": leg["side"], "k": leg["k"], "m20": leg["m20"],
            "opp_allow_z": feat["z"], "signed_z": sz, "q_box": q0, "q_box_opp": q1,
            "mid": leg.get("mid"), "tag": "OPP_LOW" if sz < -1 else None, "use": "shadow"}
```

Weights from the last fold (trained on Nov 4 – Dec 15, β = 0.5): take `W[1]` from the fold-4 rows of `CLA-906_scripts/oof906.jsonl`, one triple for floors and one for ceilings. Refit on every new block before use.

### 9.3 Shadow-output schema (one JSON line per assists leg per build)

| Field | Type | Meaning |
|---|---|---|
| `asof_utc` | string | Build time; every input predates it |
| `slate_date`, `game_id`, `team`, `opp` | string | Keys |
| `opp_games_n` | int | Earlier games behind the feature |
| `opp_last_game`, `stale` | string, bool | Last opponent game in the feed; `stale` if more than 7 days old |
| `oa`, `ov`, `os`, `opp_allow_z` | number | §4.1 |
| `ticker`, `side`, `k`, `m20` | mixed | Leg |
| `signed_z` | number | `+z` for YES, `−z` for NO |
| `q_box`, `q_box_opp` | number | Box probability without and with β = 0.5 |
| `mid`, `quote_width` | number or null | Last pregame mid and ask − bid |
| `tag` | `"OPP_LOW"` or null | signed z < −1 |
| `use` | `"shadow"` | Constant; nothing downstream may read this row as a gate |
| `result` | 0, 1 or null | Filled at settlement for the audit |

### 9.4 Promotion criteria

Nothing here is promoted now. Two forward tests are pre-registered; each counts as one entry in the multiple-testing ledger.

1. **Against the mid (expected to fail).** Legs: Kalshi assists legs with quote ≤ 5c wide and mid ≥ 0.90, first seen after Blaine opens the Dec 27+ window. Statistic: date-clustered slope of (hit − mid) on `signed_z`. Promote a leg rule only if t ≥ 3.0 with a positive sign in both halves of the window, at least 20 slate dates. At the current error (0.9 points per SD on 592 legs) a true 1-point effect needs about 4,400 legs to reach t = 3, which is more than 100 slates.
2. **Box fallback.** Legs: assists legs priced by the box fallback because no quote ≤ 5c wide existed. Statistic: date-clustered mean of Brier(`q_box_opp`) − Brier(`q_box`). Switch the fallback to `q_box_opp` only if t ≤ −3.0 forward, paper-tested on single contracts first, and only after Blaine has seen it and said yes.

Kill rule for the shadow field: drop it if the forward slope of (hit − `q_box`) on `signed_z` is not positive after 40 slate dates.

---

## 10. Limits and what was not verified

- **One season, 28 test dates, with gaps.** No games for Nov 18–30 or Dec 22–24 are in the extract. The effect size is unstable across folds (section 4.4).
- **The base model is thin.** It knows the 20-game mean and nothing else. Production probabilities were not available to this pass (the CLA-053 panel is gone), so "beats the box model" does not mean "beats production".
- **The allowance is unadjusted** for the strength of offences faced, pace, home court and rest. A schedule-adjusted version would probably be cleaner; given section 5 it would still be priced.
- **Grid edge.** Floors select β = 2 in every fold. The fixed β = 0.5 and β = 1 arms are reported for that reason.
- **Multiple testing.** This pass ran about 24 model slope cells (three features, two kinds, four bands), 27 real-leg cells, three market-pricing zones, eight continuous pair cells, six leg-pair cells and one *PROT cell. The opponent result is the same sign in all eight primary model rows and all eight fold cells; the two wrong-way real-leg cells near t = −2 are what a search of 27 cells produces by chance.
- **Tracked statistic.** Potential assists and passes made from NBA Stats are still not on disk. CLA-140's variance bound (under one point per leg) is unchanged. If Blaine wants this closed, one approved pull of the passing endpoint with an end date of Dec 26 or earlier would do it.
- **Not tested:** tail-total and spread boosters, Dabble legs, passer floor with a teammate's points floor (CLA-325 had +0.108 ± 0.054; `ph604` has no points).
- **Join losses.** 448 of 2,304 real legs had no opponent row, and 36 of 87 *PROT legs were void or had none (coverage gaps and the 8-game minimum).
- **Python prototype not executed.** The jq programs in the README are what produced every number.

---

## 11. Files

`research/claude_architect/reports/CLA-906_scripts/`:

| File | Rows | Content |
|---|---:|---|
| `README.md` | | Programs as run, checks, traps |
| `tg906.jsonl` | 688 | Team-game assists and lineup-derived makes |
| `of906.jsonl` | 440 | As-of opponent allowance per team-game |
| `oof906.jsonl` | 8 + 8,963 | Fold weights and out-of-fold rung probabilities under four elasticities |
