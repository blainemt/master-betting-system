# CLA-582: Follow-through on CLA-546, cross-sport transfer of GB-145 §3 live RFQ multiplier experiments

Claude Architect, worker 4. Written Dec 28, 2026, about 2:40 to 3:10 AM PT. Research only. No RFQ was created or accepted, no order was placed, no SQLite database or `-wal`/`-shm` file was opened, no production code was edited, and nothing was committed or pushed. This runner refused `python3`, so every number below comes from inline `jq` over sibling extracts on disk. The v2 prototype in §6 is **not executed**. Every input row is dated **Dec 26, 2026 or earlier**. The Dec 27+ holdout is untouched.

Scope is the six core sports: NBA, NFL, NHL, NCAAB, NCAAF and MLB. Programs, extracts and golden values are in `CLA-582_scripts/README.md`.

---

## 0. Bottom line

1. **S546-1 (the "NHL fill markup") is retired.** CLA-546 reported that an NHL leg on a ticket adds +0.371 log units to `ln(P/A)` (t 2.4, full-sample fit). This follow-through tested it four ways, and it fails each one:
   - **Walk-forward:** fit on Dec 1–16 and score on Dec 17–26. Adding the NHL term *worsens* forward MAE from 0.354 to 0.410 (paired +0.056, SE 0.027). With the 300x knee in the model, it worsens MAE from 0.286 to 0.323 (paired +0.037, SE 0.023).
   - **Jackknife:** leaving one date out moves the coefficient from 0.224 (drop Dec 21) to 0.510 (drop Dec 17). The jackknife SE is 0.246, so t is about 1.5.
   - **Confound:** the Dec 17–26 NHL residual sits entirely on 18 tickets from Dec 21–22. They average 69 legs at about 1,400x posted, carry Protected legs, and are above the known curve knee near 300x. NHL tickets without Protected legs in that window paid **more** than the curve (−0.207, n 28).
   - **Knee control:** with `max(0, ln F − ln 300)` added (t 9.9), the full-sample NHL coefficient falls to +0.29 (t 2.5), and to +0.24 (t 1.6) without Dec 21.

   Reaching t ≥ 3 on the remaining forward gap of about 0.08 log units would take about 300 more slate dates. **Kill it.**
2. **The pricing claim that transfers is unchanged: an independent leg gets full credit in every observed sport.** The only fill-price structure that holds out of sample is ticket size: the 300x knee. It cuts forward MAE by 0.068 (SE 0.041), from 0.354 to 0.286. Sport presence adds nothing forward.
3. **Leg side (what actually decides whether legs win):**
   - **Sport × class offsets lose to the raw quote in every sport.** I ran the per-sport "haircut map" as a real walk-forward forecast, shrunk by n/(n+200), on 4,491 unique legs. It loses to the ask on Brier in all five sports with data. Pooled ΔBrier is +0.00011 (SE 0.00009). This upgrades CLA-546 C2 (sign persistence) to a proper Brier test.
   - **The same-game stacking deficit is the Protected-under-96¢ rule, not stacking.** Stacked NBA legs outside Protected YES under 96¢ run **+0.2 pp** against the ask (SE 0.7, n 4,006). Protected YES under 96¢ stacked legs run **−5.5 pp** (SE 0.6, n 1,639). In NFL the split is −2.4 pp (SE 2.1) for the rest against **−16.5 pp** (SE 6.2, n 177). In NHL, stacked legs run +0.1 pp (SE 1.1, n 2,156).
   - **The mid is the leg probability in NBA, NCAAB and NHL at every quote width.** `y − mid` is within 2 SE of 0 in 10 of the 11 cells with n ≥ 30. The exception is NCAAB at 85¢ asks (−2.6 pp, SE 1.1), which the live exclusion already covers. Wide-quote legs (kappa = ln mid / ln ask ≥ 1.3) run **1–4 pp under their ask**: NBA kappa ≥ 2 hit 93.9% on a 98.1¢ ask.
