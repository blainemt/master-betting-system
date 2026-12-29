# CLA-663 — Live and sharp-market integration: BUM (Baseball Umpire Metric), r/Sabermetrics 1yja7zz (catalog item 1)

Claude Architect Worker 8, 2026-12-28 (session 06:42 to about 07:15 AM PT). This is research, spec and prototype only. I placed no bets, sent no RFQs, edited no production code, restarted no daemons, and made no commits or pushes. I opened no SQLite database and no `-wal`/`-shm` file. I read and printed no secrets.

Every number below comes from inline `jq` over JSON/JSONL files already on disk. `python3` needed approval in this runner, so the Python port (`CLA-663_scripts/cla663_bum_live_gate.py`) has **never been executed**. All MLB data ends 2026-09-27, so the Dec 27+ holdout is untouched by construction.

Personas: **Devon** built the joins and fits. **Maya** red-teamed them (section 11). **Sora's** angle is the dispersion hypothesis in section 2.2: an inaccurate umpire might widen outcomes instead of shifting them. It is the one idea here that no earlier BUM brief tested.

---

## 0. Verdict (read this if nothing else)

1. **BUM adds nothing once you combine it with Kalshi steam, timing or live state. It must not gate, boost, re-rung, pick a Dabble side or change a stake.** This is the ninth null on BUM and its sibling family. The earlier briefs were CLA-095, 199, 289, 387, 478 and 570, plus the CSAE twin briefs CLA-634 and 355.
2. **Steam ignores BUM, and BUM explains nothing that steam missed.** On 21,729 tight 2026 KXMLBKS legs (184 dates):
   - The 6 h → pre-game mid move per SD of "pitcher lean" (−BUM z) is **−0.002 pp (SE 0.032)**.
   - The leftover after the pre-game mid is **+0.24 pp/SD (SE 0.49)**.
   - The steam × inaccuracy continuation interaction is **−0.02 (SE 0.23)**.
   - For comparison, CSAE carried +0.052 pp/SD of steam in CLA-634. BUM carries none, because its link to direction is only −0.59 in z.
3. **The new test, dispersion, is null and points the wrong way.** If inaccurate umpires added randomness, the mid would be over-confident in low-BUM games and extreme legs would miss more there. The data say the opposite:
   - The logistic calibration slope is 1.027 (SE 0.030) in low-BUM games, against 0.954 and 0.970 in the mid and high thirds.
   - The mid × accuracy interaction is −0.025 (SE 0.019, t −1.36). It is unchanged with a CSAE control.
   - Squared residual on inaccuracy: −0.0019 (SE 0.0019).
   - The low-BUM third has the *smallest* excess over the right tail (YES 4–10c: +0.21 pp, against +1.45 and +0.72).
4. **85c+ legs, the ones that matter for protected floors and NO ceilings:**
   - YES floors: low/mid/high BUM hit −mid of +0.39 / −1.05 / −0.11 pp (n 701 / 757 / 762; SE about 1.2).
   - NO ceilings: +0.28 / −0.97 / −1.08 pp (n 1,808 / 1,872 / 1,936; SE about 0.8).
   - Across the 18 tercile × steam cells, the largest |t| is 1.94, the pattern is not monotone, and nothing survives correction.
5. **Walk-forward (month-ahead, May–Sep, 19,291 legs). Every BUM arm loses to the mid.** Differences are Brier(mid) − Brier(arm), so negative means the arm is worse:
   - Tercile-specific recalibration: **−0.00040 (SE 0.00018)**.
   - Directional BUM offset: **−0.00030 (SE 0.00011, t −2.6, significantly harmful)**.
   - Each arm loses in all 5 of 5 folds. On 85c+ legs the losses are −0.00006 and −0.00003.
6. **Live use is nil.** A half-game holds about 16 close takes. Against a median prior of 3,107 close calls plus the k = 220 shrink, in-game evidence gets **0.5% weight** for a typical umpire and 6.8% for a brand-new one. The worst case changes the rest of the game by about 0.02 strikeouts, under 0.3c on any rung. The split-half CALL correlation on the one day of takes is 0.12 (15 games).
7. **Spec decision.** BUM is a **log-only INFO tag with weight 0**, written beside the CLA-634 CSAE tag in one MLB umpire block. MLB strikeout legs are decided by the existing rules:
   - the latest mid is the leg probability;
   - re-quote if the quote is older than 15 min or wider than 5c;
   - lineup and scratch checks come first;
   - *PROT on every YES floor, and floors need 96c+;
   - switch player rather than drop to a tighter rung when the safer rung is capped;
   - no NCAAB legs on live tickets (not relevant to MLB, restated).
8. **Promotion bar (section 9).** One pre-registered 2027 forward test at t ≥ 3.0 on 85c+ legs, with the same sign in both halves and a walk-forward Brier win in at least 4 of 6 months. The BUM family is expected to retire on 2027-11-15.

---

