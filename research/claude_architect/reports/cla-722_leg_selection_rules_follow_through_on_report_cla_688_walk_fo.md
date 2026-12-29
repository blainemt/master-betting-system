# CLA-722 — Leg-Selection Rules: follow-through on CLA-688 (Walk-Forward Validation of the CLA-654 live/sharp gate), pass 2

**Worker:** Claude Architect, Worker 7 · **Date:** 2026-12-28 (PT)
**Builds on:** `cla-688_walk_forward_validation_follow_through_on_report_cla_654_liv.md`. CLA-688 showed that the gate's price rule is calibrated at the leg level: re-read at placement, require width ≤ 5c, set `p_leg` to the mid and apply the floor to the mid. This pass does not repeat its W1–W6 tables. It turns that result into leg-selection rules and adds six tests CLA-688 did not run:
- fine-band calibration (§2);
- within-game and cross-game dependence of gate-admitted legs (§3);
- a closed-form ticket-level replay at the placer's rung sizes (§4);
- a Dabble 16-leg construction replay, which also corrects a CLA-688 defect (§5);
- an audit of the placer's shared-leg exemption (§6);
- a rung-position check (§7).

**Scope:** NBA, NFL, NHL, NCAAB, NCAAF, MLB only. The input contains no other sports.
**Limits:** research, spec and prototype only. No bets, RFQs, SQLite, `-wal`/`-shm` files, production edits, daemon restarts, commits or pushes. No outcome for any game on or after 2026-12-27 was read: the panel ends Dec 26.
**Personas:** Devon built the replays and rules. **[Maya]** notes are the red-team audit.
**Method:** this runner refuses `python3`, `jq -f` and `jq -L`, so every number comes from inline `jq` over `CLA-688_scripts/p688.jsonl`. The program bodies are saved verbatim in `CLA-722_scripts/`. The Python prototype (§9.4) was **desk-checked, not executed**.

---

## 0. Bottom line

**Verdict: 0 probability promotions. Six rule changes are proposed for Blaine's review: K3, K4, K8, the K9 warning, K10 and D3. They are process, exposure and construction rules; none of them changes any leg's probability. K8 and D3 correct current behaviour that the evidence shows is wrong.**

1. **The floor-on-mid rule holds at ticket level, and ask-priced tickets fall short in a way that compounds with each leg (§4).** The test is a closed-form replay over every k-leg subset of each day's pool: 22 days, all classes, 0.90 floor, one leg per player. Realised ticket win probability ÷ claimed:

   | Policy | 12 legs | 17 legs | 26 legs |
   |---|---:|---:|---:|
   | Screen-time ask | 0.73 ± 0.05 | 0.63 ± 0.06 | 0.49 ± 0.07 |
   | Placement ask (current placer, 8c width allowance) | 0.89 ± 0.06 | 0.84 ± 0.08 | 0.79 ± 0.13 |
   | Gate (tight mid) | 0.98 ± 0.07 | 0.97 ± 0.10 | 0.97 ± 0.16 |

   Per leg, the shortfall is −2.7% on the screen ask, −0.9% on the placement ask and −0.1% on the gate. At a 40-leg 250x-style rung those extrapolate to 0.33×, 0.70× and 0.95× of the claimed win probability.
2. **No band needs its own threshold (§2).** Gate-admitted legs are calibrated to the placement mid in every 2c band from 0.85 to 0.98 in all six classes. Outside zero-miss cells, the largest |z_c| is 1.83. The inclusion rule is a single floor on the mid, plus the 96c `*PROT` floor that is already in force.
3. **Independence (§3).**
   - NBA legs on different players are independent: teammates ρ 0.000 ± 0.005, opponents −0.011 ± 0.005.
   - Legs in different games on the same slate are independent: ρ −0.002 ± 0.001.
   - Legs on the **same player** are not independent: same player, different market, same side ρ **0.135 ± 0.024** (z 5.5); same player, same market (rungs) ρ 0.50.
   - **NHL teammates** on the same side correlate: ρ **0.171 ± 0.055** (z 3.1), replicating CLA-282 and CLA-340.
   - **Rule:** one leg per player per ticket stays mandatory. Game caps are an exposure choice, not an accuracy fix: a game cap of 1 gives the same realised/claimed ratio as a player cap of 1 (§4).
4. **The placer's shared-leg exemption points the wrong way (§6).** Today a leg may go on more than 2 tickets in a wave when `model_p − side_ask ≥ 0.05`. On 754 such legs the model claimed 0.950. They hit **0.858**, against an ask of 0.880 (−2.2 pp vs ask, z_c −1.37) and a mid of 0.870 (−1.2 pp).
   - **Rule K8:** shared-leg cap = 2 tickets per leg per wave, **with no model-edge exemption**. This needs Blaine's sign-off before any code change.
5. **Dabble 16 (§5).**
   - **Defect:** CLA-688 W5 said "every slip has exactly 16 legs", but a fixed 3-per-game cap built a **9-leg** slip on Dec 22 (3 games) and 15-leg slips on Dec 11 and Dec 25 (5 games). Its "Dec 22 scored 9 of 16" was a 9-leg slip that went 9 for 9, not a slate shock.
   - **Rule D3:** game cap = max(3, ⌈16 / games⌉). With it, all 18 slates fill to exactly 16 legs, average 15.56 hits and go 16/16 on 11 of 18 slates (8.9 expected from Π mid).
   - Game-cap changes are within noise once compared on slates where both slips have 16 legs: cap 2 −0.23 ± 0.20, cap 4 0.00 ± 0.10. An NHL team cap does not help (−0.14 ± 0.14).
   - The mid-ranked top 16 never needed a leg below 0.905, so a 0.90 floor never binds.
