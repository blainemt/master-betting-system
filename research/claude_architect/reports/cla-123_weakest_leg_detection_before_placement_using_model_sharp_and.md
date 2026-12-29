# CLA-123 — Weakest-Leg Detection Before Placement Using Model, Sharp and Live Signals

Claude Architect (Worker 7), Sat Dec 26 2026 PT. Research, specification and prototype only. No SQLite database, WAL or SHM file was opened. No production code was edited, no daemon was touched, nothing was placed or quoted, no RFQ was created or accepted, and nothing was committed or pushed. Files written: this report and the folder `research/claude_architect/reports/CLA-123_scripts/`.

Scope is the six core sports (NBA, NFL, NHL, NCAAB, NCAAF, MLB). No soccer, tennis, UFC or other sport appears in any table or rule.

## Executive summary

1. **The freshest market mid is the weakest-leg score.** A 13-feature walk-forward logistic that adds raw model gap, spread, steam, quote staleness and five injury terms to the last pregame Kalshi mid did not beat the mid alone on any sport: NBA Brier 0.1335 against 0.1332 (9,648 test legs, 12 dates), NCAAB 0.1211 against 0.1208 (8,382 legs), NHL 0.1306 against 0.1292 (1,129 legs). The production calibrated model ties the mid in NBA (0.1330, where it is anchored to the price upstream) and loses badly in NCAAB (0.1318).
2. **Steam is a reason to re-price, not a probability term.** Legs whose mid fell 3c or more after the first quote hit 2.7 to 3.2 points under their first mid in NBA and 4.0 to 7.8 points under in NCAAB; against the first model probability the NCAAB shortfall is 8.7 to 16.7 points. Scored at the last mid the same legs show no shortfall. A build-time probability that is not refreshed is the largest detectable source of weak legs.
3. **Two flags survive a holdout.** Flags chosen on Dec 3–12 and scored on Dec 13–25 (NBA props, 6,589 legs, 8 dates, 62 games): *weak* legs (raw model 10c or more below the mid, or a YES leg on a player outside the 15-minute rotation table) hit 2.1 points under the mid (SE 1.05, n = 545); *strong* NO legs (raw model 10c or more above the mid, or two or more 20-minute teammates already listed Out) hit 4.4 points over it (SE 1.2, n = 1,033). A score of `mid + 0.03·strong − 0.025·weak` beat the mid on Brier by 0.0003 (SE 0.0001) and stayed within 1.2 points of realized in every probability band. On real placed NBA legs the flags keep their signs: weak −6.9 (SE 3.1, n = 59), strong +5.1 (SE 2.4, n = 198).
4. **The weak flag does not work in the lock band.** At a mid of 0.85 or higher, weak-flag legs hit 1.0 point over the mid (SE 1.8, n = 186). Strong-flag legs there hit 2.8 over (SE 2.5, n = 394). No signal in this study identifies a leg priced at 0.85 or higher that is worse than its fresh mid.
5. **A same-rung swap from a weak-flag leg to a strong-flag leg in another game raised the slot from 78.4% to 88.1%** on the holdout (361 swaps, 8 dates) with the ask moving from 0.826 to 0.824, so the payout multiple did not shrink. Against a random same-price replacement the gain is 6.1 points (SE 1.4). This is the one replacement rule with out-of-sample support, and it rests on 8 dates.
6. **Ticket outcomes do not change.** Replacing the three lowest-scored legs on each of 144 real placed tickets with same-price legs chosen by the logistic composite moved the swapped slots from 78.2% to 81.7% (431 slots) and misses per ticket from 5.83 to 5.73. Zero-miss tickets stayed at 0. Tickets averaging 44 legs and 5.8 misses are not one swap from winning, as CLA-054 already found.
7. **Sharp consensus could not be tested on props** (the Odds API archive is unreadable in this runner). On the one readable case, 381 NCAAB moneyline legs, the Kalshi mid (Brier 0.1418) beat the DraftKings no-vig close (0.1468), the open (0.1496) and the model (0.1592). The spec carries the sharp gap as a logged field and a mapping check with zero probability weight until a prop test exists.
8. **Unresolved teammate status did not hurt NO legs** in aggregate (+0.9 points against the mid, SE 1.2, n = 950) and helped YES legs (+2.4, SE 1.1, n = 524). CLA-054's news penalty is therefore set to zero as a probability term and kept as a trigger to re-quote and re-run.
9. **Builder-selected YES legs are the weak side of real tickets.** Placed YES props hit about 2 points under the fresh mid (protected: −2.0, SE 0.8, n = 343 on 4 dates; standard: −2.2, SE 1.3, n = 424) while placed NO legs hit 1.65 over (SE 0.9, n = 1,046). Protected legs also cost about 1.2c more than the standard sibling. Protection stays mandatory; the finding changes which YES legs are chosen, not whether they are protected.
10. **Dabble: weakness is a class, not a rank.** Inside 54 graded 16-leg slips neither the engine probability nor the builder's ranks legs (concordance 0.499 and 0.507). Model-only legs hit 58.6% against a builder claim of 65.9% (n = 319); legs with a book or Dabble no-vig anchor hit 3.8 to 4.7 points over their anchor. The rule is to replace model-only legs with anchored legs at the same or higher Dabble price, always 16 legs.
11. **Deliverables:** exact feature definitions and thresholds (§5), replacement rules that keep the payout rung (§6), an unexecuted Python prototype (§7 and `CLA-123_scripts/weakest_leg_proto.py`), a shadow-output schema (§8) and promotion criteria with sample sizes (§9).
12. **Not verified:** everything is December 2026 data that other studies have already examined; the holdout is one split of 8 dates and was not fully clean (§4.3); NFL, NCAAF and MLB have no priced settled Kalshi legs in a readable file; no in-game quote tape was scored; Python and DuckDB are refused in this runner, so every number is a `jq` aggregation and the prototype was never run.

---

## 0. Scope, labels, data and limits

**Evidence labels.**

| Label | Meaning |
|---|---|
| **[V]** | Verified by reading the cited file in this session |
| **[X]** | Computed in this session with `jq` on derived files. Walk-forward or holdout where stated; otherwise descriptive |
| **[R]** | Reported by an earlier CLA report or its saved extract; not recomputed here |
| **[C]** | Closed-form arithmetic (`jq -n`) |
| **[H]** | Design choice or hypothesis that must pass §9 before it is trusted |

**Terms.** `ask` is the price of the side bought; `mid = (ask + bid)/2` of the same side. A *rung* is one threshold of a player-stat ladder; a ticket's *payout rung* is its target multiple (10X … 1000X). *Fair multiple* is `1 / Π ask`. A leg is *weak for its price* when its hit probability is below what its price implies. *Steam against* means the leg's own-side mid fell.

**Data [V].**

| File | Use |
|---|---|
| `CLA-090_scripts/legs_fl.jsonl` | 25,712 graded Kalshi legs, Dec 3–25 2026, with first, previous and last pregame quote, calibrated model probability at first and last quote, tip time, result |
| `CLA-114_scripts/ft.jsonl` | 97,445 tracker quotes (NBA props, NHL points) with raw model probability, model generation time and the tracker's own injury label |
| `CLA-114_scripts/avail_h.jsonl` | 4,913 NBA player-games: ESPN status class at 360/180/90/60/30 minutes before tip, prior-10 minutes, games missed before |
| `research/loss_autopsy/legs_all.jsonl` | 8,440 placed ticket-legs on 224 tickets, Dec 1–25 |
| `CLA-113_scripts/games_ncaab.jsonl` | DraftKings opening and closing no-vig home win probability per NCAAB game |
| `CLA-111_scripts/wf_slips.jsonl` | 78 Dabble slips of 16 rows with walk-forward engine probabilities and tiers |
| `research/live_snipe/preplacement_gate.py`, `BLAINE_STANDING_ORDERS.md` | Current gate constants and standing rules (grep only) |

All paths without a prefix are under `research/claude_architect/reports/`.

**Joined panel built here** (`CLA-123_scripts/wl_panel.jsonl`, 25,712 rows) [X]:

| Sport | Legs | Dates | Games | Hit rate | Injury coverage |
|---|---|---|---|---|---|
| NBA player props (points, rebounds, assists, threes; YES and NO) | 11,914 | 17 | 104 | 83.1% | 7,823 legs |
| NCAAB lines (spread, total, moneyline) | 11,919 | 19 | 707 | 83.7% | none |
| NHL player points (almost all NO) | 1,879 | 14 | 96 | 82.8% | none |
| NFL, NCAAF, MLB | 0 | – | – | – | – |

**Information timing.** The decision time of a leg is its last pregame quote. Every feature is stamped at or before it: the quote itself, the model row logged with that quote, the first quote of the leg, and the ESPN status snapshot taken at the nearest listed horizon that is at least as far from tip as the quote (a quote 50 minutes before tip uses the 60-minute snapshot). Legs quoted more than 360 minutes before tip have no status snapshot and carry no injury features.

**Limits.**