## 1. Data and provenance

| Source (paths under `research/claude_architect/reports/`) | Rows | Use |
|---|---:|---|
| `CLA-634_scripts/l634.jsonl` (CLA-629 decode of `CLA-166_scripts/kalshi_k_legs_2026_c.parquet` joined to CLA-355 `st355.jsonl`) | 28,034 KXMLBKS YES rungs, 2,379 games, 184 dates (2026-03-25 → 09-27) | Kalshi bid/ask at 6 h before first pitch, the ask at 60 m, the last pre-game quote (median 15 min before first pitch), outcome `y`, plate umpire id `hp`, frozen CSAE z |
| `CLA-289_scripts/prior_ump_f3.jsonl` (decoded FBQ-822 prior table) | 102 umpires, 91 qualified | **Prior-only** (2023–2025 pooled, shrunk) BUM, SELL, CALL, accuracy, tercile label. Leak-free for every 2026 leg |
| `CLA-095_scripts/takes_scored_logo_20250704.jsonl` | 2,267 takes, 15 games (2025-07-04) | Within-game split-half CALL (pass E) |
| `CLA-634` report and outputs | — | CSAE × steam results, cited for contrast and not re-run |

Join: `hp` → `hp_ump_id`. The new file is `CLA-663_scripts/l663.jsonl`, with 28,034 rows:
- Tercile (from the prior table, not refit): low 8,368 legs (717 games), mid 8,484 (713), high 8,592 (733).
- Unqualified umpire: 949 legs (77 games). No umpire row: 1,641 (139 games).
- Raw hit rate against mid is flat across thirds: 42.8/42.5, 42.1/42.4, 42.7/42.3.

**Tight panel** (the same filter as CLA-634): width ≤ 5c at both 6 h and pre-game, and a qualified umpire. That leaves **21,729 legs**: low 7,026, mid 7,286, high 7,417.

Definitions:
- `bz` = (bum100_shrunk − 0.38545) / 11.7413, the mean and SD over the 91 qualified umpires.
- **Pitcher lean** = −bz. CLA-199 showed low-BUM umpires net more called strikes. In this panel corr(bz, CSAE z) = −0.59.

What the data cannot show:
- There are **no MLB sportsbook player-prop or Odds API 5M rows on disk**. FBQ-854 audited this (cited by CLA-634): every local book table has zero MLB rows. The "sharp" side is therefore tested on Kalshi's own ladder path.
- No file records **when** plate assignments were posted. Every replay row carries `BACKFILL_ONLY` and `ASSIGNMENT_TIME_UNKNOWN`.
- There are no in-game Kalshi MLB quotes (`mlb_specialist/data/kalshi/candles2/*` are empty).
- There is no as-of 2026 BUM. The prior is frozen at 2025, which is leak-free but stale by up to one season. CLA-199 measured BUM's winter persistence at 0.95, so staleness costs little.

---

## 2. Mechanism: what BUM could do to a leg

### 2.1 Location (direction): already bounded

BUM grades accuracy, and accuracy has no direction. It reaches strikeouts only through its correlation with net called strikes:
- CLA-199's central value is −0.40 to −0.44; here it is −0.59 against CSAE z.
- One SD of CSAE is worth about 0.0106 log-odds on a strikeout rung (FBQ-822 via CLA-634).
- So one SD of BUM should be worth about **0.004–0.006 log-odds**. That is about **0.1–0.15 pp on mid-band rungs and under 0.05 pp on 90c+ legs**.
- A sharp market pricing it fully would move by that much. A model adding it on top of the mid could gain at most that much.

### 2.2 Scale (dispersion): the new hypothesis tested here

A bad umpire misses close calls in both directions. If misses are symmetric, the mean barely moves, but each plate appearance becomes noisier, so a pitcher's strikeout count might spread out. That would make the mid **over-confident** at both extremes in low-BUM games:
- 90c YES floors and 90c NO ceilings would miss more than their mid;
- 5c YES "breakout" rungs would hit more.

If true, BUM would act as a **variance gate**. It would cut protected floors and NO ceilings in low-BUM games and favour right-tail breakouts, whatever the market's mean.

The sign tests:
- the calibration slope b in y ~ a + b·logit(mid) should be below 1 in low-BUM games;
- the mid × bz interaction should be positive (slope rising with accuracy);
- squared residual should rise with inaccuracy;
- extreme legs should under-hit, and tails over-hit, in the low third.

**Size prior (Maya).** Even if every extra miss is a coin flip, a low-BUM umpire misses about 1.5 more close calls per game than a high-BUM one (CLA-199). Spread across both teams' roughly 75 plate appearances, that adds variance of order 1.5 × 0.21² ≈ 0.07 K² per game, against a strikeout variance of about 4–6 per starter. That is about 1% of the variance. The expected effect is therefore tiny, and section 3.2 confirms it.

---

## 3. Results

### 3.1 Steam, residual and window split on pitcher lean (`out_b_steam_resid_on_bum.json`)

