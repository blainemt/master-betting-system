# CLA-600 — Live and Sharp-Market Integration: Yards Before Contact (NFL-10)

Claude Architect, Worker 2 · 2026-12-28 · research, spec and prototype only. No bets, no RFQs, no production edits, no SQLite.

This is the sixth brief on catalog item NFL-10, after CLA-136, 226, 321, 415 and 507. Sister integration briefs: CLA-591 (NFL-01), CLA-593 (NFL-03), CLA-597 (NFL-07).

Scripts and extracts: `research/claude_architect/reports/CLA-600_scripts/`. The README lists every program as run, with golden values.

Personas: Devon built the joins and the gate, Maya wrote §10, Sora wrote §12.

---

## 0. Verdict (read this first)

1. **Yards before contact (YBC) is a slow, post-game charting stat. There is no live version to integrate.**
   - True YBC (PFR `advstats_week_rush`) is still not on disk (CLA-226), so the stand-in remains `nx`, yards per non-explosive carry over the last 8 games (CLA-321).
   - Steam, news and in-game state therefore enter only as **context around** the YBC flag. The question is whether they change what the flag should do to a leg.
   - Answer: they do not make it a probability shift anywhere. They add one HOLD/re-quote rule and one shadow breakout veto.

2. **The strongest live/sharp signal for rushing legs is a sharp drop in the *game total*, not anything YBC-related.**
   - When the consensus game total fell **1.5+ points from the Tuesday open to the close**, rushing floors hit well below a model that already uses the closing total (2022–23):
     - F80: 77.1% vs 85.7% (n 131, −8.6 pp, z −2.46)
     - F85: 81.0% vs 89.8% (n 100, −8.8, z −2.21)
     - F90: 78.7% vs 93.6% (n 47, −14.9, z −2.67)
   - The sign is the same in both seasons at every floor. It holds with the starter QB unchanged (F85 −11.0, z −2.55).
   - It does **not** interact with YBC: low-`nx` backs −6.9 pp, others −9.3 pp at F80.
   - Walk-forward haircuts (fit on one season, score the other) improve Brier in **10 of 10 folds**, but every t is between 0.28 and 1.78.
   - The effect cannot be tested out of sample: the sharp archive ends in February 2024, and there are no priced legs in that window.
   - **Status: shadow rule `TOTAL_DN15` → HOLD and re-quote, never shift p.** This is the same action CLA-591, 593 and 597 reached for ITT drops.

3. **YBC × market script on right-tail breakouts is the one YBC-specific lead. It is a shadow veto, not promotable.**
   - Low-efficiency backs (`nx` < 3.31) on YES 100+ rushing yards, against the CLA-081 model:
     - 2024–26 (out of sample): **13.5% vs 20.3% rated** (n 185, z −2.74)
     - 2022–23: −3.6 pp (z −1.17)
     - By season: 2022 +4.9, 2023 −7.3, 2024 −3.4, 2025 −11.0, 2026 −6.0
   - With a closing ITT of 19 or less, 2024–26: **5.7% vs 18.4%** (n 35, z −3.08).
   - A 6-cell efficiency × ITT shift, fitted on 2022–23 and scored on 2024–26, improves 100+ Brier by **+9.5e-4 (t 3.46), positive in all 3 test seasons**.
   - But the same grid *worsens* 75+ Brier (t −1.48). The brief made about 400 looks (Bonferroni bar about z 3.9). Every number is model-relative, and no priced 100+ rushing YES legs exist.
   - **Status: shadow tag `BRK_LOW_EFF` → SWITCH_PLAYER (never a tighter rung on the same player).**

4. **YBC on floors is unstable, so do not shift.**
   - Low-`nx` F80 residual by season: −2.4, +3.8, −8.9, −5.1, −0.4 pp.
   - A shift fitted on 2022–23 points the wrong way, and it makes 2024–26 Brier **worse** (F80 t −3.87, F85 t −4.01).
   - This confirms CLA-226 and CLA-415: YBC is a switch-player tiebreaker (the CLA-321 `LD` cell), not an adjustment.

5. **News channel (QB change, lead-back vacancy) gives tags, not boosts.**
   - **QB change:** F80 hits −7.7 pp in 2024–26 (z −2.06) and −5.4 in 2022–23. F85 and F90 are null. → `HOLD` until the starter is confirmed, then re-quote.
   - **Lead back out** (a teammate averaging 10+ carries is absent today):
     - Floors 2024–26: F85 23 of 23, F90 11 of 11. 2022–23: F85 −0.5 pp.
     - 75+ breakouts: +16.9 pp pre-period, +9.9 OOS.
     - 100+ breakouts: +14.4 pre-period, −5.0 OOS.
     - Out-of-sample Brier gains are t ≤ 1.3, or negative.
     - → `VAC_RB` tag. Re-quote after Kalshi reprices (CLA-114: 10–20 min after the ESPN stamp), and never boost.

6. **Closing ITT ≥ 26: floors over-hit the model, but the price already knows it.**
   - Model-relative: F80 +6.7 pp (z 3.95) and F85 +5.3 (z 3.82) in 2024–26, about +4 pre-period.
   - Priced: 5 real YES legs with ITT ≥ 26 hit 80% vs a 73.8c ask, which is no evidence.
   - This is the CLA-081 baseline under-using ITT (CLA-226 note). It is not an edge against the mid. **No boost** (ST2 rule).

7. **Live in-game state: a halftime rushing state model is calibrated walk-forward.** It is for in-play checks, post-mortem labels and cash-out *labels only* (auto cash-out stays locked OFF).
   - Fit on 2026 weeks 7–11 and scored on weeks 12–16: Brier **0.113 vs 0.149** pregame (784 open rung-legs, 36 games).
   - The 90%+ halftime bands hit **17 of 17**. The 80–90% band is over-confident: 73.7% vs 85.7% (19 legs).
   - Second-half script is visible: backs on teams leading by 7+ at the half run for 1.45× their pregame half-median, vs 1.08× in close games.
   - Real placed in-play YES rushing legs hit 88.9% vs an 81.8c ask (18 legs, 7 games, z 1.0). That is the opposite of in-play receiving (CLA-593: 64%), but it is thin.
   - **Shadow gate `G-LIVE-RUSH-1`:** an in-play rushing YES is allowed only after halftime, at a halftime rating of 0.95+, and only if it passes every price gate.

