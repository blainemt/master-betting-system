# CLA-792 — Walk-Forward Validation: follow-through on CLA-747 (Cross-Sport Transfer of the Dec 26 discovery "Findings", pass 3)

Worker 6, Claude Architect. Written 2026-12-28 (analysis 11:15–11:30 AM PT). Research, spec and prototype only. I placed no bets, sent or accepted no RFQs, opened no SQLite database, changed no production code, restarted nothing and committed nothing. I read or printed no secrets. Every graded row is dated **Dec 26, 2026 or earlier**, and placed legs are filtered by **ticker date token**, so the Dec 27+ holdout stays sealed. Scripts, outputs and every jq program: `research/claude_architect/reports/CLA-792_scripts/`.

Scope is the six core sports. NCAAB is measured but stays off live tickets. NCAAF has nothing new to test (see §7).

---

## 0. Bottom line

CLA-747 proposed two shadow items (S747-1 shrunk class shift, S747-2 band-LTT leg-floor certifier) and one process lint (L747-3). Its tests used five date blocks on research rungs plus one Kalshi panel, and none of them scored the proposals against the **Kalshi mid** or against **placed ticket-legs**. Those are the tests its own promotion criteria require. This pass runs them on four data sets:

1. a 32,100-leg Kalshi tracker panel (Dec 3–26; date walk-forward);
2. 10,158 graded placed ticket-legs (Dec 1–26; 254 tickets);
3. a **season-forward** split on research rungs: MLB tested on 2024 and 2025, NFL on 2022–2026, NHL on 2024–2026, each trained only on earlier seasons;
4. a placebo arm.

