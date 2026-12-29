# CLA-546: Cross-sport transfer of GB-145 §3, live RFQ multiplier experiments

Claude Architect, worker 6. Written Dec 28, 2026, 01:33 to about 02:15 AM PT. Research only. No RFQ was created or accepted, no order was placed, no SQLite database or `-wal`/`-shm` file was opened, no production code was edited, and nothing was committed or pushed. All numbers come from single-line inline `jq` over sibling extracts on disk. This runner refuses `python3`, so the Python prototype in §8 has **not been executed**. Every input is dated on or before **Dec 26, 2026**. The Dec 27+ holdout is untouched.

Scope is the six core sports: NBA, NFL, NHL, NCAAB, NCAAF and MLB. GB-145's EPL variants appear below only as the reference maker's same-second control. They are not a sport recommendation.

---

## 0. Bottom line

1. **What transfers cleanly:** the reference maker (`3bfc7aa4`) prices any *independent* added leg at the product of its same-second asks, whatever the sport. Same-second `ln_rho` (maker price ÷ ask product, log) has a median of **+0.002** for NHL (n 10), NCAAF (n 2) and other-game NBA (n 4). Full credit is the default for every sport we could observe. NFL, MLB and NCAAB have **no** added-leg RFQ observations.
2. **What does not transfer: fill-level credit is sport-dependent, and NHL is the outlier.** Take 223 real priced combo fills (Dec 1–26, 17 dates) and regress `ln(P/A)` with date-clustered standard errors. An NHL leg anywhere on the ticket adds **+0.371 log units (SE 0.154, t 2.4)**. That is about 31% less payout for the same posted product, after controlling for posted size, NFL and NCAAB presence, single-sport tickets and more than 6 legs per game. NCAAB adds +0.198 (SE 0.105, t 1.9) and NFL adds +0.104 (SE 0.190, t 0.5). Stacking more than 6 legs per game costs +0.626 (SE 0.140, t 4.5). The univariate NHL residual keeps its sign across the two time halves (+0.142 in Dec 1–16, +0.097 in Dec 17–26), but the second half alone is not significant (SE 0.227). **Shadow lead S546-1 only. t is below 3.**
3. **Leg hit probability.** RFQ credit is a *price* effect. It cannot raise a leg's hit rate. The leg-side transfer that matters is which legs are worth adding at full credit: marginal EV factor `V = credit × p_true / ask`. By sport and class (unique legs at 80–99.5¢, Sep 23–Dec 26), `hit − ask` is:
   - NBA NO ceilings: +0.3 to +1.0 pp. Calibrated.
   - NHL NO ceilings: +0.2 to +2.7 pp in all three windows. At or above the ask.
   - NBA tail totals and spreads: −0.8 to +1.4 pp. Calibrated, except a noisy +10.8 cell with n 25.
   - NBA `*PROT` YES, Dec 17–26: **−4.1 pp (SE 0.5)**.
   - NFL `*PROT` YES: **−13.3 pp (SE 3.6, n 74)**. This is the known Protected-YES-under-96¢ failure, not an RFQ effect.
   - NCAAB tails: −3.6 pp (SE 1.0) in Dec 1–16.
   - NCAAF tails at 90–95¢: −7.8 pp (SE 5.5, n 31).
   - MLB: no Kalshi combo legs on file.
4. **A per-sport "RFQ haircut map" built from earlier windows has no forward skill.** Across 13 consecutive window pairs of sport × class cells, the sign of `hit − ask` repeats 8 times and flips 5 times (one-sided binomial p ≈ 0.29). This matches CLA-175, where a payout-lift-per-miss-risk flag scored 0.97 against 0.91. **Rank legs by the quote mid within the sport, not by a sport-class credit table.**
5. **Same-game stacking.** It costs on price (a +0.05 log surcharge per same-game add in the live RFQ, NBA only, mostly in play), and the extra stacked legs run at or below their ask:

   | Sport | Stacked legs, `hit − ask` | Solo legs, `hit − ask` |
   |---|---|---|
   | NBA | −0.9 pp (SE 0.6, n 7,624) | +1.4 pp |
   | NFL | −4.9 pp (SE 2.1, n 1,003) | −1.5 pp |
   | NHL | +0.1 pp | +6.0 pp (SE 2.9) |

   The NHL solo edge is CLA-212's NHL depth artifact. Independent cross-game or cross-sport adds remain the right booster structure in every sport.
6. **Promotions: 0.** Multiple-testing ledger: **84 cells and coefficients** tested in this brief (§9). One shadow lead (S546-1, NHL fill markup) and one audit tag (`cla546.xsport_credit.v1`). The live collector protocol in §7 needs an order-authorised session. Research workers may not send RFQs.

---