The table shows OLS slopes per SD of −bz with date-clustered SE (184 clusters, n 21,729 unless noted).

| Dependent (pp) | Sample | Slope | SE | t |
|---|---|---:|---:|---:|
| Steam, pre − 6 h mid | all | −0.002 | 0.032 | −0.06 |
| Steam | mid 0.25–0.75 (n 9,542) | −0.014 | 0.045 | −0.31 |
| Ask move, 6 h → 60 m | all | −0.006 | 0.028 | −0.20 |
| Ask move, 60 m → pre | all | +0.000 | 0.010 | +0.01 |
| y − pre mid | all | +0.24 | 0.49 | +0.49 |
| y − pre mid | mid 0.25–0.75 | +0.57 | 0.70 | +0.80 |
| \|steam\| (does the market move more in bad-umpire games?) | all | +0.022 | 0.021 | +1.07 |
| \|y − pre mid\| | all | −0.15 | 0.20 | −0.76 |
| (y − pre mid)² × 1000 | all | −1.87 | 1.94 | −0.96 |

- The market does not move toward BUM in any window.
- There is no extra steam volatility in bad-umpire games.
- The residual slope has the mechanism's sign but is 0.5 SE from zero. Its CI (−0.7 to +1.2 pp/SD) covers the whole mechanism range, so it cannot tell "priced" from "ignored". It does not matter either way at this size.

### 3.2 Dispersion: calibration slope by BUM (`out_c_calib_slope_dispersion.json`)

The model is logistic y ~ a + b·logit(mid) with date-cluster sandwich SE. Mids are clipped to [0.02, 0.98].

| Fit | n | b, slope on logit(mid) | SE | Other terms |
|---|---:|---:|---:|---|
| Pooled | 21,729 | 0.982 | 0.018 | a 0.006 (SE 0.031) |
| Low BUM | 7,026 | **1.027** | 0.030 | |
| Mid BUM | 7,286 | 0.954 | 0.031 | |
| High BUM | 7,417 | 0.970 | 0.030 | |
| 4-param: [1, x, −bz, x·bz] | 21,729 | 0.984 | 0.018 | pitcher lean +0.021 (SE 0.029); **x·bz −0.025 (SE 0.019, t −1.36)** |
| 5-param: + CSAE z | 21,729 | 0.984 | 0.018 | x·bz −0.025 (t −1.36); CSAE −0.001 (SE 0.040) |

Brier against its own expectation, mean of mid·(1 − mid). If the mid were exactly calibrated, the gap would be about zero.

| Tercile | n | Brier | Expected | Gap |
|---|---:|---:|---:|---:|
| low | 7,026 | 0.15892 | 0.16114 | **−0.00222** |
| mid | 7,286 | 0.16391 | 0.16023 | +0.00368 |
| high | 7,417 | 0.16346 | 0.16010 | +0.00336 |

Read:
- The dispersion hypothesis predicts b < 1 and a positive x·bz in low-BUM games. The **opposite** shows: low-BUM games are slightly *under*-confident (b 1.03, Brier below expectation), and accurate-umpire games are slightly over-confident.
- The low-minus-high slope gap is 0.057, with an approximate SE of 0.042 (terciles share dates, so this SE is conservative). That is z about 1.35.
- There is no mechanism for the reversed sign. Section 3.5 shows it does not survive walk-forward.
- **The mirror (EE² axis 3) was tested too.** "Accurate umpire → tighter outcomes → safer extreme legs" also fails: high-BUM NO ceilings run −1.08 pp against the mid (section 3.3).

### 3.3 85c+ legs and right tails by BUM tercile (`out_a_cells_by_bum.json`)

These use the tight width filter and include unrated umpires in "all". Hit − mid is in pp with date-clustered SE.

| Class | Cell | n | Hit % | Mid % | Hit − mid | SE |
|---|---|---:|---:|---:|---:|---:|
| YES floor, mid ≥ 0.85 (*PROT star-floor class) | all | 2,446 | 90.02 | 89.95 | +0.07 | 0.71 |
| | low BUM | 701 | 90.44 | 90.06 | +0.39 | 1.15 |
| | mid | 757 | 88.90 | 89.95 | −1.05 | 1.32 |
| | high | 762 | 89.76 | 89.87 | −0.11 | 1.20 |
| | unrated (no row or unqualified) | 226 | 93.36 | 89.92 | +3.44 | 1.53 |
| NO ceiling, NO mid ≥ 0.85 | all | 6,201 | 90.97 | 91.76 | −0.79 | 0.43 |
| | low BUM | 1,808 | 91.98 | 91.70 | +0.28 | 0.76 |
| | mid | 1,872 | 90.81 | 91.79 | −0.97 | 0.85 |
| | high | 1,936 | 90.70 | 91.79 | −1.08 | 0.79 |
| | unrated | 585 | 89.23 | 91.79 | −2.56 | 1.57 |
| YES right tail, mid 4–10c (breakouts) | all | 3,823 | 7.74 | 6.83 | +0.91 | 0.48 |
| | low BUM | 1,112 | 7.01 | 6.81 | +0.21 | 0.82 |
| | mid | 1,152 | 8.25 | 6.80 | +1.45 | 0.91 |
| | high | 1,179 | 7.55 | 6.83 | +0.72 | 0.84 |