| Item | CLA-747 status | CLA-792 walk-forward result | Verdict |
|---|---|---|---|
| **S747-1 on the Kalshi mid** | Proposed. Promotion needed a win over the mid | Null in all 16 sport × series × side cells. NBA Δ Brier −0.00e-3 (z −0.02), NCAAB +0.03 (z 0.48), NHL +0.10 (z 1.44). The unshrunk shift is worse in all three sports. The 0.90 gate is unchanged: NBA 3,108 legs at 93.5% vs mid-gate 3,112 at 93.5% | **REJECT** |
| **S747-1 on the ask** (Finding 1's "overconfident decision model") | Not tested | The shift removes almost none of the ask's excess: NBA shifted-ask is still +2.39e-3 Brier worse than the mid (z 2.91), NHL +7.56e-3 (z 2.68). Its 0.90 gate admits 3,412 NBA legs at 92.6% against the mid gate's 3,112 at 93.5% | **REJECT.** Use the mid, not a recalibrated ask |
| **S747-2 band-LTT veto (Kalshi)** | Proposed as a thin-cell veto. Promotion needed vetoed legs to hit below T at z ≤ −3 | Vetoed legs hit **above** T: 1,360 legs at 92.8% vs T 0.90 (z **+3.43**). At T 0.85: 3,263 legs at 89.5% (z +7.18). On placed legs, vetoed legs hit 94.0% (n 184). The veto discards good legs | **REJECT. Retire.** |
| **S747-1 on research booster rungs, season-forward** | Shadow | **MLB passes against raw**: −0.54e-3 pooled (z −8.19); 2024 z −8.29, 2025 z −4.17. YES-Over-low (TY) carries it (z −7.18). NFL pooled z −2.56 (fails 3.0). NHL NO Over 9.5 goals −0.30e-3 (z −3.26) | **KEEP AS SHADOW (S792-B)** for MLB TY and NHL NO Over 9.5. Not promotable: the baseline is our own line model, not a market |
| **L747-3 calibrator-selection lint** | Process | Unchanged. Also: the placebo the old criterion called for (shuffle y within game-date) cannot falsify a level shift (§5.3) | **KEEP, with a corrected placebo rule** |
| **Mid gate on placed legs** (CLA-747 "the mid stays the leg probability") | Asserted from tracker legs | Confirmed on **placed** legs. NBA `*PROT` YES at ask ≥ 0.90: mid ≥ 0.90 hit **90.4%** (n 571), mid < 0.90 hit **82.5%** (n 417); 7.9 pp gap, z 3.5, the same direction on 4 of 4 dates with both arms | **Existing rule, confirmed.** Formalized as shadow verdict S792-A |

**What this means for winning each leg.**
- **Protected star floors.** The ask does not tell you whether a `*PROT` YES floor is a 90% leg. The mid does. 42% of placed NBA `*PROT` YES legs at ask ≥ 0.90 (417 of 988 joined) had a pre-tip mid below 0.90, and they hit 82.5%. Swapping each one for a mid ≥ 0.90 leg raises that leg's hit/ask ratio from 0.901 to 0.960. Because a ticket's expected value is the product of those ratios, each swap adds about **+6.5% to ticket expected value**.
- **NO ceilings.** NBA player NO at ask ≥ 0.90 hit 92.9% when mid ≥ 0.90 (n 779) and 89.5% when the mid was lower (n 277). The mid split is smaller here (+1.9% EV per swap).
- **Tail-total boosters.** Placed NBA/NHL total and spread NO legs at ask ≥ 0.90 hit 158 of 161 (98.1% vs a mean ask of about 92.4%). They are nested rungs in only 43 games, though, and **40 of 43 games** had no booster miss (93.0%). There is no game-level evidence of edge yet. On the research side, the NHL **NO Over 9.5 goals** rung is understated by a line-blind Poisson (claimed 90.3%, hit 92.7%, 3,223 games over three seasons). For MLB, **YES Over low** stays the safer tail booster: 2,258 raw 90%+ rungs hit 96.2% against a claimed 91.4%. MLB **NO Over high** is the trap: 3,993 raw 90%+ rungs hit **90.0%** against 92.1% claimed.
- **Dabble.** No new graded Dabble data exists after Dec 7, and none of the S747 items apply to Dabble prices. Slips stay at exactly 16 legs (§7).

**Nothing is promoted.** Two items are retired. One rule is re-confirmed. One shadow (S792-B) carries forward with a market-anchored promotion test pre-registered for the 2027 MLB season and January NHL.

---

## 1. Inputs and method

| Input | Rows used | Dates | Use |
|---|---:|---|---|
| `CLA-781_scripts/g781.jsonl` | 32,100 legs (NBA 15,095; NCAAB 14,605; NHL 2,400) | Dec 3–26 | Kalshi last pre-tip ask `a1`, mid `m`, outcome `y` |
| `loss_autopsy/legs_all.jsonl` | 10,158 graded legs on 254 tickets (9,790 with an ask) | Dec 1–26 | Placed ticket-legs. Joined to `g781` by ticker + side, with `PROT` stripped from the series (the `*PROT` mid equals the standard mid, per CLA-303) |
| `CLA-747_scripts/L_mlb/L_nfl/L_nhl.jsonl` | 69,524 / 97,972 / 38,841 rungs | MLB 2023–25, NFL 1999–2026, NHL 2023–26 | Ex-ante line-model rung probability `pm` and outcomes |

- **Tools.** `python3` needs approval in this runner, so every number comes from inline `jq` (programs in `CLA-792_scripts/README.md`). `cla792_shadow.py` is an **unexecuted** prototype with a `--selftest`.
- **Kalshi walk-forward.** Cells are sport × series × side (16 cells). Test days start at a cell's 6th date. Training is every earlier date in that cell. Shift: 8 Newton steps on an intercept offset to logit(mid), fitted on training legs with mid ≥ 0.85 (needs 50). Shrunk: `pss = sigmoid(logit(mid) + δ·n/(n+2000))`. n0 = 2000 is CLA-747's pre-fixed value; I did not tune it.
- **Band-LTT walk-forward.** This is CLA-747's S747-2 exactly: 2-pp bands from 0.98 down to 0.80, n = distinct games, one-sided Wilson 95%, skip bands under 30 games, stop at the first failure. τ is the lowest certified band. Each test leg is labelled `cert` (τ exists), `fail` (the first band with ≥ 30 games failed) or `thin` (no band with ≥ 30 games).
- **Season-forward research split.** For each sport × class, the shift is fitted on all earlier seasons' rungs with pm ≥ 0.85 (needs 500) and scored on the next season. This is stricter than CLA-747's within-season date blocks.
- **Errors.** Brier differences are paired and clustered by game (research and tracker). Placed-leg rates are leg-level binomial. Per-date splits are shown where clustering matters.

---

## 2. S747-1 against the Kalshi mid (walk-forward, test legs with mid ≥ 0.85)

### 2.1 By sport (Δ Brier in 1e-3 against the mid; game-clustered z; negative = better)

| Sport | Test legs | Games | Dates | Hit | Mean mid | Mid Brier | Mean shrunk δ | **Shrunk shift** | Unshrunk shift | Placebo (rotated y) |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---|
| NBA | 5,728 | 99 | 13 | 91.1 | 90.5 | 0.0803 | +0.018 | **−0.00 (−0.02)** | +0.17 (1.56) | −0.01 (−0.41) |
| NCAAB | 6,308 | 532 | 15 | 92.6 | 92.4 | 0.0666 | +0.003 | **+0.03 (0.48)** | +0.17 (0.73) | +0.03 (0.72) |
| NHL (points NO) | 706 | 71 | 10 | 91.9 | 89.9 | 0.0740 | −0.023 | **+0.10 (1.44)** | +0.60 (1.50) | +0.10 (1.54) |

### 2.2 The 0.90 gate (test legs: count, hit %, claimed %)

| Sport | Mid ≥ 0.90 | Shrunk ≥ 0.90 | Unshrunk ≥ 0.90 |
|---|---|---|---|
| NBA | 3,112 : 93.5 / 93.2 | 3,108 : 93.5 / 93.3 | 3,662 : 92.9 / 93.4 |
| NCAAB | 4,536 : 94.5 / 94.3 | 4,436 : 94.7 / 94.4 | 4,462 : 94.4 / 94.8 |
| NHL points NO | 349 : 94.6 / 92.3 | 330 : 94.5 / 92.3 | 254 : 95.7 / 92.3 |

### 2.3 Cells that matter for tickets

| Cell | Legs | Hit / mid | Shrunk Δ (z) | Mid ≥ 0.90 : hit / mid |
|---|---:|---|---|---|
| NBA points YES (`*PROT` points floor twin) | 323 | 88.9 / 89.0 | +0.02 (0.32) | 123 : **89.4 / 91.7** |
| NBA rebounds YES | 678 | 89.8 / 89.8 | +0.04 (0.73) | 316 : 93.4 / 92.4 |
| NBA threes YES | 322 | 91.0 / 89.1 | −0.10 (−0.90) | 126 : 90.5 / 91.7 |
| NBA assists YES | 402 | 91.0 / 90.8 | +0.02 (0.77) | 232 : 92.7 / 93.3 |
| NBA points NO (ceiling) | 1,008 | 90.6 / 90.6 | +0.01 (1.19) | 560 : 93.0 / 93.1 |
| NBA rebounds NO | 985 | 91.3 / 91.0 | +0.04 (0.84) | 572 : 94.1 / 93.5 |
| NBA threes NO | 1,151 | 92.1 / 90.8 | −0.05 (−0.74) | 665 : 94.7 / 93.3 |
| NCAAB total NO (research only) | 1,485 | 91.0 / 90.7 | +0.06 (0.49) | 847 : 92.7 / 93.0 |
| NHL points NO | 706 | 91.9 / 89.9 | +0.10 (1.44) | 349 : 94.6 / 92.3 |

**Reading.**
- The mid is calibrated at the class level, so the walk-forward δ is about 0 (mean shrunk offset ≤ 0.04 logit in every cell). The shrunk shift neither helps nor hurts.
- The unshrunk shift hurts in all three sports (z 0.7–1.6, same sign). This repeats CLA-747's one-season warning, now measured against the mid.
- The placebo arm (outcomes rotated across legs within date × cell × 5-pp mid band) gives the same near-zero Δ as the real arm. There is nothing to find.
- **NBA points YES at mid ≥ 0.90 hits 89.4% against a 91.7% mid** (n 123). This is the one family where even the mid gate falls short of the floor. It matches the standing `*PROT` YES ≥ 96¢ rule. No class shift fixes it, because the class-level offset is about 0.
- NHL points NO runs about 2 pp above the mid (91.9% vs 89.9%). That is CLA-544/545/747's known effect. The walk-forward offset learned on early dates was **negative** (−0.023), so a learned shift would have pushed the wrong way on later dates. The effect is not stable enough to model as an offset.

**Verdict S747-1 on Kalshi: REJECT.** It fails promotion criterion 2 ("beat the Kalshi mid at t ≥ 3") with |z| ≤ 1.44 in every sport.

---

## 3. Finding 1 on the actual "decision model": shifting the ask

Finding 1 (Zajac-Dyrek) says a prior shift fixes an overconfident decision model. On Kalshi, the overconfident forecast is the **ask**. So I fitted the same walk-forward shift to logit(ask), on test legs with ask ≥ 0.85.

| Sport | Legs | Hit | Ask | Mid | Ask vs mid | Shrunk-ask vs ask | **Shrunk-ask vs mid** | Unshrunk-ask vs mid |
|---|---:|---:|---:|---:|---|---|---|---|
| NBA | 6,353 | 89.8 | 90.9 | 89.6 | +2.41 (2.93) | −0.03 (−0.96) | **+2.39 (2.91)** | +2.65 (3.17) |
| NCAAB | 6,838 | 92.0 | 93.5 | 91.5 | −0.07 (−0.16) | −0.10 (−1.00) | −0.16 (−0.43) | +0.01 (0.01) |
| NHL | 805 | 89.4 | 90.5 | 88.2 | +7.44 (2.64) | +0.12 (0.92) | **+7.56 (2.68)** | +8.18 (2.86) |

| Sport | Ask ≥ 0.90 : hit / ask | Shrunk-ask ≥ 0.90 : hit / claimed | Unshrunk-ask ≥ 0.90 | **Mid ≥ 0.90** |
|---|---|---|---|---|
| NBA | 3,839 : 92.2 / 93.4 | 3,412 : 92.6 / 93.7 | 3,152 : 92.5 / 93.6 | **3,112 : 93.5 / 93.2** |
| NCAAB | 5,365 : 93.8 / 95.3 | 4,881 : 94.3 / 95.3 | 4,457 : 94.6 / 95.4 | 4,536 : 94.5 / 94.3 |
| NHL | 477 : 91.0 / 92.9 | 391 : 90.8 / 93.2 | 277 : 90.3 / 93.3 | **349 : 94.6 / 92.3** |

**Reading.**
- The ask's error is not a class-level offset. It is the half-spread, which varies leg by leg with quote width.
- An intercept shift learns δ ≈ −0.03 to −0.10 logit and recovers at most 0.10e-3 of a 2.4e-3 (NBA) or 7.4e-3 (NHL) gap.
- The shifted ask's 0.90 gate is still about 1 pp worse than the mid gate in NBA and 3.8 pp worse in NHL.
- This closes Finding 1 for Kalshi: **replace the ask with the mid; do not recalibrate the ask.**

---

## 4. S747-2 band-LTT veto, walk-forward on Kalshi and on placed legs

### 4.1 Tracker panel (legs passing the mid gate `mid ≥ T`, split by LTT outcome)

| Sport | T | Mid-gate legs : hit / mid | Admit (cert, mid ≥ τ) | **Veto (cert, mid < τ)** | Fail (first band failed) | Thin (no band ≥ 30 games) |
|---|---|---|---|---|---|---|
| NBA | 0.85 | 5,728 : 91.1 / 90.5 | 1,162 : 93.9 / 94.0 | **1,854 : 90.0 / 88.8** (zT +6.06) | 1,519 : 90.5 / 90.1 | 1,193 : 90.9 / 90.4 |
| NBA | 0.90 | 3,112 : 93.5 / 93.2 | 101 : 97.0 / 96.0 | **220 : 94.5 / 92.6** (zT +2.25) | 2,173 : 93.5 / 93.1 | 618 : 92.4 / 93.2 |
| NCAAB | 0.85 | 6,308 : 92.6 / 92.4 | 3,837 : 94.6 / 94.3 | **1,409 : 88.8 / 88.1** (zT +3.98) | 920 : 89.5 / 91.0 | 142 : 98.6 / 94.0 |
| NCAAB | 0.90 | 4,536 : 94.5 / 94.3 | 2,038 : 96.9 / 96.3 | **1,140 : 92.5 / 92.2** (zT +2.76) | 1,242 : 92.2 / 92.9 | 116 : 99.1 / 95.3 |
| NHL | 0.85 / 0.90 | 706 / 349 | 0 | 0 | all (91.9 / 94.6) | 0 |
| **All** | **0.85** | 12,742 : 91.9 / 91.4 | 4,999 : 94.4 / 94.2 | **3,263 : 89.5 / 88.5** (zT **+7.18**) | 3,145 : 90.5 / 90.3 | 1,335 : 91.7 / 90.8 |
| **All** | **0.90** | 7,997 : 94.1 / 93.8 | 2,139 : 96.9 / 96.3 | **1,360 : 92.8 / 92.3** (zT **+3.43**) | 3,764 : 93.2 / 93.0 | 734 : 93.5 / 93.5 |

`zT` = (hit − T) / √(T(1−T)/n). Promotion criterion 3 needed zT ≤ −3 on ≥ 150 vetoed legs.

### 4.2 Placed legs at mid ≥ 0.90 with an LTT label

| Set | Gate | Admit | Veto (cert) | Fail |
|---|---|---|---|---|
| All placed | 1,872 : 91.1 / mid 91.9 | 231 : 91.3 | **184 : 94.0** | 1,457 : 90.7 |
| `*PROT` YES only | 592 : 90.0 / mid 92.0 | 14 : 100 | 17 : 82.4 | 561 : 90.0 |

**Reading.**
- Vetoed legs hit at their mid (zM within ±1.8 in every row) and above T. The certifier is not finding bad legs. It is finding legs whose band has too few games to clear a Wilson bound.
- At T 0.90, a band needs about a 96% observed hit rate over 30–100 games to certify, so three weeks of data cannot certify anything but the top bands.
- The "fail" class (47% of mid-gate legs at T 0.90) hits exactly like the gate.
- The only apparent sorting is that "admit" legs hit more (96.9%). They also have higher mids (96.3%), so that is the mid's sorting, not LTT's.

**Verdict S747-2: REJECT and retire it from the shadow list.** It fails criterion 3 in the wrong direction (z +3.43 and +7.18 against a required −3). Band-LTT stays useful only as an offline report on research rung tables (CLA-747 §4.1), never as a leg veto.

---

## 5. S747-1 on research booster rungs, season-forward

### 5.1 MLB (train on earlier seasons only; test legs pm ≥ 0.85)

| Test | Class | Legs | Games | Hit | Mean pm | δ (logit) | **Δ shrunk (z)** | Raw ≥ 0.90 : hit / claimed | Shrunk ≥ 0.90 : hit / claimed |
|---|---|---:|---:|---:|---:|---:|---|---|---|
| 2024 | all | 15,418 | 2,344 | 90.4 | 89.0 | — | **−0.54 (−8.29)** | 5,983 : 92.2 / 91.3 | 6,934 : 92.6 / 91.5 |
| 2025 | all | 10,798 | 1,649 | 90.4 | 89.2 | — | **−0.55 (−4.17)** | 4,202 : 92.1 / 91.4 | 5,851 : 92.0 / 92.1 |
| 2024 | TY (YES Over low) | 3,698 | 2,344 | 94.7 | 89.3 | +0.429 | −1.71 (−9.67) | 1,354 : 96.8 / 91.3 | 2,344 : 96.0 / 92.2 |
| 2025 | TY | 2,553 | 1,649 | 93.1 | 89.4 | +0.628 | −1.30 (−2.82) | 904 : 95.4 / 91.4 | 2,553 : 93.1 / 93.1 |
| 2024 | TN (NO Over high) | 4,688 | 2,344 | 88.5 | 90.1 | −0.212 | −0.22 (−1.50) | 2,344 : **90.1 / 92.0** | 2,246 : 90.2 / 91.1 |
| 2025 | TN | 3,298 | 1,649 | 88.2 | 90.2 | −0.183 | −0.34 (−1.62) | 1,649 : **89.7 / 92.2** | 1,649 : 89.7 / 91.1 |
| 2024 / 2025 | FA (fav wins by k+) | 4,688 / 3,298 | | 89.6 / 90.6 | 88.2 / 88.5 | +0.13 / +0.14 | −0.16 (−1.78) / −0.35 (−2.40) | | |
| pooled | all | 26,216 | 3,993 | 90.4 | 89.1 | — | **−0.54 (−8.19)** | 10,185 : 92.2 / 91.3 | 12,785 : 92.4 / 91.7 |
| pooled | TY | 6,251 | 3,993 | 94.0 | 89.3 | — | **−1.54 (−7.18)** | 2,258 : 96.2 / 91.4 | 4,897 : 94.5 / 92.7 |
| pooled | TN | 7,986 | 3,993 | 88.4 | 90.1 | — | −0.27 (−2.21) | 3,993 : **90.0 / 92.1** | 3,895 : 90.0 / 91.1 |

### 5.2 NFL and NHL (pooled over test seasons; per-season rows are in the README outputs)

| Sport (tests) | Class | Legs | Games | Hit | pm | **Δ shrunk (z)** | Raw ≥ 0.90 : hit / claimed | Shrunk ≥ 0.90 |
|---|---|---:|---:|---:|---:|---|---|---|
| NFL 2022–26 | all | 12,824 | 1,367 | 90.5 | 89.7 | −0.17 (−2.56) | 5,369 : 93.1 / 93.0 | 7,157 : 92.8 / 92.9 |
| NFL | TY (YES Over low) | 2,336 | 1,367 | 91.0 | 87.7 | −0.68 (−3.16) | 0 | 1,088 : 92.5 / 90.8 |
| NFL | TN (NO Over high) | 4,101 | 1,367 | 88.8 | 89.8 | −0.00 (−0.00) | 1,765 : **92.1 / 93.3** | unchanged |
| NFL | DN (dog margin NO) | 2,286 | 1,367 | 92.9 | 90.7 | −0.35 (−2.44) | 1,142 : 95.4 / 93.4 | 1,570 : 94.1 / 93.1 |
| NFL | FN (fav covers +k NO) | 4,101 | 1,367 | 90.6 | 90.2 | +0.04 (0.26) | 2,462 : 92.6 / 92.7 | 2,734 : 92.6 / 93.3 |
| NHL 2024–26 | all | 28,129 | 3,223 | 92.7 | 91.8 | 2024 −0.01 (−0.26); 2025 −0.03 (−0.55); 2026 −0.15 (−1.83) | | |
| NHL | TA (NO Over k.5) | 6,446 | 3,223 | 94.0 | 92.6 | −0.13 (−2.01) | 6,160 : 94.1 / 92.8 | 6,402 : 94.0 / 93.3 |
| NHL | **TA k = 9 (NO Over 9.5 goals)** | 3,223 | 3,223 | **92.7** | **90.3** | **−0.30 (−3.26)** | 2,937 : 92.9 / 90.4 | 3,179 : 92.7 / 91.2 |
| NHL | TA k = 10 (NO Over 10.5) | 3,223 | 3,223 | 95.3 | 95.0 | +0.04 (0.89) | 3,223 : 95.3 / 95.0 | |
| NHL | AN (NO away wins by k+) | 8,791 | 3,223 | 91.6 | 91.9 | **+0.13 (2.44)** worse | | |

**Reading.**
- **MLB holds across seasons.** The 2024 and 2025 tests both pass z ≥ 3 against raw, with the same sign and size (−0.54/−0.55e-3). The gain comes from **TY**: YES Over low is underpriced by the Normal line model by 4–5 pp at 90%+. MLB run totals are right-skewed, so the low tail is thinner than a Normal says. That is the mirror of the **TN trap**: MLB NO Over high at raw 90%+ hits 90.0% against 92.1% claimed (3,993 rungs). The shift trims the claim to 91.1%, but the hit rate stays at the floor.
- **For a 0.90 floor, MLB NO Over high is not a 90%+ leg under this model in either season.**
- **NFL fails the bar** (pooled z −2.56). NFL TN at 90%+ is overstated by about 1.2 pp and the shift does nothing for it (δ ≈ 0). This is a shape problem, not a level problem.
- **NHL**: only NO Over 9.5 goals clears |z| 3. A line-blind Poisson understates it by 2.4 pp. The shift's one harmful class is NHL AN (z +2.44), so a sport-wide shift would be wrong.

### 5.3 Placebo arm, and why the CLA-747 placebo rule must change

Outcomes were rotated across games within date × class × rung (4,474 of 26,216 labels moved). Rotation keeps each rung's daily hit count, so a level shift scores the **same** on placebo labels: MLB pooled −0.54e-3 (z −8.67), TY −1.58 (z −7.99).

A level shift uses no game-level information, so shuffling within a game-date cannot falsify it. CLA-747's criterion 4 placebo ("|t| < 2 after shuffling y within game-date") is the wrong control for S747-1. The right falsification tests are:
- **(a)** the season-forward split above, which passed for MLB;
- **(b)** a **class-swap placebo**: apply another class's δ (for example TN's −0.2 to TY), which must lose;
- **(c)** the real test, a market baseline.

