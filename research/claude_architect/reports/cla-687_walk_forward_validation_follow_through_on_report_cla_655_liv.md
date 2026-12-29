# CLA-687: Walk-forward validation, follow-through on CLA-655 (live and sharp-market integration, B: pricing, devigging and execution), pass 2

**Worker 4, 2026-12-28, research and shadow spec only.**

- No bets were placed. No RFQs were created or accepted. No production code was edited, no daemon was touched, and nothing was committed or pushed.
- No SQLite database or `-wal`/`-shm` file was opened.
- Every number comes from inline `jq` passes over sibling extract files dated Dec 26 or earlier. The Dec 27+ holdout stays sealed.
- `python3` needed approval in this runner, so the v2 prototype `CLA-687_scripts/cla687_pricing_exec_gate_v2.py` was **not executed**. A separate read-only reviewer desk-checked the CLA-655 v1 prototype (§5).

Builds on: `research/claude_architect/reports/cla-655_live_and_sharp_market_integration_b_pricing_devigging_execut.md` (P1–P4, 82 looks, schema `cla655.pricing_exec_live.v1`). CLA-655 is not repeated here. This pass adds new data (full quote paths, Kalshi tail-total legs joined to a walk-forward tail model, and a cleaned halftime panel) and new walk-forward tests.

---

## 0. Verdict

| CLA-655 claim | Pass-2 test (new data) | Result | Verdict |
|---|---|---|---|
| **Item 6/8:** the walk-forward weight on Kalshi's own move is 1.0; the last mid holds all the information | **T1:** a full-path, two-component walk-forward (last move + earlier move) over the last tight mid. 30,584 legs from `CLA-675 paths.jsonl`, 13,406 test rows | Brier change vs the last mid: NBA +0.00013 (SE 0.00008), NCAAB +0.00006 (0.00007), NHL NO +0.00001 (0.00017). Path information never helps. | **Confirmed, reject any move/path offset** |
| **S655-3** (shadow): NHL NO-side falls partly revert | **T5:** split-half replication on full paths | Dec 3–15: −0.7 pp (SE 4.2, 82 legs). Dec 16–26: +12.8 pp (31 legs, 4 dates, all hit). The walk-forward betas are negative, but the Brier gain is 0. | **Retire S655-3** |
| **Item 5:** halftime skew; a normal NO Over over-claims (NCAAB 89.1 vs YES 93.8) | **T4:** the same test after removing **9 corrupt `g628_ncaab` rows**, plus 5 expanding weekly folds (1,372 test games) and a two-piece normal arm | Clean single split: NO90 90.0 vs YES90 92.5, so the gap is 2.5 pp, not 4.7. Over the folds, the **two-piece normal is calibrated at all four claims** (91.0 / 94.5 / 90.3 / 95.6 vs 90 / 95 / 90 / 95). The plain normal over-covers YES 95 (97.3, z 3.9). The empirical arm under-covers NO 90 (87.8, z −2.7). | **Revise:** skew is real (clean skew 0.63), CLA-655's size was inflated by corrupt rows, and a two-piece normal fixes both tails. In-play legs stay blocked, so this only changes the G7 spec. |
| **Item 5, pregame mirror:** does a skew-aware tail model beat the Kalshi mid on tail-total boosters? | **T2:** 4,536 tight NCAAB total legs (`nc643`), each with a walk-forward pregame tail probability from 3 arms × 2 anchors (DK close or open) | The Kalshi mid has the best Brier on NO Over, beating all 6 arms (0.08742). Every walk-forward blend loses to the mid. One cell (YES Over, empirical-on-close at least 2 pp above the mid) hits +8.9 pp (SE 1.9, 71 legs), but **it is DK-close look-ahead**: 90% of it is a close move toward the leg after the last Kalshi quote, and the clean open-anchored twin is −0.4 pp (SE 3.5, 185 legs). | **Reject as a price.** Shadow lead **S687-1** (live book move, YES Over) needs per-book timestamps. |
| **Item 7:** rank on the mid, not the ask; the ask runs about 1 pp rich | **T3:** calibration by class × band (30,584 legs). **T6:** Dabble 16 ranking replay. | The mid is calibrated in every main class at 85–90 / 90–95 / 95+ (all 90–95: 92.23 hit vs 92.18 mid, n 6,279). The ask is 1.0–1.1 pp rich. Dabble 16 hits are the same for any ranking key (15.1–15.3 vs 15.34–15.36 expected, 19 dates). | **Confirmed:** p_leg = tight mid. The `leg_rank_p` ask blend costs nothing pregame and only matters in play, where legs are blocked anyway. |
| CLA-655 prototype v1 | Desk check (24 defects: 6 BLOCKER, 10 MAJOR, 8 MINOR) | It would run, but on a real pool every leg would HOLD. It blocks *healthy* props (`injury_status None` is the healthy value), reads phase from a start time that runs 3 h late, applies no floor, and lets a 0.0 ask become the anchor. | **Superseded by v2** (`cla687.pricing_exec_live.v2`) |

**Bottom line for winning each leg.** Nothing in pricing, devig or execution beats the current tight Kalshi mid as the leg probability, whether the move is in-sample, out-of-sample or along the path. No look in this pass reaches the promotion bar as an edge against a Kalshi price: 192 looks, Holm bar |z| ≈ 3.65, 0 promoted. The useful outputs are corrections:
1. CLA-655's halftime asymmetry was about half data corruption.
2. If we ever re-price in play, use a two-piece normal, not a symmetric one.
3. S655-3 is retired.
4. The v1 gate's injury and phase logic would have blocked healthy legs and passed in-play ones; v2 fixes both.

---

## 1. Scope, data and leakage control

- **Sports.**
  - NBA, NHL and NCAAB carry the leg-level tests; the Kalshi tracker quotes only those.
  - NFL, NCAAF and MLB have no tracker quotes in the window. They inherit the gate spec by citation: CLA-191 (MLB `normal_tail_under` −2.3 pp), CLA-594, and CLA-650 (NFL steam 0% computable).
  - NCAAB is reported for research only; it stays off live tickets and Dabble.
  - Soccer, tennis and UFC are out of scope and absent from every input.