Notes:
- **Direction check.** Pitcher-lean (low-BUM) umpires should help YES floors and hurt NO ceilings. NO ceilings do *best* in the low third (+0.28), so even the mean channel shows the wrong sign at 85c+.
- **Right tail.** The 4–10c YES rungs out-hit their mid by +0.9 pp overall. That is a known strikeout-ladder longshot under-pricing, at t 1.9. BUM does not explain it: the low third is the *smallest* excess.
- **NO-ceiling under-hit.** The −0.79 pp at 85c+ (t −1.8) matches CLA-634's −0.45 and CLA-449's −0.7 to −1.0 at 90c+. It is a standing class effect, already covered by *PROT/floor rules on the YES side and by "mid is the leg probability". BUM does not localise it.
- **Unrated lead.** This is the same games as CLA-634's L355-U0 lead, re-cut by this brief's coverage (no row or unqualified): +3.44 on floors (n 226) and −2.56 on NO ceilings (n 585). The two classes point opposite ways, there is no mechanism, and it is not an independent replication. **Log only.**

### 3.4 Steam continuation × BUM, and tercile × steam cells (`out_f_continuation_cells.json`)

Continuation is y − pre mid regressed on steam (pp on pp):

| Tercile | n | Slope | SE |
|---|---:|---:|---:|
| low | 7,026 | 0.48 | 0.36 |
| mid | 7,286 | −0.27 | 0.35 |
| high | 7,417 | 0.59 | 0.36 |
| steam × (−bz) interaction | 21,729 | −0.02 | 0.23 |

The ordering is not monotone and the interaction is zero. A bad umpire does not make Kalshi steam more or less informative.

There are 18 cells on 85c+ legs (class × tercile × steam toward/flat/away at ±1c on the 6 h → pre mid):
- The largest |t| is **1.94**: NO ceilings, mid tercile, flat steam, −1.91 pp, n 1,146.
- Next: high tercile flat NO ceilings, −1.43 (t −1.61). Then low tercile steam-toward NO ceilings, +1.84 (t 1.29).
- YES floors stay within |t| < 1 in every cell.
- The middle tercile sitting at the extreme rules out a BUM mechanism. With 18 cells, one cell at |t| ≈ 1.9 is what chance gives.

### 3.5 Month-ahead walk-forward (`out_d_walkforward.json`)

Each fold trains on all earlier months and scores month m. ΔBrier = Brier(reference) − Brier(arm), so **positive means the arm helps**.

| Month | n | n 85c+ | Train slope (low / mid / high) | Directional coef (log-odds per SD of lean) | Δ tercile-recal vs mid | Δ directional vs mid |
|---|---:|---:|---|---:|---:|---:|
| May | 3,323 | 1,186 | 1.039 / 0.996 / 0.988 | +0.006 | −0.000607 | −0.000690 |
| Jun | 3,899 | 1,495 | 1.059 / 0.993 / 0.984 | −0.077 | −0.000080 | −0.000067 |
| Jul | 3,845 | 1,458 | 1.042 / 0.978 / 1.009 | −0.054 | −0.000819 | −0.000508 |
| Aug | 4,765 | 1,771 | 1.016 / 0.978 / 1.012 | −0.002 | −0.000392 | −0.000252 |
| Sep | 3,459 | 1,115 | 1.035 / 0.968 / 0.996 | −0.003 | −0.000097 | −0.000001 |

Pooled (19,291 legs, date-clustered SE):

| Arm vs reference | All legs ΔBrier (SE) | 85c+ legs (n 7,025) |
|---|---:|---:|
| tercile recalibration vs mid | **−0.000398 (0.000181)** | −0.000061 (0.000076) |
| pooled recalibration vs mid | −0.000158 (0.000086) | n/a |
| tercile vs pooled recalibration (the BUM-specific part) | −0.000240 (0.000156) | −0.000026 (0.000071) |
| directional BUM offset vs mid | **−0.000296 (0.000113)** | −0.000033 (0.000042) |

- **Every arm loses to the mid in every fold.**
- The low-BUM slope is above 1 in every training window (1.02–1.06), yet applying it out of sample loses. The stable-looking in-sample pattern is noise of the size its SE implies.
- The fitted directional coefficient is negative in four of five folds, the opposite of the mechanism, and in June more than 10× its expected size (−0.077 against +0.004 to +0.006). That is the signature of over-fitting noise.
- Even plain recalibration of the mid loses (−0.00016), which agrees with CLA-273/648: the **mid is calibrated**.