L747-3 is amended accordingly (§8).

---

## 6. Placed ticket-legs (Dec 1–26): where the mid separates winners

### 6.1 By class (graded legs with an ask; mid = last pre-tip tracker mid where joined)

| Class \| sport | Legs | Hit / ask | Ask ≥ 0.90 : hit / ask | **Ask ≥ 0.90 and mid ≥ 0.90** | **Ask ≥ 0.90 and mid < 0.90** | Joined | Ask vs mid Brier (z) |
|---|---:|---|---|---|---|---:|---|
| `*PROT` YES \| NBA | 1,908 | 86.2 / 90.5 | 1,213 : 88.8 / 93.6 | **571 : 90.4** (ask 94.2, mid 92.0) | **417 : 82.5** (ask 91.6, mid 87.9) | 1,582 | +0.65 (1.01) |
| `*PROT` YES \| NFL | 168 | 72.6 / 88.4 | 76 : **80.3** / 92.9 | no tracker mid | | 0 | |
| Player NO \| NBA (ceilings) | 2,823 | 88.0 / 88.4 | 1,419 : 92.6 / 92.8 | 779 : 92.9 (mid 92.0) | 277 : 89.5 (mid 88.1) | 2,222 | +0.01 (0.02) |
| Player NO \| NHL | 1,610 | 86.4 / 86.5 | 635 : 91.3 / 92.5 | 51 : 98.0 | 53 : 92.5 | 711 | −0.74 (−2.97), ask better |
| Player NO \| NFL | 250 | 88.8 / 87.2 | 111 : 94.6 / 92.1 | no tracker mid | | 0 | |
| Player YES, not `*PROT` \| NBA | 1,118 | 81.2 / 84.7 | 414 : 91.1 / 92.2 | 233 : 91.8 | 87 : 87.4 | 818 | +0.50 (0.72) |
| Game line NO \| NBA | 264 | 91.7 / 87.4 | 78 : **98.7** / 92.2 | no tracker mid | | 0 | |
| Game line NO \| NHL | 178 | 84.8 / 86.0 | 86 : **97.7** / 92.5 | no tracker mid | | 0 | |
| Game line NO \| NCAAB (excluded) | 659 | 86.6 / 88.4 | 363 : 89.8 / 92.3 | 231 : 93.1 | 91 : **76.9** | 548 | −1.15 (−1.13) |
| Game line YES \| NCAAB (excluded) | 514 | 79.4 / 83.7 | 176 : 86.9 / 92.6 | 107 : **81.3** (mid 91.9) | 23 : 100 | 408 | +0.96 (1.45) |