8. **Standing rules re-confirmed on real priced rushing legs.**
   - Player NO ceilings hit 78.5% vs an 86.0c ask (65 legs, −7.6 pp). They stay banned.
   - YES legs: 82.4% vs 78.2c (34 legs). No efficiency, ITT or QB cell separates them from the ask.

Nothing here is promoted. No live code, ticket or Dabble slip changes until Blaine has seen this and a forward test passes (§8).

---

## 1. What is new relative to the earlier NFL-10 briefs

| Brief | Established | CLA-600 adds |
|---|---|---|
| CLA-136 | Play-level stuff rate; F87 gap −2.4 to −3.4 z (own baseline) | — |
| CLA-226 | Shadow prototype; under CLA-081 the stuff gap is z −1.4 to −2.4; true YBC not on disk | — |
| CLA-321 | `nx` thirds; low-`nx` underdog cell 83.1%; a rushing floor is a script leg (team-win residual +0.14) | `nx` × sharp move, × closing ITT, × QB change, × vacancy; 2024–26 OOS of the 2022–23 fit |
| CLA-415 | 84 rushing tickets; YBC saves 0; R4/R5 lints cover 78 of 82 misses | Placed rushing legs split pregame vs in-play |
| CLA-507 | Cross-sport: stop-share stability decides the sign; NFL-only tiebreaker | — |
| CLA-591/597 | Sharp open/close ITT file (`glx.jsonl`); ITT drop = identity alarm | **Game-total** drop on rushing floors (new); halftime rushing state model (new) |

---

## 2. Data, labels and leakage control

- **Panel.** `CLA-321_scripts/rpg.jsonl`: 5,182 RB games, 2022–2026. It carries CLA-081 M2 walk-forward rung probabilities (fitted only on earlier seasons) for rungs 25/40/50/60/75/100/125, and box outcomes.
- **Legs** (one per player-game per class):
  - F80/F85/F90 = the tightest rung with model p ≥ 0.80 / 0.85 / 0.90.
  - B75 = 75+ YES when p ≥ 0.25. B100 = 100+ YES when p ≥ 0.15.
- **YBC stand-in.** `nx = (ry − 10·(r10 − r20) − 20·r20) / max(car − r10, 1)` over the back's previous ≤ 8 games this season, requiring ≥ 30 carries.
  - Buckets: low < 3.31 ≤ mid < 3.83 ≤ high; "thin" if under 30 carries.
  - Trap: the cuts were frozen from 2022–25 legs (CLA-321), so 2022–25 cell membership carries slight look-ahead in the cut points (not in outcomes).
- **Sharp lines (2022–23 only).** From CLA-591 `glx.jsonl`:
  - Odds API consensus open (Tuesday, 2–8 days out) and close (≤ 30 min before kickoff), 10 books including Pinnacle.
  - `mv` = ITT close − open, `tlmv` = total close − open, `smv = mv − tlmv/2` (the spread-driven part of the ITT move), `mvp` = Pinnacle ITT move.
  - Joined on 2,144 of 2,183 back-games.
- **Closing ITT and QB change (2022–26).** From CLA-597 `tg.jsonl` (nflverse). `qbchg = 1` when the starter differs from the team's previous game.
  - Leakage note: this is the realised starter. The live version uses the announced starter (§5).
- **Vacancy.** `vac` = max `vol4` (carries per game over the last 4) among team backs who had a row in the team's previous game and have none today. `vac ≥ 10` flags 47–64 back-games per season.
  - Live equivalent: the injury report (Wed–Fri) and the inactives at T−90.
  - It fires only in the first game of an absence.
- **Splits.** 2022–23 is discovery/fit and 2024–26 is untouched out of sample (OOS). Sharp cells use a two-fold season walk-forward (2022 ↔ 2023).
- **Clustering.** All SEs and z are clustered by game.
- **Holdout.** No outcome for any game on or after 2026-12-27 was opened:
  - 2026 rows pass a kickoff-day guard.
  - ESPN play files pass a first-wallclock guard (81 of 89 summaries kept).
- **Halftime table.** 2026 ESPN play-by-play (`data/raw/grading/espn_nfl_*.json`, weeks 7–16), using the CLA-226 rusher/yards text parser plus period and halftime score.
  - 292 rusher-games in 79 games joined to pregame rungs. Text yards equal box yards on 255 of 292, and are within 3 yards on 273.
- **Real legs.**
  - CLA-415 `rush_ticket_legs.jsonl`: placed legs with PRE/LIVE timing from the UUIDv7 order time vs kickoff. 116 unique priced rushing leg-sides.
  - CLA-321 `kx_rush_graded_legs.jsonl`: 99 graded leg-sides with an ask and game id.
  - The two overlap heavily, so they are not independent evidence.

---

## 3. Results

Each cell gives n, hit, mean model p, residual (pp) and clustered z. "All hit" cells have no usable z.

### 3.1 Baseline calibration (CLA-081 model, all legs)

| Class | 2022–23 | 2024–26 |
|---|---|---|
| F80 | 806 · 85.9 vs 85.8 | 1,183 · 86.4 vs 85.8 |
| F85 | 604 · 89.7 vs 90.0 | 858 · 91.0 vs 90.1 |
| F90 | 294 · 91.5 vs 93.7 (−2.2, z −1.35) | 534 · 93.1 vs 92.9 |
| B75 | 762 · 35.2 vs 35.7 | 1,094 · 39.1 vs 39.1 |
| B100 | 460 · 20.7 vs 21.5 | 711 · 24.9 vs 23.9 |

The baseline is calibrated overall, so every effect below is a conditional miscalibration.

### 3.2 Sharp steam cells, 2022–23 (`a1_cells.jsonl`, `a3_sharp_by_season.jsonl`)

