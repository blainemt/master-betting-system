# CoS-065 Track 2B v2 — Unified Integration & OOS Verification Pass

**Author:** Model Researcher (autonomous subagent)  
**Date:** 2026-12-23 (PT)  
**Base Commit:** `7cba1bb9f` (Track 2B v1) | **Inputs Integrated:** NBA Track 1B (`3a394186c`), Strategy Lab Exp 320 (`c06bd6a54`), Results & Grading Track 1A (`1b70152f4`), NFL Track 1B (`8b1bcd5d6`), Matchup Engineer Track 2A (`60dcc881b`), Blaine Addendum (`t2702u`)  
**Guardrails Verified:** 0 live wiring; all SQLite DBs strictly read-only (`?mode=ro`); **ZERO `translated_main_fair` synthetic-ask ROI claims**; deterministic `SEED=20261223`; `B=2,000` game- & date-clustered 95% CIs; joint BH & Holm multiplicity (`N_cells=99` NBA/Sec4 + `15` NFL OOS); exact Kalshi ceil fee `ceil(7*ask*(1-ask))/100` (cont alongside); ET `slate_date` joins.  
**Artifacts:** `run_cos065_v2_unified.py`, `results.json`, `REPORT.md`.

---

## 0. Executive Summary & Verdicts (Blunt)

**Bottom line:** **Nothing is promoted to live wiring.** No rule, model, or parquet beats raw Kalshi mid `B1` on overall real-Kalshi calibration, and no filter yet achieves a game-clustered 95% ROI CI strictly above `0%` over 15+ Dec-2026 nights. However, **two concrete, out-of-sample-consistent `SHADOW_LEAD` candidates** emerged — and **Blaine's `t2702u` side-flip intuition is directionally verified** on active rotation players.

