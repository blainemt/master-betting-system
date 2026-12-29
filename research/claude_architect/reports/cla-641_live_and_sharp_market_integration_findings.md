# CLA-641 — Live and Sharp-Market Integration: "Findings" (GB-145 §3 RFQ findings × steam, injury news and in-game state)

Claude Architect, Worker 8. Written Dec 28, 2026, 06:05–06:40 AM PT. Research and spec only. I placed no bets, sent no RFQs, opened no SQLite database, edited no production code and started no daemons. All results use games through Dec 25, 2026. The Dec 27+ holdout stays sealed.

**What "Findings" refers to.** The auto-replenisher creates one brief per heading of a discovery document. This brief's heading is `### Findings` in `research/discovery/all_sport_booster_universe.md` §3 (GB-145, Dec 26 RFQ experiments). That section lists six findings:

- F1: independent legs are paid at full standalone odds.
- F2: same-game legs are haircut.
- F3: a 99–100c leg can drive away the best maker.
- F4: maker behaviour varies.
- F5: tick rounding.
- F6: caveats.

CLA-175, CLA-176 and CLA-177 have already checked those findings against real pregame fills. This brief asks the question they left open: **what happens to each finding when sharp-book steam, injury news or in-game state changes between the price we see and the price we pay?** It then turns the answers into gates.

Scope: the six core sports. NCAAB numbers are shown only to keep the panel complete; NCAAB stays excluded from live Kalshi tickets. No soccer, tennis, UFC or other sports.

---

## 0. Bottom line

1. **Legs placed after their game had started missed their asks; pregame legs did not.** I took every December real-ticket leg, excluding NCAAB, and found its game start time. Legs first placed in play hit **83.0% against an 87.1c average ask (−4.1 pp, game-clustered SE 2.1, 424 legs, 38 games)**. Pregame legs hit **87.5% against 87.9c (−0.4 pp, SE 0.75, 3,276 legs, 136 games)**. Legs placed in the **first 20 minutes after the start** were worst: **76.9% against 87.1c (−10.2 pp, SE 3.8, 117 legs, 10 games)**. The pattern is NBA −3.1 (SE 2.1, 316 legs), NHL −3.2 (SE 4.1, 56 legs) and NFL −11.0 (SE 5.6, 52 legs, 3 games). Brier score of the ask on NBA in-play legs is 0.133, against 0.101 pregame.
2. **The in-play asks we paid were live prices that had already moved our way.** On the in-play legs the tracker could match, the fill ask was **5.6c above the last pregame ask** (148 of 228 ticket-leg rows moved 3c or more). On pregame legs the gap was 0.03c. So the in-play legs were "cushion" legs bought after the price had risen, and the risen live ask overstated their true hit rate. This is the same direction as CLA-615 (live Poisson NO ceilings 1.6 pp short) and CLA-627 (halftime NO Over 2.7 pts overconfident).
3. **F1 does not hold for in-play legs on real tickets.** Within a day, and controlling for posted multiple, the share of in-play legs raises `ln(fill price / product of asks)` by **1.04 per unit share (SE 0.21, day-clustered; 147 fills on 12 days, 29 of them holding in-play legs, 6 days with both kinds)**. The average in-play ticket had 37% in-play legs. That works out to a **~47% higher price, so ~32% less payout for the same dollars**. GB-145's full credit for in-play legs came from a 1.3x ticket. That fits CLA-176's result that full credit holds only below about 20x.
4. **F2 (same-game haircut): the hit-rate cost is in play, not same-game as such.** Same-game pregame legs ran −0.5 pp (SE 0.8, 3,063 legs). Same-game in-play legs ran −3.9 pp (SE 2.1, 395 legs). Real pregame fills show no same-game price surcharge (CLA-175, CLA-177), so pregame same-game legs need no extra penalty from this brief. Injury news is different: it moves every same-game leg at once, so after news re-quote the whole game block.
5. **F3 (99–100c legs) is calibrated pregame and dangerous in play.**
   - Pregame 97c+ legs went 98.5% against 98.0c (133 legs, 23 games).
   - In-play 97c+ legs went 4 for 6.
   - The 98c+ share coefficient in the markup regression is +9.0 (SE 4.7). Only 0.7% of legs are 98c+ (90th percentile 0), so the price side of F3 cannot be tested from real fills.
   - Rule: no in-play "cushion" legs at 97c+ (or at any price) on 25x+ tickets.
6. **Pregame staleness and steam measured on our own placed legs are small and noisy.**
   - Quote age at placement (tracker sampling) did not predict misses. Under 30 min: −3.2 pp (SE 2.0). 240+ min: +2.7 (SE 2.1).
   - A pre-placement Kalshi move of 2c or more occurred on only 60 of 1,934 pregame legs (fell 2c: −5.0 pp, SE 8.0, n 26).
   - Legs whose mid fell 2c or more *after* placement ran −6.6 pp (SE 5.9, n 33). That matches CLA-113: a book move passes through about one for one.
   - The case for a steam gate therefore rests on CLA-113 (books → legs), CLA-114 (Kalshi teammate props move 10–20 min after ESPN news) and CLA-607/629 (quotes older than about 90–120 min cost 2–3.5 points). My panel does not establish it.
7. **No promotion.** Nothing here reaches forward t ≥ 3.0. The in-play block and the first-20-minutes block are **veto candidates for shadow**, not live changes. I logged 29 tests in the multiple-testing ledger (§9). The strongest cell is first-20-min in play, at t −2.7.

