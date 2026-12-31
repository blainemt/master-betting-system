# GB200-037-R3 (refill pass 3) — E_live_state: NCAAF

**Lane:** E_live_state (NCAAF only) · **Refill pass:** 3 · **Date:** 2026-12-30 · **Research only — no bets, no orders, no DB writes, no git push.**

## Summary

- **Prior state:** `GB200-037.md` tested a 528-cell grid (margin × period × remaining time); `00_FBQ-GB200-037_ncaaf_E_live_state_work` (refill 1) tested 1,054 grid variants; `GB200-037-R2.md` (refill 2) tested 393 new variants in 10 families (ESPN WP, possession, turnovers, drawdown, lead changes, total points, opponent dry streak, frontier, pregame favorite, effective margin). Prior total: **1,975 variant specs** (the two prior grids overlap). This pass tests **350 NEW unique variants** in **8 NEW families** (spread magnitude, halftime context, lead age, next-snap field position, yardage margin, momentum/2H scoring, pregame total, next-snap down) plus **35 red-team controls**. Total pass-3 specs: **385**; lane cumulative: **2,360 specs**.
- **Data / holdout:** NCAAF only. Built live states from the captured ESPN game summaries in `data/raw/cfb/summary/` (read-only): **320 completed games, 2026-10-27..2026-12-30 ET** (39 ET slate dates). **Discovery = 314 games / 38,634 leading-side states / 36 dates (2026-10-27..2026-12-26); holdout = 6 games / 712 states / 3 dates (2026-12-28..30).** One Dec 30 game finished since R2 and is included in the holdout only. No other sport is used. All lead-state rules exclude overtime.
- **Validation:** Scoring-play scores are monotonic and match the final header score in **320/320 games** (0 mismatches). Of **15 live ESPN in-progress snapshots**, **7** matched a reconstructed (period, clock) state; **7/7** matched the score and leader exactly. Feature sanity: halftime scores present for all games; next-snap scrimmage field position present on 90.2% of states; lead age defined on all states; pregame spread and total present for all 320 games.
- **Result of new variants:** **0 of 350** pass BH q≤0.10 (minimum q = **0.110**, from `leadage|age>=180s|m>=10|rem<=120s`, p=0.00271); **0** pass Bonferroni (α=0.05/350); **305/350** are fold-stable 3/3. **0 new discovery candidates are frozen -> 0 CONFIRMED, 0 INCONCLUSIVE by the frozen gate, 350 NOT CONFIRMED** (discovery multiple-testing gate failed). The minimum q misses 0.10 because these new variants are subsets of already-known late-lead states and have fewer triggering games than R2's 197-game top rule.
- **New-family top filters (all discovery 100%, all holdout 100% but in only 1–5 of 6 holdout games; all NOT CONFIRMED because discovery BH q>0.10 and holdout <10 triggering games):**
  - `lead age >=180s & margin>=10 & rem<=120s`: discovery **1,220 states / 194 games, 100% state / 100% game**, folds 3/3 (1.000/1.000/1.000), holdout **31 states / 5 games, 100%**.
  - `trailing team 2H points <=14 & margin>=10 & rem<=120s`: **1,134 / 185, 100%**, folds 3/3, holdout **31 / 5, 100%**.
  - `leader led at halftime & margin>=10 & rem<=120s`: **1,090 / 172, 100%**, folds 3/3, holdout **31 / 5, 100%**.
  - `cumulative yardage margin >=50 & margin>=14 & rem<=600s`: **2,924 / 150, 100%**, folds 3/3, holdout **65 / 4, 100%**.
  - `leader was pregame favorite by >=3 & margin>=10 & rem<=300s`: **1,731 / 138, 100%**, folds 3/3, holdout **55 / 4, 100%**.
  - `trailing team has ball pinned >=75 yards from end zone & margin>=14 & rem<=600s`: **314 / 108, 100%**, folds 3/3, holdout **4 / 2, 100%**.
