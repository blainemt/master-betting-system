# CLA-555: Cross-Sport Transfer of "Current gaps (from MASTERFINDINGS.md and queue.json)"

**Worker 3, Claude Architect. Written Dec 28, 2026 (about 2:08–2:40 AM PT). Research only.** I placed no bets, created or accepted no RFQs, edited no production code, restarted nothing, committed nothing, and opened no SQLite database or `-wal`/`-shm` file. I read no result for any game dated Dec 27, 2026 or later. `python3` needed approval in this runner, so every number below comes from inline `jq` programs run on existing repo extracts. The programs and outputs are in `CLA-555_scripts/` (see its `README.md`).

---

## 0. Bottom line

The topic is the "Current gaps" heading of `research/discovery/2026-12-24_discovery.md:5-9`. It makes four claims, all measured mostly on NBA and NCAAB. I tested each one in all six core sports.

| # | Claim in the discovery note | Does it transfer? | Evidence (this brief unless cited) |
|---|---|---|---|
| G1 | Executable-price legs are negative after fees | **Yes, in all six sports.** | After the 0.07·p·(1−p) single-contract fee, 14 of 18 tracker cells (NBA, NCAAB, NHL × 85/90/95¢ bands × two periods) lose money at the ask: −0.5% to −5.5% per $1. No positive cell has z ≥ 3. NFL combo legs: −1.95% per $1 (384 legs). NCAAF: −5.1% (45 legs). MLB 2026 K/outs: −2.3 to −4.1¢ per contract (mlb_specialist). |
| G2 | The fix for 90%+ legs is "use the ask or a flat 0.94–0.95" | **The magnitude does not transfer. The working fix is "use the mid", and that holds in every sport.** | The model's 10-leg joint overstatement on model-90%+ legs: NCAAB 1.28x, then 1.50x. NBA 1.07x, then 1.01x. NHL 1.25x, then 0.71x. In a walk-forward blend of model and mid, NCAAB's fitted model weight is 0 on every date. NBA's is about 0.5 and gains nothing (ΔBrier −0.00001, z −0.16). NHL gains −0.00017 (z −1.49). Flat 0.945 is worse than the mid in NCAAB (z 2.77 / 2.47). min(model, mid) is worse than the mid in NCAAB (z 6.47 / 3.78) and NBA (z 2.06 / 2.03). |
| G3 | RFQ fill/fair falls with sport count and same-game concentration | **Only partly.** The sport-count effect goes away once you control for the posted multiple. Same-game stacking and NHL presence remain. | Cited from CLA-184 and CLA-546: the 3-sport residual is −0.10 (SE 0.26) after the posted-multiple control. More than 6 legs per game costs +0.626 log (t 4.5). An NHL leg anywhere on the ticket costs +0.371 log (t 2.4, shadow S546-1). NCAAB +0.198 (t 1.9), NFL +0.104 (t 0.5). NCAAF has 2 observations and MLB has none. |
| G4 | NBA "NO miss0" (rung not reached in the last 20 games) wins +5.90 pp | **No. It is dead in NBA and the wrong sign in NHL.** | NBA, cited from CLA-184: pooled +0.1 pp on 1,204 legs. Dec 26: 61 legs hit 91.8% against a 95.07¢ ask. **New for NHL** (points NO, last 20 games rebuilt from the NHL box, 2,136 of 2,136 legs matched): at 90¢+, zero-reach legs hit 86.3% against a 92.2% mid (−6.0 pp, z −1.63, 80 legs, 56 games). The date-weighted contrast against other NO legs is −7.9 pp (SE 4.9), positive on only 5 of 14 dates. |

**Promotions: 0.** No live rule changes. The standing rules are confirmed in every sport where data exists:

- The Kalshi mid is the leg probability.
- `*PROT` YES needs 96¢+. NFL placed `*PROT` YES hit 17 of 23 against a 90.8¢ ask.
- NCAAB stays off live tickets.
- Rank Dabble legs by mid.
- Do not stack more than 6 legs per game.

**Two new shadow leads (t < 3, not tradable):**