### 6.2 `*PROT` YES mid split by date (NBA, ask ≥ 0.90; hits/legs)

| Date | Mid ≥ 0.90 | Mid < 0.90 | Gap (pp) |
|---|---|---|---:|
| Dec 21 | 157/175 = 89.7% | 141/173 = 81.5% | +8.2 |
| Dec 22 | 6/6 | 6/6 | 0 |
| Dec 23 | 61/66 = 92.4% | 43/52 = 82.7% | +9.7 |
| Dec 25 | 22/26 = 84.6% | 19/29 = 65.5% | +19.1 |
| Dec 26 | 270/298 = 90.6% | 135/157 = 86.0% | +4.6 |
| **Total** | **516/571 = 90.4%** | **344/417 = 82.5%** | **+7.9 (z 3.5)** |

### 6.3 Tail-total and spread NO boosters (NBA + NHL, ask ≥ 0.90, placed)

| Market \| timing | Legs | Hits | Mean ask | Games |
|---|---:|---:|---:|---:|
| NBA total NO \| pregame | 28 | 28 | 92.4 | 12 |
| NBA spread NO \| pregame | 27 | 27 | 92.0 | 11 |
| NBA team total NO \| pregame | 14 | 14 | 92.0 | 4 |
| NHL total NO \| pregame | 41 | 41 | 91.8 | 11 |
| NHL spread NO \| pregame | 17 | 16 | 91.4 | 5 |
| NHL team total NO \| pregame | 1 | 1 | 94.0 | 1 |
| Live (all markets) | 33 | 31 | 93.7 | ≤ 22 |
| **All** | **161** | **158** | ≈ 92.4 | **43 games, 39 tickets** |