### 3.6 Timing: does late-market learning depend on BUM? (`out_a`, `brier_by_ter`)

The Brier gain from the 6 h mid to the pre-game mid, by tercile:

| Tercile | Gain |
|---|---:|
| low | 0.00096 |
| mid | 0.00020 |
| high | 0.00100 |
| unassigned | 0.00116 |
| unqualified | 0.00037 |

Mean |steam| is 1.44 / 1.38 / 1.40 pp. Low-BUM games show no extra late learning, so the information arriving between 6 h and first pitch is lineups and scratches (FBQ-854, CLA-634), not the umpire. **Use the latest quote, whatever the umpire.**

### 3.7 Live in-game update (`out_e_split_half_call.json` plus arithmetic)

On the one day of takes (15 games), a half-game holds **14.0 close takes in innings 1–4 and 18.3 in innings 5–9**. The observed between-game variance of half-game CALL (1.69 early, 1.68 late) is *below* the binomial expectation (2.60, 3.21). That means per-game umpire skill variance is not even estimable from one day. The split-half r is 0.12 (SE about 0.27).

Using BUM's shrink constant k = 220 close calls (CLA-289) and the prior close-call counts in the table (qualified median 3,107, p25 2,612, minimum 977), the posterior weight on about 16 in-game close takes is 16 / (16 + N_prior + 220):

| Umpire | N_prior | Weight on in-game evidence |
|---|---:|---:|
| median veteran | 3,107 | **0.48%** |
| least-experienced qualified | 977 | 1.3% |
| brand new (no prior) | 0 | 6.8% |

Worst case is a new umpire with a −2 SD first half (about 3.2 extra misses):
- The estimate for the rest of the game shifts by about 0.068 × 3.2 ≈ 0.22 extra misses.
- At the −0.4 to −0.6 direction coupling, that is about 0.1 net called strikes, times 0.21 K per called strike ≈ **0.02 strikeouts**.
- That is under 0.3c on any rung.

A live strikeout ladder moves several cents per plate appearance on the pitcher's actual strikeouts and pitch count (CLA-629/634). **BUM has no live use.** In-play MLB legs fall under the existing in-play rules (in-play placements ran −4.1 pp against the ask in CLA-641; recompute `in_play` at submit, CLA-651).

---

## 4. Multiple-testing ledger entry (CLA-663)

Count:
- pass A: 14 cells and 5 Brier rows;
- pass B: 9 slopes;
- pass C: 4 coefficients of interest and 3 tercile slopes;
- pass D: 7 pooled and 10 fold scores;
- pass E: 1;
- pass F: 4 slopes and 18 cells.

That is **about 75 tests**.
- Largest |t| in the leg's favour: 1.66 (continuation, high tercile).
- Largest harmful: the directional walk-forward arm at t −2.6, and the tercile arm at about −2.2.
- Nothing favourable survives Holm or Bonferroni.

Ledger row: `CLA-663, family MLB-BUM (catalog 1) x live/sharp, tests ~75, max favourable |t| 1.66, verdict NULL (WF arms harmful), promoted 0`. Family total: BUM briefs CLA-199, 289, 387, 478, 570, 663 all null. The sibling CSAE family (MLB-06) is eight null briefs.

---

## 5. Leg-class impact

| Leg class | BUM role | Live/steam/news role (existing rules, restated) | Change from CLA-663 |
|---|---|---|---|
| Protected star floors (*PROT YES strikeout floors) | none; INFO tag | latest mid is the leg probability; re-quote if older than 15 min or wider than 5c; *PROT 96c+ standing rule; lineup and starter confirmed before build | none. Floors are flat across thirds (+0.39 / −1.05 / −0.11 pp) |
| Right-tail breakouts (YES 4–10c) | none | the +0.9 pp longshot excess is a ladder-wide effect, not BUM; no steam chasing (continuation unstable across thirds) | none |
| NO strikeout ceilings | none, and never a veto | the class runs about 0.8 pp under the mid at 85c+ (standing); when the safer rung is capped, switch player, never tighten the rung | none |
| Independent extreme tail-total boosters (MLB NO Over close+k) | none (CLA-199: +0.12 to +0.47 pp predicted high vs low, untestable; CLA-096 umpire totals fail correction) | MLB has no booster branch (BP-88); any future one starts from the sportsbook close and Odds API totals | none |
| Dabble 16-leg | never pick sides or swap legs by BUM (side pick 50.19% vs mid 50.05%, CLA-289) | slips stay exactly 16 legs; on MLB slates wait for lineups, not umpires | none |
| Combo multiplier efficiency | no BUM veto (random drop on 4,521 favoured strikeout sides, CLA-478); no BUM boost | dedupe, one leg per pitcher per ladder | none |
| Pre-bet audit | one INFO line per MLB strikeout leg (section 6.4), merged with the CLA-634 CSAE line | quote age, width, lineup and in-play are the real gates | adds the INFO spec |
| Post-mortem | `bum_*` fields allow miss attribution; expected share of strikeout misses attributable to BUM is under 0.5% | grade against `outcome_yes`, filled by the grader only | adds schema fields |