| Track / Candidate | Multi-Season WF OOS (Hit/Bust Only, 0 Synth ROI) | Dec-2026 Real Kalshi (15d, 23,150 legs, Ceil-Fee Taker ROI) | Verdict | Confidence |
|---|---|---|---|---|
| **NBA YES `V1_F_NO_BUST20`** (`prior_n>=10 & ever_busted_20==0`) | `n=16,241`, `95.88%` vs `89.53%`, `dBust=-6.35pp`, **`+2.54pp` vs fair** (`q=0.0013`) | `n=285`, `94.74%`, `dBust=-7.55pp`, **`+4.80pp` vs B1**, **ROI `+2.97%`** `[-0.43%, +5.67%]` (`q_bust=0.0013, q_roi=0.1035`) | **`SHADOW_LEAD`** (Top Prospective Freeze) | **Moderate-High** (consistent across WF, F3, equal-ask bands, & maker) |
| **NBA YES `SL_R4_OVERDISP_CUSHION`** (Exp 320) | `n=30,985`, `93.36%`, `dBust=-3.83pp`, `+1.83pp` vs fair (`q=0.0013`) | `n=1,001`, `91.01%`, `dBust=-3.83pp`, `+2.12pp` vs B1, ROI `+0.06%` `[-1.84%, +1.78%]` | **`VETO_KEEP` / `SHADOW_LEAD`** | **Moderate** |
| **NBA NO `SL_R5_CORE`** (Exp 320) | `n=67,428`, `90.87%` vs `90.68%`, `dBust=-0.18pp` (`p=0.1304, q=0.2348`) | `n=1,822`, `87.76%` vs `88.23%`, **`dBust=+0.47pp` WORSE**, ROI **`-2.64%`** `[-4.54%, -0.90%]` | **`KILL`** | **High** |
| **NBA Track 1B `R1`** (`emp_bust>=0.15`) | YES: `+2.13pp` vs fair (`q=0.0013`); NO: `-1.48pp` vs fair (99% fair-shift mirage) | YES: `-0.25%` ROI (`+1.90pp` vs B1); NO: **`-2.69%` ROI** (reverses in `80-85c` band: `+2.48pp` bust) | **YES `VETO_KEEP` / NO `KILL`** | **High** |
| **NBA Track 1B `R2–R7` & `UNION`** | `R6` reverses (`+0.17pp` bust); NO `R2–R4,R7` tiny (`-0.06..-0.16pp`) | `R6` reverses (`+0.22pp`); NO `R2–R4,R7` all `q>0.16`, ROI `-2.46%..-2.69%`; NO `UNION` `-2.35%` ROI | **`KILL`** (`R6`, NO `R2–R4,R7`) / **`NO_EDGE`** | **High** |
| **NFL Kalshi NO `N-A` (`ask>=0.85`) & `N-D` (ATD `ask>=0.90`)** | N/A (price floor) | OOS Wk 12–15: `N-A` `dBust=-10.72pp` (`q=0.0075`, `+1.56%` ROI, `n=73`); `N-D` `dBust=-8.24pp` (`q=0.0077`, still `-5.33%` ROI) | **`VETO_KEEP`** (defensive price floors; avoid ATD NO) | **Moderate** (small OOS `n`) |
| **NFL Kalshi NO `N-B` (`cush<0.50`) & `N-C` (`aDOT>=12`)** | 2024–25 book contracts (`n=495`): `N-B` **`-0.57pp`** `[-4.34, +3.38]`, `p=0.385` | OOS Wk 12–15: `N-B` `-4.17pp` (`p=0.0535, q=0.191`, `-1.25%` ROI); `N-C` `-3.20pp` (`q=0.191`) | **`N-B SHADOW_LEAD` / `N-C KILL`** | **Low-Moderate** (WF fails to confirm `N-B`) |
| **NFL Kalshi YES `Y-A..Y-E` & Dabble NO `D-A, D-B`** | 2024–25 WF (`n=171`): `Y-E` **reverses** (`+2.09pp`); `Y-A,Y-D` null (`-0.21pp`) | OOS Wk 12–15: ALL `Y-A..Y-E` `q>=0.29`, ROI `-2.14%..-6.31%`; Dabble NO (`n=9` OOS) reverses, full-season kept only `58–60%` | **`KILL`** (kill Dabble `>=80%` NO outright) | **High** |
| **Track 2A Parquets (`60dcc881b`) + `th_c_nb_pmf_at_N`** | `PASS_ZERO_LEAKAGE` (`max |r|=0.020`); `v2 vs v1` **null** on WF (`p=0.08..0.92`) | `th_c_nb_pmf_at_N` beats `v1` (`p<=0.0015`) **but STILL loses to raw B1 mid** (`+0.0015/+0.0033` Brier, `p=1.000`); NO `pmf<0.08` veto `-1.12pp` bust (`p=0.0005`) | **`DEFENSIVE_CAL_ONLY / DOES_NOT_BEAT_B1`** | **High** |
| **Blaine `t2702u` Side-Flip (`YES 80–92c` vs `NO 80–92c` vs `NO N+1`)** | Paired WF (`n=47,367`): `A1` `86.86%` vs `85.14%` (`p=0.0005`); `A2 +F_no_bust20` `92.65%` (`dBust=-7.74pp`, `p=0.0005`) | Paired F3: Base NO `-2.70%` ROI; **NO `N+1` WORSE `-3.24%` ROI** (`95.8c` ask trap); **`A3 +SL_R4` `+1.99%` ROI** (`n=584, dBust=-4.97pp, p=0.0085`); **`A2 +F_no_bust20` `+4.22%` ROI** (`n=150`) | **`SHADOW_LEAD`** (Blaine right on side-flip; `N+1` is a trap) | **Moderate-High** (CIs cross 0 on 15d; freeze Dec 24+) |

---

## 1. Section 1 — NBA Track 1B (`R1–R7`) + Exp 320 (`R5_CORE`, `R4`) + v1 `F_no_bust20`

### 1.1 Multi-Season Expanding WF OOS (`fs_parlay_legs.parquet`, Pooled `F1 2024-25 + F2 2025-26`, `fair >= 0.80`, ZERO Synthetic ROI)

