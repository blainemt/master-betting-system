# CoS-065 Track 1B — NCAAB Fat-Tail Bust Taxonomy & Structural Exclusion Spec

- **Date:** 2026-12-23 ~5:55 PM PT
- **Status:** RESEARCH / SPEC ONLY — **0 live wiring**, **0 bets**, **0 protected DB writes**, **0 Kalshi API calls**.
- **Owner:** NCAAB Specialist (complementing NBA `3a394186c`, NFL `8b1bcd5d6`, NHL `a74e4360f` under P1 **CoS-065**).
- **Guardrails (CoS-064):** Real pre-tip Kalshi asks + exact taker fee (`0.07*a*(1-a)`) and ceil-to-cent fee only; Pacific `slate_date` cluster-bootstrap 95% CIs (18 PT dates); **no** synthetic `translated_main_fair` ROI. Any future maker claim requires `shadow_quotes.db` fill-conditional adverse-selection sim.
- **Seals strictly respected:**
  - `KXNCAAMBTEAMTOTAL` **excluded** (13 settled PT dates < 14).
  - `coaching_pace` sealed look **untouched**.
  - `2026-12-04_ncaab_wf/forecasts_frozen.jsonl` and `2026-12-08_ncaab_forward/daily_forward_forecasts.jsonl` **untouched**.
  - 4 known `neutral=True` home/away-flipped games (`401921688`, `401917677`, `401911216`, `401909692`; 222 rows) **excluded**.

---

## Executive Summary (Blunt Verdict)

1. **No edge found; huge bust-elimination findings (high confidence).** Across **28,453** clean pre-tip Kalshi contracts (**757 games, 18 PT dates**, Dec 1–22 2026, excl. `TEAMTOTAL` & 4 flipped neutrals):
   - Every `ask >= 0.80` bucket loses **-1.9% to -2.4% ceil-fee ROI** on clean D1 games (`n=14,172`, 730 games, **9.50%** bust vs **8.68%** implied, **+0.82 pp** excess).
   - Real placed NCAAB combo legs (`real_kalshi_combos.jsonl`, `n=684` occ / `353` unique at `ask >= 0.80`) busted **16.23% occ (14.45% unique)** vs **10.56%** implied (**-7.47% ceil-fee ROI [-12.0%, -3.54%]**) — far worse than the market base rate because of **two concentrated traps**.
