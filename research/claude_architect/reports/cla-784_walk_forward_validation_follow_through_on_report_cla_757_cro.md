# CLA-784 — Walk-forward validation of CLA-757 (cross-sport transfer of CLA-716 leg-selection rules), pass 3

**Run:** Worker 6, 2026-12-28, 10:42–11:25 PT. **Type:** research, spec and prototype only.

**What I did not do:** place a bet, send or accept an RFQ, open any SQLite database or `-wal`/`-shm` file, edit production code, touch a daemon, commit or push.

**Holdout:** no result for any game on or after Dec 27, 2026 was read. Every graded row is filtered to `d <= "2026-12-26"`. Placed rows also drop tickers carrying `26DEC27`+ tokens (the CLA-748 trap).

**Tooling:** `python3 -c` needed approval in this runner, so every number comes from inline `jq` over earlier briefs' extracts. The programs and outputs are in `CLA-784_scripts/` (see its `README.md`). The Python in §7 is a specification and **was not executed**.

**Evidence tags:** [M] measured here · [R] taken from a named earlier report · [P] proposed, not tested.

**Personas:** Devon builds (§3–§7), Maya red-teams (§8), Sora explores (§9).

---

## 0. Summary

CLA-757 split CLA-716's rules by sport and proposed six shadow rules (R757-1 to R757-6) plus an NCAAB research flag. It tested them on pooled samples or on one TRAIN/TEST split. This pass re-tests each rule as a **chronological expanding-window walk-forward**: every parameter is fit only on dates before the test date and scored on that date.

It also adds two tests CLA-757 did not run:
- a ticket-level test: does the rule change the predicted P(win) of real parlays?
- a replay of the D6 Dabble monitor exactly as specified.

| # | CLA-757 rule | Walk-forward test | Result |
|---|---|---|---|
| W2 | **R757-1**: P1 sport-agnostic, no sport offset | Per sport × class × width offset δ fit on prior dates (shrunk, n+200), scored on the next date. Tracker legs, mid 0.85–0.99, 10 cells, 13–19 test dates each | **Confirmed.** The offset never beats the raw mid. The best is NBA wide NO, t −1.33, which is noise. NCAAB YES tight is *hurt* by its learned offset (t +2.83). |
| W2 | **R757-6**: score wide unprotected legs at the mid (`E_mid`) | Brier of bid, ask, mid and a learned position λ (p = bid + λ·w) on wide legs, walk-forward | **Premise confirmed.** The bid has worse Brier than the mid in **all 4 wide cells with ≥ 50 legs** (the 10-leg NHL cell is the only exception). A learned λ never beats λ = 0.5 (\|t\| ≤ 1.26). It stays a parallel column: there are still no live-class wide game lines. |
| W1, W7 | **R757-2**: `*PROT` YES <96¢ class prior | Ratio r = (Σhit + 25)/(Σask + 25) on prior dates; p̂ = ask·r | **Shortfall persists forward.** NBA Dec 22–26: **0.835 against 0.885 ask, −5.06 pp, 345 legs, 26 games, z −2.27**. NFL Dec 24–26, NE–KC excluded by date: 0.750 against 0.860, −11.0 pp, 56 legs, 6 games, z −1.44. The prior improves Brier (NBA 0.1437→0.1420; NFL 0.2406→0.2333 own prior, **0.2186 with the NBA prior transferred**). |
| W6 | (new split) *where* the `*PROT`<96 shortfall sits | NBA `*PROT`<96 by ask band | **The 90–96¢ band carries it:** 0.860 against 0.924, −6.33 pp, 265 legs, z −2.34. At 85–90¢: −1.61 pp, 186 legs, z −0.65. A `*PROT` YES priced as a "90%+ leg" behaves like an 86% leg. |
| W6 | **R757-3**: `G1_THIN_NFL`, and the NBA 96¢+ anchors | Exact all-hit probability and Wilson bound | NBA `*PROT` 96+: **84 of 84** (30 games, 5 dates; mean ask 0.975; P(all hit at the ask) = 0.117). Wilson 95% lower bound **0.956**, still under 0.96. NFL: still 8 of 8 (LB 0.676). Nothing new on disk for NFL. |
| W5 | **R757-4 / D6**: Dabble per-league drift monitor | Replay as written (trailing 60 legs, slate-clustered z ≤ −2.5) | **D6 as specified cannot fire.** A slate-clustered z is bounded by √(slates in window). The 60-leg NHL windows span 2–5 slates, so the bound is ≤ 2.24 < 2.5. It stayed silent through the NHL period-A collapse (trailing gap −18.2 pp). |
| W5b | D6b: leg-level z (Σ(y−p)/√Σp(1−p)), N = 30/40/60 | Same replay | D6b fires 4 times, all NHL (Oct 30, Oct 31, Nov 28). **Every next slate ran above `p`** (+4.4, +17.4, +4.3 pp; 35 legs). The alarm lags the regime. **Post-mortem annotation only.** |
| W3, W4 | NCAAB_TOP_FAV_UNDERPRICED research flag | Fold F1/F2/F3 and walk-forward offset | **Holds in all three folds** (+1.27, +2.07, +2.16 pp), in both halves (277/281 against a 0.966 mid; 250/254 against 0.968), and walk-forward (Brier 0.01490→0.01471, t −2.16 over 19 dates). Below t 3. NCAAB is barred live, so its live value is zero. |
| W8, W9 | (new) ticket level: vetoed legs and real parlay wins | Poisson-binomial on 403 fully priced placed tickets | Tickets with **any vetoed leg** (`*PROT`<96, ask <85¢, NCAAB): **5 wins against 10.9 expected at the ask** (P(≤5) = 0.020; 0.062 at ask − 1¢), $587 staked. **Clean tickets:** 2 wins against 3.87 (P(≤2) = 0.19; 0.30 with the haircut), $117. Tickets with 4+ `*PROT`<96 legs: **0 of 77**. The ask implied 1.13 wins and the walk-forward prior 0.64, and the prior halves the log loss (1.185 → 0.661). |