6. **Rung position (§7).** Inside the 0.85–0.98 band a player almost never has a second admissible rung: 231 NBA NO cases, 2 NBA YES, 0 NHL. The switch-player rule (CLA-306) remains a construction constraint and is not re-measured here.

**Multiple-testing ledger:** about 250 looks this pass, 0 promotions (§11). The running topic-A total is about 685 looks with 0 promotions.

---

## 1. Inputs and statistics

| Input | Rows | Role |
|---|---:|---|
| `CLA-688_scripts/p688.jsonl` | 32,356 legs, Dec 3–26 | First (`a0 b0 m0 w0`) and last (`a1 b1 m1 w1`) pre-tip quotes; model at last quote `mp1`; outcome `y`; game `g`; date `d` |
| `research/live_snipe/fast_parlay_placer.py:497-660` (read only) | — | Shared-leg cap and exemption (`model_p − side_ask ≥ shared_edge`, default 0.05) |
| `research/live_snipe/FAST_PARLAY_PLACER.md` (read only) | — | Rung leg caps 12/17/21/26; posted targets; dedupe rules |

**Classes:** `nba_yes`, `nba_no`, `nhl_no` (player props), plus `ncaab_total`, `ncaab_spread` and `ncaab_moneyline` (team legs). They are used to test mechanisms. In this panel only NBA YES at 96c+ is close to a ticket-eligible class, because of the `*PROT` 96c+ floor and CLA-303's finding that the `*PROT` mid equals the standard mid. Player NO ceilings are Dabble "Less" only, and NCAAB is never on a live ticket.

**Definitions:**
- **Gate.** `gate654(F)`: w1 ≤ 0.05, m1 ∈ [F, 0.98], a1 < 0.98; claimed p = m1.
- **Statistics.** `gap = mean(y − p)`. `z_c` is game-clustered. Halves are H1 Dec 3–14 and H2 Dec 15–26; blocks B1–B4 are as in CLA-688.
- **Leakage.** Every price is a tracker quote stamped before tip. The replays fit nothing. Every rule is fixed before any outcome is used, so each slate is out of sample for the rule. T1's thresholds are checked chronologically: pick on H1, confirm on H2 (§2).

## 2. T1 — Fine-band calibration of gate-admitted legs (`t1_bands.json`)

Format: n · games · hit · mean mid · gap pp (z_c) · H1 / H2 gap.

| Band | nba_yes | nba_no | nhl_no | ncaab_total | ncaab_spread |
|---|---|---|---|---|---|
| 0.85–0.88 | 606 · 116 · 0.886 · 0.863 · +2.3 (1.63) · +3.7/+1.2 | 1,166 · 0.872 · 0.864 · +0.8 (0.76) | 315 · 0.873 · 0.864 · +0.9 (0.41) | 755 · 0.854 · 0.863 · −0.8 (−0.61) | 469 · 0.847 · 0.863 · −1.7 (−1.03) · −0.4/−4.3 |
| 0.88–0.90 | 490 · 0.898 · 0.888 · +1.0 (0.64) | 808 · 0.896 · 0.888 · +0.8 (0.75) | 236 · 0.877 · 0.889 · −1.2 (−0.50) | 643 · 0.887 · 0.888 · −0.1 | 266 · 0.899 · 0.887 · +1.1 |
| 0.90–0.92 | 416 · 0.914 · 0.908 · +0.5 (0.37) | 822 · 0.925 · 0.909 · +1.6 (1.83) | 236 · 0.928 · 0.909 · +1.9 (1.22) | 939 · 0.907 · 0.909 · −0.1 | 337 · 0.911 · 0.908 · +0.3 |
| 0.92–0.94 | 278 · 0.921 · 0.928 · −0.8 (−0.44) | 774 · 0.926 · 0.928 · −0.2 | 207 · 0.918 · 0.927 · −0.9 | 583 · 0.938 · 0.927 · +1.1 (1.00) | 529 · 0.923 · 0.928 · −0.5 |
| 0.94–0.96 | 142 · 0.937 · 0.946 · −0.9 (−0.47) | 639 · 0.945 · 0.948 · −0.3 | 87 · 0.954 · 0.944 · +1.0 | 438 · 0.945 · 0.946 · −0.1 | 618 · 0.945 · 0.948 · −0.3 |
| 0.96–0.98 | **29 · 1.000 · 0.963** (no misses) | 237 · 0.962 · 0.962 · 0.0 | 11 · 1.000 | 57 · 0.965 · 0.961 · +0.4 | 254 · 0.976 · 0.962 · +1.5 (1.52) |

NCAAB moneylines have n 13–25 per band and swing ±10 pp; they are in the JSON only.

Reading:
- **The mid is the leg probability in every band.** Of 28 cells with n ≥ 50, none reaches |z_c| ≥ 2. The two −1.7 and −1.2 pp cells (NCAAB spreads at 0.85–0.88, NHL NO at 0.88–0.90) sit beside positive neighbours, and both flip sign between halves or blocks.
- **Chronological check.** Suppose band exclusions were chosen on H1, dropping any band whose H1 gap is below −1.5 pp. Four cells would go: NBA YES 0.90–0.92 (−1.75), NBA NO 0.96+ (−1.95), NHL NO 0.92–0.94 (−2.81) and NHL NO 0.94–0.96 (−2.68). On H2 all four beat their mid: +2.0, +1.6, +3.9 and +5.5 pp. Band exceptions picked on the past would have removed legs that out-hit their price. **The rule is a single floor on the mid, with no band exceptions.**
- **Protected star floors.** NBA YES at mid 0.96–0.98 went 29 of 29 under the gate, consistent with CLA-296/359/360/648 (47 of 47 `*PROT` 96c+). There is no reason to lower the 96c `*PROT` floor, and no evidence that 0.94–0.96 YES legs are safe: −0.9 pp, H2 −2.8.
- **[Maya]** The ask's Brier score equals the mid's to the 4th decimal in every band, because a gate-passed leg has a width of at most 5c. **For a gate-passed leg, the choice between ask and mid barely matters. The rule matters because it decides which legs get in** (CLA-688 §3.2). Positive cells at the bottom of the band (NBA YES +2.3) suggest that the 0.85–0.88 tight mid is slightly conservative, not risky.