---

## 6. Integration spec (2027 season)

### 6.1 Timeline (Pacific Time; MLB first pitch T)

| When | Event | Source | Action for the BUM tag |
|---|---|---|---|
| Season start | freeze the BUM prior | rebuild `prior_ump` with CLA-289 stages A/B through 2026-12-31, or reuse the 2023–2025 table | `seed_through` recorded. Never update intra-season from final boxes on the same slate |
| T−24 h … T−6 h | Kalshi KXMLBKS ladders list | Kalshi GET | none. The 6 h mid is worse than the pre-game mid in every fold |
| morning of game (posting time unverified) | plate umpire posted | MLB Stats API `game/{pk}/boxscore` → `officials` (`officialType == "Home Plate"`) | write an `assign` row with `first_seen_utc` from the **first** poll that shows it. **Never** backfill `first_seen_utc` from a final box |
| T−6 h … T−60 m | lineups post; most of the steam | Stats API lineups; Odds API 5M `pitcher_strikeouts` (if subscribed) | existing lineup/scratch logic. A starter scratch voids or re-quotes the leg, whatever the umpire |
| T−60 m … T−5 m | placement window | Kalshi quotes | re-quote; ticket built from the latest mid; tag frozen at build |
| T | first pitch | | tag frozen; `BUILT_AFTER_FIRST_PITCH` if a build happens later (in-play rules apply) |
| in-game | umpire injured or replaced | Stats API officials change | `ump_status = CHANGED`; no action |

### 6.2 Feature definitions (all as of the leg's `build_utc`)

- `ump_hp_id`, `ump_name`: from the first Stats API read with `first_seen_utc < build_utc`. Otherwise `ump_status = UNASSIGNED`.
- `bum100_shrunk`: the prior table value. Shrink is N/(N + 220) close calls. Season decay is λ 0.95 and centring uses within-season as-of league rates (CLA-289 stage B; never a prior-season curve on its own).
- `bum_z` = (bum100_shrunk − 0.38545) / 11.7413. Refit these constants only when the seed is rebuilt, and record them in the row.
- `bum_tercile`: low if bum ≤ −4.4863, high if bum ≥ 4.7783, else mid (the cuts from the FBQ-822 prior table). Do not refit them on 2027 data.
- `pitcher_lean_z` = −bum_z.
- `ump_status`: RATED, UNQUALIFIED (not qualified, or no prior row), UNASSIGNED or CHANGED.
- `leg_class` from the YES mid: YES_FLOOR_85 (≥ 0.85), NO_CEILING_85 (≤ 0.15), MID_BAND (0.25–0.75), SHOULDER (otherwise).
- `mid_6h`, `mid_pre`: Kalshi (bid + ask)/2 at the snapshot nearest T−6 h and at build. Null if the width is over 5c.
- `steam_6h_pp` = 100 × (mid_pre − mid_6h). `steam_dir` is up / down / flat at ±1 pp. `ask_move_60m_pre_pp` = 100 × (ask_pre − ask_60m).
- `book_k_line`, `book_over_p_novig`, `book_steam_pp`, `book_snapshot_age_s` come from Odds API 5M `pitcher_strikeouts`. Use the no-vig consensus at build and its change since the first post-lineup snapshot. **Shadow-only**, because there is no MLB book history to validate against.

### 6.3 Staleness checks

A hard fail marks the BUM tag unusable. It never blocks the leg.

| Check | Threshold | On fail |
|---|---|---|
| `assign.first_seen_utc` present and < `build_utc` | required | `ASSIGNMENT_AFTER_BUILD` or `ASSIGNMENT_TIME_UNKNOWN`; unusable |
| `assign_src == "final_backfill"` | never usable pre-bet | `BACKFILL_ONLY` |
| `seed_through < slate_date` | required | `LOOKAHEAD` |
| build clock present | required. A missing clock blocks, reversing the CLA-260 trap where jq sorts null before strings | `NO_CLOCK` |
| `build_utc < first_pitch_utc` | required | `BUILT_AFTER_FIRST_PITCH` |
| Kalshi quote age at build | ≤ 15 min, width ≤ 5c | `requote_required = true` (leg-level rule, not the umpire) |
| Odds API snapshot age | ≤ 10 min (two 5-minute cycles) | `book_*` null |

### 6.4 Gate or boost behaviour (frozen)

```
bum_weight = 0
p_leg      = mid_pre                      # mid is the leg probability
action     = NONE                         # never VETO / BOOST / RUNG_CHANGE / SIDE_PICK / STAKE_DELTA / DABBLE_SWAP
audit line = "BUM INFO | <ump> bum=<b> z=<z> ter=<low|mid|high> | steam6h=<pp> 60m_ask=<pp> | <leg_class> | status=<s> usable=<bool> | weight 0"
```