- **S555-1.** NBA and NHL legs where the model is 3+ points above a mid of 80¢+. NBA: +3.6 pp vs the mid (z 1.06, 85 legs). NHL: +6.1 pp (z 2.18, 122 legs, all points NO). In NCAAB the same flag is +0.2 pp (z 0.19, 2,091 legs).
- **S555-2.** NBA legs where the model says 90%+ but the mid is under 90¢. +5.6 pp vs the mid in Dec 3–16 (z 2.36, 164 legs). +2.6 pp in Dec 17–26 (z 1.03, 150 legs).

Both cells sit inside a walk-forward blend that gains nothing overall, so they may be selection noise. About 98 comparisons were run here, so the family-wise bar is |z| ≥ 3.5.

---

## 1. What the topic is, and the hypotheses tested

The auto-replenisher turns each heading of a discovery note into a "Cross-Sport Transfer: <heading>" brief. The heading's four bullets trace back to `research/freebuff_runs/MASTER_FINDINGS.md`, as mapped in CLA-184. CLA-184 walk-forward-tested them and CLA-274 prototyped them. Both were pooled analyses dominated by NBA and NCAAB. This brief asks whether each claim holds sport by sport.

| Hypothesis | Falsifiable form | KPI |
|---|---|---|
| H1 (G1) | In every sport, buying 85¢+ legs at the ask loses after fees | Per-$1 ROI with game-clustered SE, by sport × band × period |
| H2a (G2) | Model overconfidence at 90%+ is the same size in every sport | Mean model p ÷ hit rate, raised to the 10th power, and model-minus-hit gap z |
| H2b (G2) | A per-sport correction (model/mid blend, or a shifted model) fitted on earlier dates beats the mid | Walk-forward ΔBrier against the mid, z ≤ −3 |
| H2c (G2) | Flat 0.945 or min(model, mid) beats the mid on 90¢+ legs | ΔBrier against the mid by sport and period |
| H3 (G3) | RFQ fill/fair depends on sport mix after controlling for the posted multiple | Cited: CLA-184 and CLA-546 regressions |
| H4 (G4) | A NO ceiling whose rung was never reached in the last 20 games beats its price, in NHL as in NBA | Hit minus mid at 90¢+, date-weighted contrast with other NO legs |

---

## 2. Data, windows and method

| Source (read-only) | Sports | What it gives |
|---|---|---|
| `CLA-264_scripts/panel_cls.jsonl` | NBA, NCAAB (to Dec 23), NHL | 32,368 graded tracker legs, Dec 3–26: ask, bid, mid, quote class, model `cal_p` (`c`), game `g`, result `y` |
| `CLA-057_scripts/dataset_a_dedup.jsonl` | NFL, NCAAF, plus others | 9,751 settled Kalshi combo-leg contracts with the ask at quote time. NFL has 384 legs priced 85–99¢; NCAAF has 45 |
| `CLA-264_scripts/shadow_fb_dec26_graded.jsonl` | NFL, NCAAF | Dec 26 ladders: 1 NFL game and 4 bowls |
| `CLA-068_scripts/feat.jsonl` | NHL | 21,600 skater-games, Sept 29–Dec 22, with realized points (used for last-20 rung reach) |
| `research/mlb_specialist/backtests/REPORT.md` | MLB | 2026 Kalshi K/outs edge test after fees, and model vs market Brier (aggregate tables only) |
| CLA-184, CLA-274, CLA-544, CLA-545, CLA-546 reports | all | Cited numbers (RFQ, `*PROT` bands, Dabble replays). Not re-run |

**Method.**

- Every gap is hit minus anchor, with a **game-clustered** standard error. Rungs of one game are not independent.
- The two periods are A (slate on or before Dec 16; Dec 14 for the NHL zero-reach test, so period B is not too small) and B (after, through Dec 26).
- The walk-forward (T3) uses an expanding window. It fits only on dates strictly before each test date, and the first test date is the sixth slate.
- "In-band" means the quote class is not `OUT_OF_BAND` or `NO_BID` and a mid exists. "Tight" is the CLA-264 class (width ≤ 4¢ with a bid).
- The single-contract fee is 0.07·p·(1−p) per contract, unrounded. The rounded production formula (`engine/venue.py`, as quoted by the MLB report) is slightly higher.
- Combo tickets pay no per-leg fee. For parlays, the fee's role is played by the RFQ markup (G3).

**Holdout.** Dec 27+ results are sealed. The Dec 26 shadow file uses only graded Dec 26 rows.

---

## 3. Results

### 3.1 G1: executable prices lose after fees, in every sport