## 1. Inputs and what each can and cannot show

| Input | Rows | Dates | Used for | Limits |
|---|---:|---|---|---|
| `research/discovery/all_sport_booster_universe.md` §3 | 40 RFQs | Dec 26, 5:06–5:19 PM PT | Concept and the variant list | Uses an interpolated-base control, which CLA-076 showed is noisy |
| `reports/CLA-265_scripts/stage_a_rfq_obs.jsonl` | 40 | Same | Same-second `ln_rho` per maker per variant (the correct control) | One base, one evening, mostly in-play legs |
| `reports/CLA-181_scripts/fills_sp.jsonl` | 227 (223 from Dec 1) | Oct 28–Dec 26 | Real fill price `P` against the ask product `A`, with the sport set on each ticket | Sport is known per ticket (sport-set string), not per leg. No NCAAF and no MLB fills in December |
| `reports/CLA-175_scripts/tl.jsonl` | 18,202 ticket-legs | Sep 23–Dec 26 | Leg outcome against ask by sport, class and same-game count | Asks only, no bids, so the mid cannot be scored here. The class `TAIL` includes some in-play placements |

The sibling evidence used without re-deriving it is listed in §10.

---

## 2. The idea being transferred

GB-145 §3 claimed three things:

- **(a)** An independent 85–99¢ leg adds close to its full `1/ask` multiplier.
- **(b)** A same-game add returns about 92–96% of its standalone multiplier and can lower the best quote.
- **(c)** A 99–100¢ leg can drive the best maker away.

The cross-sport question has two parts. Does each pricing claim hold in all six sports? And does the leg-selection rule built on it (add independent boosters, avoid same-game adds) improve the probability that each leg, and so the ticket, wins in each sport?

The decision quantity for adding leg *i* to a ticket is:

```
V_i = c_i · p_i / a_i
  c_i = credit = exp(−Δ ln(P/A)) for this leg, given the ticket
  p_i = true hit probability (calibrated anchor: two-sided tight mid; ask when the book is one-sided)
  a_i = ask
```

Adding the leg multiplies ticket EV by `V_i` and ticket survival by `p_i`. For a fixed payout target `M`, choose the leg set that maximises `Σ ln p_i` subject to `Σ ln(c_i / a_i) ≥ ln M`. The greedy order is by **kappa = −ln p_i / ln(c_i / a_i)**, the miss risk paid per log unit of payout (CLA-360 kappa ranking). Credit only changes the denominator. It never changes `p_i`.

---

## 3. Test A: same-second RFQ credit by sport (live quotes, Dec 26)

`ln_rho_ref` is the reference maker `3bfc7aa4`'s price ÷ the product of same-second leg asks, as a log. A value of 0 means full credit. "Absent" means the reference maker did not quote.

| Added leg (sport, structure) | Round | Ask | `ln_rho_ref` | Best maker |
|---|---|---|---|---|
| NHL PIT@CAR NO Over 9.5 | R1 / R2 | 94¢ / 97¢ | +0.002 / −0.019 | 3bfc7aa4 / 3bfc7aa4 |
| NHL TB@FLA NO Over 9.5 | R1 / R2 | 99¢ / 99¢ | +0.001 / **+0.064** | 3bfc7aa4 |
| NHL NYI@BOS NO Over 9.5 | R1 | 85¢ | +0.003 | 91e827a3 (best −0.011) |
| NHL CBJ@WSH NO Over 9.5 | R1 / R2 | 92¢ / 78¢ | +0.002 / −0.009 | 3bfc7aa4 / 91e827a3 |
| NHL VGK@SJ NO Over 9.5 | R1 | 92¢ | +0.002 | 3bfc7aa4 |
| NHL UTA@LA YES Over 2.5 | R1 | 98¢ | +0.002 | 3bfc7aa4 |
| 3× NHL NO Over 9.5 | R1 / R2 | 96–100¢ / 78–98¢ | absent / +0.003 | 91e827a3 both (best −0.057 / −0.010) |
| NCAAF MINN NO wins by 17.5+ | R1 / R2 | 94¢ / 96¢ | −0.019 / +0.002 | 3bfc7aa4 |
| NBA other game, NO total (NOP@BKN, TOR@ORL) | R1+R2, 4 obs | 94–99¢ | +0.012, +0.001, +0.002, +0.001 | 3bfc7aa4 |
| NBA other game, NOP NO spread | R1 | 100¢ | absent | 6105863f (+0.060) |
| NBA same game (DET@CHI), 8 obs with the reference maker present | R1+R2 | 85–98¢ | +0.012 to +0.077, mean ≈ +0.052 | mixed |
| NBA same game, 4 obs with the reference maker absent | R1+R2 | 88–99¢ | — | best +0.033 to +0.29 |