- December 2026 only, 17 to 19 dates per sport. Legs within a date share games and players; all standard errors are clustered by date unless stated.
- The tracker logs a filtered pool, so the panel is not every listed Kalshi market.
- The last pregame quote is a median 50 minutes before tip in NBA. Real placement is often earlier (45% of placed NBA legs went in 90 or more minutes before tip, CLA-114 [R]), so the "fresh mid" in the placed-ticket tests is fresher than what the placer saw.
- The tracker holds no `*PROT` tickers. Protected legs are scored from the standard sibling's quote.
- No in-game Kalshi prop quote panel was scored. Live-leg rules in §5.6 come from CLA-099 and CLA-100 [R].
- `python3` and `duckdb` are refused in this runner. The Odds API parquet archive, the only store of sharp-book prop prices, is unreadable here.

---

## 1. Signals and how each is defined

| Signal family | Field | Definition (all at the decision time) |
|---|---|---|
| Market | `mid`, `half_spread` | `(ask + bid)/2` and `(ask − bid)/2` of the leg's side, standard book |
| Model | `gap_raw` | raw model probability minus `mid` |
| Model | `gap_cal` | production calibrated probability minus `mid` (NBA: never more than 7 points from the mid, so not independent of price) |
| Steam | `steam` | `mid` now minus `mid` at the first quote of the leg (median span 9 hours) |
| Steam | `steam_recent` | `mid` now minus `mid` at the previous quote |
| Freshness | `quote_age`, `model_age` | minutes from quote to decision, and from model generation to quote |
| Injury, own | `own_status` | tracker label (Not listed, Day-To-Day, Questionable) and ESPN class at the snapshot |
| Injury, own | `own_gap`, `own_b10` | games missed immediately before; mean minutes over the prior 10 games |
| Injury, team | `tm_out20`, `tm_unres20` | teammates with prior-10 minutes of 20 or more listed Out, and listed Day-To-Day, at the snapshot |
| Injury, opponent | `opp_unres20` | the same count for the opposing team |
| Sharp | `gap_sharp` | no-vig sharp consensus for the leg's side minus `mid` |

---

## 2. What each signal adds to the price [X]

Each row is the realized hit rate minus the last pregame mid for legs in the bucket, in percentage points, with a date-clustered standard error. A calibrated price gives zero. These tables use all dates and are descriptive; §4 holds the out-of-sample tests.

### 2.1 NBA props (11,914 legs, 17 dates)

| Signal | Bucket | n | Hit − mid | SE |
|---|---|---|---|---|
| Side | NO / YES | 7,739 / 4,175 | +0.5 / +0.1 | 0.5 / 0.6 |
| Spread (ask − bid) | 1c or less | 6,533 | +0.3 | 0.5 |
| | 2c | 3,283 | +0.5 | 0.8 |
| | 3–4c | 1,910 | +0.7 | 0.7 |
| | 5c or more | 188 | −1.3 (−3.7 against the ask) | 2.2 |
| Steam since first quote, NO | fell 3c+ | 530 | +2.1 | 2.3 |
| | fell 1–2c | 1,544 | +1.3 | 1.0 |
| | flat | 2,964 | +0.6 | 0.5 |
| | rose 1–2c | 2,083 | −0.3 | 0.8 |
| | rose 3c+ | 618 | −0.2 | 1.9 |
| Steam since first quote, YES | fell 3c+ | 195 | +2.1 | 3.6 |
| | rose 3c+ | 270 | −0.5 | 2.6 |
| Raw model minus mid, NO | −10c or lower | 381 | −1.9 | 2.1 |
| | −10c to −5c | 1,250 | +0.3 | 1.1 |
| | within 5c | 5,014 | +0.2 | 0.6 |
| | +5c to +10c | 657 | +1.2 | 1.3 |
| | **+10c or higher** | 437 | **+5.6** | 1.4 |
| Raw model minus mid, YES | **−10c or lower** | 496 | **−2.2** | 1.3 |
| | within 5c | 2,556 | +0.5 | 0.9 |
| | +5c to +10c | 254 | +2.6 | 1.9 |
| | +10c or higher | 84 | +1.4 | 4.7 |
| Own label (tracker) | Day-To-Day, NO / YES | 109 / 73 | +3.2 / +3.3 | 2.5 / 4.6 |
| | Questionable, NO / YES | 34 / 18 | +3.9 / −14.8 | 9.8 / 10.8 |
| Own player not in the 15-minute table | YES | 47 | **−7.1** | 3.9 |
| | NO | 134 | −1.6 | 3.9 |
| Teammate (20+ min) Day-To-Day | NO: none / one or more | 4,256 / 950 | +0.8 / +0.9 | 0.6 / 1.2 |
| | YES: none / one or more | 2,093 / 524 | +0.5 / **+2.4** | 1.0 / 1.1 |
| Teammates (20+ min) Out | NO: 0 / 1 / **2 or more** | 2,165 / 1,640 / 1,401 | −0.4 / +0.5 / **+3.1** | 0.7 / 1.0 / 1.1 |
| | YES: 0 / 1 / 2 or more | 1,057 / 829 / 731 | +1.3 / +0.5 / +0.7 | 1.2 / 1.7 / 2.4 |
| Opponent Day-To-Day | NO / YES, one or more | 1,077 / 592 | +1.3 / +0.9 | 1.2 / 1.6 |
| Quote lead before tip | under 30 min | 2,393 | +0.7 | 0.8 |
| | 30–119 min | 6,877 | +0.8 | 0.5 |
| | 120–359 min | 2,036 | −0.4 | 0.9 |
| | **360 min or more** | 608 | **−2.1** | 1.0 |
| Model age at the quote | 240 min or more | 1,818 | −0.1 | 1.0 |
| Mid band, NO | 0.90–0.95 / 0.95+ | 1,596 / 689 | +0.1 / +0.1 | 0.7 / 0.8 |
| Mid band, YES | 0.90–0.95 / 0.95+ | 614 / 93 | −0.6 / −0.4 | 0.7 / 1.8 |
| Market | YES points | 1,053 | −1.7 | 1.2 |
| | NO rebounds | 2,001 | +1.5 | 0.9 |

Readings:

- The last pregame mid is calibrated in nearly every bucket. Most rows are inside one standard error of zero.
- Steam has no residual once the leg is scored at the new mid. Legs that fell 3c or more did not go on under-hitting.
- The ask overstates the hit rate by half the spread. At 5c or more that is 3.7 points; CLA-097 measured 10.6 points on a larger set [R]. A wide spread is a price problem, and the mid already removes it.
- Raw model disagreement carries direction at the extremes: 10c or more above the mid on a NO leg (+5.6), 10c or more below on either side (about −2). The calibrated model's gap does not exist in NBA (one NO leg and seven YES legs fall 3 points or more below the mid).
- A teammate who may sit did not hurt NO ceilings. Two or more rotation teammates already out is the one injury state where NO legs beat their price. That direction matches CLA-054 §1.8 (NO legs with a teammate already out: 95.2% at a 0.896 ask, n = 21) [R].
- A quote that is six or more hours old is not a probability (−2.1).

### 2.2 NCAAB lines (11,919 legs, 19 dates) and NHL points (1,879 legs, 14 dates)

| Sport | Signal | Bucket | n | Hit − mid | SE |
|---|---|---|---|---|---|
| NCAAB | Calibrated model minus mid | −10c or lower | 1,024 | −0.1 | 0.9 |
| | | within 3c | 4,321 | +0.4 | 0.6 |
| | | +3c to +10c | 2,464 | +0.8 | 0.9 |
| | | +10c or higher | 1,882 | −0.2 | 1.6 |
| NCAAB | Steam since first quote | fell 3c+ | 1,056 | −0.6 | 2.6 |
| | | rose 3c+ | 969 | +2.3 | 1.3 |
| NCAAB | Spread | 1c or less / 5c or more | 4,422 / 415 | +0.7 / +0.3 | 0.6 / 1.8 |
| NCAAB | Quote lead | 360 min or more | 676 | +3.7 | 1.1 |
| NHL | Model minus mid | +3c to +10c | 392 | −1.2 | 1.8 |
| NHL | Steam since first quote | fell 1–2c | 597 | 0.0 | 2.0 |
| NHL | Mid band | 0.80–0.89 | 812 | +3.0 | 1.7 |

In NCAAB the model's large disagreements leave no residual against the mid: the error sits in the model (CLA-103 measured 83% realized against 95% claimed where the model exceeded the mid by more than 5 points [R]). The NCAAB stale-quote row has the opposite sign from NBA, so staleness is treated as a freshness requirement and not as a signed adjustment.

---

## 3. Stale probabilities: where steam matters [X]

Legs with at least two quotes and at least 60 minutes between first and last. "Move" is last mid minus first mid on the leg's own side. Residuals are hit rate minus the stated probability.