**Practical rule for Blaine to review (shadow first):**
- Build every Kalshi ticket and every Dabble 16 from **pregame legs only**.
- Re-read every leg's Kalshi book in the same second the RFQ is created.
- Re-quote any leg whose game had a ≥2 pp devigged sharp move against it, or a 20+ minute teammate or opponent status change, within the last 20 minutes.
- Never add an in-play leg to a ticket posted at 25x or more.

---

## 1. Data and method

| Source | What I used | Rows |
|---|---|---|
| `research/claude_architect/reports/CLA-177_scripts/tl.jsonl` | Real ticket-leg table: ask at fill `a`, result, same-game count `kg`, ticket timestamp `ts` | 9,761 December rows, 263 tickets, Dec 1–25 |
| `research/forward_tracker/log.jsonl` (read-only grep) | Kalshi bid/ask quote history for the placed legs; game start `tip` for 981 game keys | 17,213 quotes on 2,642 legs (NBA, NHL, NCAAB) |
| `research/claude_architect/reports/CLA-407_scripts/kickoffs.jsonl` | NFL kickoff times | — |
| `research/claude_architect/reports/CLA-080_scripts/fills_raw.jsonl` | Fill price `P`, ask product `A`, leg asks and games per ticket | 230 December fills with `A`; 147 with start times known for ≥80% of legs |

New extracts are in `research/claude_architect/reports/CLA-641_scripts/`; the README there has the programs:

- `placed_tk.txt`
- `q_raw.jsonl`
- `pl_join.jsonl`: placed leg × pre-placement quote state
- `tips.jsonl`
- `tl_lead.jsonl`: every December ticket-leg with minutes to start
- `fills_rows.jsonl`: fill × in-play leg count
- the `a1`–`a4` result JSONs and `fills_live.json`

**Definitions**
- `lead` = (game start − ticket timestamp) in minutes. In play means `lead < 0`.
- Unique legs are `ticker:side`. For each leg I keep the **earliest** placement (`max_by(lead)`), so a leg placed pregame on one ticket and in play on another counts as pregame. "In play" means the leg was only ever placed in play.
- Residual = hit − ask. SE is clustered by game key.
- Brier uses the fill ask, or the tracker mid where stated.
- Markup = `ln(P / A)`, where `A` is the product of the side asks recorded with the fill.

**No look-ahead.** Each feature uses quotes stamped at or before the ticket timestamp. The post-placement move (`dpost`) is labelled as a diagnostic, not a predictor. The walk-forward in §3.7 fits on earlier dates only.

**Tools.** `python3` is refused in this runner, so every number comes from inline `jq`. The Python in §7 is a specification and was not executed.

**Coverage caveats.**
- The tracker does not quote `*PROT` series. Quote-state features (§3.4) therefore cover non-PROT NBA props, NHL and NCAAB only.
- The in-play / pregame split (§3.1) covers every series, `*PROT` included, because it needs only the game start.
- 1,060 ticket-leg rows have no start time (blank `ts` or an unmatched game). They are reported as `na`.

---

## 2. What the six findings become under live conditions (summary table)

| GB-145 finding | Pregame status (CLA-175/176/177) | Under steam / news / in-game state (this brief) | Gate or boost |
|---|---|---|---|
| F1 independent legs at full credit | Holds below ~20–25x posted; above that, markup grows with posted multiple | In-play legs add +1.04 log markup per unit share within day (SE 0.21); in-play legs also miss asks by 4.1 pp | **G-LIVE-1** block in-play legs on 25x+ tickets; **G-LIVE-2** block in-play legs in the first 20 min everywhere |
| F2 same-game haircut | No surcharge on real fills; added same-game legs calibrated | Same-game in play −3.9 pp (SE 2.1) vs pregame −0.5; news moves whole same-game blocks together | **G-NEWS-BLOCK** re-quote every leg in a game after news |
| F3 99–100c leg drives away maker | Pregame 97c+ calibrated (98.5% vs 98.0c, n 133) | In play 4 of 6 at 97c+; price effect untestable (0.7% of legs) | **G-CUSHION** no in-play 97c+ legs; pregame 99c+ legs need best maker still quoting |
| F4 maker behaviour | Second-best quote 16% worse; 21 of 22 fills took the best (CLA-177) | Makers price off displayed asks at the RFQ second (CLA-076), so a stale ask is passed straight into the combo | **G-SYNC** read every leg book ≤ 2 s before RFQ creation and again before accept |
| F5 tick rounding | Tick is 4.2% of price at the median fill below $0.01 (CLA-177) | Price drift inside the 9–12 s RFQ window can exceed one tick when a leg is moving | **G-SYNC** cancel if any leg ask moved ≥ 2c against between RFQ and accept |
| F6 caveats | One evening, one base ticket | Extended here to 147 fills / 12 days and 3,700 non-NCAAB legs; still no forward t ≥ 3 | Shadow only |

---

## 3. Results

### 3.1 Hit rate by placement phase (unique legs, earliest placement; `a3_panel_live.json`, `a4_live_pooled.json`)