## 3. T2 — Dependence: what independence the rules can assume

### 3.1 Within-game pairs of gate-admitted legs (`t2_pair_dependence.json`)

ρ = Σ(y_i − m_i)(y_j − m_j) / Σ√(v_i v_j), where v = m(1 − m). The SE is game-clustered. Floor 0.85.

| Sport | Pair type | Side | Pairs | Games | ρ ± SE | Reading |
|---|---|---|---:|---:|---:|---|
| NBA | same player, same market (rung ladder) | same | 233 | 94 | +0.50 ± 0.17 | Mechanical nesting |
| NBA | same player, same market | opposite | 1,385 | 117 | −0.09 ± 0.01 | Mechanical |
| NBA | **same player, different market** | **same** | 6,233 | 117 | **+0.135 ± 0.024** | Minutes and role shock |
| NBA | same player, different market | opposite | 4,362 | 117 | −0.034 ± 0.015 | |
| NBA | teammates | same | 44,106 | 117 | −0.001 ± 0.005 | Independent |
| NBA | teammates | opposite | 31,566 | 117 | +0.005 ± 0.008 | Independent |
| NBA | opponents | same | 50,307 | 117 | −0.011 ± 0.005 | ≈ independent |
| NBA | opponents | opposite | 37,109 | 117 | −0.005 ± 0.007 | Independent |
| NHL | **teammates (all NO points)** | same | 2,211 | 108 | **+0.171 ± 0.055** | Team-scoring shock (CLA-282 0.24, CLA-340 0.17–0.21) |
| NHL | opponents | same | 3,068 | 110 | −0.015 ± 0.028 | Independent |
| NCAAB | same market, different line | same | 6,465 | 664 | +0.57 ± 0.07 | Mechanical nesting |
| NCAAB | same market, different line | opposite | 5,213 | 630 | −0.10 ± 0.02 | Mechanical |
| NCAAB | total vs spread | same | 6,690 | 640 | −0.000 ± 0.021 | Independent |
| NCAAB | total vs spread | opposite | 7,053 | 658 | −0.017 ± 0.020 | Independent |

### 3.2 After one leg per player: game- and slate-level (`t2b_slate_dependence.json`)

Highest-mid leg per player per day (props) or per game-market (team legs).

| Universe | Days | Legs | ρ within game | ρ cross-game, same day | Design effect (game) | Design effect (day) |
|---|---:|---:|---:|---:|---:|---:|
| NBA props | 18 | 1,517 | +0.002 ± 0.011 | −0.0024 ± 0.0029 | 1.02 | 0.76 |
| NHL props | 15 | 1,093 | **+0.063 ± 0.028** | −0.0030 ± 0.0053 | 1.56 | 1.31 |
| NCAAB team | 20 | 1,463 | +0.056 ± 0.046 | −0.0028 ± 0.0029 | 1.16 | 0.83 |
| All | 22 | 4,073 | +0.031 ± 0.012 | −0.0018 ± 0.0012 | 1.26 | 0.84 |

Per-day gaps (all universes) are within ±2.1 pp on every day with n ≥ 100, except Dec 4 at −6.0 pp (n 109) and Dec 26 at +3.3 pp (n 230).

Reading:
- **There is no slate shock to diversify away under the gate.** Cross-game ρ is zero to the third decimal in every universe. Spreading a day's tickets across games is exposure hygiene only; it does not raise hit rates.
- **Same-player stacking is the dependence that matters on tickets.** Two NBA 0.92 legs on one player have a joint probability of 0.846 + 0.135 × 0.074 = 0.856, which is +1.0 pp above independence. A positive correlation **raises** P(all legs hit). CLA-282 still found stacked same-player legs hit −3.8 ± 1.6 pp below their asks, and RFQ makers price same-game correlation into the posted multiple (CLA-268: "same-game costs price, not accuracy"). So the ticket pays for the correlation and gets no accuracy back. **K6 (one leg per player per ticket) stays.**
- **NHL teammates.** Two 0.90 NHL NO ceilings on teammates have a joint probability of 0.81 + 0.171 × 0.09 = 0.825, +1.5 pp above independence. Player NO ceilings are banned on Kalshi tickets, so this applies to Dabble "Less" legs only, where a positive same-side correlation helps a 16/16 slip rather than hurting it (§5, V7).
- **Replications.** These dependence figures repeat earlier work on a different universe: the gate-admitted tracker panel rather than placed tickets.
  - CLA-717 found NHL teammates +0.127 and one leg per player.
  - CLA-721 found placed stacked players double-missing 23 times against 6.9 expected.
  - CLA-400 found that same-player clustering helps all-or-nothing payouts.
  - CLA-385's NHL NO "1 per team" rule (double misses 2.3×) is the same NHL teammate ρ seen from the miss side. §5 V7 shows that, on a Dabble slip ranked by mid, the cap costs −0.14 ± 0.14 hits and does not help.
- **[Maya]** The design effect at day level is below 1 for NBA (0.76) and NCAAB (0.83), meaning daily residual sums vary less than binomial. Mids that are slightly conservative at the bottom band (§2) plus tiny negative cross-game ρ explain it. It does not support betting more on any one slate.

## 4. T3 — Ticket-level replay at the placer's rung sizes (`t3_ticket_replay.json`)