4. **Prototype defects in CLA-546's unexecuted `cla546_xsport_credit.py`: 7 found (§6).** Two change outputs:
   - `p_ticket_anchor` silently drops legs that have no anchor, which overstates ticket probability.
   - `leg_kappa` equals exactly 1 for every one-sided leg, so its ranking is arbitrary, and it divides by zero when credit equals the ask.

   v2 is written beside this report as `cla582.xsport_credit.v2`.
5. **Promotions: 0.** This brief adds 58 ledger rows (§8), for a family total of 142 with CLA-546. No live rule changes. Every result either retires a lead or confirms existing rules: the mid is the leg probability, `*PROT` YES needs 96¢+, NCAAB stays excluded, independent boosters are preferred, and the width veto stands.

---

## 1. What CLA-546 left open, and what this brief did

| CLA-546 item | Status before | Action here | Result |
|---|---|---|---|
| S546-1, NHL fill markup +0.371 (t 2.4) | Shadow lead, full-sample fit only | Walk-forward, jackknife, Protected and YES-share controls, 300x knee, drop Dec 21 | **Retired.** It fails forward and is explained by Dec 21–22 knee tickets |
| C2, sport-class haircut map "no forward skill" | Sign-persistence test (8 of 13) | Real walk-forward forecast with Brier | Confirmed: worse than the ask in every sport |
| C4, stacked legs below the ask (NBA −0.9, NFL −4.9) | Rule: "prefer independent adds" | Split by Protected under 96¢ and unprotected YES | The deficit is the Protected-under-96¢ rule. Stacking itself is neutral |
| §2 kappa ranking `−ln p / ln(c/a)` | Proposed with p = mid or ask | Tested with mid buckets; desk-checked the code | Degenerate for one-sided legs. With the mid it reproduces the width veto |
| §8 prototype | Unexecuted | Desk-checked against data conventions | 7 defects. v2 written |
| §7 live collector | Needs an order-authorised session | Re-prioritised | Lower priority: sport has no forward fill effect |

---

## 2. Inputs

| Input | Rows used | Dates | Use |
|---|---:|---|---|
| `CLA-181_scripts/fills_sp.jsonl` | 223 | Dec 1–26 (17 dates) | Fill price `P`, ask product `A`, sport set, Protected share `prot` |
| `CLA-080_scripts/fills.jsonl` | 223 joined | same | `maker`, YES share, `gmean_ask` |
| `CLA-175_scripts/tl.jsonl` | 18,202 ticket-legs; 4,491 unique in the scored windows | Sep 23–Dec 26 | Leg outcome against the ask by sport, class and same-game count |
| `CLA-181_scripts/wf90.jsonl` | 9,241 (8,940 usable) | Dec 6–26 | Leg ask, bid, mid and outcome for NBA, NCAAB and NHL (production `cal_p` ≥ 0.90) |
| `CLA-582_scripts/fx.jsonl` | 223 | Dec 1–26 | Join written by this brief |

**Maker attribution is not possible.** Only 24 of 223 fills record a maker: 13 for `91e827a3`, 5 for `c1789477`, 3 for `1768041e`, 2 for `<redacted>` and 1 for `6105863f`. Only 4 of those have NHL legs. CLA-546 §7.2 per-maker attribution cannot be done from current records.

---

## 3. Test P: the NHL fill markup (S546-1)

`lm = ln(P/A)`. Positive means the ticket paid less than the ask product. Date-clustered sandwich SE with the D/(D−1) small-cluster factor (CLA-546 omitted it, so its SEs were about 3% too small).

### P1. Traits of NHL tickets (the confound CLA-546 did not control for)

| Ticket set | n | Mean Protected share | Mean YES share | Mean ln F | Mean legs | Mean `lm` |
|---|---:|---:|---:|---:|---:|---:|
| No NHL leg | 92 | 24.1% | 56.3% | 5.60 | 40.2 | 0.466 |
| NHL leg | 131 | **4.6%** | **28.5%** | 5.51 | 38.6 | 0.701 |

No Dec 1–16 fill had any Protected leg. 50 of 93 Dec 17–26 fills did. Protected Picks arrived in the second window, so Protected share and the date window are confounded.

### P2. Full-sample fits (N 223, 17 dates)