The three misses were NHL total 8 (live), NHL VAN −3 spread (pregame) and NBA DEN 1H −11 (live). By game, 40 of 43 games (93.0%) had no booster miss.

### 6.4 Ticket level

| Tickets by number of legs with ask ≥ 0.90 but mid < 0.90 | Tickets | Won | Mean legs | Misses per ticket |
|---|---:|---:|---:|---:|
| 0 | 100 | 3 | 24.8 | 5.05 |
| 1 | 26 | 2 | 41.8 | 5.12 |
| 2+ | 128 | 1 | 48.6 | 5.92 |
| Any `*PROT` YES leg with mid < 0.90 | 76 | 1 | | 6.70 |
| No such leg | 178 | 5 | | 4.98 |

On the 86 tickets with every leg joined, 2 won against 2.70 expected from the product of mids and 3.01 from the product of asks.

**Reading.**
- On placed legs, **the mid is the selector that matters**. In every class with a tracker join except NCAAB game-line YES (23 legs, 23 hits), legs that pass the ask but fail the mid hit 3.4–16.2 pp below legs that pass both. The largest gap is the `*PROT` YES floor (7.9 pp, 4 of 4 informative dates). The cause is the existing "*PROT YES needs a 96¢+ quote" finding: sub-0.90-mid `*PROT` legs had a mean ask of 91.6¢.
- **Combo multiplier efficiency.** Leg hit/ask was 0.901 for `*PROT` YES legs with a sub-0.90 mid and 0.960 with mid ≥ 0.90. A Kalshi parlay's expected value is the product of leg hit/ask ratios, so each swap is worth about **+6.5% of ticket EV**. For NBA NO ceilings the swap is worth +1.9% (0.984 → 1.002); for unprotected NBA YES, +3.9% (0.957 → 0.995).
- Ticket-level win counts (6 of 254) cannot measure this. Tickets with 2+ sub-mid legs are twice as long, so the split is confounded by size. Report it as consistent, not as evidence.
- NHL player NO is the one class where the placement-time ask beat the last pre-tip mid on Brier (z −2.97, 711 joined legs). This fits the known NHL points NO under-pricing at the mid. Do not apply a mid gate to NHL player NO until the placement-time mid is joined (the CLA-638 quote path).
- **NFL `*PROT` YES hit 72.6%** (80.3% at ask ≥ 0.90, n 76) with no tracker mid to screen them. This is the largest uncovered leak in the placed book and the strongest case for adding NFL series to the tracker.