| Side | Rule | Kept / Base (`Ret%`) | Hit% (Base) | `dBust` (pp) | Rel Bust Red | Fair Shift | Excess vs Fair | `p_gid` / `q_BH` |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| **YES** | **`V1_F_NO_BUST20`** | 16,241 / 68,761 (23.6%) | **95.88%** (89.53%) | **-6.35pp** | **+60.6%** | +4.56pp | **+2.54pp** | 0.0005 / **0.0013** |
| **YES** | `COMBO_NOBUST20_AND_SL_R4` | 13,486 / 68,761 (19.6%) | 96.17% (89.53%) | -6.65pp | +63.5% | +5.01pp | +2.40pp | 0.0005 / 0.0013 |
| **YES** | `SL_R4_OVERDISP_CUSHION` | 30,985 / 68,761 (45.1%) | 93.36% (89.53%) | -3.83pp | +36.5% | +2.75pp | +1.83pp | 0.0005 / 0.0013 |
| **YES** | `NBA_R1` (`emp_bust>=0.15`) | 39,308 / 68,761 (57.2%) | 92.90% (89.53%) | -3.37pp | +32.2% | +2.00pp | +2.13pp | 0.0005 / 0.0013 |
| **YES** | `NBA_R5` (`prior_n<10|bench`) | 48,635 / 68,761 (70.7%) | 90.13% (89.53%) | -0.60pp | +5.7% | +0.48pp | +0.88pp | 0.0005 / 0.0013 |
| **YES** | `NBA_R6` (`starter & |sp|>=10`) | 57,501 / 68,761 (83.6%) | 89.36% (89.53%) | **+0.17pp** | -1.6% | -0.07pp | +0.66pp | 0.9910 / 1.0000 |
| **YES** | `NBA_UNION_R1_R7` | 22,587 / 68,761 (32.9%) | 93.40% (89.53%) | -3.87pp | +37.0% | +2.69pp | +1.94pp | 0.0005 / 0.0013 |
| **NO** | `SL_R5_CORE` (Exp 320) | 67,428 / 167,584 (40.2%) | 90.87% (90.68%) | **-0.18pp** | +1.9% | +0.16pp | -1.48pp | 0.1304 / **0.2348** |
| **NO** | `SL_R4_OVERDISP_CUSHION` | 73,668 / 167,584 (44.0%) | 94.43% (90.68%) | -3.75pp | +40.2% | **+4.22pp** | **-1.98pp** | 0.0005 / 0.0013 |
| **NO** | `V1_F_NO_BUST20` | 43,311 / 167,584 (25.8%) | 94.69% (90.68%) | -4.01pp | +43.0% | **+4.71pp** | **-2.21pp** | 0.0005 / 0.0013 |
| **NO** | `NBA_R1` (`emp_bust>=0.15`) | 130,093 / 167,584 (77.6%) | 92.28% (90.68%) | -1.60pp | +17.1% | **+1.58pp** | **-1.48pp** | 0.0005 / 0.0013 |
| **NO** | `NBA_R2 / R3 / R4 / R7` | 76–97% kept | 90.74–90.84% | -0.06..-0.16pp | +0.6..+1.7% | 0.00..+0.16pp | -1.44..-1.54pp | R3/R7 `p>0.10` |

**Critical Counterargument Caught on NO Side:** Every NO filter that lowers raw bust rate on Multi-Season WF (`NBA_R1`, `SL_R4`, `V1_F_NO_BUST20`) does so **mechanically by raising mean `fair` by `+1.58pp` to `+4.71pp`** — kept NO legs still underperform market `fair` by `-1.48pp` to `-2.21pp`. By contrast, **YES `V1_F_NO_BUST20`** (`+2.54pp` above fair), **YES `NBA_R1`** (`+2.13pp`), and **YES `SL_R4`** (`+1.83pp`) genuinely outperform fair!

### 1.2 Full 15-Date Dec-2026 Real-Kalshi Panel (`23,150` liquid played legs, `ask >= 0.80`, Exact Kalshi Ceil Fee)