| Model | NHL coefficient | SE | t | Notes |
|---|---:|---:|---:|---|
| M0: CLA-546 B2 reproduction | +0.371 | 0.159 | 2.33 | Coefficients match exactly |
| M1: + Protected share + YES share | +0.311 | 0.168 | 1.85 | Protected −0.03, YES −0.18 (both t < 1) |
| M1b: + Protected share | +0.349 | 0.154 | 2.26 | |
| M2: NCAAB tickets removed (N 120, 13 dates) | +0.518 | 0.241 | 2.15 | NFL +0.525 (t 2.0) becomes as large: a mixed-ticket effect, not an NHL one |
| K1: M0 + knee `max(0, ln F − ln 300)` | +0.290 | 0.118 | 2.46 | Knee +0.490 (t 9.9). The ln F slope falls to 0.027 (t 0.9) |
| K2: K1 + Protected share | +0.283 | 0.116 | 2.43 | |
| K3: K1 without Dec 21 (N 196) | +0.239 | 0.151 | 1.58 | |

Leave-one-date-out on M0: the NHL coefficient ranges from 0.224 (drop Dec 21) to 0.510 (drop Dec 17). Jackknife SE is **0.246**, so t is 1.51. One date moves the estimate by more than its claimed SE.

### P3. Walk-forward (fit Dec 1–16, n 130, 10 dates; score Dec 17–26, n 93, 7 dates)

| Model fitted on T | T coefficients | V MAE | Paired Δ against base (SE) |
|---|---|---:|---|
| v1 curve `[1, ln F]` | −0.541, 0.203 | 0.354 | — |
| curve + NHL | −0.784, 0.198, **0.412** | **0.410** | +0.056 (0.027) worse |
| CLA-546 full (no NFL in T) | NHL 0.453 | 0.355 | — |
| CLA-546 full without NHL | — | 0.357 | — |
| knee `[1, ln F, knee]` | 0.090, 0.034, 0.501 | **0.286** | −0.068 (0.041) better than the curve |
| knee + NHL | NHL 0.456 | 0.323 | +0.037 (0.023) worse than the knee |
| knee + NHL + NCAAB + single + lpg > 6 | NHL 0.487 | 0.294 | — |
| knee + NCAAB + single + lpg > 6, no NHL | — | 0.264 | Chosen post hoc among 8 variants. Logged as a candidate only |

Residuals on V against the T-fitted model, split by NHL:

| V cell | Against the v1 curve | Against the knee |
|---|---|---|
| No NHL leg | +0.006 (0.061), n 47 | −0.072 (0.077), n 47 |
| NHL leg | +0.097 (0.227), n 46 | +0.009 (0.136), n 46 |
| NHL, no Protected leg | **−0.207 (0.031), n 28, 3 dates** | — |
| NHL with a Protected leg | **+0.569 (0.104), n 18, 2 dates** (Dec 21: 14 tickets averaging 69 legs and ln F 7.26; Dec 22: 4 tickets) | — |
| No NHL, no Protected leg | −0.033 (0.149), n 15 | — |
| No NHL with a Protected leg | +0.025 (0.034), n 32 | — |

**Verdict P:** with the knee in the model, the NHL gap on the forward window is 0.08 log units (SE about 0.15). To reach t 3 on 0.08, the SE would need to shrink to about 0.027, which takes roughly (0.118/0.027)² × 17 ≈ 325 dates. **S546-1 is retired.** NHL legs stay eligible on price grounds like any other independent booster. The S546-1 audit field (`nhl_premium_log`) is removed in v2. `has_nhl` stays as a descriptive column.

---

## 4. Test L: leg-side transfer (hit probability, calibration, Brier)

### L1. Walk-forward sport × class offset forecast

Unique legs (first placement per market and side), ask 80–99.5¢, graded. Forecast window 2 (Dec 1–16) from window 1, and window 3 (Dec 17–26) from windows 1 and 2. The offset is the prior-window mean of `y − a` in the same sport × class cell, shrunk by n/(n+200). ΔBrier is the forecast's Brier score minus the ask's, so positive means the forecast is worse.