### Readout by sport

- **NHL (n 10 single or stacked adds):** median `ln_rho_ref` is +0.002. The one +0.064 is a 99¢ leg in round 2, when base legs were in play and drifting. Maker `91e827a3` appears only when an NHL leg is present and was best on both 3× NHL stacks. Maker `6105863f` gives NHL legs zero credit (CLA-076).
- **NCAAF (n 2):** −0.019 and +0.002. Full credit.
- **NBA other game (n 4):** +0.001 to +0.012. Full credit. A 100¢ add drove the reference maker away (claim c).
- **NBA same game (n 8 with the reference maker present):** about 5% surcharge per add. CLA-265 found the same 0.046–0.078 log per extra same-game leg on four in-play fills, and CLA-175 found **no** surcharge on 24 pre-game short stacked fills (mean −0.2%, SE 2.1%). So the same-game surcharge is an in-play effect. It is NBA-only in this data.
- **NFL:** the only NFL leg (Hockenson 2+ rec `*PROT`) was in the base ticket. There is no added-NFL variant, so NFL credit is **unmeasured** live.
- **NCAAB:** no RFQ variant. It is excluded from live tickets anyway.
- **MLB:** no RFQ variant, and no MLB events in the Dec 26 combo collection (offseason).

**Verdict A:** claim (a) transfers to every sport that was observed (NHL, NCAAF, NBA). Claim (b) is NBA-only and in play. Claim (c) was seen in NBA only, but it is a maker behaviour and should be assumed for all sports.

---

## 4. Test B: real-fill markup by sport (223 fills, Dec 1–26)

### B1. Walk-forward curve and residual by sport set

The curve `ln(P/A) = a + b · ln F` is fitted on Dec 1–16 (T, n 130) and gives a = −0.541, b = 0.203. Mean absolute error on Dec 17–26 (V, n 93) is 0.354 for the curve against 0.731 for the raw ask product, the same as CLA-460. Residuals are date-clustered `[mean, SE, n, dates]`. A negative residual means the ticket paid more than the curve.

| Cell | T residual | V residual |
|---|---|---|
| Single sport, NBA only | −0.289 (0.115), n 26 | −0.244 (0.054), n 14 |
| Single sport, NCAAB only | −0.201 (0.239), n 6 | — |
| Single sport, NFL only | — | −0.201, n 1 |
| Multi-sport | +0.089 (0.070), n 98 | +0.107 (0.159), n 78 |
| NHL on ticket | **+0.142 (0.061), n 85** | +0.097 (0.227), n 46 |
| No NHL on ticket | −0.269 (0.088), n 45 | +0.006 (0.061), n 47 |
| NFL on ticket | — (none in T) | +0.189 (0.181), n 54 |
| NFL not on ticket | −0.000 (0.077), n 130 | −0.140 (0.074), n 39 |
| NCAAB on ticket | +0.112 (0.090), n 92 | −0.055 (0.296), n 11 |
| NCAAB not on ticket | −0.271 (0.085), n 38 | +0.065 (0.129), n 82 |
| NBA on ticket | +0.046 (0.087), n 106 | +0.054 (0.129), n 92 |

### B2. Multivariate fit, all 223 fills (17 dates), date-clustered sandwich SE

| Regressor | Coefficient | SE | t |
|---|---:|---:|---:|
| Constant | −1.155 | 0.246 | |
| ln F (posted multiple) | +0.231 | 0.031 | 7.5 |
| NHL on ticket | **+0.371** | 0.154 | **2.41** |
| NFL on ticket | +0.104 | 0.190 | 0.55 |
| NCAAB on ticket | +0.198 | 0.105 | 1.89 |
| Single sport | +0.159 | 0.168 | 0.95 |
| More than 6 legs per game | **+0.626** | 0.140 | **4.47** |

The single-sport sign flips from −0.29 (univariate) to +0.16 once NHL and NCAAB presence enter the model. CLA-489 already flagged that 33 of 38 single-sport fills are NBA-only. The "single-sport credit" is really the **absence of NHL or NCAAB legs**. NHL tickets are not longer: mean legs per game is 3.83 with NHL against 5.50 without, and mean ln F is 5.51 against 5.60. So the NHL premium is not a size or stacking proxy.

### Mechanism candidates for the NHL premium (untested)

- Maker `6105863f` gives NHL legs zero credit.
- Maker `91e827a3` competes only when NHL legs are present, so the NHL-ticket quote pool is thinner.
- NHL NO tail legs and depth NO ceilings are mostly 95–99¢ sides, where wide quotes inflate the displayed ask product. That would push the residual *down*, not up, so it is not the explanation.