| Side | Rule | Kept / Base (`Ret%`) | Hit% | `dBust` | Mean Ask (`dA`) | Taker Ceil ROI | GID 95% CI | Excess vs `B1` Mid | `q_bust` / `q_ROI` |
|---|---|---:|---:|---:|---:|---:|---|---:|---:|
| **YES** | **`V1_F_NO_BUST20`** | 285 / 2,489 (11.4%) | **94.74%** | **-7.55pp** | 90.98c (+3.47c) | **+2.97%** | `[-0.43%, +5.67%]` | **+4.80pp** | **0.0013** / 0.1035 |
| **YES** | `COMBO_NOBUST20_AND_NBA_UNION` | 169 / 2,489 (6.8%) | 95.27% | -8.08pp | 91.48c (+3.98c) | +2.99% | `[-0.60%, +6.15%]` | +4.84pp | 0.0013 / 0.1119 |
| **YES** | `COMBO_NOBUST20_AND_SL_R4` | 252 / 2,489 (10.1%) | 94.44% | -7.26pp | 91.20c (+3.70c) | +2.40% | `[-1.42%, +5.45%]` | +4.29pp | 0.0013 / 0.1892 |
| **YES** | `SL_R4_OVERDISP_CUSHION` | 1,001 / 2,489 (40.2%) | 91.01% | -3.83pp | 89.90c (+2.39c) | +0.06% | `[-1.84%, +1.78%]` | +2.12pp | 0.0013 / 0.7102 |
| **YES** | `NBA_R1` | 1,229 / 2,489 (49.4%) | 89.83% | -2.65pp | 88.96c (+1.46c) | -0.25% | `[-2.22%, +1.51%]` | +1.90pp | 0.0013 / 0.8561 |
| **YES** | `NBA_UNION_R1_R7` | 845 / 2,489 (34.0%) | 89.35% | -2.17pp | 89.39c (+1.88c) | -1.22% | `[-3.51%, +0.99%]` | +0.99pp | 0.0371 / 1.0000 |
| **YES** | `NBA_R6` (`starter & |sp|>=10`) | 2,140 / 2,489 (86.0%) | 86.96% | **+0.22pp** | 87.53c (+0.02c) | -1.96% | `[-3.58%, -0.30%]` | +0.47pp | 0.9828 / 1.0000 |
| **NO** | `SL_R5_CORE` (Exp 320) | 1,822 / 5,210 (35.0%) | 87.76% | **+0.47pp** | 89.02c (-0.47c) | **-2.64%** | `[-4.54%, -0.90%]` | -0.26pp | 0.9908 / 1.0000 |
| **NO** | `SL_R4_OVERDISP_CUSHION` | 1,558 / 5,210 (29.9%) | 92.36% | -4.13pp | 92.86c (+3.37c) | -1.63% | `[-3.22%, -0.14%]` | +0.58pp | 0.0013 / 1.0000 |
| **NO** | `V1_F_NO_BUST20` | 706 / 5,210 (13.6%) | 94.76% | -6.53pp | 93.92c (+4.42c) | -0.18% | `[-2.12%, +1.56%]` | +1.97pp | 0.0013 / 0.8345 |
| **NO** | `NBA_R1` | 3,317 / 5,210 (63.7%) | 89.60% | -1.36pp | 91.01c (+1.52c) | **-2.69%** | `[-4.08%, -1.36%]` | -0.35pp | 0.0013 / 1.0000 |
| **NO** | `NBA_UNION_R1_R7` | 1,733 / 5,210 (33.3%) | 90.71% | -2.48pp | 91.85c (+2.35c) | -2.35% | `[-4.04%, -0.66%]` | -0.08pp | 0.0013 / 1.0000 |
| **NO** | `SL_R5_COMPOSITE` | 335 / 5,210 (6.4%) | 94.33% | -6.09pp | 92.36c (+2.86c) | +1.02% | `[-2.00%, +3.75%]` | +3.00pp | 0.0013 / 0.3612 |

### 1.3 Equal-Ask Band Beat-`B1` Check (Dec-2026 F3) & `shadow_quotes.db` Maker Sim