- **Inputs** (read-only extracts, all ≤ Dec 26):

| Extract | Rows used | Window | Used for |
|---|---|---|---|
| `CLA-675_scripts/paths.jsonl` → `lp687.jsonl` | 30,584 legs; 218k quotes reduced to tight pregame quotes | Dec 3–26 | T1, T3, T5, T6 |
| `CLA-643_scripts/nc643.jsonl` | 7,246 NCAAB total legs (4,536 tight, 0.80–0.985) | Dec 3–23 | T2 |
| `CLA-628_scripts/g628_{nba,ncaab}.jsonl` | 344 NBA and 2,224 clean NCAAB games (9 corrupt removed) | Oct–Dec 26 | T2 training residuals, T4 |

- **Walk-forward designs.**
  - **T1:** expanding window, refit on every test date from earlier dates only (first 5 dates are burn-in).
  - **T2:** the tail model for date D uses only `g628` games with slate < D. The blend weight is refit per date from earlier dates.
  - **T4:** expanding weekly folds (NBA: 3 folds; NCAAB: 5 folds), each trained on everything before the cut.
  - **T3, T5, T6:** descriptive calibration against prices known at the quote, with no fitted parameter.
  - Every SE is clustered by game unless marked binomial.
- **Information timing.**
  - Every Kalshi price is a pregame quote stamped before tip (ts < tip).
  - `paths.jsonl` quote stamps and `tip` are both PT wall-clock parsed as UTC (true epoch − 28,800 s; CLA-654, CLA-686). Because both carry the same shift, `ts < tip` and the hours-to-tip are internally correct. No ESPN or Odds API true-epoch stamp is compared against them in this pass.
  - The **DK close** used in T2's `*c` arms is *not* known at the last Kalshi quote (median 50 min before tip). Those arms are flagged as look-ahead, and the open-anchored twins (`*o`) are the clean versions.
  - T4 uses the first-half score and the DK close, both known at halftime.

---

## 2. A data trap that changes CLA-655 P3

`CLA-628_scripts/g628_ncaab.jsonl` contains 9 corrupt rows:
- 8 have `h1 = h2 = 0` with a real final total, for example 401920378 (ft 181) and 401920313 (Dec 12).
- 1 has `h1 = 150, h2 = 157` (401925079).

In the halftime regression, x = h1 − tc/2 ≈ −70 on these rows: about 5 residual SDs from the centre, so the leverage is enormous.

| NCAAB training before Dec 5 | n | slope b | intercept a |
|---|---|---|---|
| CLA-655 as run (`u = h2 − tc/2`, corrupt rows in) | 1,459 | **0.337** | 5.56 |
| Clean (`h1, h2 > 20`, `ft = h1 + h2`) | 1,451 | **0.127** | 4.88 |
| Corrupt rows in, target `ft − h1 − tc/2` | 1,459 | −0.137 | 4.06 |

Eight bad rows out of 1,459 swing the slope across zero, depending on how the target is written. Any sibling that reused `g628_ncaab` for halftime work should re-run with the filter `h1 > 20 and h2 > 20 and (ft == null or ft == h1 + h2)`. That includes CLA-628 D2 and CLA-655 P3, and possibly CLA-656's halftime script. No NBA row is affected.

---

## 3. New measurements

### T1. Full-path move weighting (items 6 and 8), walk-forward

Model: `p = m_last + b1·(m_last − m_prev) + b2·(m_prev − m_first)`, with b1 and b2 refit each test date by OLS on earlier dates. All quotes are tight pregame quotes, and the last mid is 0.80–0.985. This goes past CLA-655 P2, which saw only the first and last quotes (its limitation 3).

| Fit group | Test rows | Games | Hit | Brier last mid | Brier WF | ΔBrier (SE) | b1, b2 at start / middle / end |
|---|---|---|---|---|---|---|---|
| NBA | 6,792 | 94 | 88.0 | 0.10271 | 0.10283 | +0.00013 (0.00008) | (−0.28, −0.80) / (0.31, −0.30) / (−0.09, −0.27) |
| NCAAB | 5,725 | 483 | 90.6 | 0.08171 | 0.08177 | +0.00006 (0.00007) | (−0.10, 0.51) / (−0.17, 0.36) / (0.28, 0.37) |
| NHL NO | 889 | 69 | 90.9 | 0.08357 | 0.08358 | +0.00001 (0.00017) | (−1.14, 0.06) / (−0.39, −0.48) / (−0.48, −1.31) |
| NHL YES | 0 | | | | | | Only 3 legs |

Readings:
- The weights wander in sign from date to date and never earn Brier. The path adds nothing beyond the last mid, including the last hop and intraday reversals.
- NHL NO betas stay negative (reversion), but the gain is zero to 5 decimals. This is the walk-forward form of S655-3, and it fails.

### T5. S655-3 replication and NHL NO bands (descriptive, split-half)

| NHL NO points, last mid 0.80–0.985 | n | Games | Dates | Hit | First mid | Last mid | Hit − last (SE) |
|---|---|---|---|---|---|---|---|
| Fell ≥ 2c, first → last (S655-3) | 113 | 61 | 14 | 90.3 | 89.8 | 87.3 | +3.0 (3.2) |
| … Dec 3–15 | 82 | 44 | 10 | 86.6 | 89.9 | 87.3 | **−0.7 (4.2)** |
| … Dec 16–26 | 31 | 17 | 4 | 100 | 89.5 | 87.2 | +12.8 (0.7) |
| Fell 1–1.5c | 301 | 94 | 15 | 90.4 | 88.7 | 87.5 | +2.9 (1.7) |
| Flat | 890 | 110 | 15 | 89.4 | 88.2 | 88.2 | +1.3 (1.2) |
| Rose ≥ 1c | 213 | 80 | 15 | 89.2 | 86.1 | 87.5 | +1.7 (2.1) |
| Band 80–85, all | 416 | 109 | 15 | 88.0 | 82.8 | 82.6 | **+5.4 (1.9)** |
| … Dec 3–15 / Dec 16–26 | 299 / 117 | 79 / 30 | | 88.0 / 88.0 | | 82.6 / 82.4 | +5.3 (2.1) / +5.7 (3.9) |
| Band 80–85 and fell ≥ 2c | 34 | 30 | 12 | 97.1 | 85.2 | 82.5 | +14.6 (3.0); halves 23/24 and 10/10 |
| Band 90+ and fell ≥ 2c | 30 | 26 | 9 | 86.7 | 94.7 | 92.3 | −5.6 (6.3) |