**Tracker legs, tight quotes, 85–99¢** (`t1_fee_roi_tracker.json`). Gap = hit minus ask in pp (z). ROI = per $1 after the single-contract fee.

| Sport | Band | A: n | A: gap (z) | A: ROI | B: n | B: gap (z) | B: ROI | B: gap vs mid (z) |
|---|---|---|---|---|---|---|---|---|
| NBA | 85–90¢ | 1,597 | +0.39 (0.48) | −0.48% | 1,290 | −1.46 (−1.69) | −2.61% | −0.60 (−0.70) |
| NBA | 90–95¢ | 1,531 | −1.05 (−1.81) | −1.70% | 1,407 | +0.86 (1.07) | +0.37% | +1.71 (2.14) |
| NBA | 95–99¢ | 717 | −1.44 (−1.74) | −1.75% | 609 | −1.87 (−1.94) | −2.21% | −0.86 (−0.89) |
| NCAAB | 85–90¢ | 1,307 | −1.51 (−1.52) | −2.65% | 568 | −0.58 (−0.37) | −1.59% | +0.35 (0.22) |
| NCAAB | 90–95¢ | 1,803 | −1.03 (−1.35) | −1.67% | 849 | −1.37 (−1.14) | −2.06% | −0.37 (−0.31) |
| NCAAB | 95–99¢ | 1,512 | −0.38 (−0.72) | −0.64% | 784 | −2.08 (−2.25) | −2.41% | −1.11 (−1.21) |
| NHL | 85–90¢ | 390 | −0.63 (−0.31) | −1.58% | 123 | −1.76 (−0.47) | −2.94% | −0.96 (−0.26) |
| NHL | 90–95¢ | 440 | −0.48 (−0.31) | −1.07% | 133 | +1.98 (0.86) | +1.56% | +2.87 (1.25) |
| NHL | 95–99¢ | 63 | −4.97 (−1.32) | −5.51% | 50 | +4.18 (50 of 50) | +4.08% | n/a |

**Football and baseball.**

| Sport | Source | n (games) | Hit | Ask | Gap (z) | ROI per $1 |
|---|---|---|---|---|---|---|
| NFL | combo legs 85–99¢, Sept 27–Dec 25 | 384 (55) | 89.84% | 90.97¢ | −1.13 (−0.62) | −1.95% |
| NFL | ↳ non-`*PROT` | 361 | 90.86% | 90.99¢ | −0.13 (−0.09) | — |
| NFL | ↳ `*PROT` YES | 23 (4) | 73.9% | 90.76¢ | −16.9 (−1.55) | — |
| NFL | ↳ 90¢+ | 226 | 93.36% | 93.80¢ | −0.44 (−0.28) | — |
| NCAAF | combo legs 85–99¢, Sept 25–Dec 23 | 45 (21) | 86.67% | 90.78¢ | −4.11 (−0.90) | −5.07% |
| NCAAF / NFL | Dec 26 ladders, tight 85¢+ | 83 sides (4 bowls) / 25 (1 game) | — | — | vs mid −4.3 to −21.4 by family; each family is effectively one to four games | — |
| MLB | 2026 K and outs rungs, pre-game ask (mlb_specialist) | 2,237–2,458 rungs | — | — | — | −2.3 to −4.1¢ per contract, except outs NO with model EV > 5¢: +2.1¢ (SE 2.8) |

Read:

- The ask loses everywhere. The only positive cells are in period B (NBA 90–95¢, NHL 90¢+), and none reaches z 3.
- The NHL 90¢+ B cells are the known NHL points NO cell (CLA-184: 145 of 149; CLA-544 S544-2). It is 27 games.
- The MLB market beats the MLB model on Brier: K 0.1597 vs 0.1632, outs 0.2406 vs 0.2467.

So G1 transfers to all six sports. There is no sport where buying 85¢+ legs at the ask is a betting edge by itself.

### 3.2 G2: the 90%+ calibration fix, sport by sport

**Model 90%+ legs** (`t2_model90_by_sport.json`; quote in-band, ask 50–99¢):