- **Red-team of earlier candidates (35 controls; 18 pass BH q≤0.10 within the red-team family):**
  - **R1 top `margin>=10 & rem<=120s` remains robust:** 1,227 states / 194 games, **100% state / 100% game**, folds 3/3, LODO 100%, LOGO 100%, holdout **31 states / 5 games, 100%**. Split tests (pass 3, new): home leader 100% (694/113), away leader 100% (533/81), bowl/late Dec (date>=12-15) 100% (107/19), regular season 100% (1,120/175), favorite by >=14 100% (321/56).
  - **R2 top `margin+4*poss>=14 & rem<=300s`:** 2,468 / 197, 100% / 100%, folds 3/3, LODO/LOGO 100%, holdout **50 / 5, 100%**. Splits: favorite leader 100% (1,844/152), underdog leader 100% (624/45, small), bowl 100% (233/19), regular season 100% (2,235/178), low total ≤42 100% (178/17), high total ≥60 100% (292/20).
  - **R2 top `leader ball & margin>=10 & rem<=300s`:** 1,193 / 192, 100% / 100%, holdout **30 / 5, 100%**; favorite 100%, underdog 100% (263/45); all states are Q4 by construction (Q3 split empty).
  - **R2 top `margin>=10+1.0*remmin & rem<=900s`:** 4,230 / 186, 100% / 100%, holdout **95 / 4, 100%**; favorite 100% (3,331/144), underdog 100% (899/42), bowl 100% (367/19), regular 100% (3,863/167).
  - **Pass-1 `lead>=21 in 2H`:** 5,198 / 131, 100% / 100%, holdout **129 / 4, 100%**; favorite leader 100% (4,470/108), underdog leader 100% (728/23, small).
  - **Pass-1 `lead>=17 in 2H` still fails for underdog leaders:** overall 99.02% / 97.16% game; favorite leader **99.71% / 99.26%** (5,926/135, folds 3/3, holdout 119/4 100%); underdog leader **95.90% / 90.24%** (1,318/41, folds 1/3, LODO 93.82%) -> **NOT CONFIRMED** at 97%.
  - **Prior negatives confirm:** `lead>=13 & rem<=600s` 99.95% / 99.48% game, holdout 78/4 100%, bowl 100% (394/19), regular 99.95% (3,670/173). No new failing split found except underdog 17+ in 2H; bowl/late-Dec, home/away, favorite/underdog (except 17+ 2H), low/high total, and big-spread splits are all 100% for the top late-lead rules, but many have small n.
- **Live prices:** **No NCAAF live price quotes exist in the derived inputs.** `live_states_preholdout.jsonl` has 0 NCAAF rows; `kalshi_legs_85_95.csv.gz` is pregame only (10,816 NCAAF legs, 58 dates, 2026-08-27..2026-11-28, minimum quote 4 min before start, no live columns); `real_distinct_legs.parquet` cfb `live` is False/NaN only (0 live rows); `real_legs_preholdout.jsonl` cfb live rows = 0; **1,587 ESPN summary snapshots, 15 live, 15 with `pickcenter` (pregame spread/moneyline only), 0 with `odds` (no live win-market price)**. **No live price comparison, ROI, or EDGE claim is made.** Price in the table is `n/a`; parentheses show the mean **ESPN win probability** as a reference benchmark only.
- **ESPN WP red-team (reference model, not a price):** for discovery states with leader ESPN WP ≥0.97 (n=11,403 states, 298 games), empirical hit is **98.80%** vs mean ESPN WP **99.35%**; the 0.95–0.98 range is overconfident (0.95–0.97: 89.28% vs 95.99%, n=2,332; 0.97–0.98: 92.97% vs 97.50%, n=1,309). Use score/time/state rules, not ESPN WP alone, for near-locks.
- **Live price check:** no NCAAF live quotes are available in the derived inputs. Every 97%+ state rule still needs a real live Kalshi NCAAF ask check before live use; no ROI/EDGE claim is made.

## Candidate filters

Cluster-robust p-values use game- and date-clustered standard errors (larger of the two); primary p is max(clustered state p, exact game-first-trigger binomial p vs 0.97). Fold stability = all 3 chronological discovery folds with ≥15 states have hit ≥97% (F1 2026-10-27..11-14, F2 2026-11-15..11-24, F3 2026-11-26..12-26). Holdout = ET slate date ≥2026-12-28 (scored once with frozen rules; not used for selection). **Price column is `n/a` because no live NCAAF price quotes are available**; parentheses show the mean ESPN WP reference only. All rows below are new pass-3 variants: discovery hit/folds pass, but BH q>0.10, so verdict is NOT CONFIRMED under the pre-set gate; holdout is shown for reference only.