| Sport | Move | n | Hit − first mid | Hit − first model | Hit − last mid |
|---|---|---|---|---|---|
| NBA (11,675) | fell 5c+ | 218 | −3.2 (2.8) | −4.4 (2.8) | +4.6 (2.9) |
| | fell 3–5c | 495 | −2.7 (1.7) | −3.6 (1.7) | +0.9 (1.7) |
| | fell 1–3c | 2,365 | −0.4 (1.0) | −1.2 (1.0) | +1.1 (1.0) |
| | flat | 4,577 | +0.3 (0.3) | −0.5 (0.3) | +0.3 (0.3) |
| | rose 1–3c | 3,143 | +1.4 (0.7) | +0.5 (0.7) | −0.1 (0.7) |
| | rose 3–5c | 656 | +3.5 (1.9) | +2.2 (2.0) | 0.0 (1.9) |
| | rose 5c+ | 221 | +6.0 (3.1) | +4.5 (3.0) | −0.7 (3.2) |
| NCAAB (11,770) | fell 5c+ | 381 | −7.8 (3.9) | −16.7 (4.2) | −0.9 (3.9) |
| | fell 3–5c | 675 | −4.0 (2.3) | −8.7 (2.8) | −0.4 (2.3) |
| | fell 1–3c | 2,398 | −2.0 (0.9) | −3.1 (0.8) | −0.5 (0.9) |
| | flat | 4,461 | +0.7 (0.6) | +0.6 (0.6) | +0.7 (0.6) |
| | rose 3–5c | 662 | +5.8 (1.8) | +0.2 (2.0) | +2.3 (1.8) |
| | rose 5c+ | 307 | +9.9 (2.9) | −1.6 (2.8) | +2.5 (2.9) |

Brier of the first mid against the last mid: NBA 0.1331 against 0.1328 (difference 0.0002, SE 0.0002); NCAAB 0.1230 against 0.1220 (0.0010, SE 0.0003).

Readings:

- A move passes through to the outcome at close to one for one, the same result CLA-113 found for game lines and CLA-114 for injury news [R].
- The damage from a stale number is concentrated: 713 of 11,675 NBA legs (6%) and 1,056 of 11,770 NCAAB legs (9%) fell 3c or more. Those legs are 3 to 8 points weaker than the number the pool holds, and 4 to 17 points weaker than a model number that was never anchored to price.
- After re-pricing nothing is left. So steam enters the spec as a trigger (re-quote, recompute, re-rank) and as a logged flag, with no extra penalty.

---

## 4. Walk-forward backtests [X]

### 4.1 A 13-feature logistic composite

**Model.** Logistic regression fitted by five Newton steps with a ridge of 1 on every coefficient except the intercept and the mid. NBA features: intercept; `logit(mid)`; YES indicator; `logit(raw model) − logit(mid)` clipped to ±1.5; spread in cents divided by 10 (capped at 8c); steam since first quote times 10 (clipped to ±1); stale quote (lead of 360 minutes or more); own-player tracker label other than "Not listed"; teammate Day-To-Day × YES; teammate Day-To-Day × NO; two or more teammates Out × NO; two or more teammates Out × YES; own player missing from the 15-minute table × YES. NCAAB and NHL use the first seven terms (NCAAB with the calibrated model, NHL with the raw model).

**Splits.** Dates sorted; the first five dates are training only; each later block of two dates is predicted by a model fitted on all strictly earlier dates. NBA has six folds (2,266 to 9,535 training legs), NCAAB seven, NHL five.

| Sport | Test legs | Dates | Games | Hit | Brier: mid | ask | calibrated model | raw model | composite | constant |
|---|---|---|---|---|---|---|---|---|---|---|
| NBA | 9,648 | 12 | 86 | 83.2% | 0.1332 | 0.1332 | 0.1330 | 0.1364 | 0.1335 | 0.1401 |
| NCAAB | 8,382 | 14 | 508 | 83.6% | 0.1208 | 0.1209 | 0.1318 | – | 0.1211 | 0.1374 |
| NHL | 1,129 | 9 | 58 | 83.6% | 0.1292 | 0.1290 | 0.1288 | 0.1305 | 0.1306 | 0.1370 |

| Sport | Composite − mid, Brier (SE) | Log loss: mid / composite | AUC: mid / calibrated / composite | AUC at mid 0.85+: mid / composite (n) |
|---|---|---|---|---|
| NBA | +0.0003 (0.0002) | 0.4281 / 0.4292 | 0.669 / 0.670 / 0.667 | 0.597 / 0.589 (4,466) |
| NCAAB | +0.0003 (0.0002) | 0.3887 / 0.3901 | 0.752 / 0.663 / 0.750 | 0.675 / 0.665 (4,799) |
| NHL | +0.0014 (0.0005) | 0.4187 / 0.4230 | 0.687 / 0.685 / 0.676 | 0.549 / 0.517 (504) |

**Calibration of the composite, out of fold.**

| Predicted band | NBA n | NBA predicted | NBA hit | NCAAB n | NCAAB predicted | NCAAB hit |
|---|---|---|---|---|---|---|
| under 0.70 | 852 | 0.658 | 0.661 | 1,392 | 0.588 | 0.606 |
| 0.70–0.80 | 2,566 | 0.752 | 0.768 | 1,252 | 0.755 | 0.766 |
| 0.80–0.85 | 1,672 | 0.826 | 0.812 | 954 | 0.827 | 0.810 |
| 0.85–0.90 | 1,945 | 0.876 | 0.879 | 1,447 | 0.878 | 0.883 |
| 0.90–0.95 | 1,996 | 0.924 | 0.919 | 1,788 | 0.925 | 0.921 |
| 0.95+ | 617 | 0.962 | 0.953 | 1,549 | 0.968 | 0.972 |

**Does the composite find legs that are weak for their price?** Out-of-fold legs grouped by composite minus mid:

| Composite − mid | NBA n | NBA hit − mid (SE) | NCAAB n | NCAAB hit − mid (SE) |
|---|---|---|---|---|
| −3 points or lower | 722 | −1.2 (1.1) | 333 | +0.4 (3.0) |
| −3 to −1 | 1,664 | +1.8 (0.7) | 1,482 | +1.4 (0.7) |
| within 1 | 4,093 | −0.8 (0.5) | 4,888 | +0.1 (0.6) |
| +1 to +3 | 1,938 | +1.1 (1.0) | 1,167 | −1.3 (1.2) |
| +3 or higher | 1,231 | +2.2 (1.2) | 512 | +4.8 (1.8) |

**Fitted NBA weights**, first fold and last fold: `logit(mid)` 1.19 → 1.01; raw model gap 0.41 → 0.18; two or more teammates Out × NO 0.42 → 0.22; low-minute × YES −0.49 → −0.39; steam −0.27 → +0.03; spread −0.10 → +0.03; stale +0.15 → −0.08; own label −0.15 → +0.06.

Readings:

- The composite is calibrated and it is not better than the mid. The extra terms add fitting noise that costs slightly more than the signal they carry.
- Three weights keep their sign in every fold: the raw model gap, two or more teammates out on NO legs, and low-minute YES legs. Steam, spread, staleness and the own-status label change sign.
- The legs the composite marks as weakest for their price are 1.2 points under the mid in NBA, inside one standard error.
- Inside the lock band no score ranks legs well. An AUC of 0.59 means a missed leg has a lower score than a hit leg 59% of the time.

### 4.2 A frozen two-flag score, tested on a holdout

The three stable terms were turned into two flags using only Dec 3–12 (9 dates, 5,325 legs), then scored on Dec 13–25 (8 dates, 62 games, 6,589 legs).

```
WEAK   = (raw_model − mid <= −0.10)  OR  (side == YES and own player absent from the 15-minute table)
STRONG = not WEAK and side == NO and ( (raw_model − mid >= +0.10)  OR  (tm_out20 >= 2) )
p_hat  = clip( mid + 0.03·STRONG − 0.025·WEAK , 0.01, 0.99 )
```

| Set | Period | n | Hit | Mid | Hit − mid (SE) |
|---|---|---|---|---|---|
| Weak | Dec 3–12 (selection) | 370 | 77.8% | 0.805 | −2.7 (2.1) |
| Strong | Dec 3–12 (selection) | 644 | 82.9% | 0.798 | +3.2 (1.3) |
| Neither | Dec 3–12 (selection) | 4,311 | 82.9% | 0.833 | −0.4 (0.6) |
| **Weak** | **Dec 13–25 (holdout)** | 545 | 79.6% | 0.817 | **−2.1 (1.05)** |
| **Strong** | **Dec 13–25 (holdout)** | 1,033 | 83.2% | 0.788 | **+4.4 (1.2)** |
| Neither | Dec 13–25 (holdout) | 5,011 | 84.1% | 0.837 | +0.4 (0.4) |
| Weak, mid 0.85+ | holdout | 186 | 89.8% | 0.888 | +1.0 (1.8) |
| Strong, mid 0.85+ | holdout | 394 | 93.7% | 0.908 | +2.8 (2.5) |
| Neither, mid 0.85+ | holdout | 2,468 | 91.1% | 0.908 | +0.3 (0.5) |
| Strong by teammates out only | holdout | 751 | 88.2% | 0.841 | +4.1 (1.5) |
| Strong by model gap only | holdout | 282 | 69.9% | 0.647 | +5.2 (2.0) |

The strong set beat its mid on 7 of 8 holdout dates; the weak set fell short on 7 of 8.

**Holdout scoring of `p_hat`:** Brier 0.1298 against 0.1301 for the mid, 0.1301 for the ask and 0.1300 for the calibrated model; paired difference to the mid −0.0003 (SE 0.0001); AUC 0.677 against 0.674.