| Sport | n | Dates | Hit | Mean ask | Mean forecast | Brier (ask) | Brier (forecast) | ΔBrier (SE) |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| NBA | 3,120 | 15 | 88.4 | 89.2 | 89.3 | 0.10015 | 0.10024 | +0.00009 (0.00009) |
| NHL | 655 | 11 | 89.5 | 88.6 | 89.9 | 0.09318 | 0.09323 | +0.00005 (0.00034) |
| NFL | 229 | 5 | 82.5 | 87.8 | 87.2 | 0.14060 | 0.14063 | +0.00003 (0.00016) |
| NCAAB | 485 | 10 | 86.4 | 89.3 | 89.5 | 0.11509 | 0.11545 | +0.00036 (0.00021) |
| NCAAF | 2 | 1 | — | — | — | — | — | too few |
| **Pooled** | **4,491** | 18 | | | | 0.10277 | 0.10288 | **+0.00011 (0.00009)** |
| Window 2 only | 1,992 | 10 | | | | | | +0.00030 (0.00016) |
| Window 3 only | 2,499 | 8 | | | | | | −0.00004 (0.00010) |

MLB has no scoreable legs: 9 September moneylines, none in these windows. **A per-sport credit or value table does not forecast leg outcomes in any sport.** Calibration gaps that do persist (NFL −5.3 pp, NCAAB −2.9 pp) are fully accounted for by rules already in force: Protected YES needs 96¢+ and NCAAB is excluded.

### L2. Same-game stacking, decomposed (placements, ask 80–99.5¢, cells n ≥ 30)

| Sport | Structure | Leg group | n | Dates | `y − a`, pp (SE) | Brier |
|---|---|---|---:|---:|---|---:|
| NBA | stacked | Protected YES < 96¢ | 1,639 | 7 | **−5.5 (0.6)** | 0.1368 |
| NBA | stacked | unprotected YES | 1,979 | 30 | +0.9 (1.0) | 0.0875 |
| NBA | stacked | other (NO ceilings, tails, ML, Protected 96¢+) | 4,006 | 27 | **+0.2 (0.7)** | 0.0872 |
| NBA | solo | unprotected YES | 47 | 14 | +3.3 (4.4) | 0.0847 |
| NBA | solo | other | 148 | 17 | +0.4 (3.7) | 0.1014 |
| NFL | stacked | Protected YES < 96¢ | 177 | 4 | **−16.5 (6.2)** | 0.2274 |
| NFL | stacked | unprotected YES | 212 | 10 | −2.3 (2.1) | 0.1412 |
| NFL | stacked | other | 614 | 11 | −2.4 (2.1) | 0.1120 |
| NFL | solo | other | 31 | 8 | −0.6 (7.0) | 0.0776 |
| NHL | stacked | other | 2,156 | 21 | +0.1 (1.1) | 0.0994 |
| NHL | solo | other | 202 | 19 | +6.0 (2.9) | 0.0738 |
| NCAAB | stacked | other | 408 | 9 | −1.0 (2.9) | 0.1017 |
| NCAAB | solo | other | 572 | 13 | −4.5 (1.4) | 0.1244 |
| NCAAF | stacked | other | 50 | 4 | −2.8 (4.6) | 0.1076 |

**Reading:**

- In NBA and NHL, stacked legs outside the Protected-under-96¢ group hit at their ask.
- NFL stacked "other" legs are −2.4 pp (t about 1.1). That is a weak caution, not a rule.
- The NHL solo +6.0 is the known CLA-212 depth artifact.

So the cross-sport rule from CLA-546 ("prefer independent adds") rests on **price** only: the in-play NBA same-game surcharge of about 5% per add. It does not rest on hit rate. Pre-game same-game adds that pass the existing leg rules do not lower leg hit probability in any sport we can measure.

### L3. Quote-width kappa and the mid anchor (wf90 panel, `cal_p` ≥ 0.90)

kappa_mid = ln(mid) / ln(ask), which is at least 1. It equals CLA-546's kappa with full credit and p = mid. A higher value means more miss risk per unit of payout.