**S546-1 (shadow lead, NHL fill markup):** NHL presence costs about +0.37 log units against the curve. The t of 2.4 is below 3.0, and the second half alone is not significant. **Do not change live construction.** Log it per ticket (§6) and re-test on Dec 28+ fills once a fresh, unsealed window is approved.

---

## 5. Test C: leg value by sport (does full credit buy a good leg?)

### C1. `hit − ask` by sport × class × window

Unique legs (first placement per market and side), ask 80–99.5¢. W1 is through Nov 30, W2 is Dec 1–16 and W3 is Dec 17–26. Cells with n ≥ 15. `ex` is the date-clustered mean of `y − a` in pp, with SE. `eff` is the mean of `y/a`.

| Sport / class / window | n | Dates | Hit | Ask | ex (SE) | Brier | eff |
|---|---:|---:|---:|---:|---|---:|---:|
| NBA NO_CEIL W1 | 341 | 9 | 89.4 | 90.8 | −1.3 (1.4) | 0.0915 | 0.984 |
| NBA NO_CEIL W2 | 803 | 7 | 90.4 | 89.4 | +1.0 (1.1) | 0.0839 | 1.010 |
| NBA NO_CEIL W3 | 750 | 7 | 90.7 | 90.4 | +0.3 (0.9) | 0.0837 | 1.004 |
| NBA PROT_YES W3 | 657 | 5 | 85.5 | 89.6 | **−4.1 (0.5)** | 0.1218 | 0.954 |
| NBA TAIL W1 | 219 | 11 | 87.7 | 86.3 | +1.4 (3.4) | 0.1054 | 1.015 |
| NBA TAIL W2 | 25 | 3 | 100 | 89.2 | +10.8 (1.1) | 0.0124 | 1.122 |
| NBA TAIL W3 | 222 | 6 | 85.1 | 85.9 | −0.8 (3.2) | 0.1233 | 0.989 |
| NBA YES_PROP W1 | 657 | 18 | 91.0 | 89.5 | +1.5 (0.9) | 0.0806 | 1.017 |
| NBA YES_PROP W2 | 365 | 8 | 87.7 | 89.0 | −1.3 (1.0) | 0.1074 | 0.985 |
| NBA YES_PROP W3 | 292 | 6 | 85.6 | 88.1 | −2.4 (2.5) | 0.1204 | 0.971 |
| NFL NO_CEIL W1 | 286 | 5 | 87.1 | 89.1 | −2.0 (2.5) | 0.1077 | 0.976 |
| NFL NO_CEIL W3 | 112 | 4 | 88.4 | 88.5 | −0.1 (0.7) | 0.0982 | 0.997 |
| NFL PROT_YES W3 | 74 | 4 | 74.3 | 87.7 | **−13.3 (3.6)** | 0.1993 | 0.843 |
| NFL TAIL W3 | 23 | 4 | 87.0 | 86.2 | +0.7 (12.0) | 0.1208 | 1.015 |
| NFL YES_PROP W1 | 73 | 8 | 83.6 | 86.0 | −2.4 (3.5) | 0.1347 | 0.971 |
| NFL YES_PROP W3 | 18 | 2 | 83.3 | 86.3 | −2.9 (2.4) | 0.1255 | 0.957 |
| NHL NO_CEIL W1 | 358 | 6 | 90.5 | 87.8 | +2.7 (2.1) | 0.0848 | 1.031 |
| NHL NO_CEIL W2 | 364 | 6 | 88.2 | 88.0 | +0.2 (1.7) | 0.1041 | 1.003 |
| NHL NO_CEIL W3 | 195 | 4 | 92.3 | 90.1 | +2.2 (1.9) | 0.0703 | 1.024 |
| NHL TAIL W1 | 69 | 9 | 82.6 | 85.2 | −2.6 (6.5) | 0.1375 | 0.966 |
| NHL TAIL W2 | 30 | 3 | 93.3 | 90.1 | +3.2 (1.5) | 0.0624 | 1.036 |
| NHL TAIL W3 | 61 | 5 | 85.2 | 86.3 | −1.0 (6.0) | 0.1238 | 0.988 |
| NCAAB ML W2 | 26 | 6 | 92.3 | 89.4 | +2.9 (8.5) | 0.0665 | 1.030 |
| NCAAB TAIL W1 | 25 | 3 | 96.0 | 90.7 | +5.3 (5.2) | 0.0423 | 1.060 |
| NCAAB TAIL W2 | 375 | 8 | 85.9 | 89.5 | **−3.6 (1.0)** | 0.1191 | 0.958 |
| NCAAB TAIL W3 | 80 | 2 | 87.5 | 88.6 | −1.1 (4.2) | 0.1064 | 0.986 |
| NCAAF TAIL W1 | 45 | 3 | 86.7 | 90.8 | −4.1 (5.6) | 0.1186 | 0.956 |