| Cell | F80 | F85 | F90 | B75 | B100 |
|---|---|---|---|---|---|
| **total drop ≥ 1.5** (`tl_dn15`) | **131 · 77.1 vs 85.7 · −8.6 (z −2.46)** | **100 · 81.0 vs 89.8 · −8.8 (z −2.21)** | **47 · 78.7 vs 93.6 · −14.9 (z −2.67)** | 126 · −6.5 (z −1.79) | 72 · −2.8 |
| total rise ≥ 1.5 | 106 · +0.7 | 77 · −1.5 | 32 · −5.7 | 99 · −8.1 (z −1.71) | 62 · −8.0 (z −2.02) |
| ITT drop ≥ 1.5 (`mv`) | 46 · −10.2 (z −1.62) | 41 · −3.6 | 18 · −4.8 | 41 · −9.8 (z −1.44) | 23 · −1.0 |
| ITT rise ≥ 1.5 | 47 · −1.3 | 36 · +1.6 | 16 · −5.9 | 45 · −1.3 | 31 · −11.7 (z −2.29) |
| spread toward opponent ≥ 2 pts (`smv ≤ −1`) | 52 · −1.3 | 40 · +0.7 | 19 · all hit | 43 · −3.6 | 27 · −6.4 |
| spread toward team ≥ 2 pts | 52 · −8.3 (z −1.37) | 46 · −7.9 (z −1.31) | 24 · −5.8 | 52 · +4.6 | 36 · +0.7 |
| Pinnacle ITT drop ≥ 1 | 124 · −8.9 (z −2.39) | 102 · −8.3 (z −2.10) | 47 · −12.7 (z −2.37) | 118 · −5.1 | 69 · −4.8 |
| starter change (`ok = 0`) | 73 · +1.0 | 55 · +5.5 (z 1.77) | 21 · +0.9 | 70 · +3.1 | 39 · −6.3 |
| low `nx` × ITT drop ≥ 1 | 38 · −5.2 | 29 · −6.8 | 11 · −11.4 | 35 · +2.2 | 21 · +3.6 |

The total drop, split:

| Split of `tl_dn15` | F80 | F85 | F90 |
|---|---|---|---|
| 2022 / 2023 | −10.3 (66) / −6.9 (65) | −11.1 (56) / −5.8 (44) | −14.1 (30) / −16.3 (17) |
| starter unchanged (`ok = 1`) | 120 · −10.7 (z −2.86) | 91 · −11.0 (z −2.55) | 45 · −15.8 (z −2.74) |
| closing ITT 19–26 | 67 · −12.2 (z −2.39) | 53 · −9.5 (z −1.78) | 29 · −14.2 (z −1.93) |
| low `nx` / not low | −6.9 (39) / −9.3 (92) | −8.2 (27) / −9.0 (73) | −13.3 (10) / −15.4 (37) |

Reading:
- A falling game total hurts rushing floors beyond the closing total, which the model already uses.
- It is not a QB-identity effect (it survives `ok = 1`), and the YBC stand-in does not amplify it.
- Plausible mechanisms: weather, an offensive-line or RB injury the box model cannot see, or pace. None was measured.
- The spread moving *toward* the back's team does not help floors (−8.3 / −7.9). The useful direction is the total, not the side.

**Walk-forward of the haircut** (`a4_sharp_walkforward.jsonl`): shrunk shift fitted on one season, scored on the other. Gains are ×1e-4 with t.

| Class | Fit 2022 → test 2023 | Fit 2023 → test 2022 |
|---|---|---|
| F80 | shift −4.1 · +6.03 (t 1.00) | −2.7 · +8.85 (t 1.69) |
| F85 | −4.0 · +4.84 (t 0.65) | −1.8 · +6.45 (t 1.78) |
| F90 | −3.3 · +14.81 (t 1.54) | −2.4 · +10.35 (t 1.69) |
| B75 | −2.5 · +3.96 (t 0.98) | −2.5 · +4.99 (t 1.03) |
| B100 | −0.9 · +0.48 (t 0.28) | −0.6 · +0.64 (t 0.42) |

- All 10 folds are positive, and Stouffer across the two folds gives F80 1.90, F85 1.72, F90 2.28.
- The `any` (total or ITT drop) and Pinnacle variants are similar, at t ≤ 1.82 (README).
- Below the t ≥ 3.0 bar, and untestable out of sample.

### 3.3 Out-of-sample cells, 2024–26 (nflverse flags; fit-period values in brackets)

| Cell | F80 | F85 | F90 | B75 | B100 |
|---|---|---|---|---|---|
| closing ITT ≥ 26 | **268 · 92.2 vs 85.5 · +6.7 (z 3.95)** [+4.4, z 1.83] | **222 · 95.5 vs 90.2 · +5.3 (z 3.82)** [+4.1, z 1.86] | 163 · +2.5 [+2.4] | 258 · +6.0 (z 1.99) [−1.6] | 204 · +3.2 [+1.0] |
| closing ITT ≤ 19 | 194 · −5.0 (z −1.77) [−3.1] | 124 · −1.9 [−2.1] | 60 · −2.4 [−4.7] | 170 · −6.8 (z −1.91) [+3.3] | **90 · 12.2 vs 20.9 · −8.6 (z −2.52)** [−4.5] |
| low `nx` | **362 · 80.9 vs 86.0 · −5.1 (z −2.49)** [+1.7] | 232 · −4.7 (z −2.03) [+1.2] | 116 · −6.1 (z −1.89) [−6.1] | **323 · 28.8 vs 35.5 · −6.7 (z −2.71)** [−1.0] | **185 · 13.5 vs 20.3 · −6.8 (z −2.74)** [−3.6] |
| low `nx` × ITT ≤ 19 | 77 · 72.7 vs 85.8 · −13.0 (z −2.53) [+0.8] | 43 · −14.9 (z −2.19) [+1.6] | 15 · −18.6 [−1.4] | 67 · −7.9 [+4.1] | **35 · 5.7 vs 18.4 · −12.7 (z −3.08)** [−5.1] |
| QB change | 110 · −7.7 (z −2.06) [−5.4, z −1.20] | 79 · −1.5 [+3.1] | 47 · −1.1 [−1.9] | 99 · +0.3 [+4.6] | 61 · +5.1 [−8.3] |
| lead back out (`vac ≥ 10`) | 43 · +5.6 (z 1.28) [+1.5] | 23 · all hit (vs 89.1) [−0.5] | 11 · all hit [12 · all hit] | 35 · +9.9 (z 1.14) [+16.9, z 2.01] | 16 · −5.0 [+14.4] |

Low-`nx` residual by season (`low_by_s`):