---

## 7. Per-sport and per-format consequences

| Lane | What changes | Evidence |
|---|---|---|
| **NBA `*PROT` floors** | Unchanged rule, now measured on placed legs: require pre-tip **mid ≥ the floor** as well as the 96¢ `*PROT` ask floor | §6.1–6.2: 90.4% vs 82.5% |
| **NBA NO ceilings** | Mid gate adds +3.4 pp. Keep "switch player rather than drop to a tighter rung" when the safer rung is capped | §6.1 |
| **NHL points NO** | No mid gate yet (ask beat the stale mid). Keep CLA-747's +2.8 pp note as context only | §2.3, §6.1 |
| **NHL NO Over 9.5 goals booster** | S792-B shadow: line-blind Poisson understates by 2.4 pp over three seasons (z −3.26). Placed NHL total NO pregame went 41/41 in 11 games | §5.2, §6.3 |
| **NFL** | No class shift (pooled z −2.56). Tracker coverage of NFL `*PROT` series is the gap | §5.2, §6.1 |
| **MLB (2027)** | S792-B: TY YES Over low is the safer tail booster. **Avoid NO Over high at a "90%" model value** (hits 90.0%) | §5.1 |
| **NCAAB** | Research only. Mid-gate split is the largest of all (game line NO 93.1% vs 76.9%), but NCAAB stays off live tickets | §6.1 |
| **NCAAF** | Nothing new on disk since CLA-747 (311 games, 0 tight Kalshi legs, 49 placed legs). Keep raw + abstain | — |
| **Dabble (16 legs)** | No graded Dabble legs after Dec 7 on disk; S747/S792 items do not apply to Dabble prices. Proposal for later: where a Dabble leg has a Kalshi twin, screen it with the twin's mid ≥ 0.90 (untested, n = 0). Slips stay at exactly 16 legs | — |