Readings:
- **S655-3 is retired.** Its effect sits entirely in four late dates, and the first half is −0.7.
- The persistent NHL fact is a **level** effect, not a move effect: NHL NO points ceilings at 80–85c hit about 88%, the same in both halves (t 2.9). This matches CLA-637's "NHL points NO" note.
- The nested "80–85 and fell" cell (33 of 34) is post hoc and sits inside a retired family. It is logged as shadow lead **S687-2**, with no promotion path below 85c, and the standing order "no player NO ceiling traps" keeps these legs off tickets anyway.
- At 90c+, falls behave the opposite way (−5.6), so there is no "fade the NHL fall" rule at ticket prices.

### T2. Pregame tail-total skew vs the Kalshi mid (item 5 mirror; tail-total boosters)

**Arms.**
- For each `nc643` NCAAB total leg, a tail probability for our side comes from the training residuals (`final − DK total`) of `g628` games *before the leg's date*.
- Three model shapes:
  - normal (`n*`);
  - two-piece normal split at the median, with semi-RMS σL and σR (`s*`);
  - empirical (`e*`).
- Each shape is anchored on the DK close (`*c`, look-ahead) or on the DK open (`*o`, clean).
- Legs: last Kalshi mid tight (width ≤ 5c) and 0.80–0.985.
- Pregame skew is small: (mean − median)/SD ≈ 0.04, against 0.63 at halftime.

| Side | Arm | n | Games | Hit | Mean p | Hit − p (SE) | Brier |
|---|---|---|---|---|---|---|---|
| NO Over (booster class) | **Kalshi mid** | 2,236 | 633 | 90.1 | 89.3 | +0.9 (1.1) | **0.08742** |
| | normal / two-piece / empirical (close) | | | | 88.8 / 87.9 / 89.4 | +1.3 / +2.2 / +0.8 | 0.08782 / 0.08820 / 0.08767 |
| | normal / two-piece / empirical (open) | | | | 89.2 / 88.3 / 89.7 | +0.9 / +1.8 / +0.4 | 0.08784 / 0.08807 / 0.08771 |
| YES Over | **Kalshi mid** | 2,300 | 657 | 88.4 | 89.2 | −0.8 (1.1) | 0.09994 |
| | normal / two-piece / empirical (close) | | | | 88.0 / 88.4 / 88.4 | +0.4 / 0.0 / 0.0 | 0.09971 / 0.09975 / **0.09967** |
| | normal / two-piece / empirical (open) | | | | 87.1 / 87.6 / 87.5 | +1.3 / +0.8 / +0.9 | 0.10089 / 0.10083 / 0.10101 |

The 90%+ band table (Kalshi mid vs arms):

| Side | Mid band | n | Games | Hit | Mid | Normal (close) | Two-piece (close) | Empirical (close) | Hit − mid (SE) |
|---|---|---|---|---|---|---|---|---|---|
| NO Over | 85–90 | 761 | 514 | 88.7 | 87.6 | 87.2 | 86.2 | 87.9 | +1.1 (1.6) |
| NO Over | **90–95** | 773 | 494 | **93.1** | 91.9 | 91.5 | 90.6 | 91.7 | +1.3 (1.3) |
| NO Over | 95+ | 287 | 164 | 95.5 | 96.6 | 96.2 | 95.5 | 96.0 | −1.1 (2.0) |
| YES Over | 85–90 | 615 | 516 | 84.9 | 87.2 | 86.1 | 86.5 | 86.2 | −2.4 (1.7) |
| YES Over | **90–95** | 970 | 625 | **91.8** | 92.0 | 90.8 | 91.2 | 91.6 | −0.3 (1.2) |
| YES Over | 95+ | 238 | 170 | 97.1 | 96.1 | 95.3 | 95.7 | 95.9 | +1.0 (1.1) |

Walk-forward blend `p = m + w·(arm − m)`, with w refit per date:

| Side | Arm | Test n | w first → middle → last | Brier mid | Brier WF |
|---|---|---|---|---|---|
| NO | two-piece (close) | 1,544 | −0.69 → −0.65 → −0.49 | 0.09649 | 0.09656 |
| NO | empirical (close) | 1,544 | 1.59 → −0.11 → −0.21 | 0.09649 | 0.09692 |
| NO | two-piece (open) | 1,544 | −0.26 → −0.13 → 0.13 | 0.09649 | 0.09659 |
| YES | empirical (close) | 1,641 | 1.67 → 0.84 → 0.91 | 0.09658 | 0.09672 |
| YES | two-piece (open) | 1,641 | 0.91 → 0.34 → 0.04 | 0.09658 | 0.09696 |

(8 blend arms in all, every one worse than the mid. See `t2_tail_skew_vs_mid.json`.)

Disagreement drill (`t2b_disagree_drill.json`):