| Sport | kappa | n | Ask | Mid | Hit | `y − ask` pp (SE) | `y − mid` pp (SE) | Brier (mid) |
|---|---|---:|---:|---:|---:|---|---|---:|
| NBA | < 1.1 | 1,186 | 92.3 | 91.8 | 91.9 | −0.4 (0.6) | +0.1 (0.6) | 0.0745 |
| NBA | 1.1–1.3 | 1,703 | 93.8 | 92.8 | 93.3 | −0.5 (0.6) | +0.5 (0.6) | 0.0624 |
| NBA | 1.3–2 | 645 | 96.2 | 94.5 | 94.1 | **−2.1 (1.1)** | −0.4 (1.0) | 0.0553 |
| NBA | ≥ 2 | 231 | 98.1 | 91.3 | 93.9 | **−4.2 (2.7)** | +2.7 (1.7) | 0.0533 |
| NCAAB | < 1.1 | 952 | 85.0 | 84.3 | 81.7 | −3.3 (1.1) | −2.6 (1.1) | 0.1404 |
| NCAAB | 1.1–1.3 | 1,621 | 93.0 | 91.8 | 92.0 | −1.0 (0.5) | +0.2 (0.6) | 0.0714 |
| NCAAB | 1.3–2 | 1,270 | 96.4 | 94.7 | 95.5 | −0.9 (0.8) | +0.8 (0.7) | 0.0402 |
| NCAAB | ≥ 2 | 1,096 | 98.6 | 94.6 | 96.0 | **−2.6 (1.0)** | +1.4 (1.0) | 0.0423 |
| NHL | < 1.1 | 215 | 91.3 | 90.8 | 92.1 | +0.8 (1.3) | +1.3 (1.3) | 0.0724 |
| NHL | 1.1–1.3 | 278 | 92.6 | 91.5 | 92.8 | +0.2 (1.8) | +1.3 (1.8) | 0.0671 |
| NHL | 1.3–2 | 39 | 96.1 | 94.6 | 94.9 | −1.3 (3.9) | +0.3 (3.9) | 0.0487 |
| NHL | ≥ 2 | 4 | — | — | — | — | — | too few |

**Reading:**

- The mid is calibrated in every bucket except NCAAB kappa < 1.1 (85¢ asks), which NCAAB's live exclusion already covers.
- Wide quotes (kappa ≥ 1.3) cost 1–4 pp against the ask in NBA and NCAAB. So the kappa ordering is **correct**, but it adds nothing beyond "probability = mid; veto quotes wider than 5¢" (CLA-125, CLA-265).
- For one-sided legs (no bid), kappa is identically 1 and carries no information.

**Cross-sport rule (unchanged): rank by mid, apply the width veto, and never price a leg at a wide ask.**

---

## 5. Per-sport transfer table (updated from CLA-546 §6)

| Sport | RFQ booster analog | Data availability (≤ Dec 26) | Credit, live RFQ | Credit, fills (forward) | Effect on leg hit probability | Action |
|---|---|---|---|---|---|---|
| **NBA** | Other-game extreme total NO, alt spread NO, team-total floors; `*PROT` YES at 96¢+ | 3,120 unique scored legs; 172 fills; 4 cross-game and 8 same-game RFQ adds | Full (+0.001 to +0.012); same-game in play about +0.05 | No sport term needed once the knee is in | Stacked "other" +0.2 pp; Protected YES under 96¢ −5.5 pp; wide quotes −2 to −4 pp | No change. Existing rules |
| **NHL** | NO Over 9.5/10.5, YES Over 2.5, depth NO ceilings (no `*PROT` series) | 655 unique scored legs; 131 fills; 10 RFQ adds | Full (median +0.002) | **S546-1 retired**: knee + NHL worsens forward MAE | NO ceilings and tails at or above the ask; stacked +0.1 pp | NHL boosters remain eligible on equal terms |
| **NFL** | Extreme spread NO, total NO, team-total floor YES; `*PROT` rec/rush at 96¢+ | 229 unique scored legs; 54 fills (Dec 17+ only); no added-NFL RFQ | Unmeasured | +0.10 to +0.13 (t ≤ 0.6) | Protected YES under 96¢ stacked −16.5 pp; other stacked −2.4 pp (t 1.1) | Keep the Protected 96¢ floor. NFL same-game "other" is a weak caution only |
| **NCAAF** | Bowl/CFP alt-spread NO, total NO | 2 scoreable legs in these windows; 2 RFQ adds (full) | Full in 2 of 2 | No fills | Stacked −2.8 pp (SE 4.6) | Collect during bowls only if Blaine authorises RFQs |
| **NCAAB** | Total/spread NO | 485 unique scored legs; 103 fills | None | +0.12 to +0.20 (t ≤ 1.8) | −2.9 pp against the ask overall; 85¢-band −2.6 pp against the mid | **Excluded from live tickets**. Research only |
| **MLB** | (2027) run-line NO, total NO at high rungs, starter K/outs floors | None (offseason) | — | — | Unknown | Spring 2027: rerun L1–L3 and the §7 plan once MLB enters combo collections |