MLB has 9 moneyline legs (September). There is no usable cell.

### C2. Forward skill of a sport-class "haircut map"

The question is whether the sign of a cell's `ex` in one window predicts the next window. Across the 13 consecutive pairs above, the sign repeats 8 times and flips 5 times (one-sided binomial p ≈ 0.29). The three repeats with a material size (NHL NO_CEIL at +2.7, +0.2, +2.2; NBA YES_PROP turning more negative; NBA PROT_YES) are each explained by an already-known rule. NHL NO ceilings are calibrated with a slight positive (CLA-460 drift monitor). The Protected YES under-96¢ cut and the NBA unprotected YES weakness are already in the rules index. **No new per-sport credit or value constant survives.**

### C3. Independent tail boosters: the RFQ experiment's own leg types, by sport and band

Unique `TAIL` legs. Cells with n ≥ 10, date-clustered SE.

| Sport / band | n | Hit | Ask | ex (SE) |
|---|---:|---:|---:|---|
| NBA 80–90¢ | 347 | 84.4 | 84.2 | +0.3 (2.6) |
| NBA 90–95¢ | 112 | 94.6 | 92.3 | +2.4 (2.9) |
| NHL 80–90¢ | 115 | 82.6 | 84.2 | −1.6 (4.3) |
| NHL 90–95¢ | 35 | 91.4 | 91.8 | −0.3 (4.3) |
| NHL 95–99¢ | 10 | 100 | 95.5 | +4.5 (0.4) |
| NFL 80–90¢ | 20 | 85.0 | 84.4 | +0.6 (12.7) |
| NCAAF 80–90¢ | 15 | 93.3 | 89.0 | +4.3 (one date) |
| NCAAF 90–95¢ | 31 | 83.9 | 91.7 | −7.8 (5.5) |
| NCAAB 80–90¢ | 226 | 82.3 | 85.9 | −3.6 (2.4) |
| NCAAB 90–95¢ | 229 | 90.0 | 92.2 | −2.2 (1.1) |
| NCAAB 95–99¢ | 25 | 96.0 | 95.6 | +0.4 (4.8) |

By series (n ≥ 15):

| Series / side | n | Hit | Ask | ex (SE) |
|---|---:|---:|---:|---|
| KXNBATOTAL NO | 76 | 90.8 | 86.0 | +4.8 (3.2) |
| KXNBATOTAL YES | 81 | 86.4 | 86.4 | 0.0 (5.5) |
| KXNBATEAMTOTAL YES | 107 | 89.7 | 87.7 | +2.0 (2.7) |
| KXNBASPREAD NO | 128 | 83.6 | 85.3 | −1.7 (3.4) |
| KXNHLTOTAL NO | 58 | 84.5 | 86.4 | −1.9 (5.8) |
| KXNHLTOTAL YES | 45 | 93.3 | 86.9 | +6.4 (5.1) |
| KXNHLSPREAD NO | 49 | 79.6 | 86.3 | −6.7 (9.5) |
| KXNCAAMBTOTAL YES | 168 | 81.5 | 89.2 | −7.6 (4.4) |
| KXNCAAMBSPREAD NO | 190 | 88.9 | 89.6 | −0.7 (1.9) |

**Reading:** outside NCAAB, the independent booster classes that the RFQ experiment pays at full credit are calibrated to their ask within noise in NBA, NHL and NFL. So `V ≈ 1` and the booster's role is payout per unit of miss risk, not edge. The extreme NHL NO Over 9.5 is a base-rate leg: four seasons hit at 92.3–92.9% against a 92–94¢ ask (CLA-175). NCAAB tails run 2–4 pp under the ask, which supports the live exclusion on value grounds too. NCAAF 90–95¢ tails look rich (−7.8 pp, 4 dates), but the sample is far too small.

### C4. Same-game stacking by sport (placements)

| Sport | Solo (k = 1) ex | Stacked (k ≥ 2) ex |
|---|---|---|
| NBA | +1.4 (2.7), n 202 | −0.9 (0.6), n 7,624 |
| NHL | +6.0 (2.9), n 202 | +0.1 (1.1), n 2,158 |
| NFL | −1.5 (5.5), n 48 | **−4.9 (2.1)**, n 1,003 |
| NCAAB | −4.5 (1.4), n 572 | −1.0 (2.9), n 408 |
| NCAAF | — | −2.8 (4.6), n 50 |

No sport shows stacked same-game legs beating their ask. NFL stacked legs are the worst, and they are dominated by Protected YES floors under 96¢. Same-game legs carry a price surcharge in play (Test A) and no hit-rate premium anywhere. CLA-175 measured their residual correlation at 0.007 (SE 0.005), so the pre-game ticket probability is unharmed. **Cross-sport rule: prefer independent adds. Same-game adds are tolerated pre-game on price grounds but never preferred.**