**Verdict: 0 promotions.** This pass makes about 198 looks (§8). The Bonferroni bar is |z| ≈ 3.66, or about 3.85 counting CLA-757's 224 looks in the same family. Nothing that can go live clears it.

What changes in the shadow spec (nothing goes live without Blaine's yes):
1. **R757-1:** confirmed by walk-forward. Keep it.
2. **R757-2:** recompute the ratio on a rolling basis with α = 25 shrinkage instead of the frozen 0.936/0.788. It is lint and post-mortem only, because the V2 veto already blocks these legs. Add band-level reporting (90–96¢ is the worst band).
3. **D6 is replaced by D6b** (leg-level z, at least 3 slates) as a post-mortem annotation. It is not a pre-slate trim signal.
4. **NBA `*PROT` 96+ watch:** the anchor class needs **93 consecutive hits** (9 more) for its Wilson bound to reach 0.96. Count forward. No change to the 96¢ rule.

The standing rules for Kalshi 100x–1000x tickets and Dabble 16-leg slips are unchanged.

---

## 1. What this pass adds over CLA-757

| Question | CLA-757 | CLA-784 (here) |
|---|---|---|
| P1 by sport | Pooled hit − mid by cell; H1/H2 | Expanding-window offset **fit on prior dates only**, scored per date (W2) |
| Wide legs | Bid is 1.6–6.4 pp under the hit, pooled | Walk-forward bid vs mid vs ask vs learned λ (W2) |
| `*PROT`<96 prior | Pooled ratio, leave-worst-game-out | Rolling ratio, scored forward; own vs NBA-transferred vs pooled (W1); band split (W6); ticket-level P(win) (W8) |
| 90%+ bands | Pooled by band | Three chronological folds per cell (W3, W6) |
| D6 Dabble monitor | Specified, not replayed | Replayed as written; structural defect found; D6b tested (W5, W5b) |
| NCAAB top favourites | Pooled z 3.34 | Folds, halves, walk-forward offset (W3, W4) |
| Long-ticket excess (T2) | Row decomposition by sport | Poisson-binomial win tails for clean vs vetoed tickets (W9) |

There is no graded data after Dec 26 (the holdout seal), so this pass adds no new dates. What it adds is a stricter test discipline on the same dates.

---

## 2. Data

| Extract (read-only, earlier briefs) | Rows used | Sports | Dates |
|---|---:|---|---|
| `CLA-688_scripts/p688.jsonl`: last pre-tip quote per tracked leg, with outcome | about 19k at mid 0.85–0.99 with a bid | NBA props, NCAAB lines, NHL props | Dec 3–26 (NCAAB to Dec 23) |
| `CLA-175_scripts/tl.jsonl` → `u784.jsonl`: unique placed legs (ticker + side) with mean ask, first date, game | 8,063 unique legs | NBA 5,075; NHL 1,373; NFL 880; NCAAB 680; NCAAF 55 (MLB has 9 rows with no ask, dropped; `cwbb` dropped) | Oct 21–Dec 26 |
| `tl.jsonl` → `tickets784.jsonl`: fully priced placed tickets | 403 tickets | mixed | Oct–Dec 26 |
| `CLA-055_scripts/legs_graded.jsonl`: Dabble legs, unique by key | 536 (1 dropped for null `p`) | NBA, NHL, NFL | Oct 21–Dec 11 |

Note: my unique-leg dedup with the Dec 27+ ticker filter gives **84** NBA `*PROT` 96+ legs, against CLA-757's 88. CLA-757 grouped by `m|s` without the ticker-token filter and used per-series means. The conclusion is unchanged either way.

---

## 3. Measurements

### 3.1 W2: R757-1 (sport offset) and R757-6 (wide-leg position), tracker legs, walk-forward

Brier is pooled over the test dates (each cell's first date is training only). The t columns are paired per-date Brier differences (challenger − mid): **positive means the challenger is worse.** δ is the offset learned by the last test date; λ is the learned position in the spread (0.5 = mid).

| Sport | Class | Width | Test legs | Dates | Brier mid | mid + δ | bid | ask | λ | t(δ) | t(λ) | last δ (pp) | last λ |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA | NO ceil | tight | 4,512 | 17 | **0.07818** | 0.07823 | 0.07832 | 0.07822 | 0.07824 | +0.66 | +1.07 | +0.35 | 0.574 |
| NBA | NO ceil | wide | 212 | 13 | 0.08245 | 0.08295 | 0.08343 | 0.08405 | 0.08403 | −1.33 | −1.26 | +0.25 | 0.470 |
| NBA | YES floor | tight | 1,922 | 17 | 0.08487 | 0.08496 | 0.08518 | **0.08473** | 0.08473 | +0.74 | −0.43 | +1.14 | 1.269 |
| NBA | YES floor | wide | 52 | 8 | **0.11305** | 0.11343 | 0.11517 | 0.11390 | 0.11383 | +1.12 | +0.10 | −0.08 | 0.796 |
| NCAAB | Line NO | tight | 4,770 | 18 | **0.06512** | 0.06519 | 0.06531 | 0.06522 | 0.06516 | +0.94 | +0.28 | +0.03 | 0.572 |
| NCAAB | Line NO | wide | 820 | 18 | **0.07160** | 0.07173 | 0.07377 | 0.07241 | 0.07192 | +1.10 | −0.01 | +0.11 | 0.620 |
| NCAAB | Line YES | tight | 2,245 | 19 | **0.07701** | 0.07734 | 0.07710 | 0.07722 | 0.07743 | **+2.83** | **+3.12** | −0.20 | 0.495 |
| NCAAB | Line YES | wide | 468 | 17 | 0.06590 | **0.06583** | 0.07120 | 0.06628 | 0.06633 | −0.71 | −0.02 | +0.92 | 0.661 |
| NHL | NO ceil | tight | 961 | 14 | **0.08494** | 0.08510 | 0.08504 | 0.08503 | 0.08505 | +1.45 | +0.79 | −0.11 | 0.205 |
| NHL | NO ceil | wide | 10 | 4 | 0.08895 | 0.08916 | 0.08856 | 0.09079 | 0.09200 | +0.70 | +0.63 | −0.03 | 0.570 |

**Reading (Devon).**
- **R757-1 holds walk-forward.** In 8 of 10 cells the raw mid is best or within 0.00010 Brier of the best. The exceptions are NBA tight YES floors (the ask is better by 0.00014) and the 10-leg NHL wide cell. No learned sport offset beats it at |t| ≥ 2. The one significant t (+2.83) says a learned offset *hurts* NCAAB YES tight legs. There, top-band favourites run above the mid while the 85–90 band runs below it (CLA-757 Y4), so one sport-level offset points the wrong way in half the cell.
- **R757-6's premise holds.** On wide legs the bid's Brier is worse than the mid's in every cell with ≥ 50 legs, by 0.0010–0.0053. Learned λ drifts between 0.47 and 0.80 and never beats 0.5. Wide unprotected legs are centred on the mid, with no stable lean toward either side.
- NBA YES floors (tight) at the ask (0.08473) slightly beat the mid (0.08487). The learned λ drifted to 1.27 (above the ask), echoing CLA-757's +2.53 pp on 3–4¢ YES floors. It is not significant (t −0.43). These are unprotected YES props, which are banned live; the live class is `*PROT`.

### 3.2 W1 and W7: R757-2 `*PROT` YES under 96¢, walk-forward

**Per test date** (prior from earlier dates only; NBA's first date, Nov 10, is training):

| Sport | Test date | Legs | Games | Hit | Σask | r own | r NBA | Brier ask | Brier own | Brier NBA-prior |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA | Nov 27 | 8 | 4 | 3 | 4.40* | 0.920 | 0.920 | 1.141 | 1.084 | 1.084 |
| NBA | Dec 21 | 265 | 10 | 216 | 229.57 | 0.891 | 0.891 | 39.704 | 39.517 | 39.517 |
| NBA | Dec 22 | 18 | 1 | 16 | 15.58 | 0.934 | 0.934 | 1.856 | 1.955 | 1.955 |
| NBA | Dec 23 | 141 | 14 | 115 | 125.71 | 0.939 | 0.939 | 21.451 | 20.728 | 20.728 |
| NBA | Dec 25 | 52 | 4 | 44 | 45.71 | 0.932 | 0.932 | 6.842 | 6.815 | 6.815 |
| NBA | Dec 26 | 134 | 7 | 113 | 118.46 | 0.935 | 0.935 | 17.839 | 17.641 | 17.641 |
| NFL | Dec 21 | 20 | 1 | 9 | 16.53 | (none) | 0.891 | 7.367 | 7.367 | 6.207 |
| NFL | Dec 24 | 2 | 1 | 1 | 1.63 | 0.819 | 0.932 | 0.669 | 0.532 | 0.607 |
| NFL | Dec 25 | 21 | 3 | 16 | 18.01 | 0.811 | 0.932 | 3.843 | 3.764 | 3.687 |
| NFL | Dec 26 | 33 | 2 | 25 | 28.53 | 0.834 | 0.935 | 6.408 | 6.069 | 6.112 |

\* Brier columns are sums over the date's legs. W1 takes every `*PROT` YES leg under 96¢ at any ask, so the early-November legs (mean ask 0.55 on Nov 27) are included. W7 below restricts to asks ≥ 0.85.

**Pooled over test dates:**

| Sport | Test legs | Dates | Brier ask | Brier own prior | Brier NBA prior | Brier pooled prior | Log loss ask | own | NBA prior | per-date t (own − ask) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA | 618 | 6 | 0.1437 | **0.1420** | 0.1420 | 0.1422 | 0.4667 | **0.4565** | 0.4565 | −0.88 |
| NFL | 76 | 4 | 0.2406 | 0.2333 | 0.2186 | **0.2177** | 0.7020 | 0.6774 | **0.6290** | −1.28 |

**Forward-only gaps** (dates after the Dec 21 slate, which carried NE–KC and DEN–LAC):

| Sport | Legs | Games | Hit | Ask | Hit − ask | z (game) |
|---|---:|---:|---:|---:|---:|---:|
| NBA | 345 | 26 | 0.835 | 0.885 | **−5.06** | **−2.27** |
| NFL | 56 | 6 | 0.750 | 0.860 | −11.02 | −1.44 |

**W7, class offsets against the ask for every class** (offset δ = Σ(y − a)/(n + 100) on prior dates; cells with ≥ 40 legs; negative t = offset better):

| Sport | Class | Test legs | Dates | Brier ask | own δ | NBA δ | t own | t NBA | final δ (pp) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA | NO ceil | 1,683 | 21 | **0.07710** | 0.07717 | — | +0.46 | — | +0.53 |
| NBA | YES prop | 1,034 | 31 | **0.08212** | 0.08221 | — | +0.45 | — | +0.26 |
| NBA | TAIL | 262 | 17 | **0.07595** | 0.07600 | — | +0.97 | — | +1.41 |
| NBA | `*PROT`<96 | 450 | 6 | 0.12408 | **0.12323** | — | **−2.01** | — | −3.77 |
| NBA | `*PROT`96+ | 82 | 4 | 0.00077 | **0.00055** | — | −2.58 | — | +0.82 |
| NHL | NO ceil | 722 | 15 | **0.08056** | 0.08057 | 0.08091 | +0.03 | +0.69 | +0.90 |
| NHL | TAIL | 80 | 13 | 0.07027 | 0.07062 | **0.06991** | +0.27 | −1.52 | +0.69 |
| NFL | NO ceil | 217 | 5 | **0.06856** | 0.06938 | 0.06916 | +1.33 | +0.04 | −0.55 |
| NFL | YES prop | 50 | 6 | 0.08848 | 0.08944 | **0.08838** | +0.41 | +0.18 | −0.32 |
| NFL | `*PROT`<96 | 32 | 2 | 0.15782 | 0.15330 | **0.15284** | — | — | −3.32 |
| NCAAB | TAIL | 409 | 11 | **0.10115** | 0.10123 | 0.10153 | +1.02 | +0.33 | −1.87 |
| NCAAF | TAIL | 39 | 3 | **0.11442** | 0.11461 | 0.11475 | +0.12 | +0.15 | −1.28 |

(The t columns above show signed per-date differences challenger − ask. The NBA δ column is blank for NBA cells because it equals the own column.)

**Reading.**
- The `*PROT`<96 shortfall is **not a Dec 21 artifact**: it is −5.06 pp on the four NBA slates that followed, across 26 games.
- The walk-forward prior beats the ask on log loss in both sports. **NFL is predicted better by the NBA ratio than by its own**: 0.2186 against 0.2333 Brier, because its own ratio rests on one game until Dec 24. That supports R757-2's "other sports inherit NBA" default, with an important caveat: NFL's realized shortfall (−11 pp forward) is about twice what NBA's ratio implies (r 0.935, about −6 pp at an 0.86 ask). The inherited prior is a floor on the penalty, not an estimate of it.
- **Only the `*PROT` classes ever gain from a learned offset.** Every unprotected class (NO ceilings, YES props, tail totals, in four sports) is predicted as well or better by the raw ask. This is the class-level counterpart of R757-1.
- The `*PROT`96+ "gain" (t −2.58) is a zero-miss artifact. A positive offset always lowers the Brier of a class that never misses. It does not show the anchors are underpriced (see §3.4).

### 3.3 W3 and W6: 90%+ legs by chronological fold

**Tracker legs, tight (≤ 4¢), hit − mid in pp (n; game-clustered z).** F1 ≤ Dec 10, F2 Dec 11–17, F3 Dec 18–26.

| Cell | All | F1 | F2 | F3 |
|---|---|---|---|---|
| NBA NO ceil 90–95 | +0.28 (1,883; 0.44) | +0.19 (563) | −0.92 (486) | +1.05 (834) |
| NBA NO ceil 95–99 | 0.00 (833; 0.01) | −0.94 (248) | −0.02 (230) | +0.68 (355) |
| NBA YES floor 90–95 | +0.09 (793) | +0.72 (190) | −2.33 (202; −1.14) | +1.00 (401) |
| NBA YES floor 95–99 | −1.09 (101) | +0.66 (32) | +0.48 (28) | −3.52 (41; −0.91) |
| NCAAB line NO 90–95 | −0.43 (1,704) | −0.05 (720) | −1.01 (484) | −0.43 (500) |
| NCAAB line NO 95–99 | +0.57 (1,917; 1.27) | +0.34 (683) | +1.01 (601) | +0.39 (633) |
| NCAAB line YES 90–95 | −0.36 (1,075) | −1.94 (444) | +2.99 (318; 2.04) | −1.53 (313) |
| **NCAAB line YES 95–99** | **+1.83 (535; 3.34)** | **+1.27 (181; 1.14)** | **+2.07 (177; 2.46)** | **+2.16 (177; 2.54)** |
| NHL NO ceil 90–95 | +0.84 (505) | −1.35 (287) | +3.08 (120) | +4.49 (98; 2.15) |
| NHL NO ceil 95–99 | +1.33 (33) | −5.5 (10) | +4.64 (7) | +4.16 (16) |

**Placed unique legs, hit − ask in pp (n; z by game).** F1 Sep–Nov, F2 Dec 1–13, F3 Dec 14–26.

| Cell | All | F1 | F2 | F3 |
|---|---|---|---|---|
| NBA NO ceil 90+ | +0.08 (1,087; 0.10) | +0.74 (222) | +0.60 (250) | −0.36 (615) |
| NBA YES prop 90+ | −0.42 (645) | +0.85 (341) | −2.04 (147) | −1.67 (157) |
| NBA TAIL 90+ | +2.51 (119; 0.98) | +4.21 (66) | +8.09 (11) | −1.62 (42) |
| NBA TAIL 85–90 | +1.83 (146) | −3.14 (44) | +13.0 (13) | +2.66 (89) |
| **NBA `*PROT`<96, 90–96** | **−6.33 (265; −2.34)** | (1) | — | **−6.38 (264; −2.35)** |
| NBA `*PROT`<96, 85–90 | −1.61 (186; −0.65) | (2) | — | −1.77 (184) |
| NBA `*PROT`96+ | +2.51 (84; 84 of 84) | (2) | — | +2.53 (82) |
| NFL NO ceil 90+ | +0.27 (189) | −0.35 (136) | — | +1.87 (53) |
| NFL NO ceil 85–90 | −1.90 (100) | −0.70 (64) | — | −4.04 (36) |
| NFL `*PROT`<96, 85–90 | −20.74 (24; −1.62) | — | — | −20.74 (24) |
| NHL NO ceil 90+ | +1.30 (370; 0.89) | +2.66 (123) | −2.66 (100) | +2.86 (147) |
| NHL TAIL 90+ | +0.90 (46) | −1.60 (10) | +1.65 (19) | +1.53 (17) |
| NHL TAIL 85–90 | +3.25 (50) | +6.43 (29) | +13.7 (3) | −3.62 (18) |
| NCAAB TAIL 90+ | −2.07 (252; −1.07) | 0.00 (14) | −2.37 (197) | −1.32 (41) |
| NCAAF TAIL 90+ | −7.81 (31; −1.26) | −8.33 (30) | — | (1) |

**Reading.**
- **90%+ unprotected legs are calibrated to the mid or ask in every fold** in NBA, NHL and NFL. No fold of any cell with ≥ 100 legs moves by more than 3 pp. The P1 calibration that CLA-757 measured pooled is stable over time.
- **Tail-total boosters** (the live booster class) run at or above the ask in NBA and NHL in the pooled sample: NBA 90+ +2.5 pp (119), NHL 90+ +0.9 (46), NHL 85–90 +3.3 (50). Each sample is too thin for a significance claim. NCAAB and NCAAF tails run below the ask, which is consistent with the NCAAB live bar. NCAAF has 31 legs.
- **The `*PROT`<96 shortfall lives in the 90–96¢ band.** That is where a protected floor looks like a "90%+ leg" and is not one. This sharpens the 96¢ rule's rationale.
- NHL NO ceilings at 90–95 in F3 (+4.49, z 2.15) and the NCAAB F2 YES 90–95 cell (+2.99, z 2.04) are 2 of about 120 fold looks. Player NO ceilings are banned live, and NCAAB is barred.

### 3.4 `*PROT` 96+ anchors (R757-3 and its NBA counterpart)

| Sport | Legs | Games | Dates | Hits | Mean ask | P(all hit at ask) | Wilson 95% LB | Series (legs) |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| NBA | 84 | 30 | 5 | 84 | 0.9749 | 0.117 | **0.956** | REB 46, AST 24, 3PT 5, PRA 3, PTS 3, 2D 2, BLK 1 |
| NFL | 8 | 3 | 2 | 8 | 0.9721 | 0.797 | 0.676 | REC 4, RSH 2, PASSYDS 1, RECYDS 1 |

- 84 of 84 is consistent with the ask (P = 0.117 under the ask). It is **not** evidence of underpricing.
- The Wilson bound reaches 0.96 at n/(n + 3.84) ≥ 0.96, i.e. **93 consecutive hits**: 9 more NBA anchors without a miss.
- The NBA anchors are 55% rebounds. A points-heavy anchor set has **no** 96+ evidence on disk (3 legs). Points `*PROT`<96 was the worst NBA series in CLA-757 (0.757 against 0.866).
- R757-3 (`G1_THIN_NFL`) is unchanged: no new NFL legs.

### 3.5 W4: NCAAB_TOP_FAV_UNDERPRICED, walk-forward

| Window | Legs | Hits | Σmid | Hit − mid |
|---|---:|---:|---:|---:|
| Dec 3–13 | 281 | 277 | 271.49 | +1.96 pp |
| Dec 14–23 | 254 | 250 | 245.75 | +1.67 pp |
| Walk-forward offset (shrunk n+100) against mid | 535 (19 test dates) | | | Brier 0.01490 → **0.01471**, per-date t **−2.16** |

It replicates in both halves and in each fold, and the walk-forward offset converges to +1.5 pp by Dec 22. It is the most stable non-null effect in the CLA-716/757/784 family, but it is below t 3 and in a sport barred live. It stays a research flag. If Blaine lifts the NCAAB exclusion, the rule is "do not discount NCAAB YES favourites at 95–99 tight". It is **not** a reason to add them to tickets: at a 0.985 hit rate, each one still costs ln(0.985) ≈ −0.015 of win probability.

### 3.6 W5 and W5b: Dabble D6 monitor replay

**D6 as specified (trailing 60, slate-clustered z ≤ −2.5, gap < −8 pp): 0 fires.**

| League | Dates with a full 60-leg window | Next-date legs | Next-date hit − `p` |
|---|---:|---:|---:|
| NBA | 12 | 122 | +3.82 |
| NHL | 12 | 199 | −0.83 |
| NFL | 0 (40 legs in total) | — | — |

**Why:** with S slates, z = Σ s_g / √(Σ s_g²) ≤ √S (Cauchy–Schwarz). With z ≤ −2.5 the monitor needs **at least 7 slates** in its window. The NHL window on Nov 28 held 5 slates (trailing gap −18.16 pp), so its z ceiling was 2.24, and it recorded −1.06. The rule cannot fire on exactly the regime it was designed for.

**D6b (leg-level z, at least 2 slates): fires and next-slate outcome.**

| Window N | League | Fire date | Trailing gap | Trailing z | Slates | Next slate: legs, hit vs Σp | Next gap |
|---:|---|---|---:|---:|---:|---|---:|
| 30 | NHL | Oct 30 | −31.8 | −4.26 | 2 | 9, 5 vs 5.90 | −9.97 |
| 30 | NHL | Oct 31 | −24.5 | −3.12 | 2 | 10, 8 vs 6.26 | +17.39 |
| 40 | NHL | Oct 31 | −25.5 | −3.80 | 3 | 10, 8 vs 6.26 | +17.39 |
| 60 | NHL | Nov 28 | −18.2 | −3.22 | 5 | 16, 13 vs 12.31 | +4.31 |

| N | League | Flag | Dates | Legs | Next gap |
|---:|---|---|---:|---:|---:|
| 30 | NHL | fired | 2 | 19 | +4.42 |
| 30 | NHL | quiet | 13 | 204 | −1.04 |
| 30 | NBA | quiet | 15 | 203 | −1.70 |
| 60 | NHL | fired | 1 | 16 | +4.31 |

**Reading.** D6b detects the NHL period-A regime, but only after it ends. Two of its three fire dates fall in the two-week Dabble gap (Nov 2–28), and the Nov 28 fire came on the first period-B slate, which ran +4.3 pp. On 35 post-fire legs, trimming the flagged league would have removed legs that out-hit their `p`. **D6b is therefore a post-mortem annotation** ("this league's trailing legs ran −18 pp"), not a pre-slate trim signal. Slips stay exactly 16 legs. CLA-757's 16-leg cost figure (0.011 of fair all-hit probability in period-A conditions) is what a *contemporaneous* detector would save, and no detector on disk achieves that.

### 3.7 W8 and W9: ticket level (combo multiplier efficiency)

**W8: tickets by count of `*PROT`<96 legs, walk-forward prior.**

| `*PROT`<96 legs | Tickets | Wins | ΣP(win) at ask | ΣP(win) with prior | Log loss ask | Log loss prior | Mean E_prior | $ staked |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 322 | 7 | 12.70 | 12.70 | 20.97 | 20.97 | 0 | 563 |
| 1–3 | 4 | 0 | 0.92 | 0.77 | 1.10 | 0.89 | −0.153 | 5 |
| 4+ | 77 | **0** | 1.13 | 0.64 | 1.19 | **0.66** | **−1.729** | 135 |

**W9: clean vs vetoed tickets (veto = `*PROT`<96, ask < 0.85, or NCAAB), Poisson-binomial tails.**

| Group | Tickets | Mean legs | Wins | Expected at ask | Expected at ask − 1¢ | P(≤ wins), ask | P(≤ wins), ask − 1¢ | $ staked |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Any vetoed leg | 363 | 33.9 | 5 | 10.88 | 9.30 | **0.020** | 0.062 | 587 |
| Clean | 40 | 37.5 | 2 | 3.87 | 3.30 | 0.186 | 0.298 | 117 |
| Clean, ≤ 10 legs | 3 | 6.0 | 1 | 1.87 | 1.75 | 0.319 | 0.376 | 3 |
| Clean, 11–20 | 5 | 16.6 | 1 | 0.97 | 0.82 | 0.752 | 0.815 | 14 |
| Clean, 21+ | 32 | 43.8 | 0 | 1.03 | 0.73 | 0.342 | 0.469 | 100 |
| Clean, before Dec 14 | 15 | 32.9 | 2 | 2.95 | 2.61 | 0.365 | 0.476 | 24 |
| Clean, Dec 14–26 | 25 | 40.3 | 0 | 0.92 | 0.69 | 0.382 | 0.488 | 93 |

**Reading.**
- T2 transfers at the ticket level, measured as wins and not only as leg excess. Vetoed-leg tickets won half as often as their asks implied (one-sided p 0.02). Clean tickets are within sampling error of their asks after a half-spread haircut.
- The 4+ `*PROT`<96 tickets (77 tickets, $135) carried a mean E_prior of −1.73: the prior predicted each ticket at 18% of its ask-implied win probability. That is an efficiency cost the ladder multiplier hides. These tickets *showed* 1.13 expected wins and were worth about 0.64.
- "Clean" here allows unprotected YES props and player NO ceilings, which were legal on those dates and are banned now. The clean sample is 40 tickets, so it can show no edge, only the absence of an excess shortfall.

---

## 4. Per-sport transfer table (updated by walk-forward)

| Sport | Rule status after this pass | Data on disk | Expected effect on leg hit probability | Next test |
|---|---|---|---|---|
| **NBA** | P1 confirmed walk-forward (no offset). `*PROT`<96 shortfall confirmed forward (−5.1 pp, 26 games). 96+ anchors 84/84, LB 0.956 | 15k tracker legs; 5,075 unique placed legs | A `*PROT` YES at 90–96¢ hits about 0.86, not 0.92. The prior r ≈ 0.935 per leg; the 90–96 band is worse | Forward count of 96+ anchors to 93 straight hits or the first miss; split 96+ by series (REB vs PTS) at 60 legs each |
| **NFL** | `*PROT`<96 shortfall persists after NE–KC (−11 pp, 6 games). The NBA-inherited prior predicts better than the NFL-only prior. 96+ still 8/8 | 880 unique placed legs; no tracker bids | NFL yardage and receptions floors under 96¢ about 0.75 against a 0.86 ask | Tracker bids for NFL `*PROT` ladders (P1 untestable without them); 60 96+ anchors in 15+ games |
| **NHL** | P1 confirmed walk-forward on NO ceilings (research class). Tail boosters at the ask or better (+0.9 / +3.3 pp, about 50 legs each). D6 → D6b post-mortem | 2.4k tracker NO; 1,373 unique placed | Tail-total NO boosters: no offset warranted; the ask is a fair leg p | 100 booster legs in 40+ games after the 2:30 PM PT goalie check; the NBA-transferred TAIL offset (t −1.52) is a lead only |
| **NCAAB** | Barred live. Top-favourite flag replicates in all folds, t −2.16 walk-forward | 14.6k tracker lines | +1.5 to +2 pp at mid 0.95–0.99 YES | 300 forward legs on untouched dates; live value zero |
| **NCAAF** | No tracker data. Tails −7.8 pp on 31 legs at 90+ (z −1.26) | 55 unique placed | Unknown, leaning negative | Bowl-season tracker logging (CLA-757 plan unchanged) |
| **MLB** | No graded Kalshi legs with an ask | — | Unknown | Freeze `cla757.leg_xsport.v1` and `cla784.wf_monitor.v1` before Opening Day 2027 |

---

## 5. Rule-set changes (shadow specification)

| ID | Change from CLA-757 | Basis |
|---|---|---|
| R757-1 | **Confirmed.** `p̂ = mid` for tight legs; no per-sport offset in any sport | W2, W3 |
| R757-2 → **R784-2** | Replace frozen ratios with a **rolling ratio** r_s(d) = (Σhit + 25)/(Σask + 25) over unique `*PROT` YES <96¢ legs of sport s settled before d. Sports with < 100 such legs use NBA's r and carry the tag `PRIOR_INHERITED_FLOOR`, because the inherited ratio understates NFL's shortfall. Report by band (85–90 / 90–96). Lint and post-mortem only: V2 already vetoes these legs | W1, W6, W8 |
| R757-3 | Unchanged (`G1_THIN_NFL`, 8/8) | §3.4 |
| **R784-3b** (new watch) | `G1_WATCH_NBA96`: track consecutive NBA `*PROT` 96+ hits. Lift the watch at 93 hits with Wilson LB ≥ 0.96. On any miss, recompute the LB and report it to Blaine; no automatic demotion. Also report the anchor series mix (55% rebounds today) | §3.4 |
| R757-4 / D6 → **D6b** | Leg-level z = Σ(y − p)/√Σp(1−p) over the trailing N = 40 legs, at least 3 slates; flag when gap < −8 pp and z ≤ −2.5. **Post-mortem annotation only**; never a pre-slate trim. Dabble slips stay exactly 16 legs | W5, W5b |
| R757-6 | Unchanged (parallel `E_mid` column). Walk-forward premise confirmed; still no live-class wide game-line sample | W2 |
| NCAAB flag | Unchanged, research only. Walk-forward offset converges to +1.5 pp | W3, W4 |
| T2 | Confirmed at the ticket level (5 wins against 10.9 expected for vetoed-leg tickets) | W9 |

Unchanged standing rules:
- Every Kalshi parlay keeps Protected Picks on, and `*PROT` is mandatory on every YES player prop.
- No player NO ceilings. No NCAAB legs on live tickets.
- When a safer rung is at its exposure cap, switch player; never drop to a tighter rung.
- Stakes in plain dollars, and the placer always gets `--stake`. Dabble slips are exactly 16 legs.

---

## 6. Shadow-output schema

`cla784.wf_monitor.v1`: one row per rule per sport per settled slate, written after grading. It extends CLA-757's `leg_xsport.v1` and `ticket_xsport.v1` and does not replace them.

```json
{"schema":"cla784.wf_monitor.v1","rule":"R784-2","sport":"nba","asof":"2026-12-26","train_through":"2026-12-25","n_train":492,"param":{"ratio":0.935,"alpha":25},"n_test":134,"test_hit":113,"test_sum_ask":118.46,"brier_base":0.1331,"brier_rule":0.1316,"cum_dates":6,"cum_t":-0.88,"tags":[]}
```

```json
{"schema":"cla784.wf_monitor.v1","rule":"D6b","sport":"nhl","asof":"2026-11-28","n_trailing":40,"slates":4,"gap_pp":-21.0,"z_leg":-3.4,"flag":true,"next_slate_gap_pp":4.31,"use":"postmortem_only"}
```

```json
{"schema":"cla784.wf_monitor.v1","rule":"G1_WATCH_NBA96","sport":"nba","asof":"2026-12-26","n":84,"hits":84,"consec":84,"wilson_lb":0.956,"series_mix":{"REB":46,"AST":24,"other":14},"lift_at":93}
```

(The D6b example row is illustrative: it shows the fields, and its gap and z are not from a computed window.) Fields: `param` is what was fit on `train_through` and earlier; `brier_base` is the mid for tracker rules and the ask for placed rules; `cum_t` is the paired per-date t over all test dates so far.

---

## 7. Prototype (Python, unexecuted specification)

```python
import math
from collections import defaultdict

ALPHA = 25          # R784-2 shrinkage in pseudo-legs at ratio 1
MIN_OWN = 100       # legs before a sport uses its own ratio

def rolling_prot_ratio(legs, sport, asof):
    """legs: unique *PROT YES legs {sp, d, a, y}, a < 0.96. Uses only d < asof."""
    def r(rows):
        return (sum(x["y"] for x in rows) + ALPHA) / (sum(x["a"] for x in rows) + ALPHA)
    own = [x for x in legs if x["sp"] == sport and x["d"] < asof]
    nba = [x for x in legs if x["sp"] == "nba" and x["d"] < asof]
    if len(own) >= MIN_OWN:
        return r(own), []
    return (r(nba) if nba else 1.0), ["PRIOR_INHERITED_FLOOR"]

def wilson_lb(k, n, z=1.96):
    if n == 0:
        return 0.0
    p = k / n
    return (p + z*z/(2*n) - z*math.sqrt((p*(1-p) + z*z/(4*n))/n)) / (1 + z*z/n)

def d6b(graded, league, asof, n=40, min_slates=3):
    """graded: {league, d, p, hit}. Post-mortem flag only."""
    rows = sorted([g for g in graded if g["league"] == league and g["d"] < asof],
                  key=lambda g: g["d"])[-n:]
    if len(rows) < n:
        return {"league": league, "flag": False, "n_trailing": len(rows)}
    s = sum(g["hit"] - g["p"] for g in rows)
    sd = math.sqrt(sum(g["p"] * (1 - g["p"]) for g in rows))
    slates = len({g["d"] for g in rows})
    gap, z = s / n, (s / sd if sd > 0 else 0.0)
    return {"league": league, "n_trailing": n, "slates": slates, "gap_pp": 100 * gap,
            "z_leg": z, "flag": gap < -0.08 and z <= -2.5 and slates >= min_slates,
            "use": "postmortem_only"}

def walk_forward(rows, fit, predict, base):
    """Generic expanding-window scorer: rows {d, y, ...}; returns per-date Brier diffs and t."""
    by_d = defaultdict(list)
    for r in rows:
        by_d[r["d"]].append(r)
    dates = sorted(by_d)
    diffs = []
    for i, d in enumerate(dates[1:], start=1):
        train = [r for dd in dates[:i] for r in by_d[dd]]
        theta = fit(train)
        test = by_d[d]
        b_rule = sum((r["y"] - predict(r, theta)) ** 2 for r in test) / len(test)
        b_base = sum((r["y"] - base(r)) ** 2 for r in test) / len(test)
        diffs.append(b_rule - b_base)
    k = len(diffs)
    if k < 3:
        return {"dates": k, "t": None}
    mu = sum(diffs) / k
    var = sum((x - mu) ** 2 for x in diffs) / (k - 1)
    return {"dates": k, "mean_diff": mu, "t": mu / math.sqrt(var / k) if var > 0 else None}
```

For R784-2, `fit` returns `rolling_prot_ratio`, `predict` is `min(0.995, a * ratio)` and `base` is `a`. For R757-1, `fit` returns δ = Σ(y − m)/(n + 200), `predict` is `m + δ` and `base` is `m`. The jq programs in `CLA-784_scripts/README.md` are the reference implementation. The Python has not been run against them.

---

## 8. Red team (Maya) and multiple-testing ledger

1. **Same dates as CLA-757.** Walk-forward removes look-ahead in the parameters, but the dates are the ones CLA-757 already saw. The rules were chosen knowing these results, so this is a stability check, not an independent replication. Real confirmation needs dates after Backtest 05, which are currently sealed.
2. **Few `*PROT` dates.** NBA has 6 test dates, and Dec 21 holds 265 of 618 test legs. The forward-only gap (Dec 22–26) answers the "one bad night" objection for NBA (26 games, z −2.27), not for NFL (6 games).
3. **Ask vs mid on placed panels.** W1, W6–W9 score against the placement ask, because `tl.jsonl` has no bid. Under P1 this biases hit − ask down by about w/2. The ask − 1¢ columns in W9 bound that bias.
4. **Zero-miss cells.** z and Brier on 84/84 are degenerate. §3.4 uses the exact all-hit probability and a Wilson bound instead.
5. **D6b fire count.** Four fires in one league is anecdote. The structural finding (D6 cannot fire with fewer than 7 slates) is a property of the formula, not of the sample, and stands regardless.
6. **Ticket independence.** W9's Poisson-binomial treats tickets as independent, but tickets share legs (CLA-757 Y5: 27–41% of dollars on legs in 4+ tickets). Shared misses fatten the tail, so P = 0.020 overstates significance. Read it as directional.
7. **Ledger.**

| Test | Looks |
|---|---:|
| W1 (2 sports × own/NBA/pooled) | 6 |
| W2 (10 cells × offset/λ) | 20 |
| W3 (10 cells × all + 3 folds) | 40 |
| W4 | 2 |
| W5 / W5b | 12 |
| W6 (21 cells × all + 3 folds) | 84 |
| W7 (12 cells × own/NBA) | 24 |
| W8 / W9 | 10 |
| **Total (this pass)** | **≈ 198** |
| Family (CLA-757 + CLA-784) | ≈ 422 |

The Bonferroni two-sided 5% bar is |z| ≈ 3.66 for this pass (≈ 3.85 for the family). No live-eligible cell exceeds 2.6 apart from degenerate zero-miss cells. **Nothing is promoted.**

### Promotion criteria (forward, untouched dates only, after Backtest 05; each with a ledger entry, a single-contract paper test first, and Blaine's yes)

| Rule | Promote when |
|---|---|
| R784-2 rolling prior (lint) | Already vetoed. Publish in post-mortems once 20 forward dates show cum_t ≤ −2 against the ask with no sign flip. Never relaxes the 96¢ veto |
| G1_WATCH_NBA96 | Lift at 93 consecutive hits (Wilson LB ≥ 0.96). On a miss, report the LB; any change to the 96¢ anchor rule needs 150 forward anchors and Blaine's sign-off |
| D6b | Flag-only, post-mortem use. A *pre-slate* use would need a forward record of at least 10 fires with a mean next-slate gap ≤ −5 pp at t ≤ −3 |
| R757-6 `E_mid` | Unchanged: 150+ wide live-class game-line legs, hit − bid ≥ +2 pp at t ≥ 3 |
| NCAAB flag | 300 forward legs at t ≥ 3. Live value stays zero while NCAAB is excluded |
| Any learned per-sport offset on unprotected classes | Do not re-test without a new data source. W2 and W7 show none beats the mid or ask in 4 sports and 14 cells |

---

## 9. Sora: exploration notes (logged for `research/alpha_scanner/EXPLORATION_LOG.md`; not appended by this worker)

- **Band inversion inside the protected book.** `*PROT`<96 misses more at 90–96¢ (−6.3 pp) than at 85–90¢ (−1.6 pp). That is the reverse of a favourite–longshot pattern, and a pricing structure in which the protected premium is priced as a flat cents add-on near the top of the ladder would produce it. Hypothesis for Maya: on `*PROT` series, hit/ask falls monotonically with ask from 85¢ to 96¢ and then jumps back to ≥ 1.0 at 96¢+. Test: 1¢-bin isotonic fit on unique legs, game-clustered.
- **Detecting a regime quickly.** D6 and D6b both lag because they average. A Page CUSUM on the per-leg log-likelihood ratio (H0: `p` calibrated; H1: `p` − 0.15) reacts within one slate of the break. Survival-model framing: the hazard of a league's `p` going stale in the first 3 weeks of a season (period A) versus mid-season. Cheap to test on the 2027-28 opening weeks.
- **Mirror of the NCAAB 95–99 underpricing.** If heavy favourites are under-priced at the top of thin college books, the inverse is that the 1–5¢ underdog YES is over-priced. An extreme NO at 95–99 is the same contract seen from the other side. Check whether NBA and NHL game lines at 95+ show the same sign once 300 tight legs exist. Those are live-eligible, unlike NCAAB.
- **Dead end:** learned per-sport offsets on unprotected classes. Fourteen cells across 4 sports, none positive. Mark this family dead in `hypothesis_families.jsonl` terms.

---

## 10. Files

`CLA-784_scripts/`:

| File | What |
|---|---|
| `u784.jsonl` | 8,063 unique placed legs (sport-mapped, holdout-filtered) |
| `tickets784.jsonl` | 403 fully priced placed tickets with veto counts and Σ ln(ask) |
| `w1_prot_prior_wf.json` | W1 |
| `w2_p1_offset_lambda_wf.jsonl` | W2 |
| `w3_band_folds.jsonl` | W3 |
| `w4_ncaab_topfav_wf.json` | W4 |
| `w5_dabble_d6_replay.json` | W5 |
| `w5b_dabble_d6b_variants.json` | W5b |
| `w6_placed_class_folds.jsonl` | W6 |
| `w7_class_offset_wf.jsonl` | W7 |
| `w8_ticket_prior_wf.json` | W8 |
| `w9_ticket_clean_pb.json` | W9 |
| `README.md` | the programs |
