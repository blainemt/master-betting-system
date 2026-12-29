# CLA-748 — Cross-Sport Transfer: follow-through on CLA-722 (leg-selection rules from the CLA-688 / CLA-654 live-sharp gate), pass 2

**Worker:** Claude Architect, Worker 2 · **Date:** 2026-12-28 (PT), 08:59 to about 09:40
**Builds on:** `cla-722_leg_selection_rules_follow_through_on_report_cla_688_walk_fo.md` (CLA-722). That report pooled NBA, NHL and NCAAB tracker legs and proposed rules K3/K4 (tight quote, floor on the mid), K6 (one leg per player), K8 (no model-edge exemption from the shared-leg cap) and D3 (adaptive Dabble game cap). It did not split its ticket replay by sport, and it had no NFL, NCAAF or MLB rows.
**What this pass adds:** it tests whether each of those rules transfers across all six core sports. It does not repeat CLA-722's tables. The new tests are:
- per-sport compounding factors for the three price policies (§2);
- placed-leg calibration by sport and class, including the Protected floor (§3);
- the K8 edge exemption by sport (§4);
- a six-sport dependence map built from four sources (§5);
- Dabble 16-leg feasibility by sport, with a beta-binomial fill model (§6);
- a ticket-level reality check on 205 real placed tickets (§7).

**Scope:** NBA, NFL, NHL, NCAAB, NCAAF, MLB only. No other sport appears in any input.
**Limits:** research, spec and prototype only. No bets, RFQs, SQLite, `-wal`/`-shm` files, production edits, daemon restarts, commits or pushes.
**Holdout:**
- No outcome for a game on or after 2026-12-27 is used.
- Trap found and fixed: 68 placed legs on 3 tickets carry a `date` before Dec 27 but tickers for Dec 27+ games (all NFL `*PROT` YES under 96c). They were excluded by ticker date token, and every placed-leg pass was re-run without them. Only aggregate cell values from the first run were seen, never leg-level outcomes.
- The NFL model panel excludes 2026 weeks 16 and later.

**Personas:** Devon built the tests and rules. **[Maya]** notes are the red-team audit. **[Sora]** notes are the cross-domain angles (EE² mirror/inverse).
**Method:**
- This runner refuses `python3`, so every number comes from inline `jq`. The program bodies are saved in `CLA-748_scripts/README.md`.
- The prototype `xsport_rules_748.py` was **desk-checked, not executed**.
- All statistics are on information stamped before tip. The CLA-081 NFL rung probabilities are walk-forward by season and week. MLB as-of means use only earlier starts in the same season.

---

## 0. Bottom line

**Verdict: 0 probability promotions. CLA-722's price rules (K3/K4) transfer to NBA and NHL and fail in NCAAB. They are untested in NFL, NCAAF and MLB, because those sports have no tracker quotes. The structural rules transfer cleanly: K6 (one leg per player) holds in every sport, and K8 (no edge exemption) holds in every sport with data. D3 does not transfer as written. In football it cannot fill 16 legs from one sport's games, so it needs a cross-sport extension (D3x, §6.4).**

1. **The floor-on-mid gate transfers by sport, but not equally (§2).** Tracker legs, floor 0.90, one leg per player per day. Per-leg realised/claimed factor, and that factor extrapolated to a 26-leg rung:

   | Sport | Screen ask | Placement ask (≤ 8c) | Gate (tight mid) |
   |---|---|---|---|
   | NBA | 0.978 → 0.56 | 0.995 → 0.89 | **1.002 → 1.05** |
   | NHL | 0.948 → 0.25 | 0.998 → 0.96 | **1.008 → 1.23** |
   | NCAAB | 0.932 → 0.16 | 0.983 → 0.64 | **0.993 → 0.84** |

   - The gate is calibrated in NBA (+0.17 pp, z 0.26) and NHL (+0.74 pp, z 0.59).
   - It still over-claims in NCAAB (−0.62 pp per leg, z −0.92). That compounds to 0.84× at 26 legs. **The standing NCAAB ticket exclusion is correct even under the gate.**
   - The screen ask over-claims most in NCAAB (−6.5 pp) and NHL (−4.9 pp), so the K2 re-read matters most in those sports.
2. **The Protected star floor transfers to NFL, and the sub-96c failure is worse there (§3).** Placed unique legs:
   - `*PROT` YES at 96c+ went NBA 80 of 80 and NFL 5 of 5.
   - Under 96c: NBA −4.6 pp vs ask (579 legs, z −2.12) and **NFL −16.9 pp** (60 legs, 4 games, z −1.26).
   - NHL, NCAAF and MLB have no `*PROT` player markets (CLA-542), so those sports have no YES player-prop legs on tickets.
3. **K8's premise fails in every sport (§4).** Placed legs where model − ask ≥ 5c hit at about the ask: −1.7 pp overall, +0.2 NBA, +0.1 NHL, −6.0 NCAAB. They fall **7.8 to 15.6 pp below the model** in every sport with n ≥ 90. The same legs were also copied onto more tickets (2.25 vs 1.76 copies per leg). The "edge" is not real anywhere, so concentrating stake on it buys exposure without accuracy. **K8 holds for all sports.**
4. **Dependence map (§5).** Four independent sources agree:
   - **The same player is the dependence unit in every sport:**
     - NBA different market ρ 0.135 (tracker), placed 0.56;
     - NFL receptions × receiving yards ρ 0.62;
     - MLB starter K × batters faced r 0.28.
   - **Different players are near-independent in NBA, NFL and MLB.** NFL teammates have binary ρ −0.03 to +0.035. MLB opposing starters' K r 0.005 ± 0.013.
   - **NHL teammates** stay positive: 0.171 on the tracker, 0.058 ± 0.031 on placed legs.
   - **Mirror finding [Sora]:** opposing NFL running backs' rushing floors are **negatively** correlated (binary ρ −0.077 ± 0.030, continuous −0.11). That is game script: the leading team runs and the trailing team throws.
   - **Cross-game ρ is zero in all sports**, with |ρ| ≤ 0.025 everywhere.
   - **Rule:** K6 for every sport, extended to MLB pitcher K + outs/BF and NFL receptions + yards. Warning W748-RB for opposing-RB rushing pairs.