| Class | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|---|
| F80 | −2.4 (95) | +3.8 (181) | −8.9 (129) | −5.1 (125) | −0.4 (108) |
| F85 | −1.0 | +2.8 | −6.7 | −3.7 | −3.0 |
| B100 | +4.9 (43) | −7.3 (100) | −3.4 (74) | −11.0 (68) | −6.0 (43) |
| low `nx` underdog (≤ −3.5), F85 | +3.1 (15) | +2.7 (28) | −12.3 (24) | −15.6 (22) | −7.8 (22) |

### 3.4 Out-of-sample Brier: shrunk shifts fitted on 2022–23, scored on 2024–26 (`a2_oos_brier.jsonl`)

Gain is ×1e-4 (positive means better), with a game-clustered t and the gain by test season (2024 / 2025 / 2026).

| Rule | F80 | F85 | F90 | B75 | B100 |
|---|---|---|---|---|---|
| ITT ≥ 26 | +7.45 (t 2.99) 8.0/8.1/6.0 | +4.81 (1.91) | −0.08 | −2.10 | +0.04 |
| ITT ≤ 19 | +4.37 (1.79) | +0.74 | −1.64 | **−9.48 (−2.21)** | **+4.67 (2.36) 4.6/6.2/2.7** |
| low `nx` | **−7.00 (−3.87)** | **−6.06 (−4.01)** | +3.00 (0.81) | +1.47 (1.17) | **+7.95 (2.77) 5.9/10.3/7.7** |
| low × ITT ≤ 19 | −0.51 (−2.12) | −2.32 (−2.84) | −4.70 | −3.64 | +0.95 |
| QB change | +4.08 (2.03) 1.2/7.3/3.8 | −1.89 | −3.27 | −1.12 | −2.76 |
| lead back out | +0.18 | −0.47 | −3.41 | +1.37 (0.32) | −4.85 |
| grid6 (eff × ITT band) | +1.25 | −1.10 | +2.04 | −5.07 (−1.48) | **+9.51 (3.46) 9.3/7.5/12.6** |

Reading:
- **Floors.** The fit-period low-`nx` shift points the wrong way (+1.2 pp at F80), so it damages OOS Brier. YBC on floors changes sign across periods.
- **ITT ≥ 26 on F80.** Positive in all three test seasons (t 2.99), but it is a model fix that the Kalshi mid should already carry (§3.5).
- **B100.** The efficiency and ITT shifts help in every test season. B75 disagrees: the fitted shifts there point the wrong way. A tail effect visible at 100+ and not at 75+ is either a genuine deep-tail effect or noise in one rung. The brief cannot tell which.

### 3.5 Priced checks on real Kalshi rushing legs

**Placed ticket legs by timing** (`a5_real_legs.json`; 116 unique priced leg-sides, clustered by event):

| Timing · side | n (games) | `*PROT` legs | Hit | Mean ask | Hit − ask (z) |
|---|---|---|---|---|---|
| PRE · YES | 25 (19) | 7 | 76.0% | 77.9c | −1.9 (−0.19) |
| PRE · NO | 69 (28) | — | 78.3% | 86.0c | −7.7 (−1.36) |
| LIVE · YES | 18 (7) | 2 | 88.9% | 81.8c | +7.1 (1.01) |
| LIVE · NO | 4 (1) | — | 50.0% | 77.3c | — |

PRE YES legs with an ask of 85c+: 6 legs, 83.3% vs 87.5c. LIVE YES legs on low-`nx` backs: 7 of 7 at 82.9c (3 games).

**Graded leg-sides with an ask** (`a7_priced_cells.json`; 99, all joined to closing ITT):

| Cell | YES n · hit vs ask | NO n · hit vs ask |
|---|---|---|
| all | 34 · 82.4 vs 78.2 (+4.1) | 65 · 78.5 vs 86.0 (−7.6, z −1.23) |
| ITT ≥ 26 | 5 · 80.0 vs 73.8 | 16 · 81.3 vs 89.2 |
| ITT ≤ 19 | 9 · 88.9 vs 80.1 | 21 · 66.7 vs 82.4 (−15.8) |
| low `nx` | 11 · 90.9 vs 80.0 | 30 · 76.7 vs 83.5 |
| QB change | 6 (2 games) · 66.7 vs 80.2 | — |
| ask ≥ 85c | 11 · 90.9 vs 91.8 | — |

Reading:
- Nothing separates YES legs from the price.
- The model-relative ITT ≥ 26 floor lift and low-`nx` floor haircut have **no priced support**, and low-`nx` YES legs actually beat their asks (n 11).
- Placed YES rushing legs are mid-ladder floors, so there is **no priced breakout leg** to test `BRK_LOW_EFF` against.
- Rushing NO ceilings keep losing to their price.

### 3.6 Halftime rushing state model (`a6_halftime.json`; fit weeks 7–11, score weeks 12–16 of 2026)

Model:
- `mu` = pregame median from the rung ladder.
- Ratio `r = (H2 yards + 5) / (mu/2 + 5)`, with the empirical distribution pooled by halftime state: L = leading by 7+, T = trailing by 7+, C = otherwise.
- P(hit) = share of fit ratios that would clear the remaining need, smoothed (k + 0.5)/(n + 1).

| State (fit) | n | Mean r | Quantiles 10 / 50 / 90% |
|---|---|---|---|
| C (close) | 64 | 1.08 | 0.29 / 0.90 / 1.78 |
| L (leading 7+) | 50 | 1.45 | 0.34 / 1.03 / 2.15 |
| T (trailing 7+) | 50 | 1.23 | 0.20 / 0.88 / 2.00 |

Test, all open (not yet cleared) rung-legs: n 784, 36 games. **Brier 0.1132 (halftime) vs 0.1485 (pregame).**

| Halftime band | n (games) | Hit | Halftime p | Pregame p |
|---|---|---|---|---|
| < 20% | 470 (36) | 5.5 | 5.9 | 12.4 |
| 20–50% | 148 (36) | 33.1 | 35.1 | 42.2 |
| 50–80% | 130 (36) | 64.6 | 63.3 | 58.2 |
| 80–90% | 19 (16) | 73.7 | 85.7 | 69.0 |
| 90–95% | 9 (8) | 100 | 92.9 | 70.7 |
| 95%+ | 8 (8) | 100 | 97.3 | 65.8 |