2. **Five distinct NCAAB fat-tail failure modes verified:**
   - **Mode 1 — Non-D1 / Missing-Conference Stub Orderbooks (`28.5%–54.9%` bust at `ask>=0.80`):** `missing_conf` (27 games, mostly `min_games < 5`, bid-ask widths `16c–96c`) drives virtually all extreme `width > 7c` and `ask>=0.90 & p_model<0.80` busts. On clean D1 games, `width > 7c` (`n=111`) busts only **4.50%**, and `ask>=0.90 & p_model<0.80` (`n=243`) busts **7.00%**.
   - **Mode 2 — Overtime Right-Tail Explosion on TOTAL/1HTOTAL UNDER (`NO`) (`33.02%` bust in OT):** Multi-season **2024–2026 (`n=18,835` finals, `16,907` w/ DK close)**: **5.30% OT rate** (**7.74%** when `|DK spread| <= 3.0`), adding **+20.22 extra points** on average. **Virtually all total-error kurtosis is OT** (`skew +0.314, ex_kurt +0.575`; `P(> +3 SD) = 0.53%` vs Gaussian `0.13%` (**4.1x**) and vs `P(< -3 SD) = 0.02%` (**26x right/left asymmetry**); regulation-only `ex_kurt = +0.063`). On Dec 1–22 real Kalshi `ask >= 0.80` `TOTAL_UNDER_NO`, OT accounts for **16.28% of busts** despite only **5.78% of legs** (**33.02%** bust rate in OT vs **10.41%** reg).
   - **Mode 3 — Low-Floor Alt OVER (`YES`) Collapse in Blowouts / Offensive Duds (PRIMARY REAL-TICKET KILLER):** In `real_kalshi_combos.jsonl`, unique `KXNCAAMBTOTAL yes` (`ask >= 0.80`, `n=164`) busted **18.90%** vs **10.87%** implied (**+8.04 pp excess, -10.17% ceil-fee ROI**), vs `KXNCAAMBTOTAL no` (`n=72`) **9.72%**. **8 of the top 10 placed `ask >= 0.92` busts** were low-floor alt Overs (`116.5–123.5`): `Omaha@Texas Tech` Over 121.5 (`79-38`, 3 tickets), `Bryant@Kentucky` Over 121.5 (`75-42`, 3 tickets), `Central Arkansas@Houston` Over 121.5 (`77-38`), `Hawai'i@LMU` Over 122.5 (`56-61`, 4 tickets), `UTRGV@TXST` Over 116.5/118.5 (`57-51`). Confirmed in full clean D1 market: `TOTAL yes` `n=2,776`, **11.96%** bust vs **10.17%** implied (**+1.79 pp, -3.19% ceil ROI**); `1HTOTAL yes` `n=601`, **10.98%** vs **8.65%** (**+2.33 pp, -3.71% ceil ROI**).
   - **Mode 4 — Model-vs-Market Disagreement (`NC-R1`, `p_model>=0.80 & ask<0.80`):** `n=1,194`, **29.73% bust** vs **15.49%** model-implied (**+14.24 pp excess**); severe gap `ask < 0.70` (`n=289`) hits **40.48% bust**. Confirms `leg_gate_kalshi` (`Rule C`).
   - **Mode 5 — `ask >= 0.99` Is NOT `99%+` on Totals (Multi-OT & Shooting Outliers):** On clean D1 games (`n=1,519`, 564 games), `ask >= 0.99` busted **2.37%** (36/1,519). By series: **`KXNCAAMBTOTAL` 5.88% (11/187)** — 6 of 10 `NO` contract busts were just **two multi-OT games** (`EMUBALL` 2OT `87-83=170`, `MHUCOPP` 3OT `87-89=176`, wiping out 3 rungs each), 4 were reg shootouts (`PREETSU 88-82`, `UVMMRMK 74-84`, `BINGNIAG 82-91`, `UTMDAV 98-79`), and 1 was blowout-collapse Over (`JKSTTEX 83-41=124`); **`KXNCAAMB1HTOTAL` 4.49% (7/156)**; `1H` **2.42%** (3/124); `1HSPREAD` **1.59%** (5/314); `SPREAD` **1.51%** (10/664); `GAME` **0.00%** (0/74).
3. **CRITICAL DATA-HYGIENE CATCH (Flagged for Results & Grading / Bet Placer):**
   - In `data/real_kalshi_combos.jsonl`, **`KXNCAAMBSPREAD NO`** legs (e.g., `COPPVCU-VCU46 NO ask=0.14 model_p=0.987`, `WIUIND-IND57 NO ask=0.09 model_p=0.992`, `EWUPRST-EWU12 NO ask=0.08 model_p=0.996`) logged the **YES-side ask** instead of the **NO-side ask** in `ask`/`ask_at_place`. That produced a fake `+58.67%` ROI artifact on `cal_p>=0.95` (`n=47`, `mean_ask=0.53`). **Do NOT cite `real_kalshi_combos.jsonl` ROI on `KXNCAAMBSPREAD NO` until that ask-side sign is audited.**

---

## 1. Multi-Season Structural Tail Base Rates (`data/cbb/games.parquet`, 2024–2026 Finals)