- **YES `V1_F_NO_BUST20` beats raw Kalshi mid `B1` inside EVERY equal-ask band:**
  - `80–85c`: `95.45%` vs `81.01%` base (`n=22`, ROI **`+13.51%`** vs `-3.17%`, `+13.59pp` vs B1)
  - `85–90c`: `95.78%` vs `88.02%` base (`n=71`, ROI **`+8.25%`** vs `-0.05%`, `+9.25pp` vs B1)
  - `90–95c`: `92.59%` vs `90.75%` base (`n=135`, ROI `-0.43%` vs `-2.01%`, `+1.63pp` vs B1)
  - `>=95c`: `98.25%` vs `95.43%` base (`n=57`, ROI `+1.19%` vs `-1.66%`, `+3.38pp` vs B1)
- **NO `NBA_R1` & `NBA_UNION` FAIL equal-ask:** In `80–85c`, `NBA_R1` drops hit rate `78.95% -> 76.47%` (`-8.73%` ROI) and `NBA_UNION` drops to `75.16%` (`-10.42%` ROI)!
- **`shadow_quotes.db` (`?mode=ro`, 9 nights — `TOO SHORT` `<14`):** At `T-30m penny+1c`, `YES V1_F_NO_BUST20` fills `25/124 (20.2%)` at `96.00%` hit (`+7.58%` ceil-fee maker ROI), `YES SL_R4` fills `111/409` at `91.89%` (`+3.81%`), and `NO SL_R4` fills `35/203` at `97.14%` (`+7.22%`). All flagged `TOO SHORT` until `>=14` nights accumulate.

---

## 2. Section 2 — NFL Track 1B (`8b1bcd5d6`, `ask-pszvst`) Strictly Temporal OOS + Multi-Season WF

- **Strict Data Caveats Enforced:** Kalshi alt lines (`src != 'dabble'`) and Dabble main lines (`src == 'dabble'`) split completely; zero Dabble `market_nv >= 0.8` usage; NFL spreads/totals excluded.
- **Strict Temporal Split:** IS = Weeks `8, 9, 10, 11` (`n=412`) -> OOS = Weeks `12, 13, 15` (`n=279`), **`0` overlapping games**.

### 2.1 Strictly Temporal OOS (`Weeks 12–15`) & Full-2026 Diagnostics

| Cohort | Rule | OOS Kept/Base | OOS Hit (Excl -> Kept) | OOS `dBust` `[GID 95% CI]` | OOS `p_gid` / `q_BH` / `p_Holm` | OOS Ceil ROI (Base) | Full-2026 Kept Hit / ROI | Verdict |
|---|---|---:|---|---:|---:|---:|---:|---|
| **Kalshi NO** | **`N-A` (`ask<0.85`)** | 73 / 148 | 72.0% -> **93.2%** | **-10.72pp** `[-20.11, -5.07]` | **0.0005 / 0.0075 / 0.0075** | **+1.56%** (-4.96%) | 94.2% / +0.31% | **`VETO_KEEP`** (price floor) |
| **Kalshi NO** | `N-B` (`cush<0.50`) | 112 / 148 | 69.4% -> 86.6% | -4.17pp `[-9.75, +0.66]` | 0.0535 / 0.1911 / 0.6416 | -1.25% (-4.96%) | 90.4% / -0.86% | **`SHADOW_LEAD`** (WF null) |
| **Kalshi NO** | `N-UNION_AB` | 64 / 148 | 73.8% -> **93.8%** | **-11.32pp** `[-20.14, -5.92]` | **0.0010 / 0.0075 / 0.0140** | **+2.43%** (-4.96%) | 94.8% / +0.91% | **`VETO_KEEP`** |
| **Kalshi NO** | `N-C` (`aDOT>=12`) | 59 / 73 | 71.4% -> 88.1% | -3.20pp `[-7.58, +0.90]` | 0.0705 / 0.1911 / 0.7751 | +1.82% (-1.65%) | 91.5% / +0.92% | **`NO_EDGE / KILL`** |
| **Kalshi NO** | **`N-D` (ATD `ask<0.90`)** | 9 / 62 | 79.2% -> 88.9% | **-8.24pp** `[-13.89, -2.68]` | **0.0015 / 0.0077 / 0.0202** | **-5.33%** (-7.24%) | 88.5% / -5.39% | **`VETO_KEEP`** (avoid ATD NO) |
| **Kalshi YES** | `Y-A..Y-E` (indiv.) | 37–47 / 52 | 62.5–80.0% -> 80.8–84.1% | -0.08..-3.32pp (all CI cross 0) | 0.136–0.502 / 0.291–0.684 | -2.14%..-6.31% (-5.07%) | 79.4–81.0% / -5.3..-7.7% | **`KILL`** |
| **Kalshi YES** | `Y-UNION_ABCDE` | 23 / 52 | 75.9% -> 87.0% | -6.19pp `[-13.33, +2.78]` | 0.0765 / 0.1911 / 0.7751 | -3.26% (-5.07%) | 84.5% / -3.96% | **`NO_EDGE`** |
| **Dabble NO** | `D-A` & `D-B` | 6–8 / 9 | **Reverse in OOS** | **+6.94pp / +11.11pp** | 1.0000 / 0.8411 | N/A | 60.3% / 58.0% (clean 58%/50%) | **`KILL` Dabble `>=80%` NO** |