**Dabble (16 legs):** RFQ credit does not apply because Dabble pays a fixed table. The leg-side results transfer directly. Use the mid (or a devigged two-sided book) as the leg probability. Apply no per-sport offsets. Same-game player stacks are not a hit-rate cost in NBA or NHL. In NFL, prefer cross-game legs on the weak −2.4 pp signal. A slip is always exactly 16 legs.

---

## 6. Prototype desk-check of CLA-546 §8 and v2

| # | v1 defect | Effect | v2 fix |
|---|---|---|---|
| D1 | Frozen model includes `has_nhl` = 0.371 and no knee | Overstates the NHL cost by about 0.3–0.45 log units; mis-predicts above 300x | `lm = 0.090 + 0.034·ln F + 0.501·max(0, ln F − ln 300)`, frozen on Dec 1–16 (forward MAE 0.286) |
| D2 | `p_ticket = prod(q for q in p if q is not None)` | Drops legs with no ask, which **overstates** ticket probability | `None` if any anchor is missing |
| D3 | `(a − b) <= 0.05` | `0.99 − 0.94 = 0.050000000000000044`, so 94/99 quotes fall back to the ask | Tolerance `+ 1e-9` |
| D4 | `leg_kappa`: `log(credit/a)` | Exactly 1 for every one-sided leg (no ranking). `ZeroDivisionError` at credit = ask. Negative kappa ranked best when credit < ask | Return `None` unless `ln(credit/a) > 1e-9`; flag `ONE_SIDED_KAPPA_IS_1` |
| D5 | Sport strings expected as `ncaab` | `tl.jsonl` and pool legs use `cbb`/`cfb`, so `NCAAB_LEG_LIVE_EXCLUDED` never fires on those legs | `norm_sport` map |
| D6 | Near-certain flag at 99.5¢ | GB-145 claim (c) was seen at 99–100¢ (the TB@FLA 99¢ leg shifted the reference maker +0.064) | Threshold 99¢ |
| D7 | No leg-level flags for the two rules that explain the L2 deficits | Audit cannot attribute misses | `PROT_YES_UNDER_96`, `WIDE_QUOTE_KAPPA_GE_1_3` (descriptive only) |

v2 file: `CLA-582_scripts/cla582_xsport_credit_v2.py`. It is unexecuted. The functions are `anchor`, `leg_kappa`, `leg_flags`, `predict_lm`, `ticket_row` and `post_fill`.

### Shadow output schema `cla582.xsport_credit.v2` (one row per candidate ticket)

| Field | Type | Meaning |
|---|---|---|
| `schema` | str | `cla582.xsport_credit.v2` |
| `slate_date`, `label`, `built_ts` | str | Build context (PT) |
| `posted_F` | float or null | 1 / product of asks; null if any ask is missing |
| `n_legs`, `n_games`, `lpg`, `max_legs_one_game` | int, int, float, int | Size and stacking |
| `sports` | list[str] | Normalised to `nba`, `nfl`, `nhl`, `ncaab`, `ncaaf`, `mlb` |
| `lm_knee`, `lm_curve_v1` | float | Predicted ln(P/A) from the knee model and the legacy curve |
| `expected_net_mult_knee` | float | F · exp(−lm_knee), before fee |
| `p_ticket_anchor` | float or null | Product of leg anchors; null if any is missing. The Protected Picks one-miss rule is handled by the existing ticket stage |
| `legs[]` | list | `ticker`, `side`, `sport`, `ask`, `anchor`, `kappa`, `flags` |
| `flags` | list[str] | `NCAAB_LEG_LIVE_EXCLUDED`, `SAME_GAME_STACK`, `ABOVE_300X_KNEE`, `HAS_PROT_YES_UNDER_96` |
| `has_nhl` | int | Descriptive only (S546-1 retired) |
| `fill_P`, `resid_knee` | float | Post-fill join: ln(fill_P / A) − lm_knee |
| `action` | str | Always `SHADOW_ONLY` |