| Cell | n | Games | Dates | Hit | Mid | Hit − mid (SE) | DK move aligned with leg, share > 0 |
|---|---|---|---|---|---|---|---|
| YES, empirical (close) − mid ≥ 2 pp | 71 | 42 | 12 | 97.2 | 88.3 | +8.9 (1.9) | 90% (mean +3.4 pts) |
| … Dec 3–13 / Dec 14–23 | 36 / 35 | | 7 / 5 | 94.4 / 100 | | +5.9 (3.4) / +11.9 | |
| … last quote ≤ 60 min before tip | 38 | 22 | | 97.4 | 88.1 | +9.3 (2.6) | 92% |
| **YES, empirical (open) − mid ≥ 2 pp (clean)** | 185 | 82 | 18 | 87.0 | 87.4 | **−0.4 (3.5)** | 1% |
| YES, DK aligned move ≥ 3 pts, all | 460 | | | | | +2.4 (2.1) | 100% |
| … and empirical (close) − mid ≥ 2 pp | 49 | | | | | +10.0 (2.1) | 100% |
| … and empirical (close) − mid < 2 pp | 411 | | | | | +1.5 (2.3) | 100% |
| NO, empirical (open) − mid ≥ 2 pp | 561 | 259 | 19 | 87.9 | 86.0 | +1.9 (2.2) | 1% |
| All legs, last quote ≤ 60 min | 3,175 | 621 | 18 | 88.6 | 88.9 | −0.4 (0.8) | |

Readings:
- **For the NO Over booster class the Kalshi mid is the best price.** All six tail arms are worse by Brier. The skew-aware two-piece is the worst on NO: pregame, it pulls NO Over probabilities 1.4 pp *below* the hit rate.
  - The pregame full-game residual is nearly symmetric. The halftime skew does not carry over to pregame tails.
  - CLA-191's MLB median/mean bias is a different thing: an MLB median anchor, which stays in G7.
- **The +8.9 YES-Over cell is look-ahead.** It needs the DK close, and 90% of its legs had the close move 3+ points toward the leg *after* the last Kalshi quote. Anchored on the open, the same comparison is −0.4.
  - The real-time version is "the book moved toward a YES Over leg and Kalshi has not followed", which is G5 book steam.
  - G5 cannot be evaluated until per-book `last_update` is carried into the pool (CLA-635, CLA-643, CLA-650).
  - Shadow lead **S687-1**: YES Over only, the trigger is a *re-quote*, not a boost, and NCAAB is research-only. It would have to replicate on NBA/NFL/NCAAF/MLB team totals to matter live.
  - CLA-643's conclusion stands on the full set (DK move absorbed, +2.4, SE 2.1).

### T3. Leg calibration by class and band (item 7; 90%+ legs, protected floors, NO ceilings, tail totals)

Last tight pregame quote, mid 0.80–0.985, pooled across sports (sport rows in `t3_class_band_calib.json`):

| Class | Band | n | Games | Hit | Mid | Ask | Hit − mid (SE) | Hit − ask | Brier mid / ask |
|---|---|---|---|---|---|---|---|---|---|
| Prop YES floor (NBA standard twin of *PROT) | 85–90 | 1,107 | 118 | 89.2 | 87.4 | 88.3 | +1.7 (1.0) | +0.8 | 0.0970 / 0.0969 |
| | **90–95** | 802 | 117 | **92.0** | 92.0 | 92.8 | **+0.1 (1.0)** | −0.8 | 0.0734 / 0.0734 |
| | 95+ | 105 | 74 | 95.2 | 96.1 | 97.2 | −0.9 (2.0) | −1.9 | 0.0452 / 0.0455 |
| Prop NO ceiling | 85–90 | 2,551 | 227 | 88.0 | 87.4 | 88.3 | +0.5 (0.7) | −0.3 | 0.1057 / 0.1057 |
| | **90–95** | 2,457 | 225 | **92.6** | 92.2 | 93.1 | +0.4 (0.6) | −0.6 | 0.0691 / 0.0691 |
| | 95+ | 895 | 143 | 96.1 | 96.1 | 97.2 | 0.0 (0.7) | −1.1 | 0.0377 / 0.0378 |
| Tail total NO Over (NCAAB) | 90–95 | 821 | 516 | 92.8 | 91.9 | 93.3 | +0.9 (1.3) | −0.5 | 0.0662 / 0.0661 |
| | 95+ | 312 | 178 | 94.6 | 96.6 | 98.0 | −2.0 (2.1) | −3.5 | 0.0523 / 0.0532 |
| Tail total YES Over (NCAAB) | 90–95 | 991 | 628 | 91.5 | 92.0 | 93.4 | −0.5 (1.2) | −1.9 | 0.0775 / 0.0778 |
| | 95+ | 247 | 175 | 96.8 | 96.1 | 97.5 | +0.7 (1.1) | −0.8 | 0.0310 / 0.0310 |
| Spread NO (NCAAB) | 90–95 | 1,020 | 633 | 91.6 | 92.6 | 93.7 | −1.0 (0.9) | −2.2 | 0.0774 / 0.0779 |
| | 95+ | 1,747 | 641 | 97.7 | 96.8 | 98.0 | +1.0 (0.4) | −0.3 | 0.0224 / 0.0223 |
| Spread YES (NCAAB) | 95+ | 221 | 141 | 99.1 | 96.8 | 97.9 | +2.3 (0.6) | +1.2 | 0.0096 / 0.0092 |
| **All classes** | 85–90 | 5,859 | 903 | 87.8 | 87.4 | 88.4 | +0.4 (0.5) | −0.6 | 0.1070 / 0.1071 |
| | **90–95** | 6,279 | 902 | **92.2** | 92.2 | 93.3 | **+0.1 (0.4)** | −1.0 | 0.0716 / 0.0718 |
| | 95+ | 3,633 | 828 | 97.1 | 96.6 | 97.7 | +0.5 (0.3) | −0.7 | 0.0286 / 0.0286 |

Readings:
- **The tight mid is the calibrated leg probability in every class and band**, to within the SE.
  - The ask runs 0.6–1.1 pp rich at 85%+ and up to 3.5 pp rich on wide-ish 95+ NCAAB NO Over books.
  - Devig has nothing to add on Kalshi legs beyond the mid; CLA-191, CLA-281 and CLA-655 agree.