### 2.2 Multi-Season NFL WF Cross-Check (`2024–2025` Real `book_contract` Asks `>=0.80`, `n=666`, ZERO Synthetic ROI)

- **`NO N-B` (`cush_no < 0.50`, `n=495`):** Base `72.53%`, Excl `71.95%` (`n=246`), Kept `73.09%` (`n=249`), **`dBust = -0.57pp`** `[-4.34, +3.38]`, `p_gid = 0.3853` -> **does NOT generalize on multi-season NFL book contracts.**
- **`YES Y-A` (`rush snap < 0.55`, `n=171`):** `dBust = -0.21pp` `[-1.70, +1.02]`, `p=0.4143` (only `6` excluded).
- **`YES Y-D` (`fav >= 10`, `n=171`):** `dBust = -0.21pp` `[-1.74, +1.10]`, `p=0.4048`.
- **`YES Y-E` (`rec tgts < 4.5`, `n=171`):** **REVERSES** — Excl hit `82.76%` (`n=29`) vs Kept `70.42%` (`n=142`), `dBust = +2.09pp`, `p=0.9210` -> **KILL**.

---

## 3. Section 3 — Matchup Engineer Track 2A Parquets (`60dcc881b`, `ask-rrtnhj`) Audit & `th_c_nb_pmf_at_N`

### 3.1 File Status & Zero-Leakage Audit
- **Parquets present on disk:**
  - `nba_tail_hazard.parquet`: `23.56 MB`, `79,105 x 137`, ET `2023-10-24 .. 2026-04-12` (**does NOT cover Dec-2026 yet**)
  - `nfl_tail_hazard.parquet`: `1.44 MB`, `8,134 x 133`, ET `2023-09-07 .. 2026-01-04` (**does NOT cover Dec-2026 yet**)
  - `nhl_tail_hazard.parquet`: `12.07 MB`, `147,005 x 93` (note: on-disk parquet has 93 cols vs 99 noted in handoff), ET `2023-10-10 .. 2026-10-20` (**does NOT cover Dec-2026 yet**)
- **Zero-leakage audit (`nba_tail_hazard.parquet`):** `100.0%` join onto Multi-Season WF (`348,120 / 348,120`), `30` features tested against `y - fair`, `max |corr| = 0.02004` (`th_nba_pts_p95_exp`) -> **`PASS_ZERO_LEAKAGE`**.

### 3.2 `M_tail_ens_v2` (+Track 2A + `th_c_nb_pmf_at_N`) vs `B1`, `B1_recal`, & `v1`