- Pregame 80%+ floors already cleared at the half: 29 of 29 hit. Not cleared: 21 of 26 (80.8%).
- Among open pregame-80% legs (32, all rungs), the halftime rating improves Brier from 0.183 to 0.160.
- An H1 volume collapse (H1 carries < 35% of `vol4`) was 8 of 8 hits. That is no collapse signal, and the sample is tiny.

---

## 4. Multiple-testing ledger

| Block | Looks |
|---|---|
| a1 cells (18 flags × 5 classes × 2 periods) | 180 |
| a2 OOS Brier (7 rules × 5) | 35 |
| a3 sharp splits and by-season | ≈ 60 |
| a4 walk-forward (3 flags × 5 × 2 folds) | 30 |
| low-`nx` by season | ≈ 50 |
| a5 / a7 priced cells | ≈ 35 |
| a6 halftime | ≈ 12 |
| **Total** | **≈ 400** |

- Bonferroni at 400 looks puts the two-sided |z| bar near 3.9. Nothing in this brief clears it.
- The closest are the model-relative ITT ≥ 26 floor cells (z 3.95 / 3.82, which a price would absorb) and B100 grid6 (t 3.46).
- Entries for `hypothesis_families.jsonl`:
  - `nfl10_total_steam_floor_haircut`: live lead (shadow HOLD only)
  - `nfl10_brk_low_eff_veto`: live lead (shadow)
  - `nfl10_ybc_floor_shift`: dead (sign unstable)
  - `nfl10_vac_rb_boost`: dead OOS
  - `nfl10_itt_floor_boost`: priced, no edge vs the mid
  - `nfl10_halftime_state`: calibrated, label/in-play gate only

---

## 5. Integration architecture: timing, sources, staleness

### 5.1 Timeline for an NFL Sunday (relative to kickoff; PT)

| Clock | Source | Action on rushing legs |
|---|---|---|
| Mon night–Tue | nflverse / PFR weekly files (true YBC if ever loaded); ESPN play-by-play | Recompute `nx8`, stuff rate, `vol4`, `sh4`. **This is the only time YBC changes.** It is frozen for the week |
| Tue 15:00Z | Odds API featured lines (open): spreads, totals, Pinnacle + consensus | Store `total_open`, `itt_open` |
| Wed–Fri | Practice/injury reports (ESPN); 5M feed polls every 30–60 min on featured lines | Track `total_move`, `itt_move`. Lead back Questionable/Out → `VAC_RB` candidate. QB news → `qbchg_live` |
| T−24 h … T−3 h | Starter announcements; prop ladders open (`player_rush_yds`, `player_rush_yds_alternate`, `player_rush_attempts`) | Rate legs. `TOTAL_DN15` / `QB_ALARM` → HOLD. Do not place a rushing YES on a team whose lead back is Questionable |
| T−3 h … T−90 min | 5M feed, 5-minute polls on rushing markets + featured lines | Steam monitor (§5.4). Every leg gets staleness stamps |
| **T−90 min** | **Official inactives** | Hard checkpoint. Every rushing leg on a ticket built earlier must pass S1–S6 again. Set `vac_carries`. NHL-style goalie waits do not apply; this is the NFL equivalent |
| T−90 … T−5 min | Preferred placement window | Place pregame tickets after re-quote. Kalshi reprices 10–20 min after the ESPN stamp (CLA-114): wait for the mid to move, or 20 min |
| Halftime | `live_state_v1` (45 s) + ESPN play-by-play | `G-LIVE-RUSH-1` (shadow): any in-play rushing YES needs a halftime rating ≥ 0.95. Post-mortem labels. Cash-out labels only (auto cash-out locked OFF) |
| Final | Settlement; Odds API close (T−1 to 6 min, CLA-593) | Post-mortem fields (§9): CLV vs the T−5 close, H1 state, cause tag |

### 5.2 Staleness checks (every rushing leg, at build and again at placement)

If any check fails, the leg is `STALE`. A stale leg can be held or vetoed but never boosted.

| Id | Check | Threshold | Evidence |
|---|---|---|---|
| S1 | Kalshi quote | Age ≤ 60 s, width ≤ 5c | CLA-125 quote-width trap |
| S2 | Featured-line snapshot age | ≤ 20 min from T−3 h; ≤ 75 min earlier; ≥ 2 books | CLA-591: Pinnacle `market_last_update` at close is a median 9–10 min old |
| S3 | Pinnacle `market_last_update` | ≤ 30 min, else fall back to consensus and set `pin_stale` | CLA-591 |
| S4 | Injury snapshot age | ≤ 30 min inside T−2 h; ≤ 3 h earlier | CLA-114: archive sees ESPN items a median 21 min after the stamp |
| S5 | News horizon | The rating must post-date the latest of {Friday report, T−90 inactives, any status change for the back, his QB, or a team back with `vol4` ≥ 10} | CLA-593 S2 |
| S6 | YBC window freshness | `nx8` window ends at the team's previous game; a back who missed last week → `STALE_WINDOW` (tag only) | CLA-226 |
| S7 | Live state (in play only) | `last_play_age_s` ≤ 90, no scoreboard/play-by-play score mismatch, H1 counts re-derived from ESPN text | CLA-124 stale-score trap |

### 5.3 How the outputs gate legs before placement

| Output | Applies to | Effect today (shadow) | Effect if promoted |
|---|---|---|---|
| `TOTAL_DN15` | All rushing YES legs on both teams of a game whose consensus total fell ≥ 1.5 since the Tuesday open | Tag + `HOLD` until the cause is identified (weather / injury / QB), then re-quote | Same: HOLD + re-quote. A promoted version may also drop the leg if the Kalshi mid has not moved by half the book move |
| `ITT_DN15`, `QB_ALARM` | Same-team rushing legs | Re-quote; `HOLD` at a −2.5 ITT drop without identity news | Same (CLA-591/597) |
| `PROP_STEAM_AGAINST` | Leg whose devigged book over-probability at the rung fell ≥ 2 pp since T−3 h | Re-quote; if Kalshi has not followed → `SWITCH_PLAYER` | Drop the leg |
| `QB_CHANGE` | Same-team rushing floors | `HOLD` until confirmed, then re-quote | Same |
| `VAC_RB` | Team backs when a 10+ carry teammate is out | Re-quote after Kalshi moves (`NEWS_PENDING` before that) | None (no boost; dead OOS) |
| `BRK_LOW_EFF` (+ `_LOW_ITT`) | YES rushing 100+ on `nx` < 3.31 backs | `SWITCH_PLAYER` (shadow) | Veto; switch to a different player, never a tighter rung |
| `NX_LOW_DOG_FLOOR` | YES floors, low `nx` and underdog of 3.5+ | Tiebreaker tag (CLA-321 `LD`) | Same |
| `STUFF_HIGH` / `STUFF_CLEAN` | 2026 play-level stuff rate | Tag | Same (CLA-415: clean-stuff NO ceilings were the worst cell, and NO ceilings are banned anyway) |
| `G-LIVE-RUSH-1` | Any in-play rushing YES | `VETO_SHADOW` before halftime, or below a 0.95 halftime rating | Gate |
| Standing lints | All | YES not `*PROT`, `*PROT` YES under 96c, YES under 85c, any player NO ceiling → VETO | Already rules |