| Sport | Rule (leading side) | Discovery n (states / games) | Discovery hit (states / game) | Discovery price | Fold stability (F1/F2/F3) | BH q | Holdout n (states / games) | Holdout hit | Holdout price | Verdict |
|---|---|---:|---:|---|---|---:|---:|---:|---|---|
| NCAAF | Lead age ≥180s, margin ≥10, rem ≤120s | 1,220 / 194 | 100.00% / 100.00% | n/a (WP 0.9990) | 3/3 (1.000/1.000/1.000) | 0.110 | 31 / 5 | 100.00% | n/a | **NOT CONFIRMED** (BH q>0.10) |
| NCAAF | Trailing 2H points ≤14, margin ≥10, rem ≤120s | 1,134 / 185 | 100.00% / 100.00% | n/a (WP 0.9989) | 3/3 (1.000/1.000/1.000) | 0.110 | 31 / 5 | 100.00% | n/a | **NOT CONFIRMED** (BH q>0.10) |
| NCAAF | Led at halftime, margin ≥10, rem ≤120s | 1,090 / 172 | 100.00% / 100.00% | n/a (WP 0.9989) | 3/3 (1.000/1.000/1.000) | 0.110 | 31 / 5 | 100.00% | n/a | **NOT CONFIRMED** (BH q>0.10) |
| NCAAF | Yardage margin ≥50, margin ≥14, rem ≤600s | 2,924 / 150 | 100.00% / 100.00% | n/a (WP 0.9982) | 3/3 (1.000/1.000/1.000) | 0.110 | 65 / 4 | 100.00% | n/a | **NOT CONFIRMED** (BH q>0.10) |
| NCAAF | Pregame favorite by ≥3, margin ≥10, rem ≤300s | 1,731 / 138 | 100.00% / 100.00% | n/a (WP 0.9982) | 3/3 (1.000/1.000/1.000) | 0.110 | 55 / 4 | 100.00% | n/a | **NOT CONFIRMED** (BH q>0.10) |
| NCAAF | Trailing ball pinned ≥75 yds, margin ≥14, rem ≤600s | 314 / 108 | 100.00% / 100.00% | n/a (WP 0.9983) | 3/3 (1.000/1.000/1.000) | 0.119 | 4 / 2 | 100.00% | n/a | **NOT CONFIRMED** (BH q>0.10) |
| NCAAF | Leader ball on 4th down, margin ≥14, rem ≤600s | 157 / 101 | 100.00% / 100.00% | n/a (WP 0.9977) | 3/3 (1.000/1.000/1.000) | 0.131 | 1 / 1 | 100.00% | n/a | **NOT CONFIRMED** (BH q>0.10) |
| NCAAF | Pregame total ≤48, margin ≥10, rem ≤300s | 979 / 75 | 100.00% / 100.00% | n/a (WP 0.9975) | 3/3 (1.000/1.000/1.000) | 0.197 | 15 / 1 | 100.00% | n/a | **NOT CONFIRMED** (BH q>0.10) |
| NCAAF | Prior R1 top: margin ≥10, rem ≤120s | 1,227 / 194 | 100.00% / 100.00% | n/a (WP n/a) | 3/3 (1.000/1.000/1.000) | 0.019 | 31 / 5 | 100.00% | n/a | **INCONCLUSIVE** (holdout 5 games <10) |
| NCAAF | Prior R2 top: margin+4×poss ≥14, rem ≤300s | 2,468 / 197 | 100.00% / 100.00% | n/a (WP n/a) | 3/3 (1.000/1.000/1.000) | 0.019 | 50 / 5 | 100.00% | n/a | **INCONCLUSIVE** (holdout 5 games <10) |
| NCAAF | Prior R2 top: leader ball, margin ≥10, rem ≤300s | 1,193 / 192 | 100.00% / 100.00% | n/a (WP n/a) | 3/3 (1.000/1.000/1.000) | 0.019 | 30 / 5 | 100.00% | n/a | **INCONCLUSIVE** (holdout 5 games <10) |
| NCAAF | Prior R2 top: margin ≥10+1.0×remmin, rem ≤900s | 4,230 / 186 | 100.00% / 100.00% | n/a (WP n/a) | 3/3 (1.000/1.000/1.000) | 0.019 | 95 / 4 | 100.00% | n/a | **INCONCLUSIVE** (holdout 4 games <10) |
| NCAAF | Prior pass-1: lead ≥21 in 2H | 5,198 / 131 | 100.00% / 100.00% | n/a (WP n/a) | 3/3 (1.000/1.000/1.000) | 0.045 | 129 / 4 | 100.00% | n/a | **INCONCLUSIVE** (holdout 4 games <10) |
| NCAAF | Prior pass-1: lead ≥17 in 2H, favorite leader | 5,926 / 135 | 99.71% / 99.26% | n/a (WP n/a) | 3/3 (1.000/1.000/0.992) | 0.144 | 119 / 4 | 100.00% | n/a | **INCONCLUSIVE** (holdout 4 games <10) |
| NCAAF | Prior pass-1: lead ≥17 in 2H, underdog leader | 1,318 / 41 | 95.90% / 90.24% | n/a (WP n/a) | 1/3 (folds fail) | 0.993 | 21 / 1 | 100.00% | n/a | **NOT CONFIRMED** (discovery hit <97%, folds fail) |