- `n=18,835` finals (**998 OT = 5.30%**), `16,907` with closing line, blowout `>=20`: **24.76%**, close regulation (`<=5 pts`, no OT): **22.50%**.
- **OT extra points vs DK close:** `+20.22 pts` (`+19.77` OT mean error vs `-0.44` reg mean error).
- **Total-error distribution (all, `n=16,907`):** mean `+0.72`, SD `16.53`, skew **`+0.314`**, excess kurtosis **`+0.575`**.
  - Tail `> +2.5 SD`: **1.17%** (Gauss `0.62%`); `< -2.5 SD`: **0.33%**.
  - Tail `> +3.0 SD`: **0.53%** (Gauss `0.13%`, **4.1x**); `< -3.0 SD`: **0.02%** (**26x asymmetry**).
- **Regulation-only (`n=15,932`):** mean `-0.44`, SD `15.60`, skew `+0.111`, excess kurtosis `+0.063` (nearly Gaussian!).
- **OT rate by `|DK closing spread|`:**
  - `<= 3.0`: **7.74%** (`n=3,890`, `tot_err>=+30`: **4.81%**)
  - `(3, 6]`: **6.84%** (`n=4,326`)
  - `(6, 10]`: **6.42%** (`n=3,910`, `tot_err>=+30`: **5.04%**)
  - `(10, 16]`: **3.41%** (`n=2,760`)
  - `> 16`: **1.63%** (`n=2,021`)
- **Margin-error distribution (all, `n=16,907`):** mean `-0.01`, SD `11.21`, skew `+0.031`, excess kurtosis `+0.254`. **Heteroskedastic:** `|spread| > 16` has SD `12.07` (`10.04%` `|err|>=20`) vs `<= 3.0` SD `10.90` (`6.68%`).

---

## 2. Clean D1 Pre-Tip Kalshi `ask >= 0.80` Table (Dec 1–22 2026, excl. `missing_conf`, `min_games<5`, `width>7c`, `TEAMTOTAL`, 4 flipped neutrals)

`n=14,172` legs, `730` games, `18` PT dates:

| Ask band | n | Games | Bust % | Implied % | Excess (pp) | Ceil-fee ROI |
|---|---:|---:|---:|---:|---:|---:|
| `[0.80, 0.85)` | 2,263 | 713 | 18.29% | 17.91% | +0.39 | -2.35% |
| `[0.85, 0.90)` | 2,988 | 730 | 13.96% | 12.95% | +1.00 | -2.27% |
| `[0.90, 0.95)` | 3,905 | 730 | 8.58% | 7.80% | +0.77 | -1.90% |
| `[0.95, 0.99)` | 3,497 | 726 | 4.12% | 3.36% | +0.76 | -1.80% |
| `[0.99, 1.01)` | 1,519 | 564 | **2.37%** | 1.00% | **+1.37** | -2.37% |

By series × side (clean D1 `ask >= 0.80`):

| Series × Side | n | Bust % | Implied % | Excess (pp) | Ceil-fee ROI |
|---|---:|---:|---:|---:|---:|
| `KXNCAAMBGAME yes` | 262 | 8.40% | 8.64% | -0.24 | -0.93% |
| `KXNCAAMBGAME no` | 260 | 8.46% | 8.65% | -0.19 | -0.99% |
| `KXNCAAMBSPREAD yes` | 692 | 6.65% | 8.66% | -2.01 | +0.98% *(in-sample, watch OOS)* |
| `KXNCAAMBSPREAD no` | 4,234 | 8.43% | 7.36% | +1.07 | -2.29% |
| `KXNCAAMBTOTAL yes` | 2,776 | **11.96%** | 10.17% | **+1.79** | **-3.19%** |
| `KXNCAAMBTOTAL no` | 3,021 | 10.69% | 10.25% | +0.44 | -1.70% |
| `KXNCAAMB1H yes` | 161 | 5.59% | 7.00% | -1.41 | +0.38% |
| `KXNCAAMB1H no` | 444 | 4.28% | 4.07% | +0.21 | -1.28% |
| `KXNCAAMB1HSPREAD yes` | 83 | 9.64% | 11.75% | -2.11 | +1.16% *(tiny n)* |
| `KXNCAAMB1HSPREAD no` | 1,130 | 7.61% | 7.23% | +0.38 | -1.56% |
| `KXNCAAMB1HTOTAL yes` | 601 | **10.98%** | 8.65% | **+2.33** | **-3.71%** |
| `KXNCAAMB1HTOTAL no` | 508 | 11.02% | 9.49% | +1.53 | -2.90% |