- No output raises a probability, relaxes `*PROT`, the 96c `*PROT` YES floor or the sub-85c YES ban, or touches the NCAAB live-ticket exclusion.
- Protected Picks stays enabled on every ticket.
- If a safer rung is at its exposure cap, the selector switches to a different player and never moves down to a tighter rung on the same player.

### 5.4 Sharp-book steam rules for rushing props (5M feed)

- **Markets:** `player_rush_yds`, `player_rush_yds_alternate`, `player_rush_attempts`, plus featured `totals` / `spreads`.
- **Books:** Pinnacle (eu) as the sharp reference where offered, plus the retail median of DraftKings, FanDuel, BetMGM and Caesars (`williamhill_us`).
- **Cost:** about 8 credits per event poll for 4 markets in 2 regions. 5-minute polls from T−3 h on a 13-game Sunday ≈ 36 × 13 × 8 ≈ 3,700 credits. Rushing and receiving can share the same event calls (CLA-593 budget; well inside 5M per season).
- **Features:**
  - `book_fair(t)` = two-sided power-devig over-probability at the leg's rung (CLA-188). One-sided alternates use a 7% margin.
  - `prop_steam_pp` = `book_fair(t_place) − book_fair(t_ref)`, signed toward the leg. `t_ref` is the first capture at T−3 h (or the open).
  - `kalshi_lag_pp` = `book_fair(t_place) − Kalshi mid`.
- **Rules:**
  - ST1 against-steam: ≤ −2 pp → re-quote, and drop if Kalshi has not moved by half.
  - ST2 for-steam: never boosts (CLA-284: book close loses to the mid on Brier).
  - ST3 game-line: `TOTAL_DN15` and `ITT_DN15` as in §5.3.
- **Archive limits:** history has NFL props only at about T−96 h and T−1 to 6 min (CLA-593 §4.6), so intra-day **prop** steam on rushing legs has never been measured. Only game-line steam has (§3.2).

---

## 6. Exact feature definitions

All features are computed as of `t_dec` from sources stamped ≤ `t_dec`.

```
nx8(p, t)       = (Σry − 10·(Σr10 − Σr20) − 20·Σr20) / max(Σcar − Σr10, 1)
                  over p's last ≤ 8 games this season before t; null if Σcar < 30
                  (r10 counts 10+ runs including 20+; r20 counts 20+ runs)
eff(p, t)       = thin | low (< 3.31) | mid (< 3.83) | high
stuff8(p, t)    = carries ≤ 0 yards / carries, same window (2026 play-level; ESPN text parser, kneels/scrambles out)
total_open      = consensus median total at the Tuesday 15:00Z snapshot (2–8 days out)
total_now(t)    = consensus median total at the latest 5M snapshot ≤ t (≥ 2 books, age per S2)
total_move(t)   = total_now(t) − total_open
itt(team, t)    = total/2 − spread_team/2   (Odds API sign: spread_team < 0 when the team is favoured)
itt_move(t)     = itt(team, t) − itt_open
qbchg_live(t)   = 1 if expected starter (latest ESPN depth/injury/announcement ≤ t) != starter of the team's previous game
vac_carries(t)  = max vol4 over team backs who played the previous game and are Out/inactive at t
                  (Out on the Friday report counts from then; inactives at T−90 are final)
mu_pre          = pregame median rushing yards interpolated from the rung ladder where p crosses 0.5
ht_state        = L if team leads by ≥ 7 at the half, T if trailing by ≥ 7, else C
ht_p(rung)      = 1 − F_state((rung − yds_H1 + 5) / (mu_pre/2 + 5)); F_state is the frozen ratio quantile table
                  (CLA-600_scripts/ybc_live_gate.py HT_Q), clamped to [0.02, 0.98]; 1 if already cleared
```

**Backtest equivalents and leakage:**
- `qbchg` and `vac` use realised starters and realised presence, which equal the announced versions in almost all cases. The forward test measures the gap.
- `total_move` in the backtest is open → close. Live, it is open → now.

---

## 7. Prototype and pseudocode

`CLA-600_scripts/ybc_live_gate.py` (standard library only; **never executed** in this runner) provides:
- `nx_window`, `eff_bucket`, `itt`, `rung_median`
- `ht_prob` (the frozen halftime quantile table)
- `staleness` (S1–S7)
- `score_leg` (one shadow row)
- `ticket_lint` (ticket-level audit)
- `--selftest`, with values derived by hand from the formulas

Core loop:

```
for leg in candidate_rushing_legs(slate):                       # KXNFLRSHYDS / KXNFLRSHYDSPROT, Dabble rushing legs
    ctx   = team_context(leg.team, t_dec)                       # opens, 5M snapshot, injuries, inactives, nx8, stuff8
    fails = staleness(ctx, leg.quote, mins_to_kick)
    tags, action = lints(leg)                                    # *PROT YES, 96c, 85c, no player NO ceilings
    if ctx.total_move <= -1.5:          tags += TOTAL_DN15;   action = max(action, HOLD unless cause known else REQUOTE)
    if ctx.itt_move  <= -1.5:           tags += ITT_DN15;     action = max(action, REQUOTE)
    if ctx.itt_move  <= -2.5 and not ctx.qb_confirmed:  tags += QB_ALARM; action = max(action, HOLD)
    if ctx.prop_steam_pp <= -2.0:       tags += PROP_STEAM_AGAINST; action = max(action, REQUOTE)
        if kalshi_moved < 0.5*|steam|:  action = max(action, SWITCH_PLAYER)
    if ctx.qbchg_live == 1:             tags += QB_CHANGE;    action = max(action, HOLD until confirmed)
    if ctx.vac_carries >= 10:           tags += VAC_RB;       action = max(action, NEWS_PENDING→HOLD or REQUOTE)
    if leg.yes and leg.rung >= 100 and eff(leg.player) == "low":
                                        tags += BRK_LOW_EFF;  action = max(action, SWITCH_PLAYER)
    if in_play: require period >= 3 and ht_p(leg.rung) >= 0.95 for any YES, else VETO_SHADOW
    if fails:                           tags += STALE;        action = max(action, HOLD)
    p_leg = kalshi_mid(leg)                                      # never shifted by any tag
    emit shadow_row(..., promoted=False, stake_usd=0.00)
```