**Method (new).** For each day, policy and dedupe, take the admitted pool of N legs with H hits. Over all k-leg subsets:
- the claimed ticket win probability is the mean of Π p, using the recurrence E_k(n) = ((n−k)/n)·E_k(n−1) + (k/n)·p_n·E_{k−1}(n−1);
- the realised share of all-hit subsets is C(H,k)/C(N,k).

This is exact, with no Monte Carlo. Same-game dependence is included, because subsets mix games freely.
- **Ratio** = Σ_days realised / Σ_days claimed. SE is a leave-one-day-out jackknife. Top-3 share is the fraction of realised win mass that came from the best 3 days.
- **k = 12, 17, 21, 26** are the placer's late-slate rung caps for the 100/250/500/1000 ladder. Full-slate rungs are longer; see the extrapolation below.

**All classes, one leg per player (team legs: one per game-market)**

| Floor | Policy | Legs | Leg gap pp | k=5 | k=12 | k=17 | k=26 | Top-3 share (k=26) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 0.85 | screen ask | 3,233 | −1.96 | 0.884 ± 0.032 | 0.776 ± 0.059 | 0.696 ± 0.074 | 0.565 ± 0.087 | 0.34 |
| 0.85 | place ask | 4,272 | −0.94 | 0.950 ± 0.024 | 0.878 ± 0.055 | 0.822 ± 0.076 | 0.766 ± 0.117 | 0.37 |
| 0.85 | **gate** | 4,073 | −0.12 | **0.987 ± 0.026** | **0.989 ± 0.061** | **0.986 ± 0.087** | **0.979 ± 0.136** | 0.36 |
| 0.90 | screen ask | 2,623 | −2.22 | 0.856 ± 0.035 | 0.728 ± 0.053 | 0.634 ± 0.064 | 0.487 ± 0.072 | 0.34 |
| 0.90 | place ask | 3,647 | −0.87 | 0.952 ± 0.025 | 0.886 ± 0.059 | 0.837 ± 0.083 | 0.794 ± 0.132 | 0.37 |
| 0.90 | **gate** | 3,342 | −0.07 | **1.007 ± 0.031** | **0.975 ± 0.066** | **0.969 ± 0.098** | **0.970 ± 0.164** | 0.38 |

**Same policies with one leg per game (game cap 1), floor 0.90:** screen 0.865 / 0.637 / 0.646 / 0.488; place 0.946 / 0.852 / 0.881 / 0.684; gate 1.010 / 0.994 / 0.990 / 1.034. Only 10–13 days have 26 or more games.

**NBA + NHL props only, one per player, floor 0.90:** screen 0.922 / 0.817 / 0.780 / 0.637; place 0.977 / 0.976 / 1.048 / 1.169; gate 0.992 / 1.095 / 1.172 / 1.404 (SE at k=26: 0.10 / 0.27 / 0.33).

Reading:
- **The ask over-claim compounds with every leg.** Taking the k-th root of the 26-leg ratio gives the per-leg factor: screen 0.973, place 0.991, gate 0.999. Extrapolated to a 40-leg full-slate rung, a screen-priced ticket wins **0.33×** as often as claimed, a placement-ask ticket **0.70×** and a gate ticket **0.95×**. **The higher the multiplier, the more the floor-on-mid rule matters.** That is the main ticket-level finding of this pass.
- **A game cap does not change the gate's ratio** (0.97 with one leg per player, 1.03 with one leg per game at k=26). Within-game dependence among different players does not hurt ticket accuracy, which agrees with §3. Game caps belong to the exposure policy (K9), not the accuracy rules.
- **Props only.** The gate's ratio rises above 1 at large k (1.40 ± 0.33). With top-3 share 0.47, that reflects a few good NBA NO days. It is not an edge, and it is within 1.2 SE of 1. Place-ask legs on props look fine (0.98–1.17) because NBA/NHL screens move less than NCAAB screens (CLA-675). **The ask over-claim on tickets comes mainly from team-level legs (totals and spreads), which is exactly the booster class.**
- **[Maya]**
  - Random subsets are not the placer's safest-first selection. The replay tests the admission rule, not the wave builder.
  - The jackknife SE drops one day at a time but does not handle the overlap between k-subsets within a day. Ratios at k ≥ 21 rest on fewer than 22 days and carry SEs of 0.13–0.33.
  - Ticket realised rates are **before maker markup**. CLA-282's median fill was 0.60× the ask product, and that markup multiplies on top of every ratio here.

## 5. T4 — Dabble 16-leg construction (`t4_dabble16_caps.json`, `t4b_dabble16_paired.json`, `t4c_dabble16_adaptive_cap.json`)

The universe is CLA-688 W5's:
- NBA and NHL props, both sides;
- tight quote, m1 ∈ [0.80, 0.98), a1 < 0.98;
- greedy ranking by mid, one leg per player;
- 18 slates with ≥ 40 eligible legs.

The Kalshi mid is the probability proxy, because Dabble lines are not on disk for Dec 3–26.

### 5.1 The CLA-688 W5 defect

| Slate | Games | Fixed cap 3: legs · hits | Adaptive cap: cap · legs · hits · lowest mid · Π mid |
|---|---:|---|---|
| Dec 22 | 3 | **9 · 9** | 6 · 16 · 16 · 0.940 · 0.478 |
| Dec 11 | 5 | 15 · 15 | 4 · 16 · 16 · 0.915 · 0.331 |
| Dec 25 | 5 | 15 · 15 | 4 · 16 · 16 · 0.955 · 0.515 |

W5's per-day file (`w5_dabble16_rank_rules.json`, `per_day`) reports R1 = 9 on Dec 22 and 15 on Dec 11 and Dec 25, and averaged those as 16-leg slips. Its R-rule deltas are still valid, because every rule shared the same caps. But its level (15.06 hits) is understated, and its "Dec 22 scored 9 of 16 under every rule" was a 9-for-9 short slip. **A slip of fewer than 16 legs violates the standing order and must never be produced.**