## Multiple-testing ledger and outputs

- **New variants tested this pass:** 350 unique new specs (8 families: spread 64, halftime 38, lead_age 60, field_pos 41, yardage 48, momentum 54, ou_context 27, down 18), 0 duplicate masks removed, 350 non-empty. Plus **35 pre-specified red-team controls** (9 prior top rules + 26 new split controls).
- **Gates (new variants):** hit ≥97% state: 305; fold-stable 3/3: 305; **BH q≤0.10 (new family, m=350): 0**; **Bonferroni α=0.05/350: 0**; discovery candidates frozen: **0**. Minimum q=0.110, min p=0.00271.
- **Gates (red-team controls, m=35):** BH q≤0.10: 18; Bonferroni: 0. Holdout verdicts: all 35 rules with holdout triggers are INCONCLUSIVE (trigger 1–5 of 6 holdout games, 100%); `rt3_m17_half_dog` is NOT CONFIRMED on discovery (95.90% / 90.24%, folds 1/3); `rt3_r1_reg`, `rt3_frontier_reg`, `rt3_eff14_reg`, `rt3_m13_600_reg` have 0 holdout states (all holdout games are bowl/late-Dec).
- **Prior pass variant counts:** pass1 528, refill1 1,054, pass2 393 = **1,975 prior specs** (pass1/refill1 grids overlap); pass-3 350 new + 35 red-team = **385**; lane cumulative **2,360 specs**.
- Ledger / outputs:
  - `research/freebuff_runs/00_FBQ-GB200-037-R3_ncaaf_E_live_work/ledger_new_037_R3.csv` and `ledger_037_R3.jsonl` (350 new + 35 red-team specs)
  - `research/freebuff_runs/00_FBQ-GB200-037-R3_ncaaf_E_live_work/redteam_prior_037_R3.csv`
  - `research/freebuff_runs/00_FBQ-GB200-037-R3_ncaaf_E_live_work/summary_037_R3.json`
  - `research/freebuff_runs/00_FBQ-GB200-037-R3_ncaaf_E_live_work/gb200_037_r3_live_state.py`
  - `research/freebuff_runs/00_FBQ-GB200-037-R3_ncaaf_E_live_work/score_holdout_reps_037_R3.py`
  - `research/freebuff_runs/00_FBQ-GB200-037-R3_ncaaf_E_live_work/run_037_R3.log` and `holdout_reps_037_R3.log`
- No raw prediction CSV/parquet dumps were created; only compact eval CSV/JSON and scripts remain. Prior reports `GB200-037.md`, `GB200-037-R2.md` and all git-tracked lane reports were not modified (new versioned filename used).

## Verdict on replication

- **CONFIRMED: none.** Discovery BH q≤0.10 failed for all 350 new variants (min q=0.110); the holdout has only 6 NCAAF games and each rule triggers in at most 5 holdout games, so no rule can be confirmed at 97%. To confirm, score frozen rules on a larger untouched holdout (≥10–15 triggering games).
- **Supported on discovery + folds + red-team (still not CONFIRMED at the pre-set gate):** late leading states are near-certain when the leader is strong in score and time: `margin≥10 & rem≤120s` is 100% across 194 games, 3/3 folds, and all pass-3 subgroups (home/away, bowl/regular, favorite by ≥14); `lead≥21 in 2H` is 100% across 131 games; `margin≥13 & rem≤10m` is 99.95% states / 99.48% game-level; `margin+4×poss≥14 & rem≤300s` is 100% across 197 games; favorite leaders at 17+ in 2H or 13+ in 15m also clear 97%+ game-level. New pass-3 filters (lead age, halftime lead, 2H trailing points, yardage margin, field position, down, pregame total, spread magnitude) are subsets/refinements of these same late-lead states and add no new independent edge.
- **Not supported / AVOID:** underdog leaders at 17+ in 2H (95.90% states / 90.24% games; folds fail); `margin≥7 & rem≤5m` (94.92% game-level, folds fail); `margin≥14 in 2H` (94.42% game-level); overtime leading states; ESPN WP 0.90–0.98 as a standalone 97%+ signal (overconfident in this sample).
- **Price caveat:** no live NCAAF price series exists in the derived inputs (1,587 ESPN snapshots, 15 live, pickcenter pregame lines only, 0 live win prices), so no live edge, ROI, or maker/taker claim is made.