---

## 8. Shadow-output schema `cla600.nfl10_live.v1` (one JSON line per candidate leg per decision time)

| Field | Type | Meaning |
|---|---|---|
| `schema_version` | str | `"cla600.nfl10_live.v1"`; route on this first (CLA-223 trap) |
| `ts_decision_utc`, `mins_to_kick` | str, float | Decision time |
| `game_id`, `ticker`, `side`, `rung`, `series` | str/int | Kalshi leg (`KXNFLRSHYDS…` / `…PROT`) or Dabble leg id |
| `team`, `player_id`, `player_name` | str | Join on normalised name; Kalshi `JAC`/`LAR` vs nflverse `JAX`/`LA` |
| `features.nx8`, `features.eff`, `features.stuff_rate` | float/str | YBC stand-ins (`ybc_src: "none"` until PFR is loaded) |
| `features.total_open/now/move`, `itt_open/now/move` | float | Steam channel |
| `features.prop_steam_pp`, `kalshi_lag_pp` | float | 5M prop channel (null if no capture) |
| `features.qbchg_live`, `vac_carries` | int/float | News channel |
| `features.mu_pre`, `ht_p` | float | Live channel (`ht_p` only in play) |
| `staleness_fails` | list[str] | S1–S7 failures |
| `kalshi_bid`, `kalshi_ask`, `kalshi_mid`, `p_leg` | float | `p_leg` = mid, always |
| `model_p` | float | CLA-081 rung p (diagnostic only) |
| `tags` | list[str] | §5.3 tags, plus `LINT_*`, `STALE`, `LIVE_YES_UNDER_95`, `LIVE_BEFORE_HALF` |
| `action` | str | `NONE`, `TAG`, `REQUOTE`, `HOLD`, `SWITCH_PLAYER`, `VETO_SHADOW` |
| `would_switch_to` | str/null | Different player only |
| `promoted` | bool | Always `false` |
| `stake_usd` | float | Always `0.00` |
| `outcome`, `graded_utc` | int/str | Post-mortem only |

The ticket companion is `cla600.nfl10_live_ticket.v1`, with fields:
- `n_legs`, `prot_enabled_required` (true), `all_yes_props_prot`
- `n_player_no` (must be 0), `n_hold`, `n_total_dn15`, `n_brk_low_eff`
- `one_leg_per_player`, `est_hit_prob_mid_product`
- `audit` (FAIL if any HOLD/VETO), `stake_usd_change` (0.00)

---

## 9. Promotion criteria and forward test (pre-registered)

Shadow writer cadence: rows at T−3 h, T−90 min, T−5 min and halftime for every rushing candidate, starting with the first NFL slate after Blaine's yes. Nothing is at risk.

1. **`TOTAL_DN15` (HOLD/re-quote, possibly a drop).**
   - Test: rushing YES quotes (placed or not) captured after a total drop of 1.5+, residual = hit − Kalshi mid at the capture.
   - Promote the *drop-if-Kalshi-has-not-moved* version only if the forward residual is ≤ −4 pp with t ≤ −3.0, ≥ 150 flagged quotes, positive in ≥ 2 of 3 monthly blocks.
   - Kill the drop version (keep the re-quote) if the residual is ≥ −1 pp at 150.
   - NCAAF is a secondary check (same rule on CFB rushing ladders), outside the live NCAAB exclusion.
2. **`BRK_LOW_EFF` (veto 100+ rushing YES on low-`nx` backs).**
   - Forward window: the 2027 season. It needs a forward tracker capture of full `KXNFLRSHYDS` ladders, because placed tickets carry no breakouts.
   - Promote if the residual vs the mid is ≤ −5 pp with t ≤ −3.0 over ≥ 80 flagged quotes, and the B75 analogue is not positive.
   - Kill at 80 quotes if the residual is ≥ −1.5 pp.
   - Holdout: 2027 weeks 13–18 untouched.
3. **`G-LIVE-RUSH-1`.**
   - 4 NFL Sundays of halftime rows.
   - Pass: the 95%+ halftime band hits ≥ 95% with a Wilson lower bound ≥ 0.90, and the in-play YES rushing legs that clear it beat their asks with t ≥ 3.0 (unlikely soon at about 5 legs a week).
   - Until then it is a gate (removes legs) only.
4. **YBC floor shift:** not eligible (sign unstable). It remains a switch-player tiebreaker.
5. **Counting.** Every variant (1.5 vs 2.0 total drop; 75 vs 100 rung; with or without the ITT ≤ 19 sub-cell) goes in the multiple-testing ledger, at about 400 looks for this brief.
6. **After promotion:** a rule may only remove or hold legs. It may never add a leg, raise a p or lower a rung.

---

## 10. Impact by pipeline