### 5.2 Cap variants (Δ hits paired on slates where both slips have exactly 16 legs)

| Variant | Slates with 16 legs | Mean hits | 16/16 slips (expected Π mid) | Δ hits vs base ± SE (paired n) |
|---|---:|---:|---:|---:|
| V1 base: 1/player, ≤ 3/game | 15 of 18 | 15.47 | 8 (7.5) | — |
| V2 ≤ 1/game | 5 | 15.00 | 2 (2.5) | −0.20 ± 0.49 (5) |
| V3 ≤ 2/game | 13 | 15.23 | 6 (6.4) | −0.23 ± 0.20 (13) |
| V4 ≤ 4/game | 17 | 15.53 | 10 (8.5) | 0.00 ± 0.10 (15) |
| V5 no game cap | 18 | 15.50 | 10 (9.2) | 0.00 ± 0.10 (15) |
| V6 ≤ 2/player | 15 | 15.47 | 8 | identical to V1 (a second market never ranks top 16) |
| V7 ≤ 1 NHL leg per team | 14 | 15.36 | 7 (7.2) | −0.14 ± 0.14 (14) |
| V8 YES only | 9 | 15.11 | 4 (3.6) | −0.33 ± 0.53 (9) |
| V9 NO only | 15 | 15.47 | 8 | identical hits to V1 |
| V10 floor 0.90 | 15 | 15.47 | 8 | identical (top 16 never needed a leg below 0.905) |
| V11 NBA only | 9 | 15.44 | 5 (4.9) | identical where feasible |
| **D3 adaptive cap max(3, ⌈16/games⌉)** | **18 of 18** | **15.56** | **11 (8.86)** | — |

Reading:
- **Construction caps do not move accuracy.** Every Δ is within 1.2 SE of 0. The only thing that changes is **whether a 16-leg slip can be built at all**, and the adaptive cap is the smallest change that always builds one.
- **Stay in the 0.94+ zone.** Under the adaptive cap, the 16th leg had mid ≥ 0.935 on 16 of 18 slates. The exceptions were the 6-game Dec 4 slate and the 5-game Dec 11 slate, both at 0.915. Dabble's fixed slip payout means P(16/16) = Π p is what matters, so the ranking should stay on the mid (CLA-688 W5) and should not reach down to fill.
- **NHL Less legs.** A team cap of 1 removed a correlated-same-side leg without improving hits (V7). Since a positive same-side ρ raises P(16/16), the rule is **no NHL team cap for accuracy**. Hold NHL legs until goalie reports (~2:30 PM PT).
- **[Maya]** With 18 slates and a 16/16 standard deviation of about √(Σp(1−p)) ≈ 2.1, the 11-versus-8.86 result is z ≈ +1.0. That is in line with calibrated mids, not an edge. The hits come from Kalshi outcomes on Kalshi rungs; Dabble's own lines may differ from the Kalshi rung that served as the proxy.

## 6. T5 — Audit of the shared-leg edge exemption (`t5_shared_leg_edge_exemption.json`)

The placer lets a leg appear on more than 2 tickets in a wave when `model_p − side_ask ≥ 0.05` (`fast_parlay_placer.py:504-560`, `--shared-leg-edge`). This test replays that quantity, e = mp1 − a1, on placer-admissible legs (a1 ∈ [0.85, 0.98), w1 ≤ 0.08).

| Class | e bin | n | Games | Hit | Ask | Mid | Model | Gap vs mid (z_c) | Gap vs ask (z_c) | H1 / H2 vs mid |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| ALL | e < −5c | 4,183 | 765 | 0.896 | 0.909 | 0.898 | 0.816 | −0.2 (−0.36) | −1.4 (−2.31) | −0.9 / +0.5 |
| ALL | −5c ≤ e < 0 | 6,442 | 749 | 0.912 | 0.917 | 0.906 | 0.893 | +0.6 (1.45) | −0.5 (−1.09) | +0.9 / +0.3 |
| ALL | 0 ≤ e < 5c | 3,851 | 886 | 0.899 | 0.906 | 0.896 | 0.926 | +0.2 (0.42) | −0.8 (−1.40) | +0.5 / −0.1 |
| **ALL** | **e ≥ 5c (exempt today)** | **754** | 470 | **0.858** | 0.880 | 0.870 | **0.950** | **−1.2 (−0.73)** | **−2.2 (−1.37)** | −1.6 / −0.6 |
| nba_yes | e ≥ 5c | 32 | 23 | 0.844 | 0.866 | 0.858 | 0.927 | −1.4 | −2.3 | |
| nba_no | e ≥ 5c | 87 | 50 | 0.862 | 0.864 | 0.856 | 0.928 | +0.6 | −0.2 | |
| nhl_no | e ≥ 5c | 93 | 59 | 0.903 | 0.865 | 0.858 | 0.928 | +4.5 (1.20) | +3.8 | +2.8 / +14.3 |
| ncaab_total | e ≥ 5c | 229 | 150 | 0.830 | 0.882 | 0.869 | 0.950 | −3.9 (−1.12) | −5.2 (−1.48) | −8.0 / +1.2 |
| ncaab_spread | e ≥ 5c | 299 | 249 | 0.866 | 0.890 | 0.880 | 0.965 | −1.3 | −2.3 | +1.0 / −4.6 |