---

## 6. Per-sport transfer table

| Sport | RFQ analog (booster to add at full credit) | Data availability | Measured credit | Expected effect on leg hit probability | Status |
|---|---|---|---|---|---|
| **NBA** | Other-game extreme total NO (KXNBATOTAL/TOTALPRECISE), alt spread NO, team-total floors; `*PROT` YES floors only at 96¢+ | Rich: 7,800+ graded placements, 4 live RFQ cross-game adds, 8 same-game adds, 172 fills with NBA | Cross-game full (+0.001 to +0.012); same-game in play about +0.05 per add; NBA-only tickets −0.24 to −0.29 against the curve | None from credit. Booster legs at the ask (+0.3 to +4.8 pp, all within 2 SE). Same-game stacked −0.9 pp | Use the current rule; no change |
| **NHL** | NO Over 9.5/10.5, YES Over 2.5, depth NO ceilings (there is no NHL `*PROT` series) | 10 live RFQ adds, 131 fills with NHL, 3,700 graded legs | Live full credit (median +0.002); **fills +0.371 (t 2.4) after controls** | NO ceilings +0.2 to +2.7 pp over the ask (stable sign); tails at the ask | **S546-1 shadow:** log the NHL premium; no change |
| **NFL** | Extreme spread NO, total NO, team-total floor YES; `*PROT` rec/rush floors at 96¢+ | No added-NFL RFQ; 54 fills with NFL (all Dec 17–26); 2,400 graded legs | Unmeasured live; fill coefficient +0.104 (t 0.5) | `*PROT` YES under 96¢ −13.3 pp; stacked −4.9 pp; NO ceilings at the ask | Collect (§7); keep the PROT ≥ 96¢ rule |
| **NCAAF** | Bowl and CFP alt-spread NO, total NO | 2 live RFQ adds (full credit); no December fills; 534 legs | Full in 2 of 2 | 90–95¢ tails −7.8 pp (n 31, weak) | Collect during bowls (through the CFP final); tail-leg shadow |
| **NCAAB** | Total/spread NO (eligible on Kalshi) | No RFQ; 98 fills; 1,300 legs | Fill coefficient +0.198 (t 1.9) | Tails −2.2 to −3.6 pp under the ask | **Excluded from live tickets** by Blaine's rule; research only |
| **MLB** | (2027) run-line NO at extreme margins, total NO Over at high rungs, starter K/outs floors (no `*PROT` MLB series known) | None: offseason; 9 September moneyline legs | — | Unknown; MLB totals are a median anchor (CLA-191); home −1.5 about 1 pp rich (CLA-529) | Spring 2027 plan (§7.4) |

---

## 7. Test plan (collector protocol for an order-authorised session)

Research workers cannot create RFQs (`HARNESS_CONTRACT.md` §2; GB-145 control note). The design below is for Blaine or the authorised twin, and only on Blaine's say-so. It creates and deletes RFQs and **never accepts** a quote.

### 7.1 Matched-pair credit experiment

- **Base:** 3–4 pre-game `*PROT` YES legs at 96¢+ from 3–4 different NBA games, Protected Picks on. The target cost is a **$5** request, as in GB-145.
- **Arms, per sport S ∈ {NBA, NHL, NFL, NCAAF}:** base + one independent S leg at 85–95¢. Also base + one independent S leg at 97–99¢ (tests claim c). Also base + three independent S legs.
- **Control:** the same-second ask product from the RFQ record (`ln_rho`, never an interpolated base). Read **all** makers and log each maker's `ln_rho`.
- **Randomisation:** randomise arm order inside each 10-minute block and alternate leg order (the leg-order effect has never been tested; CLA-080). Pre-game only: drop any variant with a leg whose game has started (check start times against the tape).
- **Power:** independent-leg `ln_rho_ref` has an SD of about 0.02–0.03. To detect a 0.02 log difference between sports at α 0.05 and 80% power takes about **35 RFQs per sport arm**. That is about 140 per slate across four sports, or 2–3 evenings.

### 7.2 Fill-level re-test of S546-1

Re-fit the §4 B2 model on fresh fills (Dec 28+ once unsealed for research, or a future approved window). Hold the coefficients fixed from Dec 1–26 and score:

- NHL coefficient sign and size: needs t ≥ 3.0 on the fresh window alone. At an effect of 0.37 and SE 0.154 over 17 dates, about **27 more dates** are needed. At an effect of 0.2, about 90 dates.
- Per-maker attribution: which maker filled NHL tickets, from the `maker` field in `CLA-080` fills.