| Panel / Fold | Side (`n`) | `v2 vs B1_recal` `dBrier` (`p_gid`) | `v2 vs v1` `dBrier` `[GID 95% CI]` (`p_gid`) | `v2 vs B1_mid` `dBrier` (`p_gid`) |
|---|---:|---:|---:|---:|
| **WF F1 2024-25** | YES (35,106) | `-0.001114` (`0.0005`) | `+0.000090` `[-0.000034, +0.000217]` (`0.9220`) | N/A |
| **WF F1 2024-25** | NO (85,599) | `-0.000259` (`0.0005`) | `-0.000042` `[-0.000096, +0.000018]` (`0.0830`) | N/A |
| **WF F2 2025-26** | YES (33,655) | `-0.000998` (`0.0005`) | `-0.000021` `[-0.000091, +0.000049]` (`0.2929`) | N/A |
| **WF F2 2025-26** | NO (81,985) | `-0.000245` (`0.0005`) | `-0.000017` `[-0.000059, +0.000025]` (`0.2034`) | N/A |
| **Dec-2026 F3 (`nb_pmf`)** | YES (11,575) | `+0.000652` (`0.8061`) | **`-0.000310` `[-0.000503, -0.000121]` (`0.0015`)** | **`+0.001522` (`1.0000`, LOSES to B1)** |
| **Dec-2026 F3 (`nb_pmf`)** | NO (11,575) | `-0.007490` (`0.0005`) | **`-0.000396` `[-0.000527, -0.000267]` (`0.0005`)** | **`+0.003259` (`1.0000`, LOSES to B1)** |

- **`th_c_nb_pmf_at_N` Filter Overlays:** Excluding `th_c_nb_pmf_at_N >= 0.08` on F3 NO cuts busts `-1.12pp` (`p=0.0005`, `4,291/5,210`, ROI `-2.24%` vs `-2.63%`), and `<0.05` on `NO_SL_R5_CORE` cuts busts `-1.70pp` (`p=0.0020`, ROI `-2.12%` vs `-2.64%`), still deeply negative ROI. On `YES F_no_bust20`, `<0.05` trims `n` from `285 -> 78` (`+3.64%` vs `+2.97%`, `p=0.469` — underpowered).

---

## 4. Section 4 — Blaine Addendum (`t2702u`): Head-to-Head Side-Flip / Rung-Shift Test

> **Blaine's question:** *"See you could've alted these legs the other way and easily won."*  
> **Blunt answer:** **Yes — directionally, Blaine is RIGHT on active rotation players (`prior_min >= 20, prior_n >= 10`).** Replacing a `80–92c` NO rung with a matched `80–92c` lowered YES alt beats BOTH keeping the NO rung AND pushing the NO rung higher (`N+1`). **Pushing NO higher (`N+1`) is a pricing trap** on real Kalshi because the ask jumps to `95.79c` (`+1c` ceil fee = `96.8c` breakeven), making taker ROI *worse* (`-3.24%` vs `-2.70%`).

- **Exact-on-`N` NO-bust boundary tax verified:** `42.45%` (`194/457`) of Dec-2026 baseline NO busts and `36.16%` (`3,184/8,805`) of Multi-Season WF baseline NO busts landed **exactly on `N`**.

### 4.1 Paired Head-to-Head on Exact Same `(gid, player, stat)` Instances