| Sport | Period | n (games) | Hit | Model | Mid | Hit − model (z) | Hit − mid (z) | 10-leg overstatement: model | 10-leg overstatement: mid |
|---|---|---|---|---|---|---|---|---|---|
| NBA | A | 2,007 (61) | 92.78 | 93.36 | 92.65 | −0.59 (−0.96) | +0.13 (0.20) | 1.07x | 0.99x |
| NBA | B | 1,884 (56) | 93.31 | 93.38 | 92.56 | −0.07 (−0.11) | +0.75 (1.13) | 1.01x | 0.92x |
| NCAAB | A | 3,021 (491) | 92.06 | 94.38 | 91.82 | **−2.32 (−3.10)** | +0.23 (0.31) | **1.28x** | 0.98x |
| NCAAB | B | 1,579 (238) | 91.01 | 94.78 | 91.95 | **−3.77 (−3.67)** | −0.94 (−0.91) | **1.50x** | 1.11x |
| NHL | A | 535 (83) | 90.47 | 92.48 | 91.20 | −2.01 (−1.38) | −0.74 (−0.50) | 1.25x | 1.08x |
| NHL | B | 187 (27) | 96.26 | 93.08 | 92.05 | +3.18 (1.96) | +4.20 (2.63) | 0.71x | 0.64x |

**Model 90%+ but mid under 90¢:**

| Sport | Period | n | Hit | Model | Mid | Hit − model (z) | Hit − mid (z) |
|---|---|---|---|---|---|---|---|
| NBA | A | 164 | 92.68 | 90.83 | 87.08 | +1.85 (0.80) | **+5.60 (2.36)** |
| NBA | B | 150 | 89.33 | 91.05 | 86.79 | −1.72 (−0.69) | +2.55 (1.03) |
| NCAAB | A | 751 | 85.35 | 93.48 | 85.83 | **−8.12 (−4.66)** | −0.48 (−0.28) |
| NCAAB | B | 399 | 86.47 | 93.65 | 85.40 | **−7.18 (−3.54)** | +1.06 (0.52) |
| NHL | A | 140 | 88.57 | 90.72 | 88.77 | −2.15 (−0.74) | −0.20 (−0.07) |
| NHL | B | 38 | 89.47 | 90.64 | 88.93 | −1.17 (−0.24) | +0.54 (0.11) |

**Anchors on market-90¢+ legs** (mid ≥ 90¢). ΔBrier is anchor minus mid (z); positive means worse than the mid.

| Sport | Period | n | Ask | Model | min(model, mid) | Flat 0.945 |
|---|---|---|---|---|---|---|
| NBA | A | 1,872 | +0.00010 (0.76) | −0.00013 (−1.40) | −0.00008 (−2.06) | +0.00061 (1.91) |
| NBA | B | 1,763 | +0.00009 (0.50) | +0.00013 (1.01) | +0.00004 (2.03) | +0.00001 (0.04) |
| NCAAB | A | 3,258 | +0.00007 (0.43) | **+0.00476 (6.29)** | **+0.00441 (6.47)** | +0.00069 (2.77) |
| NCAAB | B | 1,650 | +0.00079 (2.58) | **+0.00436 (4.15)** | **+0.00368 (3.78)** | +0.00090 (2.47) |
| NHL | A | 399 | +0.00022 (0.74) | +0.00019 (0.53) | −0.00001 (−0.24) | +0.00060 (0.77) |
| NHL | B | 149 | −0.00089 (−4.68) | −0.00080 (−3.01) | +0.00005 (3.27) | −0.00145 (−2.33) |

In NHL period B the mid ran 5.1 pp low (hit 97.99% against 92.85%, 149 legs, **27 games**). Any anchor above the mid wins there, so those z values reflect that one cell, not the anchors themselves.

Joint overstatement on 10 market-90¢+ legs, using the mid: NBA 1.05x / 0.93x, NCAAB 0.95x / 1.11x, NHL 1.09x / 0.58x. These are within noise of 1 everywhere except the NHL period-B cell.

**Walk-forward correction (T3).** Rows are in `t3_wf_blend_rows.jsonl` and the summary in `t3_wf_blend_summary.json`. The blend is p = mid + w_sport·(model − mid), with w = Σ(y − mid)(c − mid) ÷ (Σ(c − mid)² + 0.5), clipped to [0, 1] and fitted on earlier dates. The alternative is a shifted model for model-90%+ legs, with the offset shrunk by n + 200. Legs have mid 80¢+ and are in-band.