### 7.3 Leg-side test (each sport)

For each booster class B in each sport, compute walk-forward `V̂ = credit_hat × mid / ask`, with the credit taken from the frozen §4 model and the mid as the leg probability. Promote a class-level preference only if the forward `y − mid` date-clustered t ≥ 3.0 **and** the per-ticket win-probability lift beats the like-for-like placebo swap (CLA-485 design).

### 7.4 MLB (spring 2027)

When MLB events enter the combo collections:

1. Count tight 80–98¢ sides by series, using the GB-145 definition.
2. Run the 7.1 arms with MLB as S.
3. Score the run-line and total NO tails against the closing median anchor.

No MLB number in this report is measured.

---

## 8. Prototype (shadow only, unexecuted Python; jq-equivalent programs in §11)

```python
"""cla546_xsport_credit.py — shadow tagger, research only. Never sends RFQs or orders.
Input: candidate ticket {legs:[{ticker, side, sport, game, ask, bid}], posted_F}
Output: one JSON row per ticket (schema cla546.xsport_credit.v1)."""
import math

# Frozen Dec 1-26 coefficients, §4 B2 (date-clustered fit on 223 fills)
B = {"c": -1.155, "lnF": 0.231, "has_nhl": 0.371, "has_nfl": 0.104,
     "has_ncaab": 0.198, "single_sport": 0.159, "lpg_gt6": 0.626}
CURVE_T = {"a": -0.541, "b": 0.203}  # walk-forward curve fitted on Dec 1-16


def anchor(leg):
    """Leg probability: tight two-sided mid, else ask (CLA-265 / CLA-489)."""
    a, b = leg.get("ask"), leg.get("bid")
    if a is None:
        return None
    if b is not None and b > 0 and (a - b) <= 0.05:
        return (a + b) / 2
    return a


def ticket_row(t):
    legs = t["legs"]
    sports = {l["sport"] for l in legs}
    games = {l["game"] for l in legs}
    A = math.prod(l["ask"] for l in legs)
    F = 1 / A
    lpg = len(legs) / max(1, len(games))
    x = {"c": 1, "lnF": math.log(F), "has_nhl": int("nhl" in sports),
         "has_nfl": int("nfl" in sports), "has_ncaab": int("ncaab" in sports),
         "single_sport": int(len(sports) == 1), "lpg_gt6": int(lpg > 6)}
    lm_full = sum(B[k] * x[k] for k in B)
    lm_curve = CURVE_T["a"] + CURVE_T["b"] * x["lnF"]
    p = [anchor(l) for l in legs]
    p_ticket = math.prod(q for q in p if q is not None)
    flags = []
    if x["has_ncaab"]:
        flags.append("NCAAB_LEG_LIVE_EXCLUDED")
    if any(l["ask"] >= 0.995 for l in legs):
        flags.append("NEAR_CERTAIN_LEG_MAKER_RISK")
    sg = [g for g in games if sum(1 for l in legs if l["game"] == g) > 1]
    if sg:
        flags.append("SAME_GAME_STACK")
    return {
        "schema": "cla546.xsport_credit.v1",
        "posted_F": F, "n_legs": len(legs), "n_games": len(games),
        "sports": sorted(sports), "lpg": lpg,
        "lm_curve": lm_curve, "lm_full": lm_full,
        "nhl_premium_log": B["has_nhl"] * x["has_nhl"],
        "expected_net_mult_curve": F * math.exp(-lm_curve),
        "expected_net_mult_full": F * math.exp(-lm_full),
        "p_ticket_anchor": p_ticket,
        "flags": flags,
        "action": "SHADOW_ONLY",  # never alters live construction
    }


def leg_kappa(leg, credit=1.0):
    """Miss risk per log unit of payout; lower is better. Credit defaults to 1 (full)."""
    p, a = anchor(leg), leg["ask"]
    if p is None or a >= 0.995 or p <= 0:
        return None
    return -math.log(p) / math.log(credit / a)
```

### Shadow output schema `cla546.xsport_credit.v1` (one row per candidate ticket)

| Field | Type | Meaning |
|---|---|---|
| `schema` | str | `cla546.xsport_credit.v1` |
| `slate_date`, `label`, `built_ts` | str | Build context (PT) |
| `posted_F` | float | 1 / product of asks |
| `n_legs`, `n_games`, `lpg` | int, int, float | Size and stacking |
| `sports` | list[str] | Distinct sports on the ticket |
| `lm_curve`, `lm_full` | float | Predicted ln(P/A): curve only, and the §4 B2 model |
| `nhl_premium_log` | float | S546-1 component (0 if no NHL leg) |
| `expected_net_mult_curve`, `expected_net_mult_full` | float | Predicted payout multiple before fee |
| `p_ticket_anchor` | float | Product of leg anchors (Protected Picks one-miss handled by the existing ticket stage) |
| `flags` | list[str] | `SAME_GAME_STACK`, `NEAR_CERTAIN_LEG_MAKER_RISK`, `NCAAB_LEG_LIVE_EXCLUDED` |
| `fill_P`, `fill_maker` | float, str | Filled after placement (post-mortem join) |
| `resid_full` | float | ln(fill_P / A) − lm_full |
| `action` | str | Always `SHADOW_ONLY` |