Reading:
- **The exemption picks legs where the model over-claims most.** Exempt legs hit 9.2 pp below the model and 2.2 pp below the ask. They are the lowest-hitting bin in the table. In both halves they sit below the mid.
- **It concentrates dollars on those legs.** The exemption exists so that a "high-edge" leg can be placed on 3 or more tickets. If one 0.86 leg sits on 4 tickets of $5, there is a 14% chance that a single miss kills $20 of stake. CLA-340 recorded one puck-line leg on 14 of 28 Dec 27 tickets ($39.30 of $80.88 staked). That leg's outcome was not read.
- **Rule K8:** shared-leg cap = 2 tickets per leg per wave for every leg. The `model_p − side_ask` edge does not exempt a leg, and it is not used as a ranking key (CLA-688 §6: weights > 0.25 cost Dabble hits).
- **[Maya]**
  - The panel's `mp1` is the tracker model snapshot. The placer's `model_p` comes from the prewarm pool, which may be blended with sharp prices (`prewarm_pool.py:1029`). A blended `model_p` dissents from the ask less often, so the live exemption probably fires on fewer legs than 754 in 15,230. The direction of the result holds because the exempt cell is worse than the ask whichever source is used.
  - The one positive class (NHL NO, +4.5) is n 93 and +14.3 in H2 only, so it is noise. NHL NO ceilings are also not ticket-eligible.

## 7. T6 — Rung position (`t6_rung_position.json`)

Among gate-admitted props at 0.85–0.98, a second admissible rung for the same player × market × side × day exists 231 times for NBA NO (gap +2.5 pp, z_c 1.22), twice for NBA YES and never for NHL NO. Rung 1 (the safest) is calibrated: NBA YES +0.9, NBA NO +0.5, NHL NO +0.4 pp. Inside the probability band where tickets operate, the "tighter rung on the same player" situation almost never arises with a tight quote. The standing rule is unchanged: if the safer rung is at its exposure cap, switch to a different player. CLA-306 showed switching beats the tighter rung, and §3.1 shows same-player legs are correlated (ρ 0.135–0.50), so a second rung on one player adds dependence without adding a new source of outcome.

## 8. Leg-selection rules (spec `cla722.leg_rules.v1`)

All rules are **proposals for Blaine's review**. Rules marked *(existing)* restate standing orders or current placer behaviour; *(new)* rules change behaviour and need sign-off before any code change. Thresholds are exact.

### 8.1 Kalshi protected combos (100x / 250x / 500x / 1000x ladders)

| ID | Rule | Threshold | Evidence | Status |
|---|---|---|---|---|
| K1 | Core six sports only. No NCAAB legs on live tickets. | — | Standing order | existing |
| K2 | Re-read every leg's two-sided quote before the order | quote age ≤ 600 s | CLA-688 §3; T3 | existing in placer, enforce in audit |
| K3 | Tight quote; 98c veto | width ≤ 0.05, mid ≤ 0.98, ask < 0.98 | CLA-688 §3.2 (dropped legs −2.7 to −7.6 pp); T1 | new (placer allows 8c) |
| K4 | `p_leg` = tight placement mid. Apply Blaine's floor to `p_leg`, not to the ask. | mid ≥ requested floor | T1 calibrated in every band; T3 ticket ratio 0.97–1.01 vs 0.79–0.95 | new (CLA-652/675/688 lineage) |
| K5 | YES player props only as Protected `*PROT` designated markets, with mid ≥ 0.96. No player NO ceilings. YES only on moneyline and team total. | `*PROT` mid ≥ 0.96 | Standing order; T1 NBA YES 0.96+ 29/29; 0.94–0.96 −0.9 pp | existing |
| K6 | At most 1 leg per player per ticket. Never a tighter rung of the same player; switch players. | 1 | T2 ρ 0.135 (z 5.5) / 0.50; CLA-282 −3.8 pp; CLA-306 | existing |
| K7 | Booster game-total NO only on a vetted extreme tail: NHL Over ≥ 9.5, NBA ≥ 255.5, NFL ≥ 58.5, filtered by goalies, xG and referees. It must pass K2–K4 on its own re-read. | as listed | T3: ask over-claim concentrated in team legs; CLA-688 NCAAB 96c screen 90.8% vs 96.4% | existing + K2–K4 |
| K8 | Shared-leg cap: a leg on at most 2 tickets per wave, **no model-edge exemption** | 2 | T5: exempt legs −2.2 pp vs ask, model over-claims 9.2 pp | **new: remove `--shared-leg-edge` exemption** |
| K9 | Exposure: max 1 total-or-team-total NO per game and max 1 spread NO per team-game (existing). On waves of 4 or more tickets, warn when a game is on more than half the wave's tickets. | 0.5 | T2b/T3: no accuracy reason for game caps; CLA-340 concentration | existing + WARN |
| K10 | Ticket lint: record Π mid, Π ask and the ask/mid ratio, and report the fair multiple 1/Π mid beside the RFQ multiple | display | T3 | new (display) |

### 8.2 Dabble 16-leg slips

| ID | Rule | Threshold | Evidence |
|---|---|---|---|
| D1 | Exactly 16 legs. Never ship 15 or fewer. | 16 | Standing order; §5.1 defect |
| D2 | Rank on the tight Kalshi reference mid. Effective model weight ≤ 0.25. | — | CLA-688 W5 dose–response |
| D3 | 1 leg per player. Game cap = max(3, ⌈16 / games⌉). Flag `thin_slate` at ≤ 5 games. | adaptive | §5: 18/18 filled, Δ within noise |
| D4 | Every leg's reference mid ≥ 0.90; prefer ≥ 0.935 | 0.90 | §5: top 16 never below 0.905 |
| D5 | NHL legs only after goalie and injury reports (~2:30 PM PT). No NHL team cap. | — | Standing order; V7 |
| D6 | A leg with no tight Kalshi reference quote is `unreferenced`. Fill from referenced legs first. | width ≤ 0.05 | T1 |

### 8.3 Pre-bet audit and post-mortem additions