| Sport | Test legs (games, dates) | Fitted w (first → last) | Blend ΔBrier vs mid (z) | Model alone (z) | Shifted model (z) | Ask (z) |
|---|---|---|---|---|---|---|
| NBA | 7,889 (99, 13) | 0.51 → 0.48 | −0.00001 (−0.16) | −0.00001 (−0.09) | +0.00001 (0.06) | +0.00010 (1.01) |
| NCAAB | 6,519 (530, 15) | **0 → 0** | 0 (equals the mid) | **+0.00551 (6.46)** | **+0.00513 (6.51)** | +0.00019 (0.85) |
| NHL | 995 (72, 10) | 0.10 → 0.46 | −0.00017 (−1.49) | −0.00051 (−1.15) | −0.00036 (−0.94) | −0.00013 (−0.43) |

Read:

- The "model is overconfident at 90%+" half of G2 is **an NCAAB property**. It is −2.3 to −8.1 pp at z −3.1 to −4.7 in NCAAB, and absent in NBA. In NHL it is unstable and changes sign between periods.
- A sport-specific shift on the model does not repair NCAAB (ΔBrier z 6.51). The model carries no information beyond the mid there (w = 0 on every date).
- In NBA, the model and the mid are interchangeable: a 50/50 blend gains nothing.
- The "use the ask or 0.945" half of G2 also fails to transfer. The ask is never better than the mid outside the NHL period-B cell. Flat 0.945 is worse in NCAAB in both periods. min(model, mid) is significantly worse than the mid in NCAAB and NBA.
- **The rule that transfers is "the mid is the leg probability."** That matches CLA-274 and CLA-544/545.
- **Football and MLB:** there is no model probability on football combo legs (13 of 384 NFL legs carry `pcal`). The MLB specialist reports that the market beats its model on Brier and that raw LightGBM beats isotonic. So the "do not trust the model over the price" lesson holds in MLB too.

### 3.3 G3: RFQ fill/fair by sport (cited, not re-run)

- **CLA-184.** Raw medians are 0.80 / 0.59 / 0.47 for 1 / 2 / 3+ sports. After a posted-multiple bucket control, the 3-sport residual is −0.10 (SE 0.26), and 7+ legs per game is −0.01 forward. The sport-count effect is mostly the posted size.
- **CLA-546** (223 fills, date-clustered):
  - An NHL leg on the ticket costs +0.371 log (SE 0.154, t 2.4). That is about 31% less payout at the same posted product.
  - NCAAB +0.198 (t 1.9). NFL +0.104 (t 0.5).
  - More than 6 legs per game costs +0.626 (t 4.5).
  - The reference maker credits an independent added leg at the product of asks in every sport observed.
  - NCAAF has 2 observations. MLB has none.
- **CLA-274**, return per $1 if every leg hits at its ask, by posted multiple: under 25x 0.82, 25–100x 0.72, 100–300x 0.64, 300–1,000x 0.48, above 1,000x 0.41.

So the multiplier-efficiency gap is **sport-blind at the leg level and sport-specific only through NHL presence**, which is a shadow lead. The same-game concentration term transfers to every sport with fills.

### 3.4 G4: "NO miss0" (zero-reach ceilings), rebuilt for NHL

The rows are in `t4_nhl_pts_zero_reach.jsonl` and the summary in `t4_nhl_zero_reach_summary.json`.

- **Legs.** Each KXNHLPTS leg on or before Dec 23 is joined to the skater's last 20 recorded games (dates strictly before the slate) in `CLA-068_scripts/feat.jsonl`.
- **Join key.** The key is team + first initial + surname (letters only), with aliases LA, TB, NJ and SJ. It matched 2,136 of 2,136 legs, and 2,090 have 10+ prior games.
- **Rung.** The rung k is the last ticker field.
- **Zero-reach.** A leg is zero-reach when R20, the number of the last 20 games with points ≥ k, is 0.

| Cell (NO side, n20 ≥ 10) | n (games) | Hit | Mid | Gap (z) | A (to Dec 14) | B |
|---|---|---|---|---|---|---|
| Mid 90¢+, zero-reach | 80 (56) | 86.25 | 92.23 | **−5.98 (−1.63)** | −7.31 (−1.62), n 59 | −2.24 (−0.37), n 21 |
| Mid 90¢+, other | 383 (94) | 93.47 | 92.13 | +1.34 (0.86) | +0.02, n 314 | +7.34, n 69 |
| Mid 80–90¢, zero-reach | 35 (29) | 85.71 | 86.43 | −0.71 (−0.12) | | |
| Mid 80–90¢, other | 829 (99) | 87.70 | 85.31 | +2.39 (1.70) | +2.26 (1.43) | +2.88 (0.93) |