5. **Dabble 16 (§6).** D3's per-game cap assumes enough eligible players per game. Supply at mid ≥ 0.90 with one leg per player:
   - NBA averages **12 players per game**;
   - NHL averages **5** (10th percentile 2);
   - NFL averages about **1** on Kalshi-style rungs (3.9 at 0.85).

   Meanwhile **56% of NFL game dates and 47% of late-season NCAAF dates have 1–2 games.** A one-sport slip on those dates cannot reach 16 legs at 0.90. **Rule D3x:** pool all core-sport legs on the date (NCAAB excluded), set the cap from the total game count, and output `NO_SLIP` rather than a short slip or a lower floor. Beta-binomial: when the mids are calibrated, positive within-game ρ raises P(16/16) and does not lower it (0.37 → 0.43 at 6 games with ρ 0.17). Thin slates are therefore a supply problem, not an accuracy problem.
6. **Real tickets confirm the compounding (§7).** 205 fully graded placed tickets, mean 35.7 legs, Dec 1–26. The product of asks claimed 7.67 wins; **2 tickets won** (P(≤ 2 | 7.67) = 0.018). At 15+ legs: 185 tickets, 2.89 claimed, 0 won (P 0.056). The per-leg factor alone (0.9917^35.7 = 0.74) predicts about 5.7 wins. The rest of the gap is consistent with `*PROT` < 96c legs and same-player stacks, which the rules above block.

**Multiple-testing ledger:** about 215 looks this pass, 0 promotions (§10). The running topic-A total is about 900 looks with 0 promotions.

---

## 1. Inputs

| Input | Rows used | Sports | Role |
|---|---:|---|---|
| `CLA-688_scripts/p688.jsonl` | 32,356 tracker legs, Dec 3–26 | NBA, NHL, NCAAB | First/last pre-tip quote, model, outcome (X1, X10, supply) |
| `research/loss_autopsy/legs_all.jsonl` | 5,031 unique graded placed legs (≈ 10,200 ticket-legs) | NBA, NHL, NFL, NCAAB, NCAAF | Fill ask, `model_p`, result, player, team, event (X2, X3, X4, X9) |
| `CLA-715_scripts/placed_asof.jsonl` | 2,368 unique placed legs with a placement quote | NBA, NHL, NCAAB | Last tracker quote before placement (X8) |
| `CLA-081_scripts/preds.jsonl` | 24,673 NFL player-games, 2022 to 2026 wk 15 | NFL | Walk-forward rung probabilities + realised stat (X5) |
| `CLA-525_scripts/mlb_sp_games.jsonl` | 11,657 MLB starts with ≥ 3 earlier same-season starts, 2023–25 | MLB | K, batters faced, game (X6) |
| `CLA-550_scripts/a3_games_unified.jsonl` | 18,178 games | all 6 | Games per date (X7) |

**Statistics:**
- `gap` = mean(y − p), where p is the claimed probability.
- `z_c` is game-clustered.
- `f` = Σy / Σp is the per-leg realised/claimed factor. `r_k = f^k` is the k-leg ticket ratio under independence, which CLA-722 §4 showed to be accurate for gate legs.
- Placed legs are de-duplicated to one row per `ticker:side` before any leg statistic (CLA-715 copy-inflation trap); `cop` is the mean number of ticket copies per leg.
- Dependence: ρ = Σ(y_i − p_i)(y_j − p_j) / Σ√(v_i v_j) on binary legs; Pearson r on standardised continuous residuals where noted. SE is clustered by game (within-game pairs) or by date/week (cross-game pairs).

## 2. X1 — Per-sport compounding of the three price policies (`x1_tracker_sport_policy.json`, `x10_gate_halves_brier.json`)

Policies as in CLA-722: **screen** = first quote's ask; **place** = last quote's ask with width ≤ 8c (the current placer); **gate** = width ≤ 5c, floor ≤ mid ≤ 0.98, ask < 0.98, p = mid. One leg per player per day (props) or per game-market (team legs).

Format: n legs · games · hit · claimed · gap pp (z_c) · f · r12 / r17 / r26 / r40.

| Floor | Sport | Screen ask | Placement ask | Gate |
|---|---|---|---|---|
| 0.85 | NBA | 1,544 · 117 · 0.924 · 0.946 · −2.16 (−3.23) · 0.977 · 0.76/0.68/0.55/0.40 | 1,532 · 0.937 · 0.945 · −0.73 (−1.16) · 0.992 · 0.91/0.88/0.82/0.73 | 1,517 · 0.936 · 0.936 · **+0.04 (0.06)** · 1.000 · 1.01/1.01/1.01/1.02 |
| 0.85 | NHL | 1,116 · 110 · 0.876 · 0.910 · −3.32 (−2.49) · 0.963 · 0.64/0.53/0.38/0.23 | 1,210 · 0.898 · 0.902 · −0.45 (−0.41) · 0.995 · 0.94/0.92/0.88/0.82 | 1,093 · 0.902 · 0.898 · **+0.37 (0.32)** · 1.004 · 1.05/1.07/1.11/1.18 |
| 0.85 | NCAAB | 1,437 · 714 · 0.881 · 0.948 · −6.70 (−7.35) · 0.929 · 0.42/0.29/0.15/0.05 | 1,530 · 0.937 · 0.952 · −1.53 (−2.42) · 0.984 · 0.82/0.76/0.66/0.52 | 1,463 · 0.933 · 0.939 · **−0.64 (−0.95)** · 0.993 · 0.92/0.89/0.84/0.76 |
| 0.90 | NBA | 1,481 · 0.928 · 0.949 · −2.10 (−3.10) · 0.978 · 0.77/0.68/0.56/0.41 | 1,465 · 0.943 · 0.948 · −0.44 (−0.69) · 0.995 · 0.95/0.92/0.89/0.83 | 1,406 · 0.942 · 0.940 · **+0.17 (0.26)** · 1.002 · 1.02/1.03/1.05/1.07 |
| 0.90 | NHL | 688 · 0.885 · 0.934 · −4.87 (−3.11) · 0.948 · 0.53/0.40/0.25/0.12 | 696 · 0.924 · 0.925 · −0.14 (−0.12) · 0.998 · 0.98/0.97/0.96/0.94 | 541 · 0.930 · 0.922 · **+0.74 (0.59)** · 1.008 · 1.10/1.15/1.23/1.37 |
| 0.90 | NCAAB | 1,324 · 0.889 · 0.954 · −6.53 (−7.08) · 0.932 · 0.43/0.30/0.16/0.06 | 1,486 · 0.938 · 0.954 · −1.63 (−2.55) · 0.983 · 0.81/0.75/0.64/0.50 | 1,395 · 0.936 · 0.942 · **−0.62 (−0.92)** · 0.993 · 0.92/0.89/0.84/0.77 |

**Chronological halves, gate at 0.90.** H1 = Dec 3–14, H2 = Dec 15–26. Brier scores are on the same legs:

| Sport | Half | n | Hit | Mid | Gap pp (z_c) | Brier mid | Brier ask | Brier screen ask | Brier base rate |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA | H1 | 600 | 0.930 | 0.941 | −1.09 (−1.03) | 0.06470 | 0.06490 | 0.06516 | 0.06510 |
| NBA | H2 | 806 | 0.950 | 0.939 | +1.10 (1.41) | 0.04724 | 0.04721 | 0.04673 | 0.04716 |
| NCAAB | H1 | 880 | 0.943 | 0.942 | +0.14 (0.18) | 0.05336 | 0.05342 | 0.05499 | 0.05359 |
| NCAAB | H2 | 515 | 0.924 | 0.944 | −1.93 (−1.56) | 0.06931 | 0.06986 | 0.07212 | 0.06999 |
| NHL | H1 | 377 | 0.907 | 0.920 | −1.32 (−0.78) | 0.08484 | 0.08515 | 0.08764 | 0.08422 |
| NHL | H2 | 164 | 0.982 | 0.927 | +5.45 (3.77) | 0.02101 | 0.02013 | 0.01830 | 0.01796 |

Reading:
- **The gate result transfers to NBA and NHL and fails in NCAAB.** At 26 legs the NBA gate ticket realises 1.05× its claim, NHL 1.23× and NCAAB 0.84×. NCAAB's per-leg shortfall is small (−0.6 pp), but it compounds: 0.77× at 40 legs. This confirms the standing NCAAB ticket exclusion from a second direction. The exclusion is not only about the screen ask (−6.5 pp); NCAAB still fails after the re-read and width rule.
- **Which sport benefits most from the re-read depends on how stale its screen is.**
  - The screen-to-placement improvement in the 26-leg ratio is NCAAB 0.16 → 0.64, NHL 0.25 → 0.96 and NBA 0.56 → 0.89.
  - On the current placer (placement ask with 8c width), NHL is already almost calibrated (−0.14 pp). NBA still loses 0.44 pp per leg and NCAAB 1.63 pp.
  - **K3's tightening from 8c to 5c buys most in NCAAB and NBA.**
- **NHL H2 +5.45 pp (z 3.77)** comes from one half of late-December NHL points NO legs. It is the same lead as CLA-545 (KXNHLPTS NO mid about 1.8 pp low) and S544-2, and H1 has the opposite sign (−1.32). It is not a selector, and NHL player NO ceilings are barred from tickets anyway. It counts in the ledger and is promoted nowhere.
- **[Maya] Brier.** Inside the gate, the mid, the placement ask and the base rate are within 0.0007 of each other in every sport-half. In NHL H1 the base rate even beats the mid (0.08422 vs 0.08484). In the 0.90–0.98 band, prices have almost no **ranking** power; their value is calibration of the level. That is exactly why the per-leg factor `f`, not Brier, is the right ticket-level metric. It is also why no "ranking" rule (edge, model weight, band exception) has survived.

## 3. X2 — Placed legs by sport and class, against the fill ask (`x2_placed_sport_class.json`)

Unique placed legs, graded hit/miss, dates before Dec 27, sealed tickers excluded. The claimed probability is the fill ask.

| Sport | Class | n | Games | Hit | Ask | Gap pp (z_c) | f | r12 / r17 / r26 | Copies |
|---|---|---:|---:|---:|---:|---:|---:|---|---:|
| NBA | `*PROT` YES ≥ 96c | 80 | 28 | **1.000** | 0.976 | +2.43 (4.59, zero-miss cell) | 1.025 | 1.34 / 1.52 / 1.89 | 3.29 |
| NBA | `*PROT` YES < 96c | 579 | 35 | 0.833 | 0.879 | **−4.62 (−2.12)** | 0.947 | 0.52 / 0.40 / 0.25 | 2.84 |
| NBA | prop YES (standard) | 747 | 95 | 0.846 | 0.849 | −0.30 (−0.22) | 0.996 | 0.96 / 0.94 / 0.91 | 1.50 |
| NBA | prop NO | 1,378 | 92 | 0.890 | 0.878 | +1.29 (1.22) | 1.015 | 1.19 / 1.28 / 1.46 | 1.83 |
| NBA | line NO | 430 | 19 | 0.907 | 0.910 | −0.33 (−0.27) | 0.996 | 0.96 / 0.94 / 0.91 | 1.33 |
| NBA | line YES | 95 | 18 | 0.853 | 0.881 | −2.84 (−0.63) | 0.968 | 0.68 / 0.57 / 0.43 | 1.08 |
| NFL | `*PROT` YES ≥ 96c | 5 | 2 | **1.000** | 0.980 | +2.0 | 1.020 | — | 2.80 |
| NFL | `*PROT` YES < 96c | 60 | 4 | 0.683 | 0.853 | **−16.92 (−1.26)** | 0.802 | 0.07 / 0.02 / 0.00 | 2.57 |
| NFL | prop YES (standard) | 36 | 5 | 0.861 | 0.820 | +4.14 (0.36) | 1.050 | — | 1.64 |
| NFL | prop NO | 160 | 6 | 0.888 | 0.872 | +1.59 (0.62) | 1.018 | 1.24 / 1.36 / 1.60 | 1.76 |
| NHL | prop NO | 725 | 64 | 0.863 | 0.860 | +0.33 (0.19) | 1.004 | 1.05 / 1.07 / 1.10 | 2.37 |
| NHL | prop YES (no `*PROT` exists) | 54 | 24 | 0.741 | 0.716 | +2.46 (0.48) | 1.034 | — | 1.56 |
| NHL | line NO | 35 | 3 | 0.771 | 0.824 | −5.26 (−0.78) | 0.936 | 0.45 / 0.33 / 0.18 | 1.91 |
| NCAAB | team YES-type | 319 | 135 | 0.793 | 0.832 | −3.87 (−1.10) | 0.954 | 0.57 / 0.45 / 0.29 | 1.61 |
| NCAAB | team NO-type | 304 | 153 | 0.855 | 0.878 | −2.23 (−1.03) | 0.975 | 0.73 / 0.65 / 0.51 | 2.12 |
| NCAAF | all | 11 | 5 | 0.818 | 0.751 | +6.7 (0.39) | — | — | 1.45 |
| **All** | **all** | **5,031** | **407** | **0.862** | **0.869** | **−0.72 (−1.16)** | **0.992** | **0.91 / 0.87 / 0.81** | **1.95** |

(`legs_all.jsonl` labels NCAAB team legs with a `player` field, so its "prop" classes are team spreads and totals. NHL `line YES` has n = 2 and is omitted.)