- **Pre-bet:** run `ticket_lint` (§9.4). BLOCK on K6, K8 or K9-dedupe. WARN on the K9 game share. Write `p_ticket_mid`, `p_ticket_ask` and `ask_over_mid` into the immutable receipt.
- **Post-mortem:** attribute each missed leg first to **admission class**, using the shadow row's `decision` and `placer_ask_admit`:
  - "admitted on ask only" (would have failed K3/K4);
  - "same-player stack";
  - "K8-exempt leg";
  - only then to news, steam or the model.

  CLA-688 showed that flags do not explain misses on gate-passed legs. Admission class is the first thing that does.

### 8.4 Worked examples

The numbers are illustrative but use the measured ratios. Stakes are in dollars.

**A. 17-leg 250x-ladder rung, $5 stake, floor 0.90.** Built from screen asks, the ticket wins 0.63× as often as its asks claim. Built from placement asks it wins 0.84×, and built under the gate 0.97× (T3). If the RFQ multiple were exactly fair to the claimed probability, expected value per $5 ticket would be:
- screen-priced: $5 × (0.63 − 1) = **−$1.83**;
- placement-ask: **−$0.82**;
- gate: **−$0.16**.

All three are before maker markup. On a 26-leg rung the same figures are −$2.57, −$1.03 and −$0.15.

**B. Leg decisions at placement, Blaine's floor 0.90.**