Merge this with the CLA-634 `MLB06 INFO` line into one umpire block per MLB leg, so the pre-bet audit prints one line, not two.

### 6.5 Shadow output schema `cla663.mlb_bum_live.leg.v1`

One JSONL row per candidate MLB strikeout YES rung per build. NO legs are recorded on the same row: P(NO) = 1 − p_leg_yes.

```json
{
  "schema_version": "cla663.mlb_bum_live.leg.v1",
  "build_utc": "2027-04-02T22:41:07Z",
  "slate_date": "2027-04-02", "game_pk": 0, "pitcher_id": 0, "rung": 6, "ticker": "KXMLBKS-...",
  "leg_class": "YES_FLOOR_85|NO_CEILING_85|MID_BAND|SHOULDER|NO_QUOTE",
  "prot_required_if_yes": true,
  "ump_hp_id": 0, "ump_name": "...", "ump_status": "RATED|UNQUALIFIED|UNASSIGNED|CHANGED",
  "bum100_shrunk": 0.0, "bum_z": 0.0, "bum_tercile": "low|mid|high", "pitcher_lean_z": 0.0, "csae_z": 0.0,
  "assign_src": "statsapi_live|final_backfill", "assign_first_seen_utc": "...", "seed_through": "2026-12-31",
  "ump_flags": [], "ump_usable_prebet": true,
  "mid_6h": 0.0, "mid_pre": 0.0, "width_pre": 0.0, "quote_age_s": 0, "quote_min_before_start": 0.0,
  "steam_6h_pp": 0.0, "steam_dir": "up|down|flat", "ask_move_60m_pre_pp": 0.0,
  "book_k_line": null, "book_over_p_novig": null, "book_steam_pp": null, "book_snapshot_age_s": null,
  "requote_required": false,
  "bum_weight": 0, "p_leg_yes": 0.0, "action": "NONE", "audit_status": "INFO",
  "outcome_yes": null, "graded_utc": null
}
```

The 2026 replay of this schema is `CLA-663_scripts/shadow_cla663_2026_replay.jsonl`:
- 28,034 rows: MID_BAND 11,955, NO_CEILING_85 7,164, SHOULDER 5,743, YES_FLOOR_85 3,172.
- RATED 25,444, UNASSIGNED 1,641, UNQUALIFIED 949.
- `action = NONE` on every row. `ump_usable_prebet = false` on every row, because the assignments are backfilled and have no posting clock.

The post-mortem joins on `ticker|build_utc`, and `outcome_yes` is filled by the grader only.

---

## 7. Reproduction

All programs are stored verbatim in `CLA-663_scripts/README.md`, and each runs as one inline `jq` call with absolute paths:
- Join: prior table + `l634.jsonl` → `l663.jsonl`.
- Passes A–F → `out_a` … `out_f`.
- Stage S → shadow replay.

Logistic fits use a Gauss-Jordan inverse with Newton steps (8–9 iterations from zero, which converge on 2–5 parameters) and a date-cluster sandwich. The README notes one as-run quirk: pass B carried no-op bindings and one duplicate key. The cleaned body is given and the numbers are unchanged.

---

## 8. Prototype Python (`CLA-663_scripts/cla663_bum_live_gate.py`, never executed)

This is a port of Stage S plus the 2027 live fields. The main functions:
- `ump_block()`: status and flags, in this order: NO_CLOCK, BUILT_AFTER_FIRST_PITCH, UNASSIGNED, BACKFILL_ONLY, ASSIGNMENT_TIME_UNKNOWN / ASSIGNMENT_AFTER_BUILD, UNQUALIFIED, LOOKAHEAD.
- `build_row()`: the schema row, including the Odds API book block gated at age ≤ 600 s and `requote_required`.
- `audit_line()`.
- `replay_row_from_l663()`: mirrors the jq stage.

The `__main__` self-checks assert:
- a usable low-BUM floor row has action NONE and weight 0;
- a backfill assignment is unusable;
- a missing clock is unusable;
- a seed built through the slate date is unusable;
- a 6c width gives a null mid;
- an assignment first seen after build is flagged;
- the `steam_6h_pp` arithmetic is right.

Before any use, run `python3 CLA-663_scripts/cla663_bum_live_gate.py` (it should print `ok`). Then diff `replay_row_from_l663` over `l663.jsonl` against `shadow_cla663_2026_replay.jsonl` on the shared keys. Two places need checking: the port drops nothing that the jq stage emits; and the port's `tight_ok` must match jq's, where a null `m6` short-circuits to false.

Minimal call:

```python
from cla663_bum_live_gate import Assign, UmpPrior, Quote, build_row, audit_line
row = build_row(leg, assign, prior, q6h, q60, qpre, build_utc, first_pitch_utc, book=odds_block)
print(audit_line(row))   # INFO only; row["action"] == "NONE", row["bum_weight"] == 0
```