Reading:
- **The protected star floor transfers from NBA to NFL.** At 96c+ both sports went unbeaten (85 of 85 combined). Under 96c, both fall far below the ask, and NFL is worse (−16.9 pp on 4 games). This is the same split as CLA-559's coverage matrix (`*PROT` < 96c NBA z −3.3, NFL z −3.0) on a cleaner, de-duplicated, sealed-filtered universe. **K5 (Protected YES ≥ 96c) is the single most important per-sport rule.** It applies only to NBA and NFL, because NHL, NCAAF and MLB have no Protected player markets.
- **Sub-96c Protected legs were also the most-copied legs:** 2.84 copies per leg in NBA and 2.57 in NFL, against 1.50–1.83 for other classes. The worst class got the most stake. K5 and K8 together remove that.
- **NHL tail-total and spread NO (line NO) is −5.3 pp on 3 games.** That is too thin to judge. It is the booster class CLA-576 and CLA-587 already found priced at the book tail.
- **[Maya]** Every cell except the two `*PROT` cells is within |z_c| 1.3. NFL cells rest on 4–8 games, so the NFL "transfer" is directional only.

## 4. X3 — K8 shared-leg edge exemption by sport (`x3_k8_exemption_by_sport.json`)

e = `model_p` − fill ask on unique placed legs that carry a model probability. The "exempt" bin is e ≥ 5c, the placer's `--shared-leg-edge` default.

**All asks:**

| Sport | e bin | n | Games | Hit | Ask | Model | Gap vs ask pp (z_c) | Gap vs model pp | Copies |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA | e ≥ 5c | 156 | 41 | 0.763 | 0.761 | 0.841 | +0.21 (0.06) | **−7.80** | 2.37 |
| NBA | 0–5c | 975 | 94 | 0.862 | 0.869 | 0.887 | −0.73 | −2.50 | 2.01 |
| NBA | < 0 | 1,154 | 95 | 0.902 | 0.905 | 0.879 | −0.25 | +2.27 | 1.78 |
| NHL | e ≥ 5c | 90 | 26 | 0.778 | 0.777 | 0.856 | +0.09 (0.02) | **−7.86** | 2.43 |
| NHL | 0–5c | 186 | 41 | 0.860 | 0.851 | 0.876 | +0.92 | −1.55 | 1.61 |
| NHL | < 0 | 66 | 28 | 0.803 | 0.778 | 0.750 | +2.47 | +5.27 | 1.24 |
| NCAAB | e ≥ 5c | 119 | 66 | 0.714 | 0.775 | 0.870 | **−6.03 (−1.04)** | **−15.58** | 1.93 |
| NCAAB | 0–5c | 142 | 77 | 0.838 | 0.864 | 0.888 | −2.63 | −5.05 | 1.85 |
| NCAAB | < 0 | 175 | 86 | 0.874 | 0.888 | 0.856 | −1.42 | +1.82 | 1.61 |
| NFL | e ≥ 5c | 5 | 1 | 0.800 | 0.704 | 0.800 | — | — | 3.00 |
| NFL | 0–5c | 73 | 2 | 0.945 | 0.872 | 0.875 | +7.3 | +7.0 | 2.04 |
| **All** | **e ≥ 5c** | **370** | **134** | **0.751** | **0.768** | **0.853** | **−1.70 (−0.64)** | **−10.21** | **2.25** |
| All | 0–5c | 1,381 | 219 | 0.863 | 0.866 | 0.884 | −0.28 | −2.13 | 1.94 |
| All | < 0 | 1,433 | 217 | 0.894 | 0.896 | 0.870 | −0.19 | +2.40 | 1.76 |

**Placer band only (ask 0.85–0.98):** exempt legs n 86 (61 games): hit 0.872, ask 0.875, model 0.942, so −0.34 pp vs ask and **−6.98 pp vs model**, at 2.27 copies.
- NBA (37): +1.95 vs ask, −4.57 vs model.
- NHL (20): +3.35 vs ask, −2.88 vs model.
- NCAAB (29): −5.79 vs ask, −12.9 vs model.

NCAAF has 10 legs with a model and no exempt leg, so the test is not possible there.

Reading:
- **The model's dissent from the ask is not an edge in any sport.**
  - Exempt legs hit within 0.2 pp of their ask in NBA and NHL, and 6 pp below it in NCAAB.
  - They hit 7.8–15.6 pp below the model in every sport with n ≥ 90.
  - The monotone pattern (model too high when e > 0, too low when e < 0) is the same in all three sports. That is the signature of a model that is a noisy version of the price, not a better one.
- **Exempt legs get more copies in every sport** (NBA 2.37, NHL 2.43, against 1.6–2.0 in the other bins). The exemption's only effect is to concentrate dollars on legs that are no better than the ask.
- **K8 (cap 2 per leg per wave, no edge exemption) transfers to every sport.** CLA-722 argued it from "hits below ask" on the NCAAB-heavy tracker panel. The six-sport reason is stronger: zero accuracy gain plus higher exposure. **[Maya]** In NBA and NHL the exempt legs do not hit below the ask, so K8 is an exposure rule there, not an accuracy rule. Only NCAAB shows an accuracy cost.

## 5. X4–X6 — Six-sport dependence map (`x4_placed_pair_dependence.json`, `x5_nfl_pairs.json`, `x6_mlb_pairs.json`)

### 5.1 Placed ticket pairs (Kalshi legs, residual vs fill ask)

Unique leg pairs that sat on the same ticket, ask 0.50–0.995.

| Sport | Pair type | Pairs | Clusters | ρ ± SE | Double misses (expected at ask) |
|---|---|---:|---:|---:|---|
| NBA | same player | 130 | 24 games | **+0.562 ± 0.201** | 14 (3.1) |
| NBA | teammates | 3,106 | 82 | +0.024 ± 0.023 | 64 (51.6) |
| NBA | opponents | 7,742 | 99 | +0.005 ± 0.019 | 142 (116.0) |
| NBA | game line × game line | 2,067 | 28 | −0.030 ± 0.020 | 23 (20.6) |
| NBA | cross-game, same date | 83,982 | 14 dates | −0.001 ± 0.003 | 1,052 (934.2) |
| NHL | teammates | 1,298 | 46 | +0.058 ± 0.031 | 21 (14.5) |
| NHL | opponents | 1,802 | 56 | +0.052 ± 0.044 | 33 (20.9) |
| NHL | cross-game | 8,304 | 12 dates | −0.025 ± 0.012 | 137 (147.5) |
| NFL | opponents | 2,343 | 6 games | +0.043 ± 0.020 | 54 (34.9) |
| NFL | teammates | 380 | 2 | +0.033 | 0 (6.1) |
| NFL | cross-game | 310 | 3 dates | +0.021 ± 0.103 | 14 (6.8) |
| NCAAB | opponents (team legs) | 146 | 89 | −0.105 ± 0.052 | 0 (2.2) |
| NCAAB | cross-game | 7,596 | 10 dates | +0.008 ± 0.012 | 218 (136.1) |
| Mixed sports | cross-game | 54,455 | 14 dates | +0.002 ± 0.004 | 1,082 (818.7) |