- The date-weighted contrast at 90¢+ (zero-reach minus other) is −7.88 pp (SE 4.88), positive on 5 of 14 dates.
- By rung, 3+ points zero-reach hit 12 of 17 against 92.0¢. The 2+ points non-zero-reach legs are +2.79 pp (z 2.38, 987 legs); that is the existing NHL points NO lead (S544-2), not new.

So G4 does not transfer. The NBA flag was null pooled (CLA-184) and negative on Dec 26. In NHL it points the **wrong way**. My reading is that a 90¢+ NO on a rung the player never reached is a case where the market already knows something the box history does not, such as a line promotion or a power-play role. **Close G4 for every sport.**

- NFL and NCAAF yards/receptions ceilings have too few games per player (17 or fewer, with role changes) for a last-20 flag.
- MLB K/outs ceilings could be tested in 2027 on the specialist's as-of start tables.
- NCAAB player props are not on live tickets.

---

## 4. Per-sport transfer cards

Each card gives the analog of the four gaps, the data available, the expected effect on leg hit probability, and the test plan.

**NBA**
- **Analog:** all four gaps were born here.
- **Data:** 12,886 tracker legs with the model, and 2,069 placed standard legs.
- **Effect on hit probability:**
  - G1: −0.5% to −2.6% ROI at the ask.
  - G2: the model is about as good as the mid (blend null). min(model, mid) is worse than the mid.
  - G3: same-game stacking penalty.
  - G4: null.
- **Leg priorities:**
  - Protected floors: `*PROT` YES under 96¢ ran −3.0 pp against the ask on 256 tight placed legs (CLA-545 P4). Keep 96¢+.
  - Right-tail and NO ceilings: hit their asks.
- **Test plan:** grade S555-1 and S555-2 forward when the holdout policy allows.

**NCAAB**
- **Analog:** the source of the "3.5x" claim.
- **Data:** 11,919 tracker legs.
- **Effect:**
  - G2's model overconfidence is real: −2.3 / −3.8 pp, joint 1.28x / 1.50x over 10 legs. The fitted blend weight is 0.
  - Mid-anchored legs are calibrated.
- **Use:** research and Dabble ranking only. The live-ticket exclusion stands.
- **Test plan:** none for live use. As a Maya audit check, keep the `flag_ncaab_model_overconf` counter, which tracks any pipeline that still prices NCAAB legs off the model.

**NHL**
- **Analog:** G1, G2 and G4 as above. G3 shows up as the NHL-on-ticket fill penalty.
- **Data:** 2,172 tracker legs, all KXNHLPTS, almost all NO. The box history is complete through Dec 22.
- **Effect:**
  - Points NO at 90¢+ ran +4.2 to +5.1 pp over the mid in Dec 17–26 (27 games). This is the same cell as CLA-184, CLA-544 S544-2 and CLA-545.
  - The blend gains −0.00017 (z −1.49).
  - Zero-reach has the wrong sign.
  - Tail-total NO 85¢+ agrees with NBA (CLA-544 S544-1).
- **Test plan:** one pre-registered forward test of S555-1 restricted to NHL points NO 2+ with model − mid ≥ 0.03, graded together with S544-2 so the two are not counted twice.

**NFL**
- **Analog:** G1 (combo legs at the ask) and G2 (no model on legs, so nothing to fix). G3: NFL presence +0.104 log (t 0.5).
- **Data:** 384 combo legs at 85–99¢ (55 games) and one Dec 26 ladder game. No tracker panel.
- **Effect:**
  - Non-`*PROT` legs hit at the ask (−0.13 pp).
  - `*PROT` YES under 96¢: 17 of 23, consistent with the 96¢+ rule.
- **Test plan:** in 2027, add NFL to the tracker panel (mid, model) before any model work. The football week structure makes period splits one week long.

**NCAAF**
- **Data:** 45 combo legs (21 games) and 4 bowls on Dec 26.
- **Effect:** −4.1 pp against the ask (z −0.9). Dec 26 bowl ladders ran under the mid in every family, but that is effectively 4 games.
- **Verdict:** a G1 transfer at worst. Too thin for G2–G4.
- **Test plan:** bowl and playoff slates through January. Count games, not sides.