| Leg | Quote at re-read | Decision | Rule |
|---|---|---|---|
| NBA star rebounds YES, `*PROT` designated | 0.96 / 0.97, 4 min old | ADMIT, p_leg 0.965 | K4, K5 |
| NBA star points YES, `*PROT` designated | 0.95 / 0.96 | VETO | K5: mid 0.955 < 0.96 |
| NHL moneyline YES | 0.90 / 0.93 | ADMIT, p_leg 0.915 | width 3c |
| NHL game total NO Over 9.5, vetted | 0.91 / 0.97 | VETO | K3: width 6c (the placer's 8c rule would admit it at a 0.97 ask) |
| NFL game total NO Over 58.5, vetted | 0.93 / 0.95, quote 14 min old | REREAD | K2 |
| Same NBA star, assists YES `*PROT` | 0.97 / 0.98 | VETO | K3: 98c ask; K6: second leg on the same player |

**C. Shared-leg cap.** A leg with `model_p` 0.95 and ask 0.88 is exempt today and can go on all four rungs. Under K8 it goes on at most two. Evidence: such legs hit 0.858. Exposure on the leg falls from $20 to $10 at a $5 stake.

**D. Dabble 3-game slate (Dec 22 shape).** A fixed cap of 3 per game gives a 9-leg slip, which is invalid. D3 sets the cap to ⌈16/3⌉ = 6 per game. The result is 16 legs, lowest mid 0.94, Π mid 0.478, marked `thin_slate`. Blaine still places the slip himself.

**E. Booster vetting.** An extreme NBA Over 255.5 NO shows 0.97 ask and 0.89 bid on the screen. Its mid is 0.93 with an 8c width, so it waits for a re-read. If the re-read shows 0.94 / 0.96 (mid 0.95, width 2c) it is admitted with p_leg 0.95. If the mid has fallen below Blaine's floor, it is dropped. CLA-688 §3.2 found that dropped booster-class legs hit 7.6 pp below their screening ask.

## 9. Shadow output, prototype and promotion criteria

### 9.1 Leg schema `cla722.leg_rules.leg.v1`

```json
{"schema":"cla722.leg_rules.leg.v1","leg_id":"KXNHLGAME-26DEC29XXXYYY-XXX:yes","slate":"2026-12-29","sport":"nhl",
 "market_type":"moneyline","side":"yes","is_prot":false,"ask":0.93,"bid":0.90,"mid":0.915,"width":0.03,"quote_age_s":240,
 "floor_requested":0.90,"decision":"ADMIT","p_leg":0.915,"reasons":[],"placer_ask_admit":true,
 "model_edge_vs_ask":0.012,"legacy_shared_exempt":false,"action":"log_only","y":null,"graded_at":null}
```

### 9.2 Ticket schema `cla722.leg_rules.ticket.v1`

```json
{"schema":"cla722.leg_rules.ticket.v1","ticket_id":"shadow-2026-12-29-W1-r250","rung":250,"n_legs":17,
 "legs":["..."],"lint_status":"PASS","findings":[],"p_ticket_mid":0.0041,"p_ticket_ask":0.0052,"ask_over_mid":1.27,
 "fair_multiple_mid":244,"rfq_multiple":null,"would_place":false,"action":"log_only","y":null}
```

### 9.3 Dabble schema `cla722.leg_rules.dabble16.v1`

```json
{"schema":"cla722.leg_rules.dabble16.v1","slate":"2026-12-29","games":7,"game_cap":3,"thin_slate":false,
 "legs":["...16 leg_ids..."],"min_p":0.935,"exp_hits":15.3,"p_all16_indep":0.48,"action":"log_only","hits":null}
```

**Validator:**
- core six sports only;
- `action == "log_only"`;
- `decision ∈ {ADMIT, VETO, REREAD}`;
- `p_leg` is non-null if and only if `decision == "ADMIT"`;
- ADMIT implies width ≤ 0.05 and floor ≤ mid ≤ 0.98;
- a Dabble row has exactly 16 unique legs and unique players;
- no `sport == "ncaab"` leg on a ticket row.

### 9.4 Prototype

`CLA-722_scripts/leg_rules_722.py` is standard library only and was desk-checked, not executed. It provides `admit_kalshi_leg(leg, floor, now_ts)`, `ticket_lint(legs, wave_usage, wave_game_tickets, wave_n_tickets)`, `build_dabble16(pool, floor)` and `shadow_leg_row(...)`. Logger pseudocode:

```
on each prewarm build (15 min), pregame only:
    for leg in pool: append(shadow_leg_row(leg_with_fresh_quote, floor, now, slate))   # never alters the pool
    shadow wave: build rungs from ADMIT legs safest-first, K6/K8/K9 via ticket_lint -> append ticket rows (would_place=false)
    dabble: build_dabble16(referenced NBA/NHL/NFL/MLB legs) -> append; NHL legs only after 2:30 PM PT
nightly: grade settled rows; compute §9.5 statistics; never read Dec 27+ outcomes for research
```

### 9.5 Pre-registered promotion criteria (frozen now)

The window opens with slates logged after this report. The Dec 27+ research holdout stays sealed.

| ID | Population | Statistic | Pass bar for Blaine review |
|---|---|---|---|
| P722-K4 | Shadow tickets at k ≥ 17 | realised/claimed by policy, using the §4 estimator on each day's ADMIT pool | gate ratio within [0.85, 1.15] **and** place-ask ratio ≤ 0.90, in each of two consecutive 7-day windows, ≥ 10 slates |
| P722-K8 | Legs with `legacy_shared_exempt` | hit − ask, game-clustered | Keep K8 unless exempt legs beat their ask with t ≥ 3.0 on ≥ 300 legs / ≥ 100 games |
| P722-D3 | Dabble shadow slips | slips with exactly 16 legs | 100% (rule check). Hits ≥ Σ p − 2·SD over ≥ 20 slates (calibration) |
| P722-T2 | NHL teammate same-side pairs | ρ | Report only. Two independent passes agree (CLA-282, CLA-340, this one). No promotion is implied. |

Any rule that changes a leg's probability still needs a forward t ≥ 3.0 and Blaine's sign-off. None is proposed.

## 10. Impact on each objective

| Objective | Finding | Rule |
|---|---|---|
| Protected star floors | `*PROT` YES mid ≥ 0.96 holds (T1 29/29); the 0.94–0.96 band is not safe | K5 unchanged |
| Right-tail breakouts | No new test. Y688-1 and S688-2 stay shadow (CLA-688) | — |
| Tail-total / spread boosters | The ask over-claim on tickets is concentrated in team-level legs (T3 all vs props) | K7: re-read and floor on mid, width ≤ 5c |
| Dabble 16 accuracy | Caps are accuracy-neutral; the fixed cap of 3 breaks 16-leg slips on thin slates | D1–D6, adaptive cap |
| Combo multiplier efficiency | Ask-priced tickets realise 0.49–0.89× of their claim at 12–26 legs; gate 0.97–1.01× | K4, K10 (fair multiple 1/Π mid beside the RFQ) |
| Independence | Different players and different games are independent; same player and NHL teammates are not | K6; no game cap for accuracy |
| Exposure | The shared-leg exemption concentrates dollars on legs that hit below the ask | K8 |
| Pre-bet audit / post-mortem | Admission class is the first-order miss attribution | §8.3 |

## 11. Multiple-testing ledger (this pass)

| Test | Looks | Max \|z\| | Result |
|---|---:|---:|---|
| T1 band × class | 36 | 1.83 (excluding zero-miss cells) | Calibrated |
| T2 pair types | 16 | 8.8 and 6.4 (mechanical nesting of lines and rungs); 5.5 same-player different market (direction pre-stated by CLA-282); 3.1 NHL teammates (replication) | Rule K6 kept |
| T2b slate dependence | 8 | 2.2 (NHL within-game, replication) | No slate shock |
| T3 ticket replay (policy × floor × universe × dedupe × k) | 144 | — (descriptive; ratios with jackknife SE) | Supports K4 |
| T4/T4b/T4c Dabble | 20 | 1.2 | Construction rule only |
| T5 exemption bins | 23 | 2.31 (ask over-claim, e < −5c, expected) | Supports K8 |
| T6 rungs | 6 | 1.27 | Thin |
| **Total** | **≈ 250** | | **0 promotions** |

Running topic-A total: about 435 looks through CLA-688, plus about 250 here, for about 685 with 0 promotions.

## 12. Limitations [Maya]

- **No ticket-eligible protected legs in the panel.** The 96c+ standard-book band stands in for `*PROT` (CLA-303). Moneyline YES and NHL/NBA/NFL tail totals are not in the tracker. The T3 classes test the admission mechanism, not live ticket legs.
- **Tracker cadence is 91–137 minutes** (CLA-668), so the "placement" quote is the last tracker quote, not a 10-minute re-read. The real K2 re-read should do at least as well as the gate row here.
- **T3 measures before maker markup and uses random subsets**, not the safest-first wave. The closed-form estimator is exact for uniform subsets. Its jackknife SE is approximate.
- **The Dabble proxy uses Kalshi mids and outcomes.** Dabble's own lines and payouts are not on disk for this window.
- **NFL, NCAAF and MLB have no tracker rows**, so the rules for them are specification only.
- **The prototype is not executed.** The jq outputs are the reference.

## 13. Files (`research/claude_architect/reports/CLA-722_scripts/`)

| File | Content |
|---|---|
| `README.md` | Inputs, programs and output map; the W5 defect note |
| `lib.jq`, `t1_bands.jq`, `t2_pairs.jq`, `t2b_slate.jq`, `t3_tickets.jq`, `t4_dabble.jq`, `t5_edge.jq` | Verbatim inline program bodies |
| `t1_bands.json` | §2 |
| `t2_pair_dependence.json`, `t2b_slate_dependence.json` | §3 |
| `t3_ticket_replay.json` | §4 (all k ∈ {5, 8, 12, 17, 21, 26}) |
| `t4_dabble16_caps.json`, `t4b_dabble16_paired.json`, `t4c_dabble16_adaptive_cap.json` | §5 |
| `t5_shared_leg_edge_exemption.json` | §6 |
| `t6_rung_position.json` | §7 (ignore its `nr` field) |
| `leg_rules_722.py` | §9.4 prototype (not executed) |