The excess double misses in the cross-game rows, where ρ is about 0, come from the marginal shortfall against the ask (§3), not from coupling.

### 5.2 NFL walk-forward model residuals, 2022 to 2026 week 15 (CLA-081 preds, model 2)

"Binary" uses, for each player-game, the highest rung whose walk-forward probability lies in [0.80, 0.97]: a floor leg (n 11,703). Calibration of those floors: receptions 0.866 vs 0.867 claimed, receiving yards 0.852 vs 0.846, rushing yards 0.861 vs 0.858. "Continuous" is the Pearson r of standardised residuals (x − μ). SE is clustered by season-week.

| Pair type | Markets | Pairs (binary) | Continuous r ± SE | Binary ρ ± SE | Double misses (expected) |
|---|---|---:|---:|---:|---|
| same player | receptions × rec yds | 4,295 | +0.776 ± 0.013 | **+0.616 ± 0.026** | 395 (84.7) |
| teammates | rec yds × rec yds | 2,996 | −0.029 ± 0.009 | −0.007 ± 0.015 | 73 (72.1) |
| teammates | receptions × receptions | 3,105 | +0.010 ± 0.008 | +0.035 ± 0.024 | 84 (57.2) |
| teammates | rush yds × rec yds | 3,608 | −0.034 ± 0.007 | −0.009 ± 0.017 | 68 (79.1) |
| teammates | rush yds × receptions | 3,651 | −0.057 ± 0.007 | −0.028 ± 0.015 | 54 (69.0) |
| opponents | rec yds × rec yds | 4,340 | +0.025 ± 0.008 | +0.010 ± 0.015 | 102 (103.4) |
| opponents | receptions × rec yds | 8,744 | +0.018 ± 0.006 | −0.008 ± 0.011 | 168 (178.5) |
| **opponents** | **rush yds × rush yds** | 714 | **−0.110 ± 0.012** | **−0.077 ± 0.030** | 8 (14.3) |

### 5.3 MLB starters, 2023–25 (as-of same-season means, ≥ 3 earlier starts)

| Pair type | n | r ± SE |
|---|---:|---:|
| same pitcher: K × batters faced | 11,657 starts | **+0.279** |
| opposing starters: K × K | 5,126 games | +0.005 ± 0.013 |
| opposing starters: K × BF (symmetrised) | 5,126 | +0.026 |
| opposing starters: BF × BF | 5,126 | +0.078 |
| cross-game same date: K × K | 133,543 pairs | −0.0042 ± 0.0026 |

### 5.4 Six-sport synthesis

| Sport | Same player, different market | Teammates | Opponents | Cross-game | Source |
|---|---|---|---|---|---|
| NBA | **+0.135** (tracker), +0.56 (placed) | 0.000 / +0.024 | −0.011 / +0.005 | −0.002 / −0.001 | CLA-722 tracker; §5.1 |
| NHL | nested (points ⊃ goals) | **+0.171** (tracker NO) / +0.058 | −0.015 / +0.052 | −0.003 / −0.025 | CLA-722; §5.1 |
| NFL | **+0.62** (rec × yds) | −0.03 to +0.035 | ≈ 0, **RB rush −0.077** | +0.021 (3 dates) | §5.2; §5.1 |
| NCAAB | team lines nested +0.57 | n/a | spread × total ≈ 0 | −0.003 / +0.008 | CLA-722; §5.1 |
| NCAAF | untested (no props panel) | — | — | — | NFL used as structural proxy |
| MLB | **+0.28** (K × BF, continuous) | n/a for starters | +0.005 (K × K) | −0.004 | §5.3 |

Reading:
- **K6 (one leg per player) is universal.** The same-player correlation is the largest non-mechanical dependence in every sport with data. Under Protected Picks a positive ρ raises the joint hit probability, but CLA-282 and CLA-268 showed that makers charge for it and that stacked legs miss more than their asks. The rule therefore prevents paying for correlation. **Extension:** in MLB, a starter's K floor and his outs or batters-faced floor count as one player. In NFL, receptions and receiving yards are one player (ρ 0.62, double misses 4.7× expected).
- **Different players are independent enough to ignore in NBA, NFL and MLB.** NHL teammates remain the one positive exception, and it is replicated across three sources (CLA-282, CLA-340, CLA-583, CLA-722 and this pass).
- **[Sora] Mirror/inverse (EE² axis 3).** NFL opposing running backs' rushing floors are **negatively** coupled (binary ρ −0.077, z −2.6; continuous −0.110, z −9). The mechanism is game script: the leading team runs out the clock and the trailing team abandons the run. It is the football mirror of the "favourite Q4 blowout" mechanism. Size on a ticket: two 0.90 rushing floors on opposing backs have a joint probability of 0.81 − 0.077 × 0.09 = 0.803, which is 0.7 pp below independence. That is small, so it is a lint warning (W748-RB), not a block. The analog to test in NCAAF is the same pair.
- **MLB opposing starters' BF correlate (+0.078) while their Ks do not (+0.005).** The game environment (park, weather, umpire tempo) moves both pitchers' batter counts; strikeouts are pitcher-specific. A pair of opposing "outs/BF" floors is therefore mildly coupled. A pair of opposing K floors is not.
- **[Maya]**
  - NFL placed-pair SEs rest on 2–6 games and are not interpretable. The NFL model-residual panel is the evidence that counts.
  - The binary NFL rungs are coarse: receptions 1+/2+ and yards in 25-yard steps from 25. Floors at 0.90+ are rare (1.06 per game), so the floor-pair panel mostly covers 0.80–0.90 legs.
  - The MLB figures are continuous r, not binary floor ρ. Binary ρ at 0.90 floors is typically about half the continuous r.

## 6. X7 — Dabble 16-leg feasibility by sport (`x7_dabble_slate_feasibility.json`)

### 6.1 Games per slate date

The game table covers NFL 2020–26, MLB 2023–25, NHL 2023–26, NBA Oct 20–Dec 25 2026, NCAAB Nov 1–Dec 23 2026 and NCAAF Oct 27–Dec 26 2026.