| Panel | Arm | Paired `n` | Arm Hit% (Mean Px) | Paired Base NO Hit% | Paired `dBust` `[GID 95% CI]` | `p_gid` | Ceil-Fee Taker ROI `[GID 95% CI]` |
|---|---|---:|---:|---:|---:|---:|---:|
| **WF OOS (24-26)** | **(C) Base NO `80–92c`** | 59,609 | 85.23% (86.20c) | — | BASELINE | — | *(WF: 0 synth ROI)* |
| **WF OOS (24-26)** | **(A1) Flip YES `80–92c`** | 47,367 | **86.86%** (85.42c) | 85.14% | **-1.73pp** `[-2.45, -0.91]` | **0.0005** | *(WF: 0 synth ROI)* |
| **WF OOS (24-26)** | **(A2) Flip YES + `F_no_bust20`** | 6,897 | **92.65%** (87.58c) | 84.91% | **-7.74pp** `[-9.23, -6.30]` | **0.0005** | *(WF: 0 synth ROI)* |
| **WF OOS (24-26)** | **(A3) Flip YES + `SL_R4`** | 20,457 | **89.81%** (86.98c) | 85.45% | **-4.36pp** `[-5.37, -3.31]` | **0.0005** | *(WF: 0 synth ROI)* |
| **WF OOS (24-26)** | **(B1) Push NO `N+1`** | 53,110 | 90.59% (**92.17c**) | 84.90% | -5.69pp `[-5.90, -5.49]` | 0.0005 | *(WF: -1.58pp below fair)* |
| **Dec-2026 F3** | **(C) Base NO `80–92c`** | 3,136 | 85.43% (86.62c) | — | BASELINE | — | **-2.70%** `[-4.28%, -1.23%]` |
| **Dec-2026 F3** | **(A1) Flip YES `80–92c`** | 1,685 | 86.53% (86.10c) | 85.28% | -1.25pp `[-4.24, +1.75]` | 0.2159 | -0.88% `[-2.93%, +1.20%]` |
| **Dec-2026 F3** | **(A1) Flip YES `>=80c`** | 1,947 | 87.52% (87.40c) | 85.16% | -2.36pp `[-5.12, +0.36]` | 0.0480 | -1.17% `[-2.99%, +0.66%]` |
| **Dec-2026 F3** | **(A3) Flip YES + `SL_R4`** | 584 | **90.58%** (87.73c) | 85.62% | **-4.97pp** `[-9.27, -1.06]` | **0.0085** | **+1.99%** `[-0.90%, +4.74%]` |
| **Dec-2026 F3** | **(A2) Flip YES + `F_no_bust20`** | 150 | **93.33%** (88.53c) | 87.33% | -6.00pp `[-13.57, +0.74]` | 0.0460 | **+4.22%** `[-0.95%, +8.40%]` |
| **Dec-2026 F3** | **(B1) Push NO `N+1`** | 930 | 93.66% (**95.79c**) | 81.83% | -11.83pp `[-13.58, -10.15]` | 0.0005 | **-3.24%** `[-5.13%, -1.36%]` (TRAP) |

- **Dec-2026 Stat Breakdown:** Unfiltered side-flip (`A1`) gains most on **`PTS`** (`-1.05%` vs `-5.60%` NO ROI, `n=424`, `dBust=-3.30pp`) and **`AST`** (`-1.02%` vs `-4.21%` NO ROI, `n=245`, `dBust=-2.86pp`), while `A2 (+F_no_bust20)` is positive across all 4 stats (`PTS +6.62%`, `3PM +4.51%`, `REB +3.07%`, `AST +1.44%`, total `n=150`).
- **Why `SHADOW_LEAD` and NOT live-ready yet:** On 15 Dec-2026 nights, game-clustered 95% ROI CIs for both `A2` (`[-0.95%, +8.40%]`) and `A3` (`[-0.90%, +4.74%]`) still cross `0%`.

---

## 5. Concrete Next Actions (0 Live Wiring)

1. **Preregister Prospective Forward Freeze (Dec 24+, `>=15` nights / `>=300` legs, 0 live wiring)** for:
   - **NBA YES `V1_F_NO_BUST20`** (`ask 0.80–0.95`, plus maker `penny+1c`), and
   - **Blaine Side-Flip `A2 (YES 80–92c + F_no_bust20)` & `A3 (YES 80–92c + SL_R4)`** replacing active-rotation `80–92c` NO rungs.
2. **Close / Kill:** Do not spend further cycles on `NO SL_R5_CORE`, NBA `R6`, NO `R2–R4/R7`, NFL `Y-A..Y-E`, NFL `N-C`, or Dabble `>=80%` NO model legs. Do not wire `N+1` NO rung shifts live (`-3.24%` ROI trap).
3. **If Matchup Engineer backfills Dec-2026 (`2026-27`) into `nba_tail_hazard.parquet`:** re-check only whether `th_nba_*` improves the prospective YES freeze — do NOT expect `M_tail_ens` to beat raw Kalshi mid `B1` overall.