| `p_hat` band | n | Mean `p_hat` | Hit | Hit − `p_hat` (SE) | Hit − mid (SE) |
|---|---|---|---|---|---|
| under 0.70 | 475 | 0.647 | 0.648 | +0.1 (2.9) | +1.2 (2.9) |
| 0.70–0.80 | 1,871 | 0.751 | 0.763 | +1.2 (1.2) | +1.2 (1.2) |
| 0.80–0.85 | 1,178 | 0.825 | 0.826 | +0.1 (0.8) | +0.3 (0.8) |
| 0.85–0.90 | 1,294 | 0.874 | 0.885 | +1.1 (0.7) | +1.2 (0.6) |
| 0.90–0.95 | 1,238 | 0.922 | 0.921 | −0.1 (0.8) | +0.2 (0.9) |
| 0.95+ | 533 | 0.965 | 0.964 | −0.1 (0.7) | +0.8 (0.6) |

### 4.3 How far to trust the flags

- **The holdout was not fully clean.** I had seen the all-date table in §2 before splitting. The Dec 3–12 screen would also have admitted "spread of 5c or more" as a strong cell (+3.8, n = 32); it reversed afterwards (−2.3 on Dec 13–25, n = 156) and I left it out. About seventeen signal families were examined, with no correction for that.
- **Stability by period** (hit − mid, SE): model gap +10c on NO: +6.4 (2.1), +2.0 (5.1), +7.0 (0.6) for Dec 3–12, Dec 13–19, Dec 20–25. Two or more teammates out on NO: +2.7 (1.9), +4.2 (1.5), +1.5 (2.3). Raw model 10c below: −2.2 (1.9), −0.6 (1.3), −3.0 (1.8). Low-minute YES: −7.0 (5.1) on 34 legs, then 13 legs. Stale quote: −0.9 (1.2), −5.0 (5.2), −5.9 (1.9).
- **Concentration of the teammates-out cell** (1,367 NO legs, all dates, 39 games, 18 teams, 126 players): +3.3 points with a standard error of 1.1 clustered by date, 1.2 by game, 1.05 by team and 1.2 by player. Fifteen of 18 teams are positive. By market (game-clustered errors): assists +4.6 (2.2), points +3.5 (1.9), rebounds +3.5 (2.3), threes +2.1 (2.0). By mid band (game-clustered): under 0.80 +4.8 (2.0), 0.80–0.89 +2.7 (1.8), 0.90+ +2.2 (0.9). This check excludes the 34 legs that also carry the weak flag.
- **The model-gap strong cell is not a lock cell.** Its legs sit at a mean mid of 0.65 and hit 70%. They beat their price; they are still 70% legs. Standing order line 95 warns about NBA legs where the model is far above the ask, and that warning stands: the flag says the price is too low, not that the model is right.

### 4.4 Finding the weak leg on real placed tickets

143 placed tickets with at least five legs that match an out-of-fold prediction (3,631 ticket-legs, 2,077 unique legs, 12 dates; NBA 2,845, NCAAB 556, NHL 230; hit rate 85.5%). "Flagged" is the lowest-scored leg or three legs on each ticket.

| Score | Within-ticket concordance | Lowest leg: hit | Tickets where it missed | Lowest three: hit | Rest: hit |
|---|---|---|---|---|---|
| Ask at placement | 0.568 | 81.8% | 26 | 79.7% | 86.3% |
| Calibrated model at placement | 0.544 | 80.4% | 28 | 80.9% | 86.2% |
| Fresh mid (last pregame) | 0.593 | 79.7% | 29 | 78.3% | 86.5% |
| Walk-forward composite | 0.576 | 76.2% | 34 | 78.1% | 86.5% |
| Composite minus placement ask | 0.500 | 76.9% | 33 | 82.5% | 86.0% |

Concordance is the share of (missed leg, hit leg) pairs on the same ticket in which the missed leg has the lower score (13,643 pairs).

- The fresh mid ranks better than the placement ask (0.593 against 0.568) and better than the model (0.544). Freshness is worth more than the extra features.
- The lowest-scored leg still hits 76 to 82%. It is the most replaceable leg, not the leg that will lose.
- These tickets averaged 44.5 graded legs and 5.8 misses.

### 4.5 Sharp consensus

**Player props: not testable here.** Sharp-book prop prices exist only in the Odds API parquet archive, which this runner cannot read, and the archive holds props only at the close (CLA-114 [R]).

**NCAAB moneyline legs** (381 legs, 19 dates) joined to the DraftKings no-vig home win probability:

| Probability | Brier |
|---|---|
| Kalshi last pregame mid | 0.1418 |
| Average of the mid and the DraftKings close | 0.1434 |
| DraftKings no-vig close | 0.1468 |
| DraftKings no-vig open | 0.1496 |
| Calibrated model | 0.1592 |

- The DraftKings close is stamped after the Kalshi quote and still does not beat it. DraftKings is a retail book, so this is not a test of a sharp consensus.
- The book and the mid differed by 3 points or more on 23 of 381 legs. A large gap is rare enough to be treated as a possible market-mapping error first.
- Where the model sat 5 points or more above the mid (138 legs) the legs hit 3.5 points under the mid (SE 3.2) and 18.5 under the model (SE 3.5). Where it sat 5 or more below (85 legs) they hit 3.7 over the mid (SE 2.1).
- The home or away side was inferred from the ticker suffix; the inferred side disagreed with the recorded result on 7 of 381 legs, which adds a little noise to the DraftKings rows.

For game lines in the other core sports, CLA-113 [R] found a book move of 2 points of probability or more against a tail leg costs about the size of the move in NBA, NCAAB and MLB totals, and that re-priced legs are calibrated. That supports the same rule: use the newest consensus as the anchor, and add nothing for the move.

### 4.6 Dabble 16-leg slips

54 fully graded slips of exactly 16 legs (864 legs; hit rate 65.5%; mean 5.5 misses per slip).

| Tier (CLA-111) | n | Hit | Engine probability | Builder's probability |
|---|---|---|---|---|
| S: recorded book or Pinnacle no-vig price | 64 | 78.1% | 0.734 | 0.732 |
| D: Dabble no-vig price | 479 | 68.3% | 0.644 | 0.647 |
| M: model only | 319 | 58.6% | 0.603 | 0.659 |

| Within-slip test | Engine probability | Builder's probability |
|---|---|---|
| Concordance (2,762 pairs) | 0.499 | 0.507 |
| Lowest leg: hit (rest) | 64.8% (65.6%) | 63.0% (65.7%) |
| Lowest three: hit (rest) | 69.8% (64.5%) | 69.1% (64.7%) |

- No score ranks legs inside a slip. The lowest three legs hit more often than the rest.
- Weakness is by tier. Model-only legs ran 7.3 points under the builder's claim. Thirty-three slips were fully anchored, 20 were entirely model-only and one had a single model-only leg, so slips were built from one source or the other.

### 4.7 Protected and builder-selected YES legs

Unique placed NBA legs from `legs_all.jsonl`, joined to the tracker's last pregame quote of the standard market.

| Group | n | Dates | Hit | Ask at placement | Hit − placement ask (SE) | Matched n | Fresh mid | Hit − fresh mid (SE) |
|---|---|---|---|---|---|---|---|---|
| Protected YES | 485 | 4 | 84.3% | 0.885 | −4.2 (0.6) | 343 | 0.857 | −2.0 (0.8) |
| Standard YES | 806 | 14 | 84.7% | 0.853 | −0.5 (1.0) | 424 | 0.869 | −2.2 (1.3) |
| Standard NO | 1,717 | 13 | 89.7% | 0.887 | +1.0 (0.9) | 1,046 | 0.877 | +1.65 (0.9) |

Placed YES legs by the builder's model probability minus the fresh mid (hit − fresh mid): from 5 points below to 3 above, −1.3 (SE 1.3, n = 362); 3 to 8 points above, −8.5 (SE 5.7, n = 77); 8 or more above, −11.0 (SE 15.0, n = 20).

- On matched protected legs the protected ask averaged 0.879 against 0.867 for the standard sibling's last ask. Part of that 1.2c is timing; the rest is the cost of protection.
- Protected and standard YES legs fall short of the fresh mid by the same 2 points, so the shortfall is not caused by protection. In the tracked universe YES legs are calibrated to the mid (+0.1), so it is a selection effect: the builder picks YES legs where its model is above the market.
- Four dates of protected legs and 77 legs in the key model-gap cell are too few for a rule. The spec logs a `YES_SELECTED` term of −0.02 and applies zero until it passes §9.

### 4.8 The two flags on real placed legs