---

## 8. Shadow items, schema and promotion criteria

### Retired
- **S747-2** band-LTT veto (§4).
- **S747-1 on Kalshi mids and asks** (§2–3).

### S792-A: mid-side verdict (existing rule as an audit shadow)

```
inputs per candidate Kalshi leg at build time t (t < start):
  ask(t), mid(t) = (bid + ask)/2 from the tracker or the placer's own quote, series, side, sport
verdict = BLOCK if any of:
  sport == NCAAB                                    (standing exclusion)
  side == yes and player prop and series not *PROT  (standing *PROT rule)
  *PROT YES and ask < 0.96                          (standing 96¢ rule)
  mid is null                                       (NO_MID; report, do not guess)
  mid < floor                                       (floor = Blaine's requested probability floor)
reason ASK_PASSES_MID_FAILS logged whenever ask ≥ floor > mid
exception: NHL player NO uses the placement-time mid only; the pre-tip tracker mid is not valid for it
```

Prototype: `CLA-792_scripts/cla792_shadow.py::mid_verdict` (unexecuted).

### S792-B: season-forward shrunk class shift for research booster rungs

```
for sport s in {MLB, NHL}, class c in {MLB TY, NHL TA k=9}:
  train = all graded rungs of (s, c) from seasons < current season, pm ≥ 0.85, n ≥ 500
  δ    = argmin_δ Σ logloss(sigmoid(logit(pm) + δ), y)     (8 Newton steps)
  pss  = sigmoid(logit(clip(pm, 0.005, 0.995)) + δ · n / (n + 2000))
excluded: MLB TN (shape error, not level), NHL AN (shift harmful), NFL (fails z 3)
use: shadow only; compared to the Kalshi mid of the matching alt-total rung when one exists
```

### Shadow output schema (`CLA-792_scripts/shadow_s792.jsonl`, one row per candidate leg or rung)