- **Protected floors.** The tracker does not quote *PROT, so the rows here are the standard twins. CLA-303 found *PROT mid = standard mid. A twin at 90–95 hits at its mid (92.0 vs 92.0), so a *PROT YES priced at 92 would hit about 92%. That is why the 96c *PROT ask floor (CLA-276, CLA-296) stays: it is a structural rule, and nothing here weakens it.
- NCAAB spread YES 95+ (+2.3, t 3.5) is the largest cell. NCAAB is excluded from live tickets, and the cell is one of 63 looks, below the Holm bar at 192 looks. It is logged, not pursued.

### T4. Halftime tails on clean data (item 5, CLA-655 P3 re-run)

Arms at each claim (NO: final < rung; YES: final > rung):
- normal: `c ± z·σ`;
- **two-piece:** `c + M + z·σR` for NO, `c + M − z·σL` for YES;
- empirical: training-residual quantiles.

The centre is `c = h1 + tc/2 + a + b·(h1 − tc/2)`.

| Sport, design | Test games | Arm | NO 90 | NO 95 | YES 90 | YES 95 | Mean \|error\| pp |
|---|---|---|---|---|---|---|---|
| NCAAB, single split Dec 5 (clean) | 773 | Normal | 90.0 | 94.4 | 92.5 | 97.0 | 1.3 |
| | | **Two-piece** | 91.8 | 95.2 | 90.6 | 95.2 | 0.7 |
| | | Empirical | 87.8 | 94.4 | 91.3 | 95.6 | 1.2 |
| NCAAB, CLA-655 as run (corrupt rows in) | 774 | Normal | 89.1 | 94.8 | 93.8 | 97.3 | 2.0 |
| **NCAAB, 5 pooled folds (clean)** | **1,372** | Normal | 89.5 | 93.9 | 91.9 | **97.3** (z 3.9) | 1.45 |
| | | **Two-piece** | **91.0** (z 1.2) | **94.5** (z −0.8) | **90.3** (z 0.4) | **95.6** (z 1.0) | **0.60** |
| | | Empirical | **87.8** (z −2.7) | 93.8 | 91.0 | 96.1 | 1.38 |
| NBA, 3 pooled folds | 134 | Normal | 93.3 | 95.5 | 91.8 | 98.5 | 2.0 |
| | | Two-piece | 93.3 | 97.0 | 91.0 | 96.3 | 1.9 |
| | | Empirical | 93.3 | 97.8 | 91.0 | 96.3 | 2.1 |

Binomial SE at n = 1,372 is 0.81 pp at 90% and 0.59 pp at 95%. At NBA n = 134 it is 2.6 pp and 1.9 pp.

Clean NCAAB training fits are stable across the folds: a 4.67–4.94, b 0.10–0.13, σ 12.2–12.5, σL 11.1–11.5, σR 12.8–13.7, skew 0.53–0.67. NBA: b ≈ −0.05 to −0.02, skew 0.33–0.41, σR/σL ≈ 1.14–1.28.

Readings:
- **The asymmetry is real but half as large as CLA-655 reported.** Clean single split: NO90 90.0 vs YES90 92.5, a gap of 2.5 pp (CLA-655: 4.7).
  - The skew itself is larger once the left-tail garbage is removed (0.63 vs 0.27).
  - A symmetric normal therefore over-covers YES floors (97.3 at the 95 claim) and is marginal on NO Over.
- **The two-piece normal fixes both tails out of sample**: within 1.2 SE at all four NCAAB claims across 5 folds.
  - This corrects CLA-655's reading that "neither median shift nor empirical fixes the NO side". The two-piece arm, which CLA-655 did not test, does.
  - The empirical arm is the worst on NO 90 (87.8). It is too thin in the right tail, and it ignores level drift.
- **NBA has too little power** (134 test games). All arms are within about 1 SE.
- **What this does and does not license.**
  - It is self-calibration of a halftime model, not an edge against a Kalshi live mid.
  - The tracker never quotes in play, so the live-mid comparison cannot be run.
  - In-play legs stay blocked (G3). The only change is the **G7 spec**: *if* an in-play tail re-price is ever built, it must be two-piece, and it must still be paper-tested against the live Kalshi mid (S655-2 mirror: right-tail YES breakouts) before any use.

### T6. Dabble 16 ranking replay (Dabble 16-leg accuracy; item 7 ranking key)