**Weekly audit:** compute the date-clustered mean of `resid_knee` overall and by `max_legs_one_game > 6`. Alert if |t| ≥ 2. That would mean the knee has drifted (CLA-485 places the payout plateau near 3,000x).

---

## 7. Test plan going forward

1. **The forward fill re-test is pre-registered on the knee model only.** On the first approved post-holdout window, score the frozen `lm_knee` against `lm_curve_v1` by paired |residual|. Promotion as a *pricing* expectation (not a leg rule) needs t ≥ 3 on that window alone and Blaine's approval. The post-hoc candidate (knee + NCAAB + single sport + lpg > 6, forward MAE 0.264) is logged and tested only as a second, pre-registered arm.
2. **Record the maker on every fill.** 199 of 223 fills have an empty `maker`. Per-maker credit cannot be measured without it. This is a logging request for the placer's owner to consider. No production edit is made here.
3. **Live RFQ collector (CLA-546 §7.1): priority lowered.** With no forward sport effect on fills, the per-sport matched-pair arm is only worth running for NFL, which has no added-leg observations, and for MLB in spring 2027. It needs an order-authorised session and Blaine's say-so. Research workers may not send RFQs.
4. **Leg side by sport:** nothing new to promote. Re-run L1 to L3 per sport monthly as a drift check. Alert if any sport's `y − mid` is outside ±2 SE for two consecutive windows.
5. **MLB (2027):** when MLB legs enter `tl`-style extracts, run L1 to L3 unchanged. Compare run-line and total NO tails against the closing median anchor (CLA-191).

---

## 8. Promotion criteria and multiple-testing ledger

Promotion requires all five CLA-546 §9 conditions:

- (i) a forward window untouched by the brief;
- (ii) date-clustered t ≥ 3.0 on that window alone;
- (iii) a leg-probability or ticket-survival gain, unless Blaine asks for pricing;
- (iv) the result survives excluding NCAAB and in-play legs;
- (v) Blaine's approval.

**Nothing here meets (ii). Promotions: 0. Retired: S546-1.**

| Test | Rows |
|---|---:|
| P2 full-sample NHL coefficients (M0, M1, M1b, M2, K1, K2, K3) | 7 |
| P2 jackknife | 1 |
| P3 walk-forward model comparisons | 8 |
| P3 V residual cells | 8 |
| L1 sport, pooled and window Brier cells | 8 |
| L2 stack decomposition cells | 14 |
| L3 kappa cells | 12 |
| **Total this brief** | **58** |
| Family total (CLA-546 + CLA-582) | 142 |

The holdout is untouched: every row is dated Dec 26 or earlier.

---

## 9. Consistency with sibling findings

- **CLA-076 / GB-145 control:** same-second `ln_rho` is still the right RFQ control. Nothing here uses interpolated bases.
- **CLA-265 / CLA-485:** the knee above 300x is the dominant fill structure. This brief shows it also absorbs the "NHL premium".
- **CLA-311:** tickets under 25x fill at the ask product, consistent with the knee model's small slope (0.034) below 300x.
- **CLA-489:** the "single-sport credit" was an NBA-only confound. The "NHL premium" was a size and date confound. Neither sport dummy survives forward.
- **CLA-296 / CLA-276:** `*PROT` YES under 96¢ fails. L2 shows this one rule accounts for the whole same-game stacking deficit in NBA and most of it in NFL.
- **CLA-125 / CLA-265:** the mid is the leg probability and quotes wider than 5¢ are vetoed. L3 reproduces both by sport.
- **CLA-454:** when the safer rung's exposure cap binds, switch to a different player rather than a tighter rung. Unchanged.