| Sport | Dates | Median games | 1 game | ≤ 2 games | ≤ 5 games (cap 3 cannot fill 16) | D3 cap distribution (cap: dates) |
|---|---:|---:|---:|---:|---:|---|
| MLB | 506 | 14 | 1.0% | 1.4% | 4.9% | 3: 481 · 4: 15 · 6: 3 · 8: 2 · 16: 5 |
| NBA | 49 | 7 | 2.0% | 16.3% | 38.8% | 3: 30 · 4: 7 · 6: 4 · 8: 7 · 16: 1 |
| NHL | 611 | 7 | 3.6% | 11.5% | 42.1% | 3: 354 · 4: 133 · 6: 54 · 8: 48 · 16: 22 |
| NFL | 383 | **1** | **56.1%** | 64.5% | 68.1% | 3: 122 · 6: 14 · 8: 32 · **16: 215** |
| NCAAF (late season) | 36 | 3 | 13.9% | **47.2%** | 83.3% | 3: 6 · 4: 4 · 6: 9 · 8: 12 · 16: 5 |
| NCAAB | 53 | 38 | 0% | 1.9% | 1.9% | 3: 52 · 8: 1 |

### 6.2 Supply: distinct players per game with an eligible leg (one leg per player)

| Sport | Eligibility | Mean players per game | 10th pct | Games with ≥ 8 | Games with ≥ 16 |
|---|---|---:|---:|---:|---:|
| NBA | tight mid ≥ 0.90 (tracker) | 12.0 | 10 | 100% | 1.7% |
| NHL | tight mid ≥ 0.90 (tracker) | 5.0 | 2 | 13% | 0% |
| NFL | walk-forward floor ≥ 0.90 (rec / rec yds / rush yds rungs) | 1.06 | — | — | 0% |
| NFL | ≥ 0.85 | 3.9 (max 10) | — | 0.8% | 0% |
| NFL | ≥ 0.80 | 5.4 | — | — | 0% |

### 6.3 Beta-binomial P(16/16) when legs share games (p = 0.94 per leg, legs spread evenly over G games, within-game ICC ρ)

| ρ \ G games | 1 | 2 | 3 | 4 | 6 | 16 |
|---|---:|---:|---:|---:|---:|---:|
| 0 | 0.372 | 0.372 | 0.372 | 0.372 | 0.372 | 0.372 |
| 0.02 | 0.423 | 0.397 | 0.388 | 0.383 | 0.378 | 0.372 |
| 0.06 | 0.500 | 0.442 | 0.418 | 0.405 | 0.391 | 0.372 |
| 0.135 | 0.599 | 0.511 | 0.469 | 0.443 | 0.416 | 0.372 |
| 0.17 | 0.633 | 0.538 | 0.490 | 0.460 | 0.427 | 0.372 |

Reading:
- **D3 as written assumes per-game supply that only NBA has.** On an NFL Thursday or Monday, or a one- or two-game bowl day, D3 sets the cap to 8–16 per game, but a game supplies about one 0.90 floor leg on the Kalshi-style rungs. A one-sport slip cannot reach 16 legs without breaking D4 (floor 0.90) or K6 (one per player). NHL 1–2 game nights supply about 5–10 players, so the same is true there.
- **Concentration is not an accuracy problem.** With calibrated mids, positive within-game ρ raises P(16/16) (table above), and in NBA, NFL and MLB the measured ρ between different players is about 0. The binding constraint is **supply**. The standing order (exactly 16 legs) plus D4 (mid ≥ 0.90) means a thin date needs legs from more sports, not lower-quality legs.
- **Rule D3x (§6.4).** Dabble slips are built per date, so the pool should be every core-sport game on that date. A Monday with 1 NFL game, 7 NBA games and 8 NHL games is a 16-game slate with cap 3, not a 1-game slate.
- **[Sora] Inverse.** The one place D3's "concentrate in few games" is a feature is NHL Less legs on the same team, where the positive teammate ρ (0.17) raises P(16/16). CLA-722 V7 found that removing a team cap changes hits by only −0.14 ± 0.14. D3x therefore keeps no NHL team cap, unchanged.
- **[Maya]** Dabble's own menu is wider than Kalshi's rungs (pass yards, TDs, kickers, longest reception). NFL supply on Dabble may be higher than the Kalshi-rung proxy. Dabble lines are not on disk for this window, so the proxy is a lower bound.

### 6.4 D3x specification

```
inputs: date D, pool = legs on date D in {NBA, NFL, NHL, NCAAF, MLB} (NCAAB excluded per standing order),
        each with tight Kalshi reference mid (width <= 0.05) or flagged unreferenced
G      = number of distinct games on D with >= 1 referenced eligible leg (all sports together)
cap_g  = max(3, ceil(16 / G))
rank   = referenced legs by mid desc; one leg per player (K6 incl. MLB K+outs, NFL rec+rec yds); <= cap_g per game
floor  = 0.90 (D4); NHL legs only after goalie/injury reports (~2:30 PM PT)
if count(selected) == 16: emit slip, thin_slate = (G <= 5)
else: emit NO_SLIP {reason: "supply", eligible_players: n, games: G}   # never 15 or fewer, never below 0.90 silently
lint W748-RB: warn if slip holds rushing floors on both teams' running backs of one NFL/NCAAF game
```

## 7. X9 — Ticket-level reality check on real placed tickets (`x9_ticket_ratio_by_sport.json`)

All 205 placed tickets with every leg graded hit or miss, a fill ask on every leg, dates Dec 1–26, and no sealed tickers. Claimed = Π ask; realised = all legs hit. P is the Poisson probability of that few wins or fewer, given the claimed total.

| Group | Tickets | Mean legs | Claimed wins | Won | Ratio | P(≤ won) |
|---|---:|---:|---:|---:|---:|---:|
| All | 205 | 35.7 | 7.67 | 2 | 0.26 | 0.018 |
| 2–8 legs | 7 | 6.1 | 3.51 | 1 | 0.28 | 0.135 |
| 9–14 legs | 13 | 11.4 | 1.28 | 1 | 0.78 | 0.635 |
| 15+ legs | 185 | 38.6 | 2.89 | 0 | 0.00 | 0.056 |
| NBA-only | 46 | 36.5 | 4.34 | 2 | 0.46 | 0.192 |
| Mixed sports | 153 | 36.2 | 2.05 | 0 | 0.00 | 0.129 |
| NCAAB-only | 6 | 17.8 | 1.28 | 0 | 0.00 | 0.277 |

Reading:
- **Real tickets won about a quarter as often as their asks claimed.** That matches the direction CLA-722 §4 extrapolated (an ask-priced 40-leg rung at 0.33–0.70×). The per-leg factor on these legs (0.9917) predicts 0.74× at 35.7 legs, about 5.7 wins. The extra shortfall comes from the two dependencies the rules target: sub-96c `*PROT` legs (0.80–0.95 per-leg factor, most copies) and same-player stacks (double misses 4.5× expected, §5.1).
- **There are no single-sport NHL or NFL tickets.** Those legs only sit on mixed tickets, so a per-sport ticket test for them must be built from leg factors, as in §2 and §3.
- **[Maya]** Tickets with any void or unfinalised leg are excluded, which may bias the ratio in either direction. The 2 wins make every ratio here a wide interval (all-ticket 95% Poisson interval for wins 0.24–7.2). This section confirms direction, not size.