Per date: NBA and NHL player legs with mid 0.85–0.97, one leg per player (the player's best by the score), top 16 by the score. NCAAB is excluded. 19 dates have at least 16 players.

| Ranking key | Mean hits of 16 | Mean Σ mid (expected) | All 16 hit | ≥ 15 hit |
|---|---|---|---|---|
| Tight mid | 15.11 | 15.36 | 6 / 19 | 15 / 19 |
| Ask | 15.32 | 15.34 | 10 / 19 | 15 / 19 |
| cal_p (model) | 15.21 | 15.34 | 7 / 19 | 16 / 19 |
| 0.5·cal_p + 0.5·ask (the `leg_rank_p` form) | 15.21 | 15.35 | 7 / 19 | 16 / 19 |

Readings:
- Null. The ask − mid difference is +0.21 hits per date (paired t ≈ 1.5). The keys pick almost the same 16 legs, and the expected hits differ by 0.02.
- All arms are calibrated to the expected count (15.1–15.3 vs 15.34–15.36). With a tight-book filter in place, the ranking key does not matter for Dabble pregame.
- What does matter (CLA-645, CLA-664): re-quote within 15 min before the slip, exactly 16 legs, one per player, and NHL after the goalie window.
- Caveat: Dabble lines are not Kalshi rungs, so this replay is a proxy for leg selection only.

---

## 4. What carries forward from CLA-655 unchanged

The following stand; they were cited, not re-derived:
- **Taker spread:** 0.8 pp per leg, about 0.009 log (CLA-655 P1). T3 confirms: ask − mid ≈ 1.0 pp at 90–95 in every class.
- **In-play cushion chase:** 20+ min in play, −10.4 pp vs the fill ask (CLA-655 P4). CLA-671 found the minute split unstable, and CLA-677 measured −3.3 pp on 436 in-game legs. **Rule:** pregame legs only, with in-play status recomputed at submission.
- **RFQ markup:** multiplicative, about 0.40 log per ticket (CLA-470, CLA-670). The CLA-470 accept rule (fair ticks ≥ 5, Π anchor ÷ quote ≥ 0.35) stays shadow.
- **Book freshness is unaudited:** `sharp_age_min` is the cache mtime; Odds API `last_update` is the poll stamp; the pool has no book stamp (CLA-635, CLA-646, CLA-643). G5 stays NOT_EVALUATED.

---

## 5. Desk check of CLA-655's prototype (v1) and the v2 fixes

A read-only reviewer checked `CLA-655_scripts/cla655_pricing_exec_live_gate.py` against CLA-655 §5/§7 and against the later gates (CLA-671, CLA-680). It found **24 defects: 6 BLOCKER, 10 MAJOR, 8 MINOR.** The file imports and runs. On a real prewarm pool, every leg would come out HOLD_REQUOTE (no quote-stamp field), and `dabble16` would return n = 0.

| # | Severity | v1 defect | v2 fix (`cla687_pricing_exec_gate_v2.py`) |
|---|---|---|---|
| 1 | BLOCKER | `injury_status is None` → BLOCK_NOT_FOUND. But the pool writes `None` for a **found, healthy** player (`prewarm_pool.py:556`), and a not-found player has no key and passes. | Uses an explicit `injury_found` marker. False → BLOCK_NOT_FOUND; missing → NOT_EVALUATED + HOLD. |
| 2 | BLOCKER | Phase comes from `start_utc`/`tip` (Kalshi occurrence time, about 3 h late: CLA-649). A missing start → pregame. | Requires `event_start_verified`; also reads `phase=="live"`, `is_live` and `live`. No start → NOT_EVALUATED + HOLD. |
| 3 | BLOCKER | No 85/90 floor anywhere, so legs below the floor pass. | `--floor`, compared on p_leg in integer half-cents, giving BLOCK_BELOW_FLOOR. |
| 4 | BLOCKER | Float-difference thresholds: 0.96 − 0.93 < 0.03 misses an exact 3c chase, and 0.93 − 0.95 misses an exact 2c fall. | All thresholds in integer half-cents (`hc()`). |
| 5 | BLOCKER | A 0.0 ask (the pool's `or 0.0`) becomes the anchor. | ask ≤ 0 or ≥ 1 → BLOCK_NO_QUOTE. |
| 6 | BLOCKER | No check that a YES prop is `*PROT` (standing order). | BLOCK_YES_PROP_NOT_PROT; the *PROT ask must be ≥ 96c. |
| 7 | MAJOR | NO-side prices are never derived from YES. | NO ask = 1 − YES bid, NO bid = 1 − YES ask. |
| 8 | MAJOR | Sport matched by label only; a mislabelled KXNCAAMB ticker passes. | Alias map plus an NCAAB series-prefix override. |
| 9 | MAJOR | G5: no book-stamp age check, poll-stamp equality not flagged, missing Kalshi 15-min mid passes, keyed by ticker rather than ticker:side. | Each case → NOT_EVALUATED; side info keyed `ticker:side`. |
| 10–11 | MAJOR | A bad news stamp passes G6; an in-play leg with no pregame anchor → SHADOW. | NOT_EVALUATED + HOLD; BLOCK_INPLAY_NO_ANCHOR. |
| 12 | MAJOR | A naive PT stamp read as UTC gives a negative age, which passes G2/G3. | Naive ISO → None; age < −1 min → NOT_EVALUATED. |
| 13 | MAJOR | Downstream treats NOT_EVALUATED in G4–G6 as a silent PASS. | Per-row `not_evaluated` list and a summary `not_evaluated_by_gate`. |
| 14 | MAJOR | `ticket_accept` multiplies over all PASS legs in the pool. | Takes the actual ticket's legs. |
| 15 | MAJOR | One-per-player key is the ticker stem, so PTS / PTSPROT / REB count as different players. | Key on (sport, game_key, normalised player). |
| 16 | MAJOR | G1_prot and G7 are not recorded when they do not apply. | NOT_APPLICABLE recorded. |
| 17–24 | MINOR | Tax None on an ask anchor; a crossed book counted as tight; epoch-ms crash; `bool("false")`; book age filled when NOT_EVALUATED; docstring drift; generator reused; spec items not implemented. | Fixed, or listed as out of scope. Exposure caps and switch-player stay in the ticket builder. |

---

## 6. Specification v2 (changes from CLA-655 §5 only)

### 6.1 Feature definitions (new or changed)

| Feature | Definition |
|---|---|
| `hc(p)` | `round(p × 200)`, integer half-cents. **Every** threshold is compared in `hc`. |
| `p_leg` | Tight mid if `hc(bid) ≥ 60` and `hc(ask) − hc(bid) ≤ 10`; the ask if `hc(bid) < 60`; NOT_PRICEABLE if wider than 5c or crossed; BLOCK_NO_QUOTE if the ask is ≤ 0 or ≥ 1 |
| `phase` | `inplay` if `now ≥ event_start_verified`, or any of `phase=="live"`, `is_live`, `live`. `unknown` if there is no verified start and no live flag. **Recomputed at submission.** |
| `injury_found` | Explicit boolean from the injury join. `injury_status = None` means healthy, never "not found". |
| `player_key` | (sport, game_key, lower-cased player with dots removed and whitespace collapsed) |
| `tail_model` (G7, research only) | Two-piece normal: centre `c`, median offset M, semi-RMS σL and σR fitted on clean training games (`h1, h2 > 20`, `ft = h1 + h2`). NO rung at claim q: `c + M + Φ⁻¹(q)·σR`. YES rung: `c + M − Φ⁻¹(q)·σL`. |

### 6.2 Gate table v2 (first failing gate decides; every gate is recorded; boost = 0 always)

| Gate | Condition | Action |
|---|---|---|
| G0 | Sport not in the core 6 / NCAAB (label or series prefix) | BLOCK_SCOPE / EXCLUDED_LIVE |
| G1 anchor | No or invalid quote; crossed; width > 10 hc; `hc(bid) < 60` | BLOCK_NO_QUOTE; NOT_PRICEABLE; NOT_PRICEABLE; anchor = ask (FLAG) |
| G1 *PROT | YES prop not *PROT; *PROT ask < 192 hc | BLOCK_YES_PROP_NOT_PROT; BLOCK_PROT_UNDER_96 |
| G1 floor | `hc(p_leg) < hc(floor)` (Blaine's floor, for example 0.85 or 0.90) | BLOCK_BELOW_FLOOR |
| G2 | Quote stamp missing, in the future, or > 15 min old | HOLD_REQUOTE |
| G3 | Phase unknown | HOLD_REQUOTE (NOT_EVALUATED) |
| G3 | In play: quote > 2 min old; no pregame anchor; `hc(ask) − hc(last_pregame_mid) ≥ 6`; otherwise | BLOCK_INPLAY_STALE; BLOCK_INPLAY_NO_ANCHOR; BLOCK_CUSHION_CHASE; SHADOW_INPLAY |
| G4 | `hc(mid_screen) ≥ 180` and the move since screen ≤ −4 hc | Re-screen at the current mid (the floor is re-applied by G1). **No move offset: T1 null.** |
| G5 | Book stamp missing, equal to the poll stamp, or > 10 min old; or the Kalshi 15-min mid missing | NOT_EVALUATED (never PASS) |
| G5 | Book move ≤ −3 pts in 15 min and Kalshi moved < 2 hc | HOLD_REQUOTE |
| G6 | Prop with `injury_found == False` / marker missing / bad stamp / status change ≤ 30 min | BLOCK_NOT_FOUND / HOLD / HOLD / HOLD |
| G7 | In-play tail total; MLB `normal_tail_under` | FLAG; use the live mid only. Any future in-play re-price must be two-piece (T4). |
| G8 | Ticket accept (actual ticket legs): fair ticks < 5 or `rfq_multiple / fair < 0.35` | Ticket FLAG (shadow) |

**Removed from consideration this pass:**
- S655-3 NHL NO fall reversion (retired).
- Any Kalshi path, momentum or reversion weight (T1).
- Any pregame tail-model blend over the Kalshi mid on totals (T2).
- Any ask-based ranking concern pregame (T6).

### 6.3 Pseudocode (v2)

```
now = utc_now()
for leg in pool:                                   # GET-only quotes, stamped by us
    row = evaluate_leg(leg, side_info[ticker:side], now, hc(floor))
    # first failing gate sets action; all gates recorded; NOT_EVALUATED listed per row
holds = [r for r in rows if r.action == HOLD_REQUOTE]
sleep 5 min; re-GET holds; re-evaluate once; drop still-held legs
survivors = [r for r in rows if r.action == PASS]  # NOT_EVALUATED in G4/G5 allowed only if counted
ticket: rank survivors by p_leg; one leg per player_key; exposure caps;
        if the safer rung of a player is at cap -> switch player, never a tighter rung
        recompute phase for every leg at submission; ticket_accept(ticket_legs, rfq_multiple) (shadow)
dabble: exactly 16 PASS legs, one per player_key, ranked by p_leg, re-quoted <= 15 min before
        the slip, NHL after ~2:30 PM PT goalie confirmations; complete=false (never pad) if < 16
emit summary: actions, not_evaluated_by_gate, dabble16
```

### 6.4 Shadow-output schema `cla687.pricing_exec_live.v2`

Same as `cla655.pricing_exec_live.v1` §7, with these changes:

| Field | Type | Change |
|---|---|---|
| `schema` | str | `cla687.pricing_exec_live.v2` |
| `gates` | {gate: PASS/FAIL/FLAG/NOT_EVALUATED/NOT_APPLICABLE} | Adds `G1_floor` and `NOT_APPLICABLE` |
| `not_evaluated` | [str] | **New**: gates that had no data |
| `player_key` | [sport, game_key, player] | **New**: one-per-player key |
| `mid_move_since_screen_hc` | int | Replaces the float `mid_move_since_screen` |
| `book_last_update_age_min`, `book_move_pts` | float/null | Null unless G5 was evaluated |
| `taker_tax_log` | float | 0.0 on an ask anchor (was null) |
| Summary `not_evaluated_by_gate` | {gate: count} | **New** |
| Summary `dabble16` | {n, complete, expected_hits, legs} | `complete=false` when fewer than 16; never padded |

Post-mortem join keys: unchanged, `ticker:side` + `decided_at` ↔ `data/real_bets/<slate>_<label>.json` and `data/real_kalshi_combos.jsonl` (read-only).

---

## 7. Impact by objective

| Objective | Pass-2 finding | Action |
|---|---|---|
| **Protected star floors (*PROT YES)** | Standard twins hit at the mid in every band (90–95: 92.0 vs 92.0). The mid gives the *PROT no extra cushion. | Keep the 96c *PROT ask floor. v2 adds the missing "YES prop must be *PROT" block, which v1 lacked. |
| **Right-tail breakouts** | Halftime skew is real (0.63). A symmetric in-play model under-states the right tail; the two-piece fixes calibration. Pregame skew is about 0. | No in-play legs. S655-2 (player-level right-tail YES in play) stays an untested shadow lead. |
| **Extreme tail-total / spread boosters** | NO Over: the Kalshi mid beats every tail model (Brier 0.08742) and is calibrated at 90–95 (93.1 vs 91.9). The YES-Over "model above mid" cell is DK-close look-ahead. | p_leg = tight mid. S687-1 is a re-quote trigger only, pending live book stamps. |
| **Dabble 16 accuracy** | Ranking key is null (15.1–15.3 hits vs 15.35 expected). | Rank by p_leg; exactly 16; re-quote ≤ 15 min before; NHL after goalies. v2 `dabble16` never pads. |
| **Combo multiplier efficiency** | Ask − mid ≈ 1.0 pp per leg (about 0.01 log), negligible against the 0.40-log RFQ markup. | The levers stay pregame-only legs, single-sport tickets and the RFQ accept rule (CLA-470, CLA-645, CLA-670). |
| **Pre-bet / post-mortem audit** | v1 would have blocked healthy props, passed in-play legs and let 0.0 asks through. NOT_EVALUATED was silently treated as PASS. | v2 counts NOT_EVALUATED per gate per slate; the post-mortem reports hit − p_leg by gate action. |

---

## 8. Promotion criteria and forward test

These need Blaine's sign-off before any live wiring. None of them is a price change.

| Item | Status | Forward claim / pass bar |
|---|---|---|
| G1 floor on p_leg, half-cent thresholds, *PROT YES check, NO-side derivation, phase recompute, `injury_found` | Process fixes (bugs in the shadow prototype, not edges) | Shadow-log v2 on 5 forward slates: 0 PASS legs with an invalid quote, unprotected YES props or below-floor p_leg; NOT_EVALUATED counts reported per gate |
| G3 in-play blocks | Unchanged from CLA-655, CLA-671, CLA-677 | t ≤ −3.0 on at least 150 blocked legs across 30 games |
| G7 two-piece tail model (research only) | Self-calibrated (T4) | Before any use: player- or team-level halftime legs vs the **live Kalshi mid**, with walk-forward Brier gain t ≥ 3.0 after Holm. Needs live orderbook logging first. |
| S687-1 (YES Over, book toward leg, Kalshi lagging) | Shadow; look-ahead in backtest | Needs per-book `last_update`. Then forward on non-NCAAB totals: re-quoted legs vs the pre-move mid, at least 100 legs, t ≥ 3.0. Re-quote only, never a boost. |
| S687-2 (NHL NO points 80–85c level, +5.4) | Shadow, sub-85, NO-ceiling class | No ticket path (below floor; no NO-ceiling traps). Record only. |
| S655-3 | **Retired** | — |

General rules for every item: count every version in the ledger, use Holm across families, keep one untouched holdout (Dec 27+ stays sealed), paper-test single contracts first, and promote nothing without Blaine's yes.

---

## 9. Multiple-testing ledger (`CLA-687_scripts/multiple_testing_ledger.jsonl`)

| Family | Looks | Largest \|t\| | Note | Promoted |
|---|---|---|---|---|
| T1 path-move walk-forward | 3 | 1.6 (the walk-forward arm is *worse*) | Null | No |
| T2 pregame tail arms vs mid | 46 | 4.75 | DK-close look-ahead; clean twin −0.4 (SE 3.5) | No |
| T2b disagreement drill | 15 | 4.84 | Same family; becomes S687-1 | No |
| T3 class × band calibration | 63 | 3.5 (NCAAB spread YES 95+) | NCAAB excluded; one 106/106 cell has a degenerate SE | No |
| T4 halftime clean folds | 48 | 3.9 (the normal over-covers YES 95) | Self-calibration, not an edge | No |
| T5 S655-3 replication | 13 | 4.9 (a nested 34-leg cell) | Post hoc inside a retired family; S687-2 | No |
| T6 Dabble 16 ranking | 4 | 1.5 | Null | No |
| **Total** | **192** | Holm 5% bar ≈ \|z\| 3.65 | None of the cells over the bar is an edge against a Kalshi price that is clean of look-ahead, replicated, and in a live-eligible class | **0** |

Combined with CLA-655's 82 looks, this topic has 274 looks and 0 promotions.

---

## 10. Red team (Maya) and limitations

1. **T2's best cell is look-ahead by construction.** It needs the DK close, known only at tip. It was kept in the report to show why. The clean open-anchored twin is null, and the real-time analogue (G5) is untestable until book timestamps exist.
2. **T4 is self-calibration.** Halftime legs were never quoted by the tracker, so the two-piece model has not been tested against a Kalshi live mid. It cannot be promoted, only specified.
3. **The corrupt `g628` rows** were found by a slope that would not reproduce. Other sibling extracts may hide similar junk rows (for example zero halves, or a doubled box). Every regression on hand-joined panels should print its leverage outliers.
4. **T1 and T5 use the tracker's sampling cadence** (mean 6.8 quotes per leg, roughly hourly). Moves inside 10 minutes are invisible (CLA-668: tracker cadence 91–137 min). "The path adds nothing" holds at this cadence only.
5. **T3's NBA YES-floor rows are standard twins, not *PROT quotes.** The *PROT claim rests on CLA-303 (*PROT mid = standard mid).
6. **T6 is a Kalshi proxy for Dabble.** Dabble lines and payouts differ. The ranking-key null is about leg selection, not Dabble prices.
7. **NHL is thin** (69–110 games), and NHL YES props are almost absent (3 legs). NFL, NCAAF and MLB have no tracker quotes in the window.
8. **The v2 prototype is unexecuted.** It is a desk-corrected port. Before any shadow run it needs a unit pass (golden rows for each of the 24 defects).

---

## 11. Files

- Report: this file.
- `research/claude_architect/reports/CLA-687_scripts/`:
  - Results: `lp687.jsonl` (leg extract), `t1_path_move_wf.json`, `t2_legs.jsonl`, `t2_tail_skew_vs_mid.json`, `t2b_disagree_drill.json`, `t3_class_band_calib.json`, `t4_halftime_clean.json`, `t5_s6553_nhl_no_replication.json`, `t6_dabble16_rank_replay.json`.
  - `multiple_testing_ledger.jsonl`: 192 looks, 0 promoted.
  - `cla687_pricing_exec_gate_v2.py`: shadow gate v2, schema `cla687.pricing_exec_live.v2`, unexecuted.
  - `README.md`: programs, the data-trap filter and golden values.

Stakes, where mentioned, are in dollars. The research-only hold (Dec 27, 12:36 PM PT) applies: nothing here changes live pools, tickets, Dabble slips or models without Blaine's explicit yes.