| Cell | Legs | Games | Mean ask | Hit | Hit − ask | SE | Brier (ask) |
|---|---|---|---|---|---|---|---|
| **All non-NCAAB, in play** | 424 | 38 | 0.871 | 0.830 | **−0.041** | 0.021 | — |
| All non-NCAAB, pregame | 3,276 | 136 | 0.879 | 0.875 | −0.004 | 0.008 | — |
| Pregame, last 30 min before start | 390 | 29 | 0.892 | 0.895 | +0.003 | 0.017 | — |
| NBA in play | 316 | 23 | 0.879 | 0.848 | −0.031 | 0.021 | 0.133 |
| NBA pregame | 2,506 | 82 | 0.886 | 0.880 | −0.006 | 0.008 | 0.101 |
| NHL in play | 56 | 12 | 0.853 | 0.821 | −0.032 | 0.041 | 0.135 |
| NHL pregame | 635 | 50 | 0.855 | 0.855 | +0.001 | 0.019 | 0.118 |
| NFL in play | 52 | 3 | 0.840 | 0.731 | −0.110 | 0.056 | 0.185 |
| NFL pregame | 135 | 4 | 0.855 | 0.867 | +0.012 | 0.043 | 0.118 |
| NCAAB in play (excluded sport) | 48 | 22 | 0.877 | 0.896 | +0.019 | 0.040 | 0.089 |
| NCAAB pregame (excluded sport) | 494 | 158 | 0.852 | 0.820 | −0.032 | 0.022 | 0.141 |

Minutes after the start (non-NCAAB, in play):

| Minutes in | Legs | Games | Ask | Hit | Hit − ask | SE |
|---|---|---|---|---|---|---|
| 0–20 | 117 | 10 | 0.871 | 0.769 | **−0.102** | 0.038 |
| 20–60 | 133 | 8 | 0.892 | 0.842 | −0.050 | 0.030 |
| 60–120 | 143 | 19 | 0.851 | 0.867 | +0.016 | 0.028 |
| 120+ | 31 | 11 | 0.871 | 0.839 | −0.032 | 0.062 |

The 0–20 minute cell splits as NBA −7.2 pp (SE 2.8, 85 legs, 8 games) and NFL −18.2 pp (SE 5.0, 32 legs, 2 games).

By side, in play: NO −3.1 pp (SE 2.1, 246 legs), YES −5.5 pp (SE 3.2, 178 legs).

By date: 404 of the 424 in-play legs fall on Dec 16–25 (−4.4 pp, SE 2.2). The 20 legs on Dec 1–15 ran +3.2 (SE 5.0). The effect is concentrated in the late-December live waves, on only 9 slate days.

On the tracker-matched subset (`pl_join`, non-PROT NBA legs only), in-play legs ran −7.9 pp (SE 2.8, 120 legs, 17 games). The 3PM ceilings and floors in that subset were the worst series: −14.3 pp (SE 7.5, 34 legs).

### 3.2 Fill markup and in-play legs (`fills_rows.jsonl`)

Regression of `ln(P/A)` on `ln(posted)` and in-play share. Posted = 1/A. Sample: 147 December fills whose start times are known for ≥80% of legs. SEs are day-clustered.

| Specification | `ln posted` | In-play share | 98c+ share |
|---|---|---|---|
| Pooled OLS | 0.280 (0.069) | 0.927 (0.182) | — |
| Day fixed effects | 0.272 | **1.011 (0.189)** | — |
| Day FE + 98c+ share | 0.283 (0.066) | **1.037 (0.207)** | 8.97 (4.71) |

- **Bands.** Median `P/A` by posted band:

  | Posted band | Pregame median P/A (n) | In-play median P/A (n) |
  |---|---|---|
  | Under 25x | 1.00 (7) | 1.18 (2) |
  | 25–100x | 1.38 (25) | 1.80 (4) |
  | 100x+ | 1.62 (86) | 3.70 (23) |

  The 100x+ in-play tickets were also larger (median posted 1,540x against 457x), which is why the fixed-effect regression is the number to quote.
- **Six days carry the identification.** Only six days had both pregame and in-play tickets, so treat the coefficient as directional. Its sign and size are stable across the three specifications.
- **In dollars.** A $5 ticket posted at 500x with 37% in-play legs is expected to pay about $5 × 500 / 1.47 ≈ **$1,700 instead of $2,500**.

### 3.3 In-play fill asks were live prices that had moved our way (`pl_join.jsonl`, raw ticket-leg rows)

| Phase | Rows | Mean (fill ask − last pregame tracker ask) | Within 1c | Moved ≥ 3c | Hit / ask, within 1c | Hit / ask, moved |
|---|---|---|---|---|---|---|
| Pregame | 3,894 | +0.03c | 3,704 | 54 | 0.851 / 0.865 | 0.830 / 0.880 (n 188) |
| In play | 228 | **+5.6c** | 47 | 148 | 0.872 / 0.906 | 0.851 / 0.912 (n 181) |

The in-play fills were not stale pregame prices. Their asks had risen in-game by about 5–6c, and the legs then hit about 6 pp below that risen ask. The likely mechanism is that the live Kalshi ask overreacts to early game state (an early run, an early bucket). Our placer then selects exactly the legs whose ask rose past the floor, so it buys the overreaction. That fits CLA-627 (halftime normal re-price of NO Over overconfident by 2.7 points) and CLA-615 (live Poisson NO ceilings 1.6 pp short). It is the opposite of CLA-617, where a pregame-mid Poisson live re-price was calibrated. The fix is therefore to **price a live leg from the pregame mid plus game state, never from the live ask**.

**Independent cross-check.** Sibling brief CLA-635 finished during this run. It found that NBA legs placed after tip-off (156 legs, 5 dates, all on the manual path) hit 0.846 against a live ask of 0.901, while their **pregame mid was 0.854**. So the pregame mid predicted these legs better than the live ask did. That is the basis for §4.4.

The pregame gap between fill ask and tracker ask is small. The mean is 0.09c on unique legs, and 69 of 1,831 differ by 2c or more. The pool-to-fill path is not a major staleness source pregame.