The flags of §4.2 applied to unique placed NBA legs that match the panel (flag inputs at the tracker's last pregame quote; residual is hit minus fresh mid).

| Set | n | Dates | Hit | Fresh mid | Hit − mid (SE) |
|---|---|---|---|---|---|
| Weak flag, all dates | 59 | 7 | 78.0% | 0.848 | −6.9 (3.1) |
| Strong flag, all dates | 198 | 11 | 90.9% | 0.858 | +5.1 (2.4) |
| No flag, NO legs | 839 | 12 | 89.3% | 0.882 | +1.1 (1.1) |
| No flag, YES legs | 717 | 12 | 84.5% | 0.865 | −2.0 (0.6) |
| Weak flag, Dec 13–25 | 58 | 6 | – | – | −7.2 (3.3) |
| Strong flag, Dec 13–25 | 113 | 7 | 92.9% | 0.852 | +7.8 (2.1) |
| Strong flag, Dec 13–25, mid 0.90+ | 35 | 5 | 94.3% | 0.926 | +1.7 (2.9) |
| No flag, NO legs, Dec 13–25, mid 0.90+ | 219 | 6 | 93.2% | 0.921 | +1.1 (1.5) |

- Both flags keep their sign on the legs the builder actually chose, with larger point estimates and wide errors. The builder placed few weak-flag legs (59 of 1,813 matched legs).
- Strong-flag placed legs beat the ask paid at placement by 3.8 points (SE 2.2).
- At a mid of 0.90 or higher the strong flag is indistinguishable from unflagged NO legs (35 legs).
- Unflagged placed YES legs are 2.0 points under the fresh mid (SE 0.6, 12 dates). That is the strongest single piece of evidence for the `YES_SELECTED` term, and it is still descriptive.

---

## 5. Specification: the weakest-leg score

### 5.1 Principle

```
p_hat  = freshest two-sided market mid for the leg's side
         + a small, bounded adjustment from flags that passed a holdout
wl     = −ln p_hat                      the leg's share of the ticket's log-failure
v      = p_hat − ask_paid               strength for its price (ask_paid is the *PROT ask on a protected leg)
```

The weakest leg on a ticket is the leg with the lowest `p_hat`. The most replaceable leg is the one with the lowest `v` for which a same-rung leg with a higher `p_hat` exists. Model edge over price is never a strength score.

### 5.2 Freshness requirements (checked before any score is computed)

| Check | Threshold | Action | Evidence |
|---|---|---|---|
| `STALE_QUOTE` | quote older than 10 minutes at the decision time | Re-quote, then score | Quotes 6+ hours old: −2.1 (1.0) in NBA; Kalshi re-prices 10–20 minutes after injury news (CLA-114 [R]) |
| `STALE_INJURY` | NBA status snapshot older than 20 minutes | Refresh, then score | CLA-114: archive sees an item a median 21 minutes after its stamp [R] |
| `STALE_MODEL` | model generated more than 60 minutes before the quote | Model flags set to off; price anchor unaffected | Model age itself shows no residual (−0.1); the rule keeps `gap_raw` from comparing a new price with an old forecast |
| `NO_TWO_SIDED_QUOTE` | bid or ask missing | Leg cannot be scored; `HOLD_TICKET` unless replaced | Ask alone overstates by half the spread |
| `WIDE_SPREAD` | ask − bid of 5c or more | Flag; leg enters the weak set | −3.7 against the ask (n = 188) |

### 5.3 Flags and probability adjustments (pre-game NBA player props)

| Flag | Exact definition | Adjustment to `p_hat` | Status |
|---|---|---|---|
| `MODEL_BELOW` | `raw_model − mid <= −0.10`, model fresh | −0.025 (WEAK) | [X] holdout −2.1 (1.05) for the weak set |
| `LOW_MIN_YES` | side YES and own prior-10 minutes under 15 or unknown | −0.025 (WEAK) | [X] −7.1 (3.9), n = 47; pooled into the weak set |
| `MODEL_ABOVE_NO` | side NO and `raw_model − mid >= +0.10`, model fresh, not WEAK | +0.03 (STRONG) | [X] holdout +5.2 (2.0), n = 282 |
| `TM_OUT2_NO` | side NO and two or more teammates with prior-10 minutes of 20+ listed Out at the snapshot, not WEAK | +0.03 (STRONG) | [X] holdout +4.1 (1.5), n = 751 |
| `STEAM_AGAINST` / `STEAM_FOR` | `mid − mid_build <= −0.03` / `>= +0.03` | 0; forces a re-score and re-rank | [X] §3 |
| `TM_UNRESOLVED` | one or more 20-minute teammates Day-To-Day, Questionable or Doubtful | 0; ticket is re-run at the next injury refresh | [X] NO +0.9 (1.2), YES +2.4 (1.1) |
| `OWN_RETURNING` | own player missed the previous game | 0 on Kalshi; exclusion on Dabble | CLA-114: 28–33% sit [R] |
| `YES_SELECTED` | builder-selected YES prop | logged −0.02, applied 0 | [X] −2.0 to −2.2; [H] until §9 |
| `SHARP_BELOW` | `sharp − mid <= −0.03`, 3+ books, consensus under 15 minutes old | 0; logged | Untested on props |

WEAK and STRONG do not stack; a leg that is both is WEAK. Adjustments are in probability points, not log-odds, because the fitted residuals were roughly flat across price bands.

### 5.4 Mandatory flags (rules, not probability terms)

| Flag | Definition | Consequence |
|---|---|---|
| `PROT_REQUIRED` | YES player prop, a `*PROT` market is listed for the player, stat and line, and the leg is the standard market | Replace with the protected market or with another leg. Never placed as standard |
| `OWN_STATUS_YES` | YES player prop whose own player is Day-To-Day, Questionable or Doubtful | Replace (existing own-player filter) |
| `SHARP_MISMATCH_CHECK` | `abs(sharp − mid) >= 0.08` with 3+ books and a fresh consensus | Confirm the market mapping (player, stat, line, side) before the leg is used |
| `LIVE_NO_INGAME_PRICE` | leg's game has started and no in-game two-sided quote is attached | Leg cannot be scored |
| `OUT_OF_SCOPE_SPORT` | sport outside the six core sports | Leg removed |

### 5.5 Other sports and venues

| Case | `p_hat` | Flags |
|---|---|---|
| NHL points, NCAAB lines | fresh mid, no adjustment | Freshness and mandatory flags only. NHL sample too small (1,129 test legs); NCAAB model terms lose to the mid |
| NFL, NCAAF, MLB | fresh mid, no adjustment | Freshness and mandatory flags only. No priced settled Kalshi legs in a readable file (CLA-103: 228, 30 and 0 legs at 0.90+ [R]); every probability term is untested |
| Protected YES leg | mid of the standard sibling; `v` uses the protected ask | `PROT_REQUIRED` satisfied; `prot_premium = prot_ask − sibling_ask` logged |
| Dabble, tier S or D | the no-vig anchor | `v = p_hat − 1/decimal` |
| Dabble, tier M | `expit(0.09 + 0.55·logit(model))` (CLA-111 [R]) | `DABBLE_MODEL_ONLY`: weak class |
| Dabble, any tier | – | `DABBLE_AVAILABILITY` (mandatory) if the player is unresolved or missed the previous game: a scratch breaks a 16-leg slip |

### 5.6 Live (in-game) legs

No in-game quote panel was scored in this session. The rules below restate measured results from other reports [R] so that the score does not silently apply pre-game numbers to a live leg.

- The anchor for a live leg is the in-game mid. A pre-game model probability is never attached (CLA-099: twelve live legs carried a pre-game 0.741 against an in-game ask of 0.958).
- A live radar probability of 97% is read as needing a raw 0.99 (CLA-100: raw 97–99% legs hit 93–98%).
- YES floors that still need production after the third quarter are a weak class: points floors rated 90%+ hit 77%, and 42–45% with a 20+ margin (CLA-100).
- Post-tip placed NBA legs at 85c+ hit 85.6% against a 0.903 mean ask (243 legs, CLA-100), so a live leg's ask is not its probability either.

### 5.7 Ranking and the weak set

```
rank legs by p_hat ascending; ties by v ascending, then ticker
weak_set = { legs with a mandatory flag }
         ∪ { up to k = 3 legs, lowest p_hat first, carrying MODEL_BELOW, LOW_MIN_YES, WIDE_SPREAD or DABBLE_MODEL_ONLY }
```

A leg with no flag is not put in the weak set merely for having the lowest price on the ticket. Replacing it with a higher-priced leg would shrink the payout, and at equal price the only leg that scores higher is a strong-flag leg (+0.03). Preferring strong-flag legs when a rung is first filled is a builder rule (§6.1, R1 ranking); the pass does not strip unflagged legs to make room for them, because each strong-flag leg can sit on one ticket per slate and the pool is small (about 129 strong legs per slate in the tracked universe, before the gate's rung floors).

### 5.8 Worked example [C]

| Leg | Side | Ask / bid | Mid | Raw model | Teammates out | Flags | `p_hat` | `v` |
|---|---|---|---|---|---|---|---|---|
| A, assists 8+ | NO | 0.83 / 0.81 | 0.820 | 0.80 | 2 | `TM_OUT2_NO` | 0.850 | +0.020 |
| B, threes 3+ | NO | 0.83 / 0.82 | 0.825 | 0.70 | 0 | `MODEL_BELOW` | 0.800 | −0.030 |
| C, rebounds 6+ | YES, protected | 0.89 (sibling 0.875 / 0.855) | 0.865 | 0.88 | 0 | `YES_SELECTED` (logged) | 0.865 | −0.025 |
| D, points 35+ | NO | 0.94 / 0.88 | 0.910 | 0.93 | 1 | `WIDE_SPREAD` | 0.910 | −0.030 |

B is in the weak set and A is an admissible replacement for it at the same ask (gain +0.050). C is the lowest-`v` leg only because of the protection premium, and it stays protected. D is priced at 0.94 and is worth 0.91; it is replaced only if a 0.92–0.94 leg with a `p_hat` of 0.93 or more exists.

---

## 6. Replacement rules that keep the payout rung

### 6.1 Order of actions

| Step | Rule |
|---|---|
| R0 | **Refresh.** Clear every freshness flag (re-quote, refresh injuries), recompute `p_hat`, re-rank. A ticket with an uncleared freshness flag is `REFRESH_REQUIRED` |
| R1 | **Same rung, different player.** For weak leg `w`, a candidate `c` must be a different player in a different game, not on the ticket, with `ask_w − 0.02 <= ask_c <= ask_w` and `p_hat_c − p_hat_w >= 0.02`. Rank: STRONG flag first, then highest `p_hat`, then narrowest spread, then lowest player exposure on the slate |
| R2 | **Safer rung only inside the ticket's slack.** If the ticket's fair multiple exceeds its rung target, the same family's next-safer rung may be used while `fair_multiple_after >= target`. This is CLA-054's `c1`, limited so the rung is not lost |
| R3 | **Capped safer rung.** If the safer rung chosen under R2 is at its exposure cap, the slot goes to a different player (R1 at the safer rung's price if slack allows, otherwise at the original price). A tighter rung of the capped player is never a fallback |
| R4 | **No candidate.** A non-mandatory weak leg is kept and logged `no_same_rung_candidate`. A mandatory leg with no replacement makes the ticket `HOLD_TICKET` (Kalshi) or `NO_SLIP` (Dabble). The leg is never dropped to make the ticket pass |

Each accepted swap satisfies `ask_in <= ask_out`, so the fair multiple after the pass is at least the fair multiple before it. The RFQ fill is not the fair multiple: the ticket must be re-quoted after any swap, and the existing fill-to-fair floor still applies. This spec does not send RFQs.

### 6.2 Hard constraints

| # | Constraint | Reject code |
|---|---|---|
| H1 | Six core sports only | `out_of_scope_sport` |
| H2 | Candidate is a different player and a different game from the removed leg; one leg per player per ticket | `same_player`, `same_game_as_removed`, `player_duplicate` |
| H3 | Leg on at most 1 ticket per slate (`DEFAULT_MAX_TICKETS_PER_LEG = 1`, `MAX_TICKETS_PER_NO_LEG_SLATE = 1` [V]) | `leg_cap` |
| H4 | Family (player, stat, side, all rungs) on at most 2 tickets per slate; no rung tighter than the family's rung already on the slate | `family_cap`, `tighter_rung` |
| H5 | **Capped rung:** when a safer rung is at its cap, no rung of that player is admissible for a further ticket | `capped_family_no_fallback` |
| H6 | **Protected Picks on for every Kalshi parlay.** A YES player-prop candidate is the `*PROT` market. A protected leg is never replaced by its standard sibling | `prot_required`, `prot_downgrade` |
| H7 | **Payout rung:** `ask_in <= ask_out` (Kalshi); Dabble decimal of the incoming leg at least that of the outgoing leg | `payout_rung_shrinks` |
| H8 | Price window: `ask_in >= ask_out − 0.02` | `price_window` |
| H9 | **Dabble exactly 16 legs** before and after; replace only; markets and sides the app offers; players clean and played last game | `dabble_16`, `dabble_gate` |
| H10 | Existing gate rules are untouched: BP-87 NBA rebounds NO only at 16+ and points NO only at 35+, each with ask and model at 0.92 or more [V]; own-player injury filter; cross-ticket contradiction rule | `gate_rule` |
| H11 | Candidate has no mandatory or freshness flag | `candidate_flagged` |

**Evidence for H5 [R].** On the YES side the safer rung hit 91.2%, a tighter rung of the same player 73.9%, and the safer rung of another player 92.1% (n = 712, CLA-101). On the NO side a tighter rung never survived when the safer rung of the same player failed (0 of 2,270 ladders, CLA-087). The tighter rung adds a leg that loses whenever the safer one does, and loses on its own as well.

### 6.3 Dabble mode

- The weak set is the model-only legs (lowest `p_hat` first, at most three) plus any leg with `DABBLE_AVAILABILITY`.
- A replacement is an anchored leg (tier S or D) from the current board with a decimal price at least that of the leg removed and `p_hat` higher by 0.02 or more, one leg per player.
- If the board has no such leg, the model-only leg stays. If a mandatory leg has no replacement, the output is `NO_SLIP`. A 15-leg or 17-leg slip is never produced.
- The app's all-hit total must be re-read after any change; the proposal is marked `REQUOTE_REQUIRED`.

### 6.4 Backtests of the swap [X]

**(a) Frozen flags, holdout Dec 13–25, NBA.** For each weak-flag leg, candidates are legs on the same date in a different game with an ask from 2c below to equal. The replacement is the highest-priced strong-flag candidate not already used that day.

| | n | Hit | Ask | Mid |
|---|---|---|---|---|
| Weak-flag legs on the holdout | 545 | – | – | – |
| Swaps made (a strong candidate existed) | 361 | – | – | – |
| Leg removed | 361 | 78.4% (2.1) | 0.826 | 0.817 |
| Leg added | 361 | 88.1% (1.6) | 0.824 | 0.815 |
| Mean of all strong candidates | – | 87.4% (2.0) | – | – |
| Random same-price candidate (control) | – | 82.0% (1.0) | – | – |

Added minus removed: +9.7 points (SE 2.9). Added minus control: +6.1 (SE 1.4). Removed minus control: −3.6 (SE 1.7). Eight dates.

**(b) Walk-forward composite, tracker universe.** The weak set is the lowest tenth of composite minus ask on each test date; the same candidate window; three ways of choosing the replacement.

| Sport | Swaps | Dates | Removed: hit / ask | Composite pick: hit / ask | vs control (SE) | Model pick vs control (SE) | Narrowest spread vs control (SE) | Removed vs control (SE) |
|---|---|---|---|---|---|---|---|---|
| NBA | 949 | 11 | 79.5% / 0.804 | 80.7% / 0.793 | +1.3 (0.6) | +1.1 (0.9) | −0.1 (1.3) | 0.0 (1.4) |
| NCAAB | 815 | 14 | 73.4% / 0.748 | 75.7% / 0.738 | +2.0 (1.5) | −3.8 (2.0) | +0.1 (1.2) | −0.4 (1.8) |
| NHL | 88 | 8 | 72.7% / 0.704 | 72.7% / 0.696 | +2.5 (2.1) | −6.6 (4.5) | −4.3 (2.8) | +2.5 (5.6) |

**(c) Real placed tickets.** 144 tickets with at least five matched legs (mean 44.5 graded legs). The lowest one or three legs by the walk-forward composite are replaced by the same-price leg with the highest composite minus ask, each replacement used once per slate.

| k | Slots | Removed: hit | Added: hit | Control | Added − control (SE) | Ask removed → added | Misses per ticket | Zero-miss tickets | Tickets with at most one miss |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 143 | 76.2% | 75.5% | 76.6% | −1.0 (4.0) | 0.791 → 0.779 | 5.83 → 5.84 | 0 → 1 | 13 → 14 |
| 3 | 431 | 78.2% | 81.7% | 78.7% | +3.0 (2.0) | 0.811 → 0.799 | 5.83 → 5.73 | 0 → 0 | 13 → 10 |

Readings:

- The flag-based swap (a) is the only arm clearly above its control. The composite-based swap (b) gains 1.3 points in NBA; in (b) the removed legs are no worse than a random same-price leg, so all of the gain comes from the leg added.
- Choosing the replacement by model edge loses to a random pick in NCAAB and NHL.
- No arm shrinks the multiple: the added leg's ask is at or below the removed leg's in every swap by construction.
- Ticket outcomes do not move. On a 44-leg ticket three slots at +3 points each multiply the win probability by about 1.10 [C], and the tickets in this sample were 5.8 misses from winning.

**What a swap is worth in dollars [C].** A 40-leg ticket at an average ask of 0.88 has a fair multiple of 166X, so a $5.00 stake pays about $831 at fair prices with a win probability of 0.60%. Three accepted swaps of +3 points each raise the win probability to 0.67% (×1.106) and leave the payout at $831 or more. The expected return at fair prices goes from $5.00 to $5.53 per $5.00 staked, before the maker's haircut. That is the size of the effect when every swap works as well as the holdout suggests.

---

## 7. Prototype

`CLA-123_scripts/weakest_leg_proto.py` holds the full prototype (`score_leg`, `admissible`, `propose_swaps`, thresholds in one `CFG` dictionary). **It has never been executed**; Python is refused in this runner. The control flow is:

```
function WEAKEST_LEG_PASS(ticket, pool, wave_state, now):
    for leg in ticket:  S[leg] = SCORE_LEG(leg, now)                 # §5: anchor, flags, p_hat, wl, v
    if any leg unscored:                 return HOLD_TICKET("unscored_leg")
    if any STALE_QUOTE or STALE_INJURY:  return REFRESH_REQUIRED       # R0
    order     = legs by (p_hat asc, v asc, ticker)
    mandatory = legs with a mandatory flag                             # §5.4
    flagged   = legs in order with MODEL_BELOW, LOW_MIN_YES, WIDE_SPREAD or DABBLE_MODEL_ONLY
    weak      = mandatory + first 3 of flagged
    for w in weak:
        best = none
        for c in pool (scored, no mandatory flag):
            code = ADMISSIBLE(c, w, ticket, wave_state)                # H1..H11, first failure
            if code: log reject(code); continue
            gain = p_hat(c) − p_hat(w)
            if gain < 0.02 and w not mandatory: log reject("gain_below_threshold"); continue
            key = (c has STRONG flag, p_hat(c), −spread(c), −player_exposure(c))
            if key > best.key: best = c
        if best:   replace w by best; update wave_state counts; log action
        elif w mandatory:  return HOLD_TICKET("mandatory_leg_no_replacement")     # NO_SLIP on Dabble
        else:      log keep(w, "no_same_rung_candidate")
    assert leg count unchanged                                         # Dabble: exactly 16
    assert fair_multiple_after >= fair_multiple_before                 # payout rung not shrunk
    return PROPOSE if any action else NO_CHANGE
```

The pass is a pure function. It writes a proposal and a log row. Its output still goes through the unchanged placement gate and pre-bet audit.

---

## 8. Shadow-output schema

One JSON line per ticket per pass, written to `research/weakest_leg/<slate_date>/wl_shadow.jsonl`. Unknown values are null. Prices are in dollars per $1 contract (0.00–1.00) and stakes in dollars. The example values are illustrative.

```json
{"run_id": "2026-12-27T15:05:11-08:00_7f3a", "spec": "CLA-123", "config_sha256": "…", "stage": "SHADOW",
 "slate_date": "2026-12-27", "ticket_id": "D27_500", "venue": "kalshi", "payout_rung": 500, "stake_usd": 5.00,
 "protected_picks": "on", "pass": "build|pre_placement_refresh", "decision_ts": "2026-12-27T15:05:11-08:00",
 "inputs": {"pool_file": "…", "pool_sha256": "…", "quote_ts_min": "…", "quote_ts_max": "…",
            "injury_snapshot_ts": "…", "model_generated_ts": "…", "sharp_cache_ts": null},
 "before": {"n_legs": 40, "fair_multiple": 166.2, "sum_wl": 5.11, "p_win_indep": 0.0060,
            "min_p_hat": 0.800, "n_weak": 3, "n_strong": 6, "n_mandatory": 0},
 "legs": [{"ticker": "…", "side": "no", "sport": "nba", "market": "player_threes", "player": "…", "game_id": "…",
           "rung": 3, "is_prot": false, "phase": "pre",
           "ask": 0.83, "bid": 0.82, "mid": 0.825, "quote_age_min": 2.1, "mid_build": 0.84, "steam": -0.015,
           "model_p_raw": 0.70, "model_cal_p": 0.82, "model_age_min": 31, "gap_raw": -0.125,
           "sharp_p": null, "sharp_books": 0, "gap_sharp": null,
           "own_status": "NL", "own_gap": 0, "own_b10": 27.4, "tm_out20": 0, "tm_unres20": 1, "injury_age_min": 6,
           "flags": ["MODEL_BELOW", "TM_UNRESOLVED"], "mandatory": [],
           "adj": -0.025, "yes_selected_shadow": null, "p_anchor": 0.825, "p_hat": 0.800, "wl": 0.2231, "v": -0.030,
           "rank": 1, "in_weak_set": true}],
 "candidates": [{"for": "…", "ticker": "…", "side": "no", "ask": 0.83, "mid": 0.820, "p_hat": 0.850,
                 "flags": ["TM_OUT2_NO"], "gain": 0.050, "admissible": true, "reject_code": null, "accepted": true},
                {"for": "…", "ticker": "…", "admissible": false, "reject_code": "leg_cap"}],
 "control": {"for": "…", "n_same_price_candidates": 41, "random_pick_ticker": "…"},
 "actions": [{"type": "replace", "out": "…", "in": "…", "ask_out": 0.83, "ask_in": 0.83, "p_out": 0.800, "p_in": 0.850}],
 "after": {"n_legs": 40, "fair_multiple": 166.2, "sum_wl": 5.05, "p_win_indep": 0.0064, "min_p_hat": 0.810},
 "invariants": {"leg_count_unchanged": true, "payout_rung_kept": true, "prot_ok": true, "caps_ok": true,
                "dabble_16": null, "core_sports_only": true},
 "decision": "PROPOSE|NO_CHANGE|REFRESH_REQUIRED|HOLD_TICKET|NO_SLIP|REQUOTE_REQUIRED",
 "settlement": {"out_result": null, "in_result": null, "control_result": null,
                "ticket_misses_as_built": null, "ticket_misses_as_proposed": null}}
```

Rules:

- Every leg on the ticket is logged with every input, flagged or not, so calibration of `p_hat`, the mid and the ask can be scored on all legs.
- Every candidate evaluated is logged with its reject code. The closed list is the codes in §6.2 plus `gain_below_threshold`, `candidate_flagged` and `no_same_rung_candidate`.
- `control` records one random admissible same-price candidate per weak leg, drawn with a seeded generator. Without it the swap cannot be told apart from "any same-price leg".
- The nightly grader fills `settlement` for the leg removed, the leg added and the control.
- The log holds tickers, prices and dollar stakes. No account identifiers, balances or credentials.

---

## 9. Promotion criteria

Thresholds in §5 and §6 are frozen as of this report. Confirmation uses slates from Dec 27 2026 on; December 1–25 is exposed and may not be reused as evidence. All intervals are clustered by slate date; the teammates-out cell is also reported clustered by team.

| Gate | Question | Metric and pass mark | Minimum sample |
|---|---|---|---|
| P1 | Is `p_hat` calibrated? | Realized hit within 1.5 points of mean `p_hat` in every band of §4.2 with 300+ legs; Brier(`p_hat`) ≤ Brier(mid) | 15 slates, 5,000 scored NBA legs |
| P2 | Is the strong flag real? | Hit − mid ≥ +2.0 points with the lower 90% bound above 0, for `TM_OUT2_NO` and `MODEL_ABOVE_NO` separately | 725 legs per flag for 80% power at +4 points on independent legs [C]; 1,400 allowing a design effect of 2 |
| P3 | Is the weak flag real? | Hit − mid ≤ −1.0 with the upper 90% bound below 0 | About 3,100 legs for 80% power at −2 points [C]. At about 68 weak legs per slate in the tracked universe this is about 46 slates, so P3 will read out late |
| P4 | Does the swap beat a random same-price leg? | Hit(added) − hit(control) ≥ +2.0 with the lower 90% bound above 0 | 300 graded swaps over 15 slates (a 6-point effect needs about 700 swaps for 80% power [C]; 300 gives a first read) |
| P5 | Are the rules airtight? | Zero violations of H1–H11; zero tickets with a changed leg count; zero swaps with `ask_in > ask_out`; zero standard YES props where a `*PROT` market was listed; every Dabble output 16 legs or `NO_SLIP` | Every pass; a property test, no sample needed |
| P6 | Is the anchor fresh? | No scored leg with a quote older than 10 minutes or an NBA status snapshot older than 20 minutes | Every pass |
| P7 | `YES_SELECTED` | Builder-selected YES props hit − fresh mid ≤ −1.0 with the upper 90% bound below 0, protected and standard reported apart | 1,500 placed YES legs over 15 slates |
| P8 | Sharp gap on props | Legs with `SHARP_BELOW` hit − mid ≤ −1.0, upper 90% bound below 0 | Needs the Odds API prop archive read by a runner with Python; 1,000 flagged legs |

**Stages.**

| Stage | Entry | What runs |
|---|---|---|
| S0 UNWIRED | now | Prototype and unit tests only |
| S1 SHADOW | P5 and P6 pass on fixtures | Proposals logged beside every pre-flight; nothing changes at placement |
| S2 ADVISORY | S1 for 15 slates, with P1, P2 (at least `TM_OUT2_NO`) and P4 passed | Proposals shown to the placer; freshness rule R0 enforced; swaps still manual |
| S3 LIVE | Owner sign-off after S2 | Swaps under R1 applied automatically; R2 and R3 only where the ticket has slack above its rung |

**Kill rules.**

| If | Then |
|---|---|
| P1 fails | `p_hat = mid`; both adjustments set to 0 |
| P2 fails for a flag | That flag's adjustment is 0 and it no longer ranks candidates |
| P3 fails | `MODEL_BELOW` and `LOW_MIN_YES` leave the weak set; the weak set is mandatory flags plus `WIDE_SPREAD` |
| P4 fails | The pass does R0 and the mandatory replacements only |
| P5 or P6 fails | Not shippable at any stage |
| P7 passes | `adj_yes_selected` moves from 0 to the measured value, capped at −0.03. Protection is unaffected |

The freshness rule R0 does not need P1–P4. It removes a measured error (§3) and changes no probability model; it needs unit tests and a replay only.

---

## 10. Conflicts with production state and standing rules [V]

Line numbers are from `research/live_snipe/preplacement_gate.py` as read at about 9:40 PM PT on Dec 26; other agents edit this file.

- **NCAAB.** The brief lists NCAAB as a core sport. The gate refuses NCAAB series on Kalshi tickets (`NCAAB_PREFIXES`, line 82). NCAAB results are reported here; a NCAAB leg is never proposed as a Kalshi replacement while the gate refuses it.
- **Leg caps.** `DEFAULT_MAX_TICKETS_PER_LEG = 1` (line 94) and `MAX_TICKETS_PER_NO_LEG_SLATE = 1` (line 3551). CLA-054 assumed 2. H3 uses 1.
- **BP-87 rung floors.** `BP87_EXTREME_TAIL_NO_MIN_RUNG = {"KXNBAREB": 16.0, "KXNBAPTS": 35.0}` with ask and model at 0.92 or more (lines 3561–3563). The strong set's mean mid in the backtest was 0.79, so its rebounds and points NO legs priced under 0.92 are refused by that rule (rung membership was not tabulated here). On Kalshi today the strong-flag replacement pool is therefore assists and threes NO legs plus rebounds 16+ and points 35+ at 0.92 or more. The strong flag held in the 0.90+ band (+2.2, SE 0.9), but the holdout swap result in §6.4 (a) was measured at a mean ask of 0.826 and does not transfer to that restricted pool without a new test.
- **Protected Picks.** `mandatory_prot_yes_player_props` defaults to `None` (line 2068), and the check runs only when the flag or the ticket sets it (lines 2424–2428). The brief requires protection on every Kalshi parlay, so the caller must set it. H6 does not depend on the gate's default.
- **Standing order line 95** requires 90%+ on both model and Kalshi price for auto-placed tickets and warns about NBA legs where the model is far above the ask. `MODEL_ABOVE_NO` does not override that: it is a tie-break among same-price legs, not a licence to use a 0.65 leg on a lock ticket.
- **Dabble.** Standing order line 36: "16 picks always, only markets/sides the app actually offers". H9 and §6.3 follow it. Line 99 asks for 20 ranked picks so 16 can still be filled; the four extras are the first replacement pool.
- **Stakes.** Line 34: $1 minimum per ticket, amounts in plain dollars. This spec changes no stake.

---

## 11. Not verified, and risks

- **Exposure of the data.** Dec 1–25 has been examined by many earlier studies and by §2 of this one. The holdout in §4.2 is a single split of 8 dates, chosen after the all-date tables were seen.
- **Multiple comparisons.** About seventeen signal families and five swap selectors were examined. The strong-flag holdout result (z = 3.6) survives a rough correction; the weak-flag result (z = 2.0) does not.
- **Teammates-out cell.** Thirty-nine games and 18 teams. Teams with two rotation players out stay that way for weeks, so date-clustered errors may understate the uncertainty; the team-clustered error was similar (1.05 against 1.1).
- **Low-minute flag.** In the backtest `LOW_MIN_YES` means the player was absent from the table of players with 15 or more prior-10 minutes. A name that failed to match lands in the same flag, so some of its 47 legs may be matching errors.
- **Decision time.** Features are stamped at the last pregame quote, a median 50 minutes before tip. Placement is often earlier. The flags have not been tested at placement-time quotes.
- **Replacement prices.** Tracker asks, not RFQ fills. Combo fills, same-game structure and maker haircuts were not modelled.
- **Tracker pool.** The tracker logs a filtered pool and no `*PROT` tickers. Protected legs were scored through the standard sibling; the protected quote tape was not read.
- **Sharp consensus on props.** Untested. The NCAAB moneyline test used a retail book and inferred home or away from the ticker.
- **NFL, NCAAF, MLB, and most of NHL.** No probability term is tested. The spec gives them the fresh mid and the freshness and mandatory rules only.
- **Live legs.** §5.6 restates other reports; no in-game quote was scored here.
- **Dabble.** Fifty-four slips; tiers come from CLA-111's walk-forward engine; the Dabble payout law and how a voided leg is re-priced were not checked.
- **`YES_SELECTED`.** Four dates of protected legs; the fresh mid is later than placement for both sides.
- **Prototype.** `weakest_leg_proto.py` was never run, imported or tested.
- **Injury snapshots.** ESPN status only, at five fixed horizons. ESPN showed about 22% of fresh absences as clean 30 minutes before tip (CLA-114 [R]), so `tm_out20` undercounts late scratches.

---

## Appendix A — thresholds

| Symbol | Value | Section | Status |
|---|---|---|---|
| Maximum quote age | 10 minutes | 5.2 | [H]; CLA-114 timing [R] |
| Maximum NBA injury snapshot age | 20 minutes | 5.2 | [H]; CLA-114 [R] |
| Maximum model age for model flags | 60 minutes | 5.2 | [H] |
| Wide spread | ask − bid ≥ 0.05 | 5.2 | [X] |
| Steam trigger | abs(mid − mid at build) ≥ 0.03 | 5.3 | [X] §3 |
| `MODEL_BELOW` | raw model − mid ≤ −0.10 | 5.3 | [X] holdout |
| `MODEL_ABOVE_NO` | raw model − mid ≥ +0.10, NO side | 5.3 | [X] holdout |
| `LOW_MIN_YES` | prior-10 minutes under 15 or unknown, YES side | 5.3 | [X], small n |
| `TM_OUT2_NO` | 2+ teammates with prior-10 minutes ≥ 20 listed Out, NO side | 5.3 | [X] holdout |
| Weak / strong adjustment | −0.025 / +0.03 | 5.3 | [X] fitted on Dec 3–12 |
| `YES_SELECTED` | −0.02 logged, 0 applied | 5.3 | [H] |
| Sharp consensus quorum, age | 3 books, 15 minutes | 5.3, 5.4 | [H] |
| Sharp mismatch check | abs(sharp − mid) ≥ 0.08 | 5.4 | [H] |
| Weak-set size | 3 flagged legs plus all mandatory legs | 5.7 | [H] |
| Swap gain | `p_hat` in − `p_hat` out ≥ 0.02 | 6.1 | [H] |
| Price window | ask in between ask out − 0.02 and ask out | 6.1 | [X] used in §6.4 |
| Leg cap / family cap | 1 / 2 tickets per slate | 6.2 | [V] gate / CLA-007 [R] |
| Dabble legs | exactly 16 | 6.3 | Standing order line 36 [V] |
| Dabble model-only map | `expit(0.09 + 0.55·logit(model))` | 5.5 | CLA-111 [R] |

## Appendix B — how the numbers were produced

All with single-line `jq` programs; no Python, DuckDB or database. The three main programs are saved verbatim in `CLA-123_scripts/README.md`.

- **Panel (`wl_panel.jsonl`).** `ft.jsonl`, `avail_h.jsonl` and `legs_fl.jsonl` streamed in that order through `foreach`. For each leg: the latest tracker row before tip (raw model, injury label, team, player); lead minutes from last quote to tip; the status horizon `j` = the smallest of 360/180/90/60/30 that is at least the lead; counts of teammates and opponents with prior-10 minutes ≥ 20 by status class at horizon `j`, excluding the leg's own player by letters-only name.
- **Residual tables (§2, §3).** `hit − mid` per bucket; standard error = `sqrt(D/(D−1) · Σ_dates (Σ_legs in date (e − mean))²) / n`.
- **Logistic (§4.1).** Newton steps from a start of intercept 0 and mid coefficient 1; gradient and Hessian accumulated per leg; Gauss-Jordan solve; ridge 1 on all terms but the first two. Out-of-fold predictions saved as `wf_nba.jsonl` and `wf_other.jsonl` (rows with `fold` hold the weights).
- **Scoring.** Brier and log loss (probabilities clipped to 0.01–0.99); AUC with ties counted half; paired Brier differences clustered by date.
- **Holdout (§4.2).** Flags and adjustments fixed from Dec 3–12 rows; all reported holdout numbers use rows dated after Dec 12.
- **Swaps (§6.4).** Per date, weak legs in file order; candidates in a different game with ask in the window; a replacement is used once per date; the control is the mean hit rate of all candidates in the window.
- **Placed tickets (§4.4, §4.7, §6.4 c).** `legs_all.jsonl` rows with result hit or miss, joined on ticker and side after stripping `PROT-`; unique legs by ticker and side for leg-level rows; tickets with at least five matched legs for ticket-level rows.
- **NCAAB sharp test (§4.5).** Moneyline legs joined to `games_ncaab.jsonl` by ESPN game id; home if the event code ends with the ticker's team suffix.
- **Dabble (§4.6).** `wf_slips.jsonl` slips with 16 legs, all graded and scored.
- **Closed-form values** ([C]) were computed with `jq -n`.

## Appendix C — files written

- `research/claude_architect/reports/cla-123_weakest_leg_detection_before_placement_using_model_sharp_and.md` (this report)
- `research/claude_architect/reports/CLA-123_scripts/wl_panel.jsonl` (25,712 legs with market, model, steam, freshness and injury features at the last pregame quote)
- `research/claude_architect/reports/CLA-123_scripts/wf_nba.jsonl`, `wf_other.jsonl` (walk-forward fold weights and out-of-fold predictions)
- `research/claude_architect/reports/CLA-123_scripts/weakest_leg_proto.py` (prototype, never executed)
- `research/claude_architect/reports/CLA-123_scripts/README.md` (field guide and the three main programs)