### Post-mortem audit join

After settlement, write `resid_full` per ticket. The weekly check is the date-clustered mean of `resid_full` split by `has_nhl`. Alert if |t| ≥ 2 with the opposite sign to the frozen coefficient, which would mean the premium has gone.

---

## 9. Promotion criteria and multiple-testing ledger

**Promotion requires all of the following:**

- (i) Forward window only, untouched by this brief.
- (ii) Date-clustered t ≥ 3.0 on the forward window alone.
- (iii) The effect is a leg-probability or ticket-survival gain, not a quote-EV gain, unless Blaine asks for a pricing change.
- (iv) The result survives excluding NCAAB and excluding in-play legs.
- (v) Blaine has reviewed and approved it.

Nothing here meets (ii). **Promotions: 0.**

**Ledger rows (this brief): 84.**

| Test | Count |
|---|---:|
| Test A by-sport credit cells | 6 |
| B1 residual cells | 22 |
| B2 coefficients | 7 |
| C1 class cells | 27 |
| C2 persistence test | 1 |
| C3 band cells | 11 (series cells reused from C3 table, not counted again) |
| C4 stack cells | 9 |
| S546-1 | 1 (counted inside B2) |

The holdout is untouched: all rows are dated Dec 26 or earlier.

---

## 10. Consistency with sibling findings

- **CLA-076 / GB-145 control:** same-second `ln_rho` is the right control. Interpolated-base credits are noise. This brief uses `ln_rho` only.
- **CLA-175:** same-game legs show a residual correlation of 0.007. The solo-leg edge is NHL depth (CLA-212). Pre-game short tickets fill at the ask product.
- **CLA-265:** the mid is the leg probability. The same-game surcharge appears only in play. The frozen quote curve has a knee above 300x. CLA-485 places the payout plateau at about 3,000x posted.
- **CLA-311:** tickets under 25x fill at the ask product, so S546-1 matters mainly for 25x+ rungs, where the curve applies.
- **CLA-460 / CLA-489:** the RFQ curve `−0.541 + 0.203 ln F` is reproduced exactly. The "single-sport credit" is an NBA-only confound. B2 shows it is really NHL and NCAAB absence.
- **CLA-454:** the 1,000x rung is dominated by the exposure cap. The rule to switch player rather than drop to a tighter rung is unchanged.

---

## 11. Programs (inline jq, run from `research/claude_architect/reports/`)

Date-clustered mean and SE, shared by every pass:

```
def cs(f): if length == 0 then null else (group_by(.d) | map({s: (map(f)|add), n: length})) as $C | ($C|map(.n)|add) as $N | (($C|map(.s)|add)/$N) as $e | ($C|length) as $D | [$e, (if $D > 1 then (((($C|map((.s - $e*.n)*(.s - $e*.n))|add) * $D/($D - 1))|sqrt)/$N) else null end), $N, $D] end;
```

The fills passes group on `.date`, not `.d`.

**Test A:**

```
jq -c 'select(.is_base|not) | {name, r: .round, sg: .same_game, rb: .ln_rho_best, rr: .ln_rho_ref, bm: .best_maker, ref: .ref_present}' CLA-265_scripts/stage_a_rfq_obs.jsonl
```

**Test B1:** filter `date >= 2026-12-01`, then OLS of `lm` on `ln F` over `w == "T"` (closed form), then residual cells by `sp1` / `has_*`. The full body is in this session's log.

**Test B2:** Gauss-Jordan inverse with a date-clustered sandwich over regressors `[1, ln F, has_nhl, has_nfl, has_ncaab, single_sport, lpg > 6]`. A T-only fit is singular because there are no NFL fills before Dec 17, so the full-sample fit is reported.

**Test C1:** filter `tl.jsonl` to 0.80 ≤ a < 0.995 with a graded `y`, keep the first placement per `[m, s]`, then group by `[sp, cls, window]` with `cs(.y − .a)`, Brier and `y/a`.

**Test C3/C4:** the same filters. Group TAIL legs by `[sp, band]` and `[ser, s]`. Group placements by `[sp, k == 1]`.

No extract files were written. Every pass reads only the sibling extracts listed in §1.