### 3.4 Pregame quote age and Kalshi moves (`a2_age_move.json`; non-PROT, non-NCAAB, 1,934 pregame legs)

| Feature | Bucket | Legs | Ask | Hit | Hit − ask | SE | Brier ask / mid at placement / last pre-tip mid |
|---|---|---|---|---|---|---|---|
| Quote age at placement | < 30 min | 502 | 0.874 | 0.843 | −0.032 | 0.020 | 0.128 / 0.128 / 0.128 |
| | 30–90 | 667 | 0.878 | 0.894 | +0.015 | 0.011 | 0.092 / 0.093 / 0.093 |
| | 90–240 | 452 | 0.867 | 0.881 | +0.013 | 0.015 | 0.097 / 0.098 / 0.097 |
| | 240+ | 199 | 0.878 | 0.905 | +0.027 | 0.021 | 0.084 / 0.085 / 0.085 |
| Kalshi mid move in 60 min before placement | fell ≥ 2c | 26 | 0.858 | 0.808 | −0.050 | 0.080 | |
| | flat | 1,649 | 0.873 | 0.879 | +0.006 | 0.009 | |
| | rose ≥ 2c | 34 | 0.868 | 0.912 | +0.044 | 0.049 | |
| Kalshi move after placement to last pre-tip quote (diagnostic, lead ≥ 30 min) | fell ≥ 2c | 33 | 0.854 | 0.788 | −0.066 | 0.059 | |
| | flat | 1,433 | 0.871 | 0.877 | +0.006 | 0.010 | |
| | rose ≥ 2c | 70 | 0.878 | 0.871 | −0.007 | 0.042 | |

- **Quote age.** "Age" is the time since the tracker's last logged quote. That is a sampling interval, not the market's last trade. It partly sorts legs by how close to the start they were placed, not by staleness. Fresh-quote placements have a median lead of 79 min (251 of 527 inside the last hour), against 118 min for the rest. By lead alone, the 120–360-minute bucket dips −2.1 pp (SE 1.5). None of these cells is significant.
- **Moves are rare.** The tracker sees a 2c+ move on only 3% of placed legs, so it cannot test steam on our own legs.
- **Where the steam thresholds come from.** They rest on CLA-113. Book moves of 2 pp or more against a tail leg cut its hit rate by about the size of the move: NBA −5.1/−4.5, NCAAB −4.3/−5.6, MLB totals −2.7. Re-pricing at the close calibrates those legs. The thresholds also rest on CLA-090: Kalshi prop mids that fell 2c+ ran −2.6 pp.

### 3.5 Price tier × phase (non-NCAAB unique legs)

| Ask tier | Pregame n / hit / ask / resid (SE) | In play n / hit / ask / resid (SE) |
|---|---|---|
| < 85c | 747 / 0.771 / 0.791 / −0.019 (0.018) | 119 / 0.748 / 0.788 / −0.040 (0.050) |
| 85–93c | 1,823 / 0.895 / 0.888 / +0.007 (0.008) | 215 / 0.851 / 0.886 / −0.035 (0.024) |
| 93–97c | 573 / 0.920 / 0.938 / −0.019 (0.012) | 84 / 0.905 / 0.942 / −0.038 (0.024) |
| 97c+ | 133 / 0.985 / 0.980 / +0.005 (0.010) | 6 / 0.667 / 0.970 / −0.303 (0.157) |

### 3.6 Same-game × phase, and Protected legs

| Cell | Legs | Games | Hit − ask | SE |
|---|---|---|---|---|
| Solo-game leg, pregame | 213 | 79 | +0.014 | 0.024 |
| Solo-game leg, in play | 29 | 18 | −0.070 | 0.073 |
| Same-game block leg, pregame | 3,063 | 130 | −0.005 | 0.008 |
| Same-game block leg, in play | 395 | 30 | −0.039 | 0.021 |
| NBA `*PROT` YES, pregame (88.3c mean) | 474 | 29 | **−0.047** | 0.023 |
| NBA `*PROT` YES, in play | 46 | 5 | −0.040 | 0.032 |
| NBA non-PROT, pregame | 2,032 | 82 | +0.004 | 0.008 |

The `*PROT` shortfall below 96c is a pregame price-level effect that has already been documented: CLA-296/297 report −6 pp under 96c, and the standing advice is 96c+. Being in play adds nothing measurable on top of it here.

### 3.7 Walk-forward: is an in-play *offset* better than a *block*?

I fitted the mean in-play residual on all earlier dates and tested it on the next window. Brier was scored on in-play legs only.

| Test window | Train legs (offset) | Test legs / games | Test hit vs ask | Brier ask | Brier ask + offset |
|---|---|---|---|---|---|
| Dec 18–20 | 104 (+2.9 pp) | 25 / 3 | 0.760 vs 0.897 | 0.2084 | 0.2169 |
| Dec 21–22 | 129 (−0.3 pp) | 90 / 2 | 0.778 vs 0.868 | 0.1610 | 0.1605 |
| Dec 23–25 | 219 (−3.9 pp) | 208 / 15 | 0.846 vs 0.890 | 0.1320 | 0.1301 |

Every forward window had in-play legs below their ask: −13.7, −9.0 and −4.4 pp. A learned offset is unstable, because early in-play legs happened to hit, and it barely changes Brier. The right control is a **block, or a re-price from the pregame mid**, not a probability shift. That matches CLA-114's advice: re-quote, do not shift.

---