## 8. Per-sport transfer table (the brief's core deliverable)

| Sport | CLA-722 idea → analog | Data available | Expected effect on leg hit probability | Test plan |
|---|---|---|---|---|
| **NBA** | Same: tracker props + `*PROT` YES; K3/K4 gate, K6, K8, D3 | Tracker quotes (p688), placed legs, ESPN boxes | Gate legs calibrated (f 1.002); `*PROT` ≥ 96c unbeaten (80/80); < 96c −4.6 pp; same-player ρ 0.135–0.56; others ≈ 0 | **Done** (§2–§5). Forward: P748-1 on NBA tight-quote shadow rows; K5 audit on every ticket |
| **NHL** | Ticket legs are game lines (moneyline, tail totals) because there is no `*PROT` and NO ceilings are barred. Tracker NO points stands in for the gate test | Tracker NO points; placed props and lines; ESPN closes (CLA-585) | Gate calibrated on NO points (f 1.008, H2-driven); screen ask −4.9 pp → re-read critical; teammates ρ 0.06–0.17; booster line NO −5.3 pp on 3 games | Log tight quotes for KXNHLGAME / KXNHLTOTAL / KXNHLSPREAD in the shadow feed; P748-1 at ≥ 200 legs. D3x feasibility logged on every 1–4 game night |
| **NFL** | `*PROT` YES floors (rec, rush, pass yds), NO Over tail totals; K6 rec × yds; W748-RB | Placed legs (261 unique, 8 games); CLA-081 walk-forward floors 2022–26; no tracker quotes | `*PROT` ≥ 96c 5/5; < 96c **−16.9 pp**; walk-forward floors calibrated (0.866 vs 0.867); same-player ρ 0.62; opposing RB −0.077; teammates ≈ 0 | Add NFL `*PROT` and game-line series to the tracker (zero tight-quote rows today). P748-1 needs ≥ 200 legs over ≥ 30 games, i.e. the rest of the season plus playoffs. W748-RB double-miss Poisson test |
| **NCAAB** | Team spreads, totals and moneylines — **not on live tickets** | Tracker (largest panel), placed legs | Gate still −0.62 pp/leg (0.84× at 26 legs); screen −6.5 pp; exempt legs −6.0 pp vs ask | No live use. Keep the shadow measurement to detect if NCAAB ever becomes calibrated; any change needs Blaine's direct order |
| **NCAAF** | Bowl game lines and player floors; thin-slate D3x | 11 graded placed legs; ESPN bowl summaries (CLA-062); no quotes | Unknown. Expect the NFL structure (same-player ρ high, opposing RB negative); bowl opt-outs make the screen stale (CLA-531) | Spec only. Log tight quotes on bowl days, run W748-RB on bowl box scores (CLA-062 extract), P748-1 at ≥ 100 legs (the season ends in January, so likely next season) |
| **MLB** | K and outs floors, NO Over tail totals; K6 K × outs; D3 rarely binds | 2023–25 starts and games; no Kalshi quotes in window (off-season) | Same-pitcher K × BF r 0.28 → one leg per pitcher; opposing K independent; BF mildly coupled (0.078); D3 cap 3 on 95% of dates | Spring 2027: tracker MLB series from Opening Day; P748-1 after ≥ 200 tight legs; K6 lint on pitcher stacks from day 1 |

## 9. Rules, shadow output, prototype and promotion criteria (spec `cla748.xsport_leg_rules.v1`)

All rules are **proposals for Blaine's review**. None changes a leg's probability. "Existing" means a standing order or a CLA-722 proposal; "new" changes behaviour and needs sign-off.

| ID | Rule | Sports | Threshold | Evidence | Status |
|---|---|---|---|---|---|
| XK4 | p_leg = tight placement mid; floor applied to the mid. Sport tier: `tested` (NBA, NHL), `spec` (NFL, NCAAF, MLB), `excluded` (NCAAB). Spec-tier legs are allowed under standing orders but logged as untested | all | width ≤ 0.05, mid ≥ floor | §2 | CLA-722 K4 + tier field (new, display) |
| XK5 | Protected YES player legs only at mid ≥ 0.96; NBA and NFL only (the sports with `*PROT` series) | NBA, NFL | 0.96 | §3: 85/85 vs −4.6 / −16.9 pp | existing |
| XK6 | One leg per player per ticket, with "player" extended to: NFL receptions + receiving yards (+ longest reception); MLB pitcher K + outs + BF; NHL points + goals + assists | all | 1 | §5: ρ 0.62 / 0.28 / nested | existing + entity map (new) |
| XK8 | Shared-leg cap 2 per wave, no model-edge exemption | all | 2 | §4: exempt legs at ask in NBA/NHL, −6 pp NCAAB, −7 to −16 pp vs model everywhere | CLA-722 K8 (new) |
| W748-RB | Warn when a ticket or Dabble slip holds rushing floors on running backs from both teams of one NFL/NCAAF game | NFL, NCAAF | warn | §5.2 ρ −0.077 | new (lint only) |
| XD3x | Dabble pool across all core sports on the date (NCAAB excluded); cap max(3, ⌈16/G_total⌉); `NO_SLIP` when fewer than 16 distinct players at mid ≥ 0.90 | all Dabble | 16 / 0.90 | §6 | new (replaces D3) |
| XL1 | Ticket lint shows the per-sport factor product Π f_sport(class) beside Π mid and the RFQ multiple | all | display | §2, §3, §7 | new (display) |

### 9.1 Shadow schema `cla748.xsport.leg.v1`

```json
{"schema":"cla748.xsport.leg.v1","slate":"2026-12-29","sport":"nfl","leg_id":"KXNFLRECYDSPROT-...:yes",
 "entity":"nfl:player:00-00xxxxx","entity_group":"nfl:player:00-00xxxxx","market_family":"receiving",
 "is_prot":true,"ask":0.97,"bid":0.95,"mid":0.96,"width":0.02,"quote_age_s":300,
 "tier":"spec","decision":"ADMIT","p_leg":0.96,"reasons":[],"model_edge_vs_ask":0.01,
 "lints":[],"action":"log_only","y":null}
```

### 9.2 Dabble schema `cla748.xsport.dabble16.v1`