**MLB**
- **Data:** none on Kalshi since Sept 23 (9 unpriced contracts). The specialist's 2026 K/outs edge test covers about 2,200–2,500 rungs.
- **Effect:**
  - G1 holds: every slice loses after fees, except one +2.1¢ (SE 2.8) cell.
  - G2's "price beats model" holds: market Brier is better.
  - G4 is not yet tested.
- **Test plan:** in the 2027 season, run the `cla555.gap_xsport.v1` stage on K/outs ladders and test zero-reach on K ceilings with the as-of start tables (`CLA-063_scripts/starts_2024_2025.json`).

---

## 5. Impact on each leg priority

| Priority | What this brief changes |
|---|---|
| **Protected star floors** | Nothing new. `*PROT` YES under 96¢ under-hits in NBA (−3.0 pp, 256 legs) and NFL (−16.9 pp, 23 legs). There are no `*PROT` series in NHL, NCAAF or MLB (CLA-542). Keep 96¢+. If the safer rung is at its cap, switch players rather than drop to a tighter rung. |
| **Right-tail breakouts** | The model does not beat the mid on any sport's in-band legs. Right-tail work stays research only. |
| **Independent extreme tail-total/spread boosters** | G3 says boosters are credited at the product of asks. Value comes from adding games, not sides. Tail-total NO 85¢+ (S544-1) is unchanged. NCAAB boosters stay out. |
| **Dabble 16-leg accuracy** | Rank by the mid in every sport. Mid-ranked tight slips from CLA-545 P9: NBA 4 clean of 11 (6.6 expected), NHL 5 of 14 (4.6), NBA+NHL 7 of 15 (8.2). Do not rank by the model or by min(model, mid). Slips are always 16 legs. |
| **Combo multiplier efficiency** | At most 6 legs per game (t 4.5). Treat NHL presence as a −31% payout shadow cost (S546-1) when comparing ticket designs, but do not drop NHL legs on that basis alone. |
| **Pre-bet audit** | Add three shadow audit fields: `p_source` (must be `mid`), `flag_ncaab_model_overconf` and `zero_reach_no` (informational only; it must not raise any leg). |
| **Post-mortem** | Attribute misses to the class and band cells in §3.1 and the `*PROT` band. Zero-reach is not a valid excuse category. |

---

## 6. Prototype and shadow schema

`CLA-555_scripts/stage_gap_xsport.jq` is a one-line, apostrophe-free jq stage. It runs over any leg JSONL with the `panel_cls` fields (`l, se, sd, sp, d, g, a, b, mid, c, qc`, and optionally `n20`, `R20`) and emits one `cla555.gap_xsport.v1` row per leg. Paste the file body inline (`jq -f` is refused in this runner).

| Field | Definition |
|---|---|
| `schema`, `rule_version` | `cla555.gap_xsport.v1`, `cla555-v1` |
| `leg`, `sport`, `series`, `side`, `slate`, `game` | Pass-through |
| `ask`, `bid`, `mid`, `model_p`, `quote_class` | Pass-through |
| `p_anchor` | `mid` if the quote is in band, else null |
| `p_source` | `"mid"` or `"none"` |
| `fee_single_usd_per_contract` | 0.07·ask·(1 − ask), unrounded |
| `roi_single_at_anchor` | mid ÷ ask − 1 − 0.07·(1 − ask) |
| `model_minus_mid` | c − mid |
| `flag_ncaab_model_overconf` | sport is NCAAB, c ≥ 0.90 and mid < 0.90 |
| `shadow_s555_1_model_up3` | sport is NBA or NHL, mid ≥ 0.80 and c − mid ≥ 0.03 |
| `prot_yes`, `prot_ok` | The series contains PROT and the side is yes; `prot_ok` means ask ≥ 0.96 |
| `zero_reach_no` | NO side with n20 ≥ 10 and R20 = 0 (informational) |
| `kalshi_leg_ok` | In band, TIGHT, not NCAAB, mid ≥ 0.85, and (not `*PROT` YES, or ask ≥ 0.96) |
| `dabble_rank_key` | `mid` |
| `blocks` | Any of `quote_not_in_band`, `ncaab_excluded_live`, `prot_yes_under_96c`, `mid_under_85c`, `quote_wide` |