| Pipeline | Impact |
|---|---|
| **Protected star floors (`*PROT` YES)** | The total-drop HOLD is the only change: 17% of 2022–23 F85 floors (100 of 604) sat in a game with a 1.5+ total drop, and they hit about 9 pp under rating. Holding them until re-quote protects the anchor legs. YBC itself never moves a floor. Keep the 96c `*PROT` YES floor, one leg per player, and switch players when a safer rung is at its exposure cap |
| **Right-tail breakouts** | `BRK_LOW_EFF`: low-`nx` 100+ legs rated about 20% hit about 13.5% (OOS), so they need about 1.5× the multiplier to break even; with ITT ≤ 19, about 6% vs 18%. In 2024–26 about 26% of B100 candidates (185 of 711) were low-`nx`. Shadow only |
| **Extreme tail-total / spread boosters** | A sharp total drop is a *total* move, so it must never be read as support for a NO Over 9.5-style booster in the NFL without its own test. The CLA-298 tail-total NO lead stays separate. A rushing-floor leg and a same-game NO Over booster both fail when the game goes low-scoring for an unseen reason, so `TOTAL_DN15` games should not carry both |
| **Dabble 16-leg** | Slips are always exactly 16 legs, finalised by Blaine after T−90 inactives (and after the 2:30 PM PT goalie/injury window on NHL nights). The graded Dabble table has no rushing "more" leg (CLA-321). The YBC flag does nothing at a median line (CLA-321). Practical use: skip rushing "more" on `TOTAL_DN15` games or a `VAC_RB` team until re-checked. This changes which 16 legs, never the count |
| **Combo multiplier efficiency** | Holding or switching legs whose real probability is 0.65–0.9× their rating raises the realised-to-quoted hit ratio. Stakes are unchanged (for example a $2.50 ticket stays $2.50; a $5.00 ladder rung stays $5.00) |
| **Pre-bet audit** | Add `total_move`, `itt_move`, `qbchg_live`, `vac_carries`, `nx8`/`eff`, the staleness fields and `ht_p` (in play) to the immutable pre-bet snapshot. `audit = FAIL` if any leg is HOLD or VETO |
| **Post-mortem** | Tag each rushing miss: `{total_steam, qb_change, vac_rb, low_eff_breakout, in_play_yes, stale_news, steam_against, player_no_ceiling, other}`, plus CLV vs the T−5 close and the H1 state (`ht_state`, `ht_p`). CLA-415 found YBC saves 0 tickets; these labels let the next post-mortem test whether `TOTAL_DN15` would have |

---

## 11. Red team (Maya)

1. **Model-relative, not price-relative.** Every backtest number is against CLA-081 M2, which knows the closing spread and total but not the open. Books and Kalshi saw the move. The total-drop effect may already be in rushing prop prices at the close, which is why the action is "HOLD and re-quote" and not "haircut".
2. **No out-of-sample period for steam.** The sharp archive ends in February 2024. Two folds on two seasons with t ≤ 1.8 each is a lead, not evidence.
3. **The breakout veto is rung-selective.** B100 improves (t 3.46) while B75 worsens (t −1.48) under the same fitted grid. A real mechanism should show at both rungs, so this smells of selection across 35 Brier looks.
4. **The cut points carry look-ahead.** `nx` terciles were fitted on 2022–25 legs, and the "OOS" low-`nx` bucket in 2024–25 is partly in-sample for the cut. The low-`nx` sign flip (2023 +3.8, 2024 −8.9) shows how fragile the bucket is.
5. **Vacancy and QB-change flags use realised presence.** The live versions use announced status. The gap is unmeasured, and a late scratch is exactly when a stale leg hurts most.
6. **The halftime model is small.** It was fitted on 164 back-games over 5 weeks and pools all backs. The 80–90% band is over-confident (73.7% vs 85.7%). The 95%+ band is 8 legs in 8 games. The 0.95 gate is a safety floor, not a claim of edge.
7. **The real-leg tables overlap.** `a5` and `a7` share most legs. Treat them as one small sample (about 100 leg-sides over about 30 games).
8. **Name joins.** ESPN abbreviated names joined to full names lost 37 of 292 exact yard matches (within 3 yards on 273). A mis-joined back shifts the halftime fit slightly.

---

## 12. EE² expansion (short) and Sora note

- **Horizontal.**
  - NCAAF rushing ladders can take `TOTAL_DN15` directly. A CFB YBC stand-in is weak (CLA-507: NCAAF stuff split-half r 0.08, plus the "for N yards loss" parse trap).
  - NBA, NHL, NCAAB and MLB have no carry-contact analogue. CLA-507 routed the NHL blocked-share finding to the attempts model.
  - CLA-113 found game-line moves do not predict NBA prop legs, so the total-drop rule is football-specific.
- **Vertical.** The data → simulation path is blocked on true YBC (PFR weekly). If it is loaded, re-run §3.3 with exact YBC per attempt before anything else.
- **Mirror.** The inverse of a total drop is a total rise. It hurt breakouts in 2022–23 (B75 −8.1, B100 −8.0), not floors, so there is no "rise boost".
- **Second-order.** Kalshi rushing ladders appear to follow books 10–20 minutes late (CLA-114). If makers start keying on the total, `KALSHI_STALE` stops firing; the forward log will show it.
- **Automation.** The shadow writer runs on 5M captures at fixed checkpoints, and the post-mortem labels feed the family ledger automatically.
- **Sora (for `research/alpha_scanner/EXPLORATION_LOG.md`; not written there by me):**
  - The rushing floor's sensitivity to the *total* move rather than the *spread* move suggests weather is the hidden channel.
  - Hypothesis: forecast wind ≥ 15 mph or heavy precipitation between Tuesday and Sunday predicts both the total drop and rushing floor misses through fewer plays, not fewer carries.
  - Test: join game-day weather (CLA-086 noted the NFL weather gaps) to `tl_dn15` games, and split the effect into weather-explained and unexplained parts. Send to Maya.

---

## 13. Limitations

- Python needed approval in this runner and was not used. All statistics are inline jq (README), and the prototype is unexecuted.
- True YBC is not on disk. Every YBC statement is about the `nx` / stuff-rate stand-ins.
- No intra-day prop steam can be measured from the archive. The 5M rules (§5.4) are specification only.
- No in-game NFL player-tracking data exists. The halftime state uses ESPN play-by-play only.
- No 2026-12-27-or-later outcome was opened. No exploration slot was used.

## 14. Files

- `CLA-600_scripts/j0.jsonl`, `j.jsonl` (5,182 back-games with sharp, ITT, QB, vacancy fields)
- `a1_cells.jsonl`, `a2_oos_brier.jsonl`, `a3_sharp_by_season.jsonl`, `a4_sharp_walkforward.jsonl`
- `a5_real_legs.json`, `a7_priced_cells.json`
- `rush_plays_raw.jsonl`, `ht_rush.jsonl`, `a6_halftime.json`
- `ybc_live_gate.py` (prototype, not executed), `README.md`