---

## 9. Promotion and retirement (pre-registered)

- **Single primary test (2027 forward, shadow rows only).**
  - Sample: MLB strikeout legs at ask ≥ 85c (YES floors and NO ceilings pooled, NO legs from 1 − p) with `ump_usable_prebet = true`.
  - Regress hit − mid_pre on `pitcher_lean_z` signed toward the leg (+ for YES, − for NO), with date-clustered errors.
  - Secondary pre-registered dispersion test: the mid × bz interaction in the 4-parameter logistic. **It must be positive** to mean "inaccuracy widens outcomes". The 2026 value is −0.025.
- **To promote**, all of these must hold:
  - forward t ≥ 3.0 on the primary over the full season;
  - the same sign in April–June and July–September;
  - month-ahead ΔBrier vs mid positive in at least 4 of 6 months, and pooled ΔBrier ≥ +0.0003 with date-clustered t ≥ 3;
  - a ticket-level replay with the CLA-449 simulator (top-k by mid, one leg per game, refill after any change) loses no tickets on either half;
  - every tested variant counted in the multiple-testing ledger;
  - the 2027 postseason kept as the untouched holdout;
  - **Blaine has seen it and said yes.**
  - Even then, promotion would allow only a **tie-break between otherwise equal legs**, never a veto, boost, rung change, Dabble swap or stake change.
- **Descriptive (not promotable):** steam on BUM in the 6 h → 60 m window; the unrated-umpire lead; the book-vs-Kalshi strikeout gap once Odds API MLB props are logged.
- **Retire** the BUM × live/sharp line on 2027-11-15 if forward t < 1. Retire it immediately if `ump_usable_prebet` coverage stays under 50% by June 1, which would mean posting times cannot be captured. At the mechanism size (about 0.1 pp/SD), z 2.5 needs decades of legs. **Expect retirement.**

---

## 10. Owed and not done here

1. **Odds API MLB `pitcher_strikeouts` logging (5M feed)** from opening day 2027. This is the only route to a true sharp-book strikeout test. It costs credits, so Blaine needs to approve the budget first (`FREE_ODDS_SOURCES.md` billing notes).
2. **Record plate-assignment posting times** in 2027: the first Stats API read that shows an officials block. Without them, every replay assumes knowledge that may not have existed at build.
3. **As-of 2026 BUM** by running CLA-289 stages A/B over decoded `fbq822_work/takes_2023..2026.parquet` (CLA-289 ticket T6). It would replace the frozen 2025 prior. The expected gain is small, given winter persistence of 0.95.
4. **Execute the Python port** in a runner that allows `python3`, and diff it against the jq replay (section 8).

---

## 11. Maya red-team

- **Leakage.** BUM comes from the 2023–2025 pooled prior, and every leg is a 2026 leg, so it is leak-free. The plate assignment comes from a final backfill, so the replay assumes the umpire was known by the 6 h quote. If an assignment posted later, the 6 h → 60 m steam slope could be biased. That slope is −0.006 (t −0.2) anyway, so the bias cannot hide a real effect of interest.
- **Dispersion test power.** With SE 0.019 on the interaction, the test could detect a slope gap of about 0.05 across ±1 SD at z 2.5. The size prior (section 2.2) says the true dispersion effect is about 1% of strikeout variance, which is a slope change near 0.005. **This test cannot confirm the mechanism even if it exists.** The reversed sign and the walk-forward losses make it a clear null for betting purposes, not a disproof of the mechanism.
- **Sample-size illusion.** The low-BUM slope sits above 1 in every training window, which looks stable. Those windows overlap (expanding), so the five numbers are not five replications. Out of sample the arm loses every month.
- **Proxy-price trap.** I scored mids, not asks. At 85c+ the ask is about 1c above the mid, so hit − ask would be about 1 pp worse in every cell and would change no contrast. No EV claim is made, so fees do not affect the verdict.
- **Tercile labels.** They come from the prior table, not refit, so there is no garden of forking paths in the cuts. The 3.5% of legs with no umpire row cluster in 139 games, so the "unrated" cells are game-clustered beyond the date clustering. Their SE is understated.
- **Overlap with CLA-634.** Both briefs use the same 21,729-leg panel. BUM and CSAE correlate −0.59, so the two nulls are not independent evidence. They are two views of one weak umpire channel. Count them as one family for any combined decision.
- **Challenge system.** 2026 was the first season with ABS challenges. Challenges overturn exactly the borderline misses that BUM counts, which shrinks the realised effect of a bad umpire on outcomes in 2026 and after. BUM itself grades the original call (thread methodology), so an umpire can look inaccurate while the outcome effect has been partly fixed by challenges. This pushes any 2027 effect toward zero.
- **Scope.** BUM is MLB-only. CLA-570 closed officials-accuracy transfer to NBA, NCAAB and NFL (dispersion at chance). No other sport is touched here.