## 4. Integration spec: timing, staleness checks, gates and boosts

### 4.1 Timeline per leg (all times relative to the leg's game start, T)

| Window | Odds API 5M polling | Kalshi | ESPN / official injury | Action |
|---|---|---|---|---|
| T−12h → T−6h | Game lines bulk per sport every 15 min | Pool build (`prewarm_pool.py`) every 15 min | ESPN injuries every 15 min | Candidate list only |
| T−6h → T−90 | Game lines every 5 min; props (6 markets + alternates) per event every 15 min | Pool refresh every 15 min | ESPN every 5 min; NBA official report each edition | Score legs; compute steam features |
| T−90 → T−15 | Props every 5 min | Re-read book of every candidate leg every 5 min | ESPN every 2 min | **Preferred placement window** (after injury checks; NHL goalies ~2:30 PM PT) |
| T−15 → T | Props every 1 min (the API's documented update interval) | Same-second book read at RFQ | ESPN every 1 min | Last placement; G-SYNC applies |
| T → T+20 min | — | — | — | **G-LIVE-2: no new legs from this game** |
| T+20 → final | Game lines every 2 min (only for games already on a ticket) | Live tape for audit | ESPN play-by-play for audit | In-play legs only via §4.4 exception path (shadow) |

**Credit budget on the 5M plan ($119 per month, 5,000,000 credits).** I took these figures from `research/FREE_ODDS_SOURCES.md:229-243`; they were not re-verified against the live API here.

- **Billing rule.** Each call costs markets × regions, and the ten named books fit one billing group.
- **Props per game.** 18 + 15 + 15 = 48 calls × 12 markets (6 standard + 6 alternate) = 576 credits per game. At about 25 core-sport games a day, that is about 14,400 per day, or about 432k per month.
- **Game lines.** About 3 credits per bulk call, 6 sports, every 5 min across 10 h, comes to about 2,200 per day, or about 65k per month.
- **In-play game lines.** Every 2 min for 3 h on about 15 ticketed games is about 4,000 per day, or about 120k per month.
- **Total.** About **620k credits per month, 12% of the plan**, which leaves room to double the prop cadence in the final 90 minutes.

### 4.2 Feature definitions (computed at decision time t; nothing after t)

| Feature | Definition | Source |
|---|---|---|
| `lead_min` | (game start − t) / 60 | ESPN or tracker `tip`; NFL `kickoffs` |
| `in_play` | `lead_min < 0` | |
| `min_in` | `−lead_min` when in play | |
| `k_age_s` | t − timestamp of the Kalshi orderbook read used for this leg's ask | Kalshi GET at RFQ |
| `k_mid`, `k_ask`, `k_width` | (bid + ask)/2, ask and ask − bid on the leg's own side at t | Kalshi |
| `k_d60` | `k_mid(t) − k_mid(t−60 min)` | Kalshi tape or tracker |
| `pool_gap` | `k_ask(t) − ask in the pool file used to select the leg` | pool JSON + Kalshi |
| `sharp_p(t)` | Devigged consensus probability for the leg's own side. Use Pinnacle, Circa and BetOnline when present; otherwise the median of ≥3 retail books. Power devig (CLA-188). Lines are moved to the leg threshold with the sport slopes in CLA-090 P1. | Odds API |
| `sharp_age_s` | t − max(`market_last_update`) of the books used. Never use the pool's `sharp_age_min`: CLA-635 found it is the cache-file mtime age (`prewarm_pool.py:598`), and the prop cache can be 720 min old. | Odds API response |
| `sharp_fresh` | `sharp_age_s ≤ 600` pregame, `≤ 120` in play; and ≥ 2 sharp or ≥ 3 retail books fresh | |
| `steam30`, `steam90` | `sharp_p(t) − sharp_p(t − 30 min)`, same for 90 min; signed toward the leg (positive = for us) | Odds API |
| `lag` | `sharp_p(t) − k_mid(t)` | |
| `news_own` | Status change for the leg's player in the last 20 min (any of Out/Doubtful/Questionable/GTD/active) | ESPN injuries, NBA official report |
| `news_team` | Status change in the last 20 min for a teammate or opponent averaging 20+ minutes (NBA/NCAAB), or a starting goalie / QB / lineup change (NHL/NFL/MLB) | ESPN, official report, goalie confirmations |
| `news_age_s` | t − ESPN item stamp of the most recent such change | |
| `same_game_n` | Number of other legs on the ticket from the same game | ticket |
| `posted` | 1 / product of leg asks | ticket |
| `best_maker_present` | Best quote on the current RFQ comes from a maker that quoted the base ticket | RFQ response (order-authorised role only) |

### 4.3 Gates (in order) and the one boost

| ID | Condition | Action | Evidence |
|---|---|---|---|
| **G-LIVE-2** | `in_play and min_in < 20` | **BLOCK** | §3.1: −10.2 pp (SE 3.8) |
| **G-LIVE-1** | `in_play and posted ≥ 25` | **BLOCK** | §3.1 (−4.1 pp) and §3.2 (+1.04 log markup per unit share) |
| **G-CUSHION** | `in_play and k_ask ≥ 0.97` | **BLOCK** | §3.5 (4 of 6); CLA-615 |
| **G-NEWS-OWN** | `news_own` and the status is not confirmed active | **BLOCK** YES props; NO ceilings re-quote | CLA-114: Day-To-Day sits 29% at T−30 |
| **G-NEWS-BLOCK** | `news_team and news_age_s < 1200` | **HOLD** every leg from that game until `news_age_s ≥ 1200`, then re-read the Kalshi book and re-score from the new mid | CLA-114: teammate mids move fully 10–20 min after the stamp |
| **G-STEAM-AGAINST** | `sharp_fresh and steam90 ≤ −0.02` | Re-price: `p_leg = min(k_mid, sharp_p)`. If `p_leg <` Blaine's floor → **BLOCK** | CLA-113: one-for-one pass-through |
| **G-STEAM-HARD** | `sharp_fresh and steam30 ≤ −0.04` | **BLOCK** for 15 min, then re-evaluate | CLA-113/114 lag |
| **G-STALE-K** | `k_age_s > 2` at RFQ creation, or `pool_gap` against ≥ 0.02 | Re-read the book. If the side moved ≥ 2c against since selection → re-score | CLA-076: makers price the displayed asks |
| **G-STALE-SHARP** | `not sharp_fresh` | No steam boost. Gates fall back to Kalshi-only checks; flag `NO_SHARP` | |
| **G-SYNC-ACCEPT** | Between RFQ quote and accept, any leg ask moved ≥ 2c against | Cancel and re-RFQ (order-authorised role) | F5 drift > tick |
| **B-STEAM-FOR** (shadow only) | `sharp_fresh and steam90 ≥ +0.02 and lag ≥ +0.02 and not in_play and no news flags` | **Rank boost**: sort candidates by `min(sharp_p, k_mid + 0.5·lag)` instead of `k_mid`. Never raise the probability used for the floor check above `k_mid`. | CLA-113 pass-through. Unproven on props: CLA-113 found game-line moves do not predict NBA props, and CLA-635 found Kalshi's own steam is absorbed by the current mid (walk-forward momentum null). Expect this boost to fail unless the sharp book leads Kalshi. |

A **BLOCK** removes the leg. Follow the standing rule: if a safer ceiling rung is at its exposure cap, switch players, never tighten the rung. `*PROT` stays mandatory on every YES player prop, and Protected Picks stay on for every Kalshi parlay.

### 4.4 In-play exception path (shadow only; never on live tickets without Blaine)

An in-play leg may enter a **shadow** ticket only if all of the following hold:

1. `min_in ≥ 20`.
2. `posted < 25`.
3. `k_ask < 0.97`.
4. A live probability `p_live` built from the **pregame mid plus game state** clears the ask by 2 pp: `p_live ≥ k_ask + 0.02`. The model is the CLA-617 Poisson for counts, the CLA-627 normal with the +5 NCAAB H2 intercept for totals, and the CLA-602 halftime tables for rebounds.
5. No other ticket leg comes from the same game.

### 4.5 Pseudocode / prototype Python (specification; not executed in this runner)

```python
from dataclasses import dataclass, field
from typing import Optional, List

@dataclass
class LegCtx:
    ticker: str
    side: str
    sport: str
    game_key: str
    is_prot: bool
    is_player_yes: bool
    lead_min: Optional[float]           # (start - t)/60
    k_bid: float
    k_ask: float
    k_read_ts: float                    # unix seconds of the book read
    pool_ask: Optional[float]
    sharp_p: Optional[float] = None     # devigged, own side, at t
    sharp_p_30: Optional[float] = None  # at t-30 min
    sharp_p_90: Optional[float] = None  # at t-90 min
    sharp_age_s: Optional[float] = None
    sharp_books_fresh: int = 0
    news_own: bool = False
    news_own_confirmed_active: bool = False
    news_team_age_s: Optional[float] = None   # seconds since latest teammate/opponent change
    p_live: Optional[float] = None            # pregame-mid + game-state model, in play only

@dataclass
class GateOut:
    action: str                 # PASS | BLOCK | HOLD | REPRICE
    p_leg: Optional[float]
    rank_key: Optional[float]
    flags: List[str] = field(default_factory=list)

def live_sharp_gate(leg: LegCtx, t: float, posted: float, floor: float,
                    same_game_n: int, shadow_boost: bool = True) -> GateOut:
    f: List[str] = []
    mid = (leg.k_bid + leg.k_ask) / 2.0
    in_play = leg.lead_min is not None and leg.lead_min < 0
    min_in = -leg.lead_min if in_play else 0.0

    if leg.sport == "ncaab":
        return GateOut("BLOCK", None, None, ["NCAAB_EXCLUDED"])
    if leg.is_player_yes and not leg.is_prot:
        return GateOut("BLOCK", None, None, ["YES_PROP_NOT_PROT"])
    if in_play:
        if min_in < 20:
            return GateOut("BLOCK", None, None, ["G_LIVE_2_FIRST20"])
        if posted >= 25:
            return GateOut("BLOCK", None, None, ["G_LIVE_1_POSTED25"])
        if leg.k_ask >= 0.97:
            return GateOut("BLOCK", None, None, ["G_CUSHION"])
        if same_game_n > 0:
            return GateOut("BLOCK", None, None, ["LIVE_SAME_GAME"])
        if leg.p_live is None or leg.p_live < leg.k_ask + 0.02:
            return GateOut("BLOCK", None, None, ["LIVE_NO_MODEL_EDGE"])
        f.append("LIVE_SHADOW_ONLY")
    if leg.news_own and not leg.news_own_confirmed_active:
        return GateOut("BLOCK", None, None, ["G_NEWS_OWN"])
    if leg.news_team_age_s is not None and leg.news_team_age_s < 1200:
        return GateOut("HOLD", None, None, ["G_NEWS_BLOCK"])
    if t - leg.k_read_ts > 2:
        return GateOut("HOLD", None, None, ["G_STALE_K_REREAD"])
    if leg.pool_ask is not None and leg.k_ask - leg.pool_ask >= 0.02:
        f.append("POOL_GAP_AGAINST")    # ask rose: same leg now costs more payout

    fresh_limit = 120 if in_play else 600
    sharp_fresh = (leg.sharp_p is not None and leg.sharp_age_s is not None
                   and leg.sharp_age_s <= fresh_limit and leg.sharp_books_fresh >= 2)
    p_leg = mid
    rank = mid
    if sharp_fresh:
        s30 = leg.sharp_p - leg.sharp_p_30 if leg.sharp_p_30 is not None else 0.0
        s90 = leg.sharp_p - leg.sharp_p_90 if leg.sharp_p_90 is not None else 0.0
        lag = leg.sharp_p - mid
        if s30 <= -0.04:
            return GateOut("HOLD", None, None, f + ["G_STEAM_HARD_15MIN"])
        if s90 <= -0.02:
            p_leg = min(mid, leg.sharp_p)
            f.append("G_STEAM_AGAINST_REPRICE")
        elif shadow_boost and s90 >= 0.02 and lag >= 0.02 and not in_play:
            rank = min(leg.sharp_p, mid + 0.5 * lag)
            f.append("B_STEAM_FOR_SHADOW")
    else:
        f.append("NO_SHARP")
    if p_leg < floor:
        return GateOut("BLOCK", p_leg, rank, f + ["BELOW_FLOOR"])
    return GateOut("REPRICE" if "G_STEAM_AGAINST_REPRICE" in f else "PASS", p_leg, rank, f)
```

Accept-time check, for the order-authorised role only:

```python
def accept_ok(legs_now, legs_at_rfq):
    # every leg's own-side ask must not have moved >= 2c against since the RFQ second
    return all(now.k_ask - then.k_ask < 0.02 for now, then in zip(legs_now, legs_at_rfq))
```

### 4.6 Shadow-output schema (one JSON line per candidate leg per decision; proposed path `research/live_sharp_gate/shadow/<slate>.jsonl`)

| Field | Type | Meaning |
|---|---|---|
| `ts_decision` | ISO-8601 PT | Decision time t |
| `slate` | `YYYY-MM-DD` | Slate date (must be < sealed date for research replays) |
| `ticker`, `side`, `sport`, `series`, `game_key` | str | Leg identity |
| `is_prot`, `is_player_yes` | bool | |
| `lead_min`, `in_play`, `min_in` | float/bool | §4.2 |
| `k_bid`, `k_ask`, `k_mid`, `k_width`, `k_age_s`, `pool_ask`, `pool_gap` | float | Kalshi state |
| `sharp_p`, `sharp_p_30`, `sharp_p_90`, `steam30`, `steam90`, `lag`, `sharp_age_s`, `sharp_books_fresh`, `sharp_fresh` | float/int/bool | Odds API state |
| `news_own`, `news_own_status`, `news_team_age_s` | bool/str/float | Injury state |
| `p_live` | float/null | In-play model probability |
| `posted_ticket`, `same_game_n`, `ticket_label` | float/int/str | Ticket context (shadow ticket) |
| `action` | `PASS`/`REPRICE`/`HOLD`/`BLOCK` | Gate output |
| `flags` | list[str] | Every gate that fired |
| `p_leg`, `rank_key` | float | Probability used for the floor; ranking key |
| `would_place_baseline` | bool | Whether the current placer logic would have used this leg |
| `result` | `hit`/`miss`/`void`/null | Filled after settlement by the grader |
| `fill_P`, `fill_A` | float/null | Filled only if the leg was on a real ticket |

### 4.7 Effect on each lane

- **Protected star floors (`*PROT` YES).** G-LIVE blocks in-play Protected floors. In-play Protected legs ran −4.0 pp (SE 3.2, 46 legs), but the larger issue is pregame price: −4.7 pp at an 88c mean. Keep the 96c+ guidance (CLA-296/297). The news hold matters most here: a teammate Out moves star floors 10–20 minutes later (CLA-114), and CLA-602/609 show vacated chances are only partly inherited.
- **Right-tail breakouts.** These are usually YES legs in the 30–70c range. That is outside this panel's 80c+ mass, so the in-play result is not tested for them. Apply only G-NEWS and G-STEAM, and use B-STEAM-FOR as a ranking aid in shadow.
- **Independent extreme tail-total and spread boosters** (for example NHL NO Over 9.5). Use them pregame only. A booster added in play costs both a miss rate around 4 pp and the markup in §3.2, whereas GB-145's full credit was measured on a 1.3x ticket. Re-read the goalie confirmation at 2:30 PM PT (NHL) as a `news_team` event.
- **Dabble 16-leg accuracy.** Build the 16 from pregame legs frozen after the last news window (T−30, or after goalies for NHL). Four in-play legs at −4 pp each would cut the all-16 hit probability by about (0.83/0.87)⁴ ≈ 0.83, a 17% relative loss. The slip is always exactly 16 legs; when a leg is blocked, replace it with the next pregame leg, not a live one.
- **Combo multiplier efficiency.**
  - Every in-play leg on a 25x+ ticket costs about a third of the payout at a typical share (§3.2). It also lowers the hit probability.
  - Read every leg's book in the RFQ second. Makers multiply the displayed asks (CLA-076), so any staleness goes straight into the price.
  - Pregame, the fill ask differed from the last tracker ask by 2c or more on only 3.8% of legs (69 of 1,831). The `pool_gap` check is cheap and catches those.
- **Pre-bet and post-mortem auditing.**
  - Before the bet: write the shadow row (§4.6) for every candidate.
  - In the immutable snapshot, store `lead_min`, `k_age_s`, `steam90`, `news_team_age_s` and the RFQ maker set.
  - Post-mortem: attribute each miss to `in_play`, `news`, `steam_against` or `none`.
  - Add `in_play_share` to the fill audit so markup can be decomposed.

---

## 5. Promotion criteria

A gate or boost moves from shadow to Blaine's review only when all of the following hold:

1. **Forward data.** At least 300 shadow legs on at least 10 slates after the brief's start date. Use no Dec 27+ results until the holdout is formally unsealed.
2. **Veto gates** (G-LIVE-1/2, G-CUSHION, G-NEWS-BLOCK). The blocked legs' hit − mid is ≤ −3 pp, with a game-clustered forward **t ≤ −3.0**. Ticket-level replay: the share of tickets fully hit (Protected rule applied) does not fall when blocked legs are replaced by the next-ranked pregame legs, and rung payouts stay within 8% of target (CLA-267 margin).
3. **Boost** (B-STEAM-FOR). The selected legs' hit − mid is ≥ +2 pp with forward t ≥ 3.0, and Brier of `rank_key` beats the mid (paired day-clustered t ≥ 3.0).
4. **Markup claim** (§3.2). The in-play share coefficient stays ≥ 0.5 with t ≥ 3.0 on at least 10 new days that contain both kinds of ticket.
5. **Multiple testing.** Every variant is counted in the ledger below and in `multiple_testing_ledger.jsonl`. Holm correction across the 29 rows here plus any new ones.
6. **Paper first.** Before any multi-leg use, test on single contracts.

---

## 6. Multiple-testing ledger (this brief)

| # | Test | Statistic | Result |
|---|---|---|---|
| 1 | In play vs ask, non-NCAAB | −4.1 pp, SE 2.1 | t −1.96 |
| 2 | Pregame vs ask | −0.4, SE 0.75 | null |
| 3–5 | In play by sport (NBA / NHL / NFL) | −3.1 (2.1) / −3.2 (4.1) / −11.0 (5.6) | t −1.5 / −0.8 / −2.0 |
| 6–9 | Minutes-in buckets | −10.2 (3.8) / −5.0 (3.0) / +1.6 (2.8) / −3.2 (6.2) | best t −2.7 |
| 10–11 | In play YES / NO | −5.5 (3.2) / −3.1 (2.1) | |
| 12–15 | In-play tier cells | §3.5 | |
| 16–19 | Quote-age buckets | §3.4 | null |
| 20–21 | Pre-placement move fell / rose | −5.0 (8.0) / +4.4 (4.9) | null |
| 22–23 | Post-placement move fell / rose (diagnostic) | −6.6 (5.9) / −0.7 (4.2) | null |
| 24–25 | Same-game × phase | §3.6 | |
| 26–28 | Markup in-play share, 3 specifications | 0.93–1.04, SE 0.18–0.21 | t ~5 (6 identifying days) |
| 29 | Walk-forward offset vs ask (3 windows) | Brier −0.0085 / +0.0005 / +0.0019 | null |

After Holm correction across 29 tests, only the markup coefficient survives. That coefficient is identified on six days and comes from data that were not designed to test it. **Nothing is promoted.**

---

## 7. Limitations

- **Small in-play sample.** There are 424 non-NCAAB in-play legs on 38 games and 9 slate days, and 404 of them fall on Dec 16–25. One bad night can carry a cell. The Dec 18 NBA cell, for example, is −13.7 pp on 3 games.
- **Selection.** In-play legs were chosen by whatever live wave logic ran at the time, so the result describes "legs our live waves bought". It does not describe a random in-play leg. That is the relevant population for a gate, but it does not measure Kalshi's live calibration in general.
- **No sharp-book quote at placement.** The repo has no readable Odds API prop history at placement times: the archive holds props only at the close (CLA-114), and the zstd parquet is unreadable without Python here. The steam gates are therefore specified from CLA-113's game-line pass-through. They are not fitted on our placed props.
- **Tracker blind spots.** The tracker does not quote `*PROT` series, and its quotes are sampled about every 30–60 minutes. Quote "age" is sampling age, not book age.
- **Start-time gaps.** Start times come from the tracker's `tip` and CLA-407's NFL kickoffs. 1,060 ticket-leg rows lack one. NCAAF (4 rows) and MLB (off-season) are not covered.
- **Fill regression.** It uses the asks recorded with the fill. If the logger recorded pool asks rather than same-second asks for some tickets, part of the markup is staleness rather than maker pricing. §3.3 suggests the in-play asks were live.

---

## 8. Reproduction

All programs are inline `jq` from the repo root. They are listed in `research/claude_architect/reports/CLA-641_scripts/README.md`. Order:

1. `placed_tk.txt`
2. `q_raw.jsonl`
3. `pl_join.jsonl`
4. `tips.jsonl`
5. `tl_lead.jsonl`
6. `fills_rows.jsonl`
7. the analysis passes `a1`–`a4`, then the markup regressions and the walk-forward

Related briefs: CLA-076 and CLA-175/176/177 (pregame findings), CLA-113 (steam pass-through), CLA-114 (news latency), CLA-607 and CLA-629 (quote-age gates), CLA-615, CLA-617 and CLA-627 (live re-pricing), CLA-639, CLA-640 and CLA-642 (sibling headings of the same document, running in parallel).