| Field | Type | Meaning |
|---|---|---|
| `asof_utc` | string | Scoring time; must be before start |
| `slate` | string | `YYYY-MM-DD` |
| `sport` | enum | NBA / NFL / NHL / NCAAB / NCAAF / MLB |
| `ticker` or `rung_id` | string | Kalshi ticker, or `sport:game:class:k` |
| `side` | enum | yes / no |
| `cls` | string | PROT_YES, PLAYER_NO, PLAYER_YES_UNPROT, GAMELINE_NO/YES, or research class TY/TA |
| `ask`, `mid` | float/null | At `asof_utc` |
| `floor` | float | Blaine's requested floor for this build |
| `s792_verdict`, `s792_reasons` | enum, list | S792-A |
| `x_raw`, `delta`, `n_train`, `x_shrunk` | float, float, int, float | S792-B (research rungs only) |
| `prot_required` | bool | true for every YES player prop |
| `ncaab_excluded` | bool | true for NCAAB |
| `y` | int/null | Filled after grading; stays null for any leg dated Dec 27, 2026 or later until the holdout is released |

### Promotion criteria (all required, then Blaine's sign-off)

1. **S792-A** is an existing rule, so there is nothing to promote. It is an audit metric. Over ≥ 300 forward placed legs from Jan 2027, report hit rate for `ASK_PASSES_MID_FAILS` vs PASS legs. Flag the build if the gap falls below 3 pp with a one-sided 95% bound.
2. **S792-B** must beat the **Kalshi mid** of the same rung (MLB 2027 alt totals; NHL totals from January) on paired Brier. The bar is game-clustered t ≥ 3.0 over ≥ 300 legs, ≥ 100 games and ≥ 10 dates, with a shifted ≥ 0.90 hit rate not below the mid ≥ 0.90 hit rate (one-sided 95%). Beating raw `pm` (done here for MLB) is necessary, not sufficient.
3. **Placebo (amended L747-3).** For level shifts, the control is (a) a season- or month-forward split and (b) a class-swap placebo that must lose at z ≥ 2. Within-date y shuffles are not a valid control for a level shift.
4. **Multiple-testing ledger.** This pass made about 270 looks: Kalshi shift 16 cells × 3 arms + 3 sports × 5 ask contrasts; LTT 4 sets × 2 targets × 4 labels; placed legs 12 class cells × 5 + 8 veto cells + 5 date rows + 12 booster rows + 3 ticket rows; season-forward MLB 10 + NFL 25 + NHL 9 cells × 2 arms; placebo 5. With CLA-747's ~150, that is about 420 cumulative. A Bonferroni two-sided 5% bar at 420 looks is |z| ≈ 3.9. Survivors: MLB 2024 (8.3), MLB 2025 (4.2), MLB TY pooled (7.2). Not surviving: NHL NO Over 9.5 (3.3), the PROT mid split (3.5). The latter is a confirmation of a pre-existing rule, not a discovery.
5. **Ticket rules untouched.** Protected Picks on every Kalshi ticket, `*PROT` on every YES player prop, NCAAB off live tickets, Dabble exactly 16 legs, switch player rather than tighten a capped ceiling rung, stakes in dollars set by Blaine.

---

## 9. Caveats (Maya's list)

- **Mid timing.** The tracker mid is the last pre-tip quote. Placement-time asks can be hours earlier, and live placements (831 legs with a negative lead) are compared with a pre-tip mid. The NHL player NO result shows this can mislead. The `*PROT` and NBA NO splits are mostly pregame (lead > 0 on 6,410 of 7,254 timed legs).
- **Join coverage.** 6,289 of 9,790 placed legs (64%) join a tracker mid. NFL, NBA/NHL game lines and most NHL props have none.
- **Selection.** Placed legs were chosen by the bot's own filters, so their hit rates are conditional on that selection. The booster 158/161 is a selected set in 43 games, and the game-level rate (93.0%) shows no edge.
- **Research baseline.** `pm` is our own Normal/Poisson line model, not a sportsbook alt price. Books likely price MLB run skew. S792-B shows only that our model needs the shift.
- **Three weeks of Kalshi data.** NBA test folds cover 13 dates. The rejections in §2–4 are null-against-mid results, not proofs that no offset exists.
- **Prototype.** `cla792_shadow.py` was not executed; every number above comes from the jq programs in the README.

## 10. Files

- `CLA-792_scripts/P1_mid.jsonl`, `P1_ask.jsonl`: Kalshi walk-forward shift test legs.
- `CLA-792_scripts/P2_ltt.jsonl`: Kalshi walk-forward band-LTT labels.
- `CLA-792_scripts/P4_placed.jsonl`: placed graded legs joined to the tracker mid and LTT labels (reclassify with `c2`; the stored `cls` mislabels game lines).
- `CLA-792_scripts/P5_mlb.jsonl`, `P5_nfl.jsonl`, `P5_nhl.jsonl`, `P5_mlb_placebo.jsonl`: season-forward research rungs.
- `CLA-792_scripts/cla792_shadow.py`: unexecuted S792-A/B prototype with `--selftest`.
- `CLA-792_scripts/README.md`: every jq program and the golden values.