```json
{"schema":"cla748.xsport.dabble16.v1","slate":"2026-12-29","games_total":16,"games_by_sport":{"nba":7,"nhl":8,"nfl":1},
 "game_cap":3,"thin_slate":false,"status":"SLIP","legs":["...16 leg_ids..."],"min_mid":0.935,
 "eligible_players":41,"lints":[],"action":"log_only","hits":null}
```

`status ∈ {SLIP, NO_SLIP}`. On NO_SLIP, `legs` is empty and `reason` is set.

**Validator:**
- core six sports only;
- `action == "log_only"`;
- SLIP rows have exactly 16 unique legs and 16 unique `entity_group` values;
- no NCAAB leg on a ticket or Dabble row;
- `p_leg` is non-null if and only if ADMIT;
- ADMIT `*PROT` implies mid ≥ 0.96.

### 9.3 Prototype

`CLA-748_scripts/xsport_rules_748.py` (standard library only; **desk-checked, not executed**) provides:
- `entity_group(leg)`, which implements the XK6 map;
- `tier(sport)`;
- `admit(leg, floor, now_ts)`, for XK4 and XK5 on Kalshi legs (the Dabble builder takes the reference mid directly, because Dabble "Less" legs are allowed there);
- `lint_ticket(legs, wave_usage)`, for XK6, XK8 and W748-RB;
- `build_dabble16_xsport(pool)`, for XD3x.

Logger pseudocode:

```
every prewarm build (15 min), pregame only:
  for leg in pool (all core sports): row = admit(leg_with_fresh_quote, floor); append cla748.xsport.leg.v1
  shadow tickets: CLA-722 wave builder + lint_ticket -> append (would_place = false)
  dabble: build_dabble16_xsport(referenced legs of the date) -> append SLIP or NO_SLIP; NHL legs after 2:30 PM PT
nightly: grade settled rows; compute P748-1..4; never read Dec 27+ outcomes for research
```

### 9.4 Pre-registered promotion criteria (frozen now; window opens with slates logged after this report)

| ID | Population | Statistic | Pass bar for Blaine review |
|---|---|---|---|
| P748-1 | Tight-quote ADMIT legs per sport (tier `spec` → `tested`) | gap vs mid, game-clustered; f per sport | ≥ 200 legs over ≥ 30 games, \|gap\| ≤ 2 pp, \|z_c\| < 2, both chronological halves within ±3 pp |
| P748-2 | Dabble shadow rows | share of rows that are 16-leg SLIPs or NO_SLIPs | 100% (rule check); NO_SLIP rate reported by sport mix |
| P748-3 | W748-RB pairs | double misses vs expected (Poisson) | Promote to BLOCK only if t ≥ 3 on ≥ 150 pairs; otherwise it stays a warning |
| P748-4 | Placed legs with model − ask ≥ 5c, per sport | hit − ask | Keep XK8 unless exempt legs beat the ask with t ≥ 3.0 on ≥ 300 legs in that sport |

Any rule that changes a leg probability still needs a forward t ≥ 3.0 and Blaine's sign-off. None is proposed.

## 10. Multiple-testing ledger (this pass)

| Test | Looks | Max \|z\| | Result |
|---|---:|---:|---|
| X1 sport × policy × floor | 18 | 7.35 (NCAAB screen ask; replication of CLA-688/675) | Gate holds NBA/NHL, fails NCAAB |
| X10 gate halves + Brier | 6 | 3.77 (NHL H2; sign flips vs H1) | No selector |
| X2 placed sport × class | 25 | 4.59 (zero-miss `*PROT` 96c+ cell); 2.12 (`*PROT` < 96c NBA) | K5 confirmed in NBA + NFL |
| X3 K8 bins × sport × band | 45 | 1.21 | K8 holds |
| X4 placed pairs | 20 | 2.8 (NBA same player) | K6 |
| X5 NFL pairs | 13 × 2 | 9.2 (continuous opposing RB; binary 2.6); same-player mechanical | W748-RB warning |
| X6 MLB pairs | 5 | 1.6 (cross-game) | K6 entity map |
| X7 Dabble feasibility + supply | 12 | — (descriptive) | D3x |
| X8 placement-quote gate by sport | 14 | 1.44 | Few wide legs at placement (13 of 2,368); NCAAB passes still −3.5 pp |
| X9 ticket reality | 7 | P 0.018 | Direction confirmed |
| BB table | 30 | — (analytic) | — |
| **Total** | **≈ 215** | | **0 promotions** |

Running topic-A total: about 685 through CLA-722, plus about 215 here, for about 900 looks with 0 promotions.

## 11. Limitations [Maya]

- **No tight-quote panel exists for NFL, NCAAF or MLB.** Their K3/K4 transfer is untested. NFL evidence is placed legs on 4–8 games plus a model panel, not market quotes. Football results are directional only.
- **The NHL tracker is player NO points**, which are not ticket-eligible. NHL ticket legs (game lines) have no tracker quotes, so the NHL gate result is a mechanism test.
- **Placed legs are a selected sample** (picked by the model and placer), and the copy counts reflect the placer's behaviour during Dec 1–26, not a design.
- **The Dabble supply proxy uses Kalshi rungs**, not Dabble's menu. The Dabble outcome replay is CLA-722's (NBA and NHL only).
- **MLB dependence is continuous r on box stats from 2023–25**, not binary legs on prices.
- **X8 (placement-quote gate) mostly replicates CLA-715.** Only 13 placed legs were wide at placement, so K3's width tightening is tested on the tracker (§2), not on placed legs.
- **The prototype is not executed.** The jq outputs are the reference.

## 12. Files (`research/claude_architect/reports/CLA-748_scripts/`)

| File | Content |
|---|---|
| `README.md` | Inputs and every program body verbatim |
| `x1_tracker_sport_policy.json` | §2 per-sport policy factors |
| `x10_gate_halves_brier.json` | §2 halves and Brier |
| `x2_placed_sport_class.json` | §3 |
| `x3_k8_exemption_by_sport.json`, `x3b_k8_exemption_band85.json` | §4 (the first file holds both bands; the second is the pre-fix band run, identical where it overlaps) |
| `x4_placed_pair_dependence.json` | §5.1 |
| `nfl_resid.jsonl`, `x5_nfl_pairs.json` | §5.2 extract and pairs |
| `mlb_resid.jsonl`, `x6_mlb_pairs.json` | §5.3 extract and pairs |
| `x7_dabble_slate_feasibility.json` | §6.1 |
| `x8_placed_gate_by_sport.json` | §10 X8 |
| `x9_ticket_ratio_by_sport.json` | §7 |
| `xsport_rules_748.py` | §9.3 prototype (not executed) |