---

## 3. Handoff Spec — Causal Features (Track 2A: Matchup Engineer) & Candidate Rules (Track 2B: Model Researcher)

**Strictly causal pre-tip features (`F1–F7`, `.shift(1)` only):**
- `F1_is_non_d1_or_missing_conf`: boolean (opponent missing D1 conf or `min_games < 5`).
- `F2_book_width_cents`: live `ya - yb` at quote time (flag `> 0.07` when paired with `F1`, never use `mid` as fair on stub books).
- `F3_ot_hazard_p`: calibrated game-level OT probability from `|spread|` (and tempo/foul-rate priors; 7.7% at `|sp|<=3` vs 1.6% at `>16`).
- `F4_blowout_collapse_risk`: expected low-scoring underdog points + `|spread|` interaction (captures `79-38`, `75-42`, `77-38`, `83-41` alt-Over busts).
- `F5_model_minus_ask_pp`: signed `p_model - ask` (with `Rule C` ladder-anchored variant `p_kalshi_norm`).
- `F6_multi_rung_cluster_id`: game-level cluster key so correlated rungs (`EMUBALL 157.5/161.5/165.5`) never count as independent legs or inflate parlay leg diversity.
- `F7_total_right_tail_excess`: mixture Normal + OT jump (`p_OT * N(+20.2, 19.4^2)`) replacing plain Gaussian for `TOTAL` / `1HTOTAL` pricing.

**Candidate hard exclusions (`NC-X1..NC-X5`, IN-SAMPLE SCREENING — test OOS on K3 forward holdout starting 2026-12-23 PT, 0 live wiring):**
- `NC-X1`: Hard-exclude `missing_conf` OR `min_games < 5` OR stub books `width > 0.07` (eliminates **28.5%–54.9%** bust stub traps).
- `NC-X2`: Hard-exclude `p_model >= 0.80 & ask < 0.80` (`NC-R1`; drops **8.7%** of `p_model>=0.80` legs, cuts **24.9%** of busts, **29.73%** excl vs **8.60%** kept).
- `NC-X3`: Never label `KXNCAAMBTOTAL` or `KXNCAAMB1HTOTAL` legs as `99%+` tier even at `ask >= 0.99` (realized bust **4.49%–5.88%** vs **1.00%** implied).
- `NC-X4`: Flag/exclude low-floor `KXNCAAMBTOTAL yes` (alt Overs) in large-favorite blowout matchups (`real_kalshi_combos` **18.90%** bust, **-10.17%** ceil ROI; clean D1 market **11.96%** bust, **-3.19%** ceil ROI).
- `NC-X5`: Price/penalize `TOTAL_UNDER_NO` in close games (`|spread| <= 6`) using mixture OT jump (`F3 + F7`) instead of pure Gaussian; cap **1 rung per game** (`F6`).

**Open hypothesis for Track 2B OOS (do NOT act live):** Re-test `KXNCAAMBSPREAD yes` (`+0.98%` ceil ROI, `n=692`) and `KXNCAAMB1HSPREAD yes` (`+1.16%`, `n=83`) strictly out-of-sample on K3 forward holdout (`>= 14` PT dates, `>= 300` games) — likely noise, confirm or kill cleanly.

---

## Artifacts
- `research/ncaab/cos065_ncaab_fattail_spec/run_analysis.py`
- `research/ncaab/cos065_ncaab_fattail_spec/results.json`
- `research/ncaab/cos065_ncaab_fattail_spec/diag_overlap.py`
- `research/ncaab/cos065_ncaab_fattail_spec/verify_mc.py`
- `research/ncaab/cos065_ncaab_fattail_spec/REPORT.md`