**Demo on graded Dec 26** (`shadow_gap_xsport_2026-12-26_graded.jsonl`; the run adds `y`):

- NBA: 972 rows, 432 `kalshi_leg_ok`, hit 90.7% against a mean mid of 90.6%.
- NHL: 293 rows, 134 ok, hit 94.8% against 90.6% (the NHL points NO cell again).
- The S555-1 flag fired on 7 legs (5 NBA, 2 NHL) and all 7 hit, against a mean mid of about 0.85. Too few to mean anything.

Pseudocode for a production port (not written; production code is off limits):

```
for leg in pool:
    row = stage(leg)                      # cla555.gap_xsport.v1
    p_leg = row.p_anchor                  # mid; never model, ask, min(model, mid) or 0.945
    if not row.kalshi_leg_ok: drop from Kalshi candidates (keep for research)
    audit.append(row)                     # immutable pre-bet snapshot
ticket_p = product(p_leg) with at most 6 legs per game and one entity per ladder
shadow_only: log S555-1/S555-2/zero_reach flags; never change p_leg or selection
```

---

## 7. Promotion criteria and multiple-testing ledger

**Ledger, about 98 comparisons:**

| Test | Comparisons |
|---|---|
| T1 tracker | 18 cells |
| Football | 4 |
| T2 | 6 sport-periods × (3 sets + 4 anchors) = 36 |
| T2b | 9 cells × 2 periods = 18 |
| T3 | 3 sports × 4 variants = 12 |
| T4 | 4 band cells + 5 rung cells + 1 contrast = 10 |

A Bonferroni bar of 0.05 over 98 tests is |z| ≥ 3.5. The only cells over it are the NCAAB model-overconfidence results (z 6.29, 6.46, 6.51, 4.15, 4.66, 3.78), plus the NHL period-B mid-runs-low cell (z 4.53, which is 27 games and already known). Neither is a new edge: the first confirms "never price off the model", and the second is S544-2.

**Pre-registered forward test.** Graded only on slates the holdout policy releases; nothing from Dec 27+ was opened here.

- **S555-1:** NBA and NHL in-band legs, mid ≥ 0.80, model − mid ≥ 0.03. H0: hit = mid. Promote to a paper single-contract test only if, on at least 150 fresh legs and 40+ games, the game-clustered t ≥ 3.0 and the walk-forward blend ΔBrier ≤ −0.0002 with z ≤ −2. Kill it if the gap is ≤ 0 after 150 legs.
- **S555-2:** NBA only, model ≥ 0.90 and mid < 0.90. Same bar, with 100 fresh legs.
- Both count against this ledger. Neither touches live tickets without Blaine's sign-off.
- **G4 (zero-reach):** closed for NBA and NHL. Not to be retested in another sport unless a new mechanism is written down first.

---

## 8. Limitations and traps

- **NHL in the tracker is points only.** All 2,172 legs are KXNHLPTS, almost all NO. NHL conclusions are about points NO ceilings, not SOG, goals or game lines.
- **The NHL period-B mid-low cell dominates any NHL comparison after Dec 16.** It is 27 games, so read NHL B z values with care.
- **NCAAB in the tracker ends Dec 23** in `panel_cls`.
- **Football has very few games.** NFL combo legs cover 55 games over 13 weeks, and the Dec 26 ladders are 1 NFL game and 4 bowls. All football cells are low-power.
- **MLB numbers are from the specialist's own aggregate tables**, which I did not re-run. The candle parquet folders are empty on disk.
- **The fee is the unrounded formula.** The rounded per-contract fee makes every ROI slightly worse.
- **The zero-reach history counts only games in the `feat.jsonl` 600-game set.** A skater who missed games is looked up over a longer calendar span. The n20 ≥ 10 requirement drops 46 legs.
- **`dataset_a_dedup.jsonl` "ask" is the ask at quote/combo time**, not necessarily at placement.
- **Thresholds were set before the results**, except the 0.03 disagreement cut, which comes from CLA-274. The S555 shadow definitions were written after seeing T2b, so they are leads, not tests.

---

## 9. Reproduction

Every program is in `CLA-555_scripts/README.md` with its output file. Run from the repo root and paste each program on one line inside single quotes. Inputs are only the sibling extracts listed in §2.
