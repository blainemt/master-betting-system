# CLA-335 — Leg-selection rules: opponent shot-blocking rate (NHL-02)

- Written December 27, 2026, 4:18–4:45 PM PT, by Claude Architect worker 5. Research only: nothing here is live, no bet was placed, no production file was edited.
- Rule set `cla335.v1`, shadow schema `cla335.rules.v1`. Builds on CLA-150 (walk-forward validation of the feature) and CLA-240 (feature prototype and as-of table).
- Tools: `python3` is refused in this worker session, so every number below comes from inline `jq` over JSON extracts. No SQLite database, `-wal`/`-shm` file or parquet file was opened.
- Holdout: no result for a game on or after December 27 was opened. December 27 bet receipts were read for tickers, sides, quotes, titles, stakes and multiples only.
- Evidence tags: **[V]** measured in this brief, **[P]** taken from an earlier brief (named), **[POLICY]** a cap or choice that needs Blaine's decision.

## 1. Summary

**The opponent's shot-blocking rate does not pick legs.** Two earlier briefs found it null at 90%+ and failing its first forward day. This brief re-tested it as a selection rule at both 85c+ and 90c+ with chronological folds, and every version lost to the plain market mid:

| Rule tried on tracked Kalshi NHL points NO legs (tight quotes) | In-sample gap, hit minus mid | Out-of-sample gap (3 chronological folds, 8 test dates) | Brier change when the rule adjusts the mid |
|---|---|---|---|
| Demote legs against a low-block defence, 85c+ | −1.7 ± 1.7 (n 422) | −0.0 ± 2.4 (n 230) | +0.0013 ± 0.0017 (worse) |
| Promote legs against a high-block defence, 85c+ | +2.9 ± 1.1 (n 344) | +1.9 ± 1.7 (n 197) | +0.0003 ± 0.0012 (no gain) |
| Veto "leaky low-block" defences (flag S1), 85c+ | −3.4 ± 2.5 (n 300) | +0.3 ± 2.6 (n 166) | +0.0056 ± 0.0031 (worse) |
| Same three at 90c+ | −3.5, +3.2, −5.5 | +1.2, +2.3, +1.4 | +0.0096, +0.0001, +0.0190 (all worse or flat) |

Gaps are in percentage points with date-clustered standard errors.

**What the topic does give us is a dependence rule.** Players on the same team face the same defence, and their legs move together:

- Points NO legs of teammates (same game, same opposing defence) have a price-adjusted correlation of **0.13 ± 0.03** (3,149 pairs, 15 dates, z 3.9). CLA-104 reported 0.15 for the same pair type and called it the third estimate; this is a fourth, on partly overlapping dates. **[V]**
- Legs on the two different teams in one game: −0.02 ± 0.03. Legs in different games on one date: −0.003 ± 0.006. Both are zero. **[V]**
- The dependence comes from the shooter's own team's goals: a points NO leg at 85c+ hit 100% when the team scored 0–1 goals and 72% when it scored 5 or more. The opponent's goals did not matter (87%, 91%, 90%). **[V]**
- Shots-on-goal legs of teammates in the Dabble price range are close to independent: 0.008 ± 0.004. **[V]**

**Rules, at a glance** (full text in section 5; all are shadow or audit rules until Blaine approves):

| ID | Rule | Status |
|---|---|---|
| B1, B2 | The block index never changes a leg's probability, rank, rung or inclusion, and never vetoes a leg. It is logged only | Evidence-based [V] |
| I1–I5 | NHL player NO leg inclusion: quote no wider than 5c, floor applied to the mid (not the ask), points rung 2+ or higher, pre-game only. No NHL YES player floor qualifies at 85c+ | [V] and [P] |
| V1–V4 | Lint vetoes: wide quote, rung-1 NO, YES player prop not `*PROT`, opposed pair in one game (a leg that needs goals with a leg that needs few) | [V], shadow |
| D1–D4 | Same-defence group: price it with the 0.13 dependence, count it as one unit, one booster per game, a booster is "independent" only if no other leg on the ticket is in its game | [V], shadow |
| E1–E3 | Caps: one player leg per same-defence group per ticket (a second only if the re-quote does not charge for it), a dollar cap per NHL game per slate, switch players when a rung is capped | [POLICY] |
| T1, T2 | Tail-total boosters and right-tail legs: the block index is not a filter. One unconfirmed lead is logged | [V], log only |
| DAB1–DAB4 | Dabble: always 16 legs, block lean not used for shots legs, at most two points/assists legs per same-defence group | [V] and [POLICY] |

**Real tickets through the lint (section 6).** December 26: 21 NHL points NO legs on 13 tickets, never more than one per same-defence group, 21 of 21 hit. Four late-evening tickets carried an opposed pair and quotes 7c to 29c wide. December 27 (pre-bet facts only): no NHL player legs, no flags; one puck-line leg sits on 14 of 28 tickets and carries $39.30 of the day's $80.88.

**Nothing is promoted.** Three leads go to the shadow log with pre-registered tests (section 10).

## 2. Scope, data and method

Scope: NHL only. The topic has no NFL, NCAAF or MLB counterpart; the NBA analogue (opponent blocks per two-point attempt) was null on real 90c+ legs in CLA-150 **[P]** and is not re-opened. No soccer, tennis or UFC. Protected Picks stay on for every Kalshi parlay, `*PROT` stays mandatory on YES player props, Dabble slips stay at 16 legs.

| Source | Rows | Used for |
|---|---:|---|
| `CLA-240_scripts/stage_b_asof.jsonl` | 2,641 team-date rows | As-of block index and shots-allowed index for every team before each date (sums from strictly earlier dates) |
| `CLA-240_scripts/kl240.jsonl` | 2,435 | Tracked Kalshi `KXNHLPTS` legs, Dec 3–21 and Dec 26, last pre-game ask and bid, graded |
| `CLA-240_scripts/legs240.jsonl` | 59,916 | Production shots-on-goal rung probabilities and outcomes, Nov 9–Dec 21 |
| `CLA-240_scripts/stage_a_games.jsonl`, `box_lite.jsonl` | 600 + 11 games | Final scores for tail totals |
| `CLA-212_scripts/legs_depth.jsonl` | 5,356 | Placed legs by series (hit rate and ask) |
| `data/real_bets/2026-12-26_*.json`, `2026-12-27_*.json` | 36 + 28 receipts | Ticket structure, quotes, stakes (all 64 marked placed) |

Method:

- Leg probability is the tight mid, `(ask + bid) / 2`, on quotes no wider than 5c. Earlier briefs found the mid calibrated and the ask about 1 point high (CLA-103) **[P]**; this panel agrees (section 4.1).
- Walk-forward: three folds. Train on dates before the fold, test on Dec 10–15, Dec 16–21, and Dec 26. The rule's adjustment is a shift of the mid in log-odds, `logit((hits + 2) / (n + 4)) − logit(mean mid)` on the training legs it flags, applied only if 20 training legs exist.
- Standard errors cluster by date (sandwich for means, leave-one-date-out jackknife for correlations).
- Dependence: one leg per player per date (the lowest rung in the band), residual `r = (hit − mid) / sqrt(mid × (1 − mid))`, correlation = mean of `r_i × r_j` over pairs.
- The block labels use the cuts frozen in CLA-150 (`idx < 0.981` low, `idx ≥ 1.027` high). Those cuts were set from the index distribution through Dec 21, not from outcomes.

## 3. Definitions

- **Block index** of a defence before a date: its share of opposing shot attempts blocked, shrunk toward the league share (24.2%) and divided by it. `idx` shrinks with 600 pseudo-attempts, `idx_cal` with 1,200. Teammate blocks are excluded. Full definition: CLA-240 section 4. The range across teams before Dec 27 is 0.895 to 1.103.
- **Labels:** `low_block` `idx < 0.981`; `high_block` `idx ≥ 1.027`; else `mid_block`. **S1** ("leaky low-block"): `idx < 0.981` and shots-allowed index `≥ 1.020`.
- **Game block index** `gidx`: the mean of the two teams' `idx_cal`. Its upper-third cut on 442 games is 1.0121.
- **Same-defence group:** all player legs on one ticket whose players skate for the same team in the same game. They face the same opposing defence. Size `k`.
- **Direction of a leg:** `low` if it wins when few goals or points are scored (player NO, total NO, team-total NO); `high` if it needs goals (player YES, total YES, team-total YES); `none` for moneyline and puck-line legs.
- **Opposed pair:** two legs in one game with different directions, where one is the game total or both belong to the same team.
- **Safer rung:** for a NO leg the higher threshold is safer (3+ points NO is safer than 2+ points NO).

## 4. Evidence

### 4.1 Tracked points NO legs against the mid [V]

Tight quotes, Dec 3–21 and Dec 26, 15 dates.

| Band (ask) | Legs | Hit | Mean ask | Mean mid | Hit minus mid | Brier at mid / model `cal_p` / ask |
|---|---:|---:|---:|---:|---:|---|
| 85c+ | 1,209 | 89.7% | 90.2c | 89.3c | +0.4 ± 1.1 | 0.09117 / 0.09124 / 0.09122 |
| 90c+ | 696 | 92.4% | 92.6c | 91.6c | +0.8 ± 1.1 | 0.07025 / 0.07032 / 0.07027 |

By opposing-defence label:

| Band | Label | Legs | Hit | Mid | Hit minus mid |
|---|---|---:|---:|---:|---:|
| 85c+ | low_block | 422 | 87.7% | 89.4c | −1.7 ± 1.7 |
| 85c+ | mid_block | 443 | 90.1% | 89.5c | +0.5 ± 2.4 |
| 85c+ | high_block | 344 | 91.9% | 89.0c | +2.9 ± 1.1 |
| 85c+ | S1 flagged / not | 300 / 909 | 86.0% / 91.0% | 89.4c / 89.3c | −3.4 ± 2.5 / +1.7 ± 1.5 |
| 90c+ | low_block | 243 | 88.1% | 91.6c | −3.5 ± 2.2 |
| 90c+ | mid_block | 274 | 94.5% | 91.6c | +3.0 ± 1.5 |
| 90c+ | high_block | 179 | 95.0% | 91.8c | +3.2 ± 1.6 |
| 90c+ | S1 flagged / not | 178 / 518 | 86.0% / 94.6% | 91.5c / 91.7c | −5.5 ± 3.5 / +2.9 ± 0.9 |

Read alone, this table looks like a rule. Section 4.2 shows it is not.

### 4.2 The same rules, walk-forward [V]

Each row fits the shift on earlier dates and scores it on later ones. "Shift" is in log-odds.

| Band | Flag | Fold shifts (Dec 10–15, Dec 16–21, Dec 26) | Test legs | Test hit vs mid, by fold | Pooled hit minus mid | Brier: mid → shifted | Change |
|---|---|---|---:|---|---:|---|---:|
| 85c+ | low_block | −0.40, −0.29, −0.26 | 230 | 89.2/89.6, 88.0/89.5, 92.5/89.7 | −0.0 ± 2.4 | 0.0922 → 0.0935 | +0.0013 ± 0.0017 |
| 85c+ | high_block | +0.36, +0.38, +0.26 | 197 | 92.0/88.4, 87.7/89.0, 93.2/90.2 | +1.9 ± 1.7 | 0.0808 → 0.0810 | +0.0003 ± 0.0012 |
| 85c+ | S1 | −0.72, −0.59, −0.45 | 166 | 86.5/89.6, 91.5/89.5, 93.9/89.1 | +0.3 ± 2.6 | 0.0911 → 0.0967 | +0.0056 ± 0.0031 |
| 90c+ | low_block | −0.95, −0.67, −0.56 | 139 | 90.9/91.4, 92.7/91.8, 96.9/92.0 | +1.2 ± 2.4 | 0.0672 → 0.0768 | +0.0096 ± 0.0037 |
| 90c+ | high_block | +0.30, +0.40, +0.25 | 103 | 95.1/91.4, 90.3/92.3, 96.8/92.0 | +2.3 ± 2.8 | 0.0532 → 0.0534 | +0.0001 ± 0.0015 |
| 90c+ | S1 | −1.21, −0.98, −0.76 | 98 | 87.0/91.3, 97.0/91.7, 100/91.4 | +1.4 ± 4.5 | 0.0675 → 0.0865 | +0.0190 ± 0.0094 |

- The low-block and S1 penalties learned on early December were far too large for later dates. Pooled over the test folds, flagged legs hit within 0.3 points of their mid at 85c+ and above it at 90c+. In the first fold they were still slightly under their mid; in the last two they were over it.
- The high-block lean keeps its sign in two of three folds and is 1.1 standard errors from zero out of sample. It is the one lead worth logging (L1, section 10); it is not a rule.
- No shifted version improved the Brier score.

### 4.3 Dependence between legs [V]

Price-adjusted residual correlation, tight quotes, one leg per player per date.

| Pair type | 85c+ pairs | Correlation | 90c+ pairs | Correlation |
|---|---:|---:|---:|---:|
| Teammates, same game (same opposing defence) | 3,149 | **0.130 ± 0.033** | 1,121 | **0.122 ± 0.042** |
| … opposing defence low_block | 1,171 | 0.220 ± 0.096 | 419 | 0.243 ± 0.085 |
| … opposing defence mid_block | 1,168 | 0.096 ± 0.050 | 466 | 0.058 ± 0.067 |
| … opposing defence high_block | 810 | 0.050 ± 0.032 | 236 | 0.037 ± 0.029 |
| Opposite teams, same game | 3,316 | −0.020 ± 0.025 | 1,117 | −0.024 ± 0.028 |
| Different games, same date | 55,315 | −0.003 ± 0.006 | 18,806 | −0.001 ± 0.012 |

- Without the price adjustment the raw figure is 0.116 ± 0.024 at 85c+: two teammates' NO legs both miss 2.4% of the time against 1.2% if independent.
- Dependence looks stronger against low-block defences (0.22 against 0.05; difference 0.17 ± 0.10 at 85c+, 0.21 ± 0.09 at 90c+). The two bands overlap, so this is one test, about two standard errors. Logged as lead L2, not used.

How much a same-defence group is worth, measured directly. A random `k`-leg subset of one group, all legs hit:

| k | Groups (85c+) | Observed all-hit | Product of mean mid | Groups (90c+) | Observed | Product |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 220 | 90.0% | 89.3% | 210 | 92.8% | 91.5% |
| 2 | 215 | 82.1% | 79.7% | 176 | 86.5% | 84.0% |
| 3 | 202 | 75.9% | 71.1% | 129 | 78.4% | 77.1% |
| 4 | 185 | 70.8% | 63.6% | 87 | 78.9% | 70.7% |
| 5 | 151 | 64.2% | 57.1% | 53 | 77.9% | 64.6% |

- Part of the excess is legs beating their own mid (k = 1 row). Removing that, dependence alone adds about 1.4% to survival at k = 2, 4.3% at k = 3 and 7.9% at k = 4 (85c+).
- The first-order formula in rule D2 with ρ = 0.13 gives 1.5%, 4.7% and 9.3% for the same cases, close enough to use.
- In the 203 groups with three or more legs on offer, 125 had no miss, 41 had exactly one and 37 had two or more. At the same miss rate and mean group size, independence would give roughly 103, 74 and 26. Misses come in bunches.

Positive dependence between same-direction legs **raises** a ticket's chance of hitting; it does not lower it. The costs are elsewhere: the market maker's same-game charge (section 4.7), and the whole slate's stake riding on one team's night.

### 4.4 What drives a points NO leg [V]

Same 1,209 legs (85c+, tight), by what happened in the game:

| Shooter's own team goals | 0–1 | 2 | 3 | 4 | 5+ |
|---|---:|---:|---:|---:|---:|
| Legs | 218 | 218 | 262 | 227 | 284 |
| Hit | 100% | 97.7% | 94.7% | 88.5% | 72.2% |

| Game total goals | 0–3 | 4–5 | 6–7 | 8–9 | 10+ |
|---|---:|---:|---:|---:|---:|
| Legs | 149 | 350 | 398 | 157 | 155 |
| Hit | 98.0% | 96.6% | 88.7% | 84.7% | 74.2% |

By the opponent's goals (0–1, 2–3, 4+): 87.1%, 90.8%, 89.9%. Flat.

So a points NO leg is a bet that one team has a quiet night. A team-total NO on the same team, or a game-total NO, wins and loses with it. A leg that needs that team to score works against it.

### 4.5 Rungs and quote width [V]

| Leg | Quote | Ask band | Legs | Hit | Mid | Hit minus mid |
|---|---|---|---:|---:|---:|---:|
| Points 2+ NO | tight | 85–90c | 442 | 86.0% | 86.2c | −0.2 ± 2.2 |
| Points 2+ NO | tight | 90c+ | 507 | 93.1% | 91.4c | +1.7 ± 1.1 |
| Points 3+ NO | tight | 85–90c | 71 | 87.3% | 86.8c | +0.5 ± 4.6 |
| Points 3+ NO | tight | 90c+ | 188 | 90.4% | 92.2c | −1.8 ± 2.1 |
| Points 1+ NO | wider than 5c | 90c+ | 18 | 55.6% | 61.7c (ask 97.2c) | — |
| Points 1+ YES | wider than 5c | 90c+ | 12 | 33.3% | 50.7c (ask 97.9c) | — |
| Points 1+ YES | tight | 85c+ | 1 | — | — | — |

- No rung earns credit beyond its mid. The safer 3+ rung is not safer than its price says.
- Every rung-1 leg at an ask of 85c or more sat on a wide quote and hit like a coin flip. A high ask on an empty book is not a 90% leg (the quote-width trap of CLA-125 **[P]**).
- A tight-quoted NHL YES player floor at 85c+ appeared once in 15 dates. There is no NHL protected star floor to select with this or any other feature.

### 4.6 Tail totals and puck lines by game block index [V]

442 games, Oct 20–Dec 26, both teams with at least 10 prior games. Thirds of `gidx` (cuts 0.9901 and 1.0121).

| Third | Games | Mean total | 8+ goals | 9+ | 10+ | 4 or fewer | Margin 3+ |
|---|---:|---:|---:|---:|---:|---:|---:|
| Low | 147 | 6.38 | 26.5% | 19.0% | 6.1 ± 1.8% | 19.0% | 38.8% |
| Middle | 147 | 6.45 | 27.2% | 17.7% | 7.5 ± 2.2% | 16.3% | 36.7% |
| High | 148 | 6.36 | 27.7% | 22.3% | 12.8 ± 2.1% | 23.0% | 42.6% |

Slope per standard deviation of `gidx` (0.028): mean total −0.06 ± 0.14 goals; 8+ −0.4 ± 2.4 points; 10+ +2.1 ± 1.4 points (+1.8 ± 1.8 after removing the shots-allowed index, with which `gidx` correlates −0.55); margin 3+ +0.7 ± 2.2.

- The block index does not move the mean total, the 8+ rate or the blowout rate.
- One cell stands out: games in the high third reached 10+ goals 12.8% of the time against 6.8% elsewhere (+6.0 ± 2.6, z 2.3). That would put a "NO Over 9.5" leg at 87.2% in those games against 93.2% elsewhere. It is one of about ten contrasts looked at, the continuous slope is z 1.5, November supplies most of it (10 of 72 against 5 of 137; December 7 of 57 against 11 of 119), there is no price control, and its sign is the opposite of the naive story (more blocks, fewer goals). Logged as lead L3, not used.
- Placed legs for scale (through Dec 26, CLA-212 extract): `KXNHLTOTAL` NO 32 legs, 90.6% at a 90.1c ask; `KXNHLTOTAL` YES 32, 96.9% at 88.8c; `KXNHLSPREAD` NO 27, 88.9% at 89.9c; `KXNHLPTS` NO 496, 91.5% at 89.2c; `KXNHLGOAL` NO 178, 92.7% at 91.1c; `KXNHLAST` NO 67, 85.1% at 91.8c.

### 4.7 What the maker charges for same-game legs [P]

- Real fills under 25x posted match the product of asks even with many same-game legs (CLA-175, 21 fills, median error 3.9%).
- The maker's quoted flat same-game charge of 5.7% per added leg (GB-145) equals a pair correlation of 0.32–0.51 at 85–90c legs (CLA-104). The measured value is 0.13.
- So where the charge is applied, a second same-defence leg costs 5.7% of multiplier for 1.4% of survival. Where it is not applied, the second leg is slightly underpriced.

### 4.8 Dabble [V] and [P]

- Graded Dabble NHL legs on disk: 149 shots on goal, 143 assists, 121 points, 35 goals, 3 saves. There is no blocked-shots prop to apply the topic to directly.
- Shots legs that agreed with the block lean hit 60.0% (n 45); those that opposed it hit 64.8% (n 54) (CLA-240) **[P]**. Wrong sign.
- Model-side shots legs in the Dabble probability range (55–85%), Nov 9–Dec 21, 36 dates: 9,411 "less" legs hit 70.2% against a model 71.7%; teammates' pair correlation 0.008 ± 0.004 (77,764 pairs), and 0.006 / 0.015 / 0.002 by opposing label. 8,629 "more" legs hit 69.4% against 68.9%; teammates 0.008 ± 0.004. Opposite teams −0.007 ± 0.004 and −0.002 ± 0.004. **[V]**
- Shots are not shared between teammates; points are (a goal credits up to three players). The same-defence rule therefore applies to points and assists legs, not to shots legs.

### 4.9 Real tickets [V]

The lint stage (section 7) ran on all 64 receipts.

| Slate | Receipts | Staked | With NHL legs | NHL player legs | Largest same-defence group | Tickets flagged |
|---|---:|---:|---:|---:|---:|---:|
| Dec 26 | 36 | $171.68 | 17 ($84.76) | 21 points NO | 1 | 4 structural, 4 log-only S1 |
| Dec 27 | 28 | $80.88 | 18 ($49.18) | 0 | — | 0 |

Dollars riding on one NHL game (sum of stakes of tickets holding any leg in it):

| Slate | Game | Tickets | Dollars | Share of slate stake |
|---|---|---:|---:|---:|
| Dec 26 | UTA at LAK | 10 | $49.91 | 29% |
| Dec 26 | VAN at CGY | 6 | $29.94 | 17% |
| Dec 26 | VGK at SJS | 5 | $24.90 | 15% |
| Dec 27 | OTT at NYI | 14 | $39.30 | 49% |
| Dec 27 | BOS at NJD | 9 | $22.09 | 27% |
| Dec 27 | COL at ANA | 9 | $22.10 | 27% |

Protected Picks was recorded true on 28 of 28 December 27 receipts and on 14 of 36 December 26 receipts.

### 4.10 Ledger of looks in this brief

For the multiple-testing ledger. None is a promotion.

| Family | Statistics computed | Passed a bar? |
|---|---:|---|
| Label and S1 gaps, two bands (4.1) | 12 | No (in-sample only) |
| Walk-forward shifts (4.2) | 6 | No: 0 of 6 improve Brier |
| Dependence by pair type and label, two bands (4.3) | 12 | Same-defence 0.13 confirms three earlier estimates; label split not significant |
| Group survival by k (4.3) | 10 | Descriptive |
| Leg hit by game state (4.4) | 13 | Descriptive |
| Rung and width cells (4.5) | 10 | No rung effect |
| Tail totals: thirds, slopes, contrasts (4.6) | about 35 | One cell at z 2.3, not adjusted; no |
| Shots-leg dependence (4.8) | 7 | Null |

## 5. Rule set `cla335.v1`

Standing orders come first and are not restated as rules: Protected Picks on every Kalshi parlay, `*PROT` on every YES player prop, no NCAAB legs on live tickets, no soccer, tennis or UFC, Dabble at exactly 16 legs, stakes in dollars, live bets only on Blaine's request. The standing order "no player NO ceiling traps" also stands: sections 5.2 to 5.5 say how an NHL player NO leg should be handled wherever the NO-leg gate (BP-87) admits one; they do not re-admit the class.

### 5.1 The topic: opponent block index

- **B1 — No promotion, no demotion.** `opp_block_idx`, `opp_block_idx_cal`, the labels and S1 do not change a leg's probability, rank, rung or inclusion, on Kalshi or Dabble. The leg probability stays the tight mid. Evidence: 4.2 (0 of 6 walk-forward versions improve Brier), CLA-150, CLA-240.
- **B2 — No veto.** `low_block`, `high_block`, S1 and the game-level watch flag are written to the shadow row and never block a leg.
- **B3 — Log every exposure.** Each NHL player leg's opposing-defence index, label and S1 state go into the pre-bet snapshot so the leads in section 10 accumulate forward data.

### 5.2 Inclusion thresholds for an NHL player NO leg

- **I1 — Quote.** `ask − bid ≤ 0.05` and `bid ≥ 0.30` (the empty-book veto of CLA-213 **[P]**). Evidence: 4.5.
- **I2 — Floor on the mid.** For an "85%+" request the mid must be at least 0.85; for "90%+" at least 0.90. The ask averages 0.9c above the mid, and realised hit rates sit on the mid (4.1).
- **I3 — Rung.** Points NO at threshold 2 or higher only. For a NO leg the higher threshold is the safer rung. A safer rung gets no probability credit beyond its mid (4.5).
- **I4 — YES floors.** No NHL YES player floor is selected from this topic. Any YES player prop that appears must be a `*PROT` market, and I1 applies to it.
- **I5 — Pre-game.** The quote time must be before the start time taken from the schedule, not from the pool file (the start-time trap of CLA-303 **[P]**).

### 5.3 Vetoes (lint flags; hard in the shadow lint, proposed for the pre-bet audit)

| Flag | Fires when | Why |
|---|---|---|
| `WIDE_QUOTE` (V1) | any NHL leg with `ask − bid > 0.05` | 4.5: wide-quote legs at 90c+ asks hit 33–56% |
| `RUNG1_NO` (V2) | a player NO leg at threshold 1 | no tight quote exists at 85c+; 20 wide ones hit 55% |
| `YES_PLAYER_NOT_PROT` (V3) | a YES player prop whose leg is not marked protected | standing order |
| `OPPOSED_PAIR_SAME_GAME` (V4) | an opposed pair as defined in section 3 | two totals in opposite directions are a band bet: the joint chance is `p1 + p2 − 1`, always below `p1 × p2`. A leg needing a team's goals against that team's player NO legs: 4.4 |

Not vetoes, by B2: `S1_LEAKY_LOW_BLOCK_LOG`, `HIGH_BLOCK_GAME_WATCH`, block labels.

### 5.4 Independence requirements

- **D1 — Same-defence group.** Group the ticket's NHL player legs by game, team and direction. Legs of the two teams in one game are separate groups and are treated as independent (−0.02 ± 0.03). Legs in different games are independent (−0.003 ± 0.006).
- **D2 — Price the group, do not multiply.** For a group with mids `p_i`, same direction:
  `P(all hit) = Π p_i × (1 + 0.13 × Σ_{i<j} sqrt(o_i × o_j))`, with `o_i = (1 − p_i) / p_i`.
  Use this in the pre-bet audit's chance of a clean ticket. The expected number of misses is still `Σ (1 − p_i)`.
- **D3 — What counts as an independent booster.** A tail-total, team-total or puck-line booster is independent only if no other leg on the ticket is in the same game. In a game that already holds player NO legs, a same-direction total is part of that game's group, not an extra independent leg.
- **D4 — One booster per game per ticket** (`MULTI_BOOSTER_SAME_GAME`), and never an opposed pair (V4).

### 5.5 Exposure caps, in dollars [POLICY: need Blaine's decision]

- **E1 — One player leg per same-defence group per ticket.** This is what the December 26 builder already did (21 legs, largest group 1). A second leg from the same group is allowed only if rule M1 passes. Never three.
- **E2 — Per slate.** Proposed: no more than 25% of the slate's stake on tickets holding legs in any one NHL game, and no more than 15% behind any one same-defence group. On an $80.88 slate that is $20.22 per game and $12.13 per group. Measured: December 26 put 29% on UTA at LAK; December 27 has 49% on OTT at NYI through one leg on 14 tickets.
- **E3 — Capped rung, switch player.** When the safer rung for a player is at its copy cap: do not take the tighter rung on that player. Take, in order, (1) a player in a different game, (2) a player on the other team in the same game, (3) a teammate, only as the second leg of that group and only if M1 passes.
- Copy cap per leg: this brief did not test it; CLA-269 found one copy per wave beat four **[P]**.

### 5.6 Boosters and right-tail legs

- **T1 — Tail totals and puck lines.** `gidx` is not a filter for "NO Over 9.5", "NO Over 8.5", team totals or puck lines (4.6). `HIGH_BLOCK_GAME_WATCH` is logged when a game-total NO leg at 9.5 or higher sits in a game with `gidx ≥ 1.0121`.
- **T2 — Right-tail breakouts.** No YES long shot is promoted because the opponent blocks few shots. Kalshi lists no NHL shots market (series seen: points, goals, assists, totals, team totals, puck line, moneyline, first period, first goal). The mid-band shots lean of CLA-150 failed its forward day (CLA-240) **[P]**.

### 5.7 By product

| Product | What applies |
|---|---|
| Kalshi 100x, 250x, 500x, 1000x | Same rules at every rung. Bigger multiples need more legs; add games (or other sports), not legs in an NHL game already used. E2 binds first on big ladders because ladder tickets share legs |
| Dabble 16-leg slip | DAB1: exactly 16 legs after every swap. DAB2: the block lean does not choose the side of a shots leg. DAB3: shots legs of teammates are independent and need no group cap from this topic. DAB4: at most two points or assists legs per same-defence group, never an opposed pair in one game; if a swap is needed to honour this, take a leg from another game |

### 5.8 Combo multiplier efficiency

- **M1 — Re-quote test for a second same-defence leg.** Quote the ticket with and without the candidate leg. Accept it only if
  `multiple_with / multiple_without ≥ 1 / (p_new × (1 + 0.13 × Σ_j sqrt(o_new × o_j)))`,
  the sum running over the group's existing legs. For a leg at a 0.895 mid joining one teammate at 0.895, the bar is 1.1005; an independent leg at the same price needs 1.1173. If the maker applies the 5.7% same-game charge the ratio offered is about 1.054 and the leg is refused.
- A booster in a game with no other leg needs no dependence credit: its fair ratio is `1 / mid`.
- An opposed pair is never efficient: the product of mids overstates the joint chance, so the multiple is always short of fair.

## 6. Worked examples

### 6.1 December 27 tickets, pre-bet audit (no outcome opened)

NHL legs on today's 28 tickets:

| Leg | Side | Mid | Tickets | Dollars | Game `gidx` |
|---|---|---:|---:|---:|---:|
| New York I wins by over 2.5 | NO | 0.895 | 14 | $39.30 | 0.997 |
| Montreal wins by over 2.5 | NO | 0.845 | 6 | $14.71 | 1.035 |
| Anaheim wins by over 2.5 | NO | 0.865–0.870 | 5 | $12.31 | 1.031 |
| Columbus wins by over 2.5 | NO | 0.885 | 5 | $12.31 | 0.972 |
| Boston wins by over 2.5 | NO | 0.880 | 5 | $12.29 | 0.988 |
| New Jersey over 1.5 goals | YES | 0.895 | 4 | $9.79 | 0.988 |
| Colorado over 1.5 goals | YES | 0.895 | 4 | $9.79 | 1.031 |

Lint result: every ticket has at most one NHL leg per game, no player legs, no wide quotes, no opposed pairs. Zero flags on 28 tickets. B1 says the game index changes nothing. Under the proposed E2 the New York Islanders leg would draw a warning: $39.30 against a $20.22 cap. That is a concentration note, not a view on the leg.

### 6.2 December 26 post-mortem: 21 points NO legs

21 legs on 13 tickets, one per same-defence group, mean mid 0.896. All 21 hit. By opposing label: low_block 7 of 7, mid_block 9 of 9, high_block 5 of 5; S1-flagged 5 of 5. Expected hits at the mids: 18.8. A clean sweep of 21 independent legs at these prices happens about one slate in ten (0.896^21 ≈ 0.10), so the day says nothing for or against any label. On the wider tracked panel it is the second test block in a row where S1-flagged legs beat their mid (4.2).

### 6.3 Pricing a same-defence pair

Two Boston legs against the Islanders were on offer on December 26: Fraser Minten 2+ points NO (mid 0.905) and Casey Mittelstadt 2+ points NO (mid 0.880). The builder put them on different tickets. Had both gone on one ticket:

- Product of mids: 0.905 × 0.880 = 0.796.
- `o` values 0.105 and 0.136; `sqrt(o1 × o2)` = 0.120; dependence factor 1 + 0.13 × 0.120 = 1.0156.
- Group chance (D2): 0.796 × 1.0156 = 0.809.
- M1 bar for adding Mittelstadt second: 1 / (0.880 × 1.0156) = 1.119. An independent leg at 0.880 needs 1.136. With a 5.7% same-game charge the maker would offer about 1.072, below the bar: refuse it and take a leg from another game.
- The Islanders were `low_block` and S1 on that date. Logged, no action (B2). Both legs hit.

### 6.4 A capped rung

Artemi Panarin 3+ points NO (Los Angeles against Utah, mid 0.900) was on one ticket on December 26. Suppose its copy cap is reached and another ceiling slot is open.

- Not allowed: Panarin 2+ points NO. That is the tighter rung on the same player.
- First choice (E3.1): a player in another game, for example Jordan Staal 2+ NO (Carolina against Pittsburgh, 0.885) or Mavrik Bourque 2+ NO (Nashville against Detroit, 0.890).
- Second choice (E3.2): a Utah player in the same game (Anders Lee 2+ NO, 0.895). Opposite teams are independent.
- Last choice (E3.3): a Los Angeles teammate (Brandt Clarke 2+ NO, 0.900), only as the second leg of that group and only if M1 passes.

### 6.5 Opposed pairs

`D26LATE_PROT_500X` ($5.00) held "Over 3.5 goals" YES and "Utah over 3.5" NO in the Utah at Los Angeles game: one leg needs goals, the other needs Utah quiet. It also held the Utah leg on a quote of 79c ask against 64c bid. Lint: `OPPOSED_PAIR_SAME_GAME`, `MULTI_BOOSTER_SAME_GAME` (four NHL legs in that one game), `WIDE_QUOTE`. All four late-evening ladder tickets of December 26 drew the same three flags; the widest quote was 71c against 42c. I did not check whether those legs were already in play when quoted.

The arithmetic of a band, using two real December 26 quotes that sat on different tickets: Vegas at San Jose "Over 5.5" YES at a 0.785 mid and "Over 8.5" NO at 0.755. Both win only if the total is 6, 7 or 8: 0.785 + 0.755 − 1 = 0.540. The product of mids says 0.593. A ticket holding both would be credited 5.3 points of hit chance it does not have.

### 6.6 A tail-total booster in a high-block game

Today's Colorado at Anaheim (`gidx` 1.031) and Dallas at Montreal (1.035) are in the high third. No ticket holds a game-total NO leg in either. If "NO Over 9.5" were added there, the lint would write `HIGH_BLOCK_GAME_WATCH` and nothing else would change (T1).

### 6.7 A Dabble slip

Sixteen legs, five of them NHL: three shots legs and two points legs.

- Shots legs: sides come from the model and the price. The block lean is ignored (DAB2). Two of the three may be teammates (DAB3).
- Points legs: if both are "less" legs on teammates, they form one same-defence group of two, which is the cap (DAB4). A third points or assists leg from that team is replaced by a leg from another game.
- A "more" points leg on a player and a "less" points leg on his linemate in the same game is an opposed pair: replace one.
- After every replacement the slip is counted again: exactly 16.

## 7. Prototype

### 7.1 What ran

`stage_lint.jq` (in `CLA-335_scripts/`) was executed as an inline one-line `jq` program on the as-of team table and all 64 receipts. Output: `shadow_cla335_tickets.jsonl`, 64 rows, 35 with NHL legs. Flag counts: `OPPOSED_PAIR_SAME_GAME` 4, `MULTI_BOOSTER_SAME_GAME` 4, `WIDE_QUOTE` 4, `S1_LEAKY_LOW_BLOCK_LOG` 4, all on December 26; none on December 27.

A first version classed moneyline and puck-line legs as "needs goals" and counted ten opposed pairs on the four late tickets. The version saved and reported here gives those legs direction `none` and counts four, one per ticket.

Real tickets never held two player legs in one same-defence group, so the group-pricing branch was checked on two fixture tickets (`tests/fixture_tickets.jsonl`, built from real December 26 tickers and quotes plus one invented third leg):

| Fixture | Result from the stage | Hand calculation |
|---|---|---|
| `FIXTURE_PAIR`: the two Boston legs of 6.3 | `k` 2, `prod_mid` 0.796, `dep_factor` 1.016, `block_p` 0.809; only the S1 log flag | 0.796, 1.0156, 0.809 |
| `FIXTURE_ALL_FLAGS`: three Boston legs, a rung-1 NO on a 67c-wide quote, an unprotected YES player leg, "NO Over 9.5" and a team-total YES in the Utah at Los Angeles game | Boston group `k` 3: 0.709, 1.047, 0.742; three opposed pairs in that game; nine of the ten flags fire | 0.709, 1.047, 0.742; three pairs |

The tenth flag, `NO_DEF_HISTORY`, is not exercised by any fixture or real ticket. The saved `stage_lint.jq` has the same checksum as the text that was executed (`88328408da778ef943b891e72dd29397`, newlines stripped).

`cla335_lint.py` is a Python port of the same logic. **It has not been run.** Run it against `shadow_cla335_tickets.jsonl` and `tests/out_fixture.jsonl` in a Python session before relying on it.

### 7.2 Logic

```
for each ticket:
    for each NHL leg:
        parse series, game, team, threshold from the ticker (Kalshi LA/NJ/SJ/TB -> LAK/NJD/SJS/TBL)
        mid   = (ask + bid) / 2 ; width = ask - bid
        cls   = player | total | teamtotal | spread | other
        dir   = low if side is NO else high, for player/total/teamtotal ; none otherwise
        gidx  = mean idx_cal of the two teams, as of the ticket's slate date
        if player leg: opp = other team ; label and S1 from the opponent's as-of row (null under 10 games)
    def_blocks = player legs grouped by (game, team, dir)
        prod_mid   = product of mids
        dep_factor = 1 + 0.13 * ((sum sqrt(o))^2 - sum o) / 2        with o = (1 - mid) / mid
        block_p    = prod_mid * dep_factor
    games = legs grouped by game: legs, player legs, boosters, opposed pairs
        opposed pair: dir differs, neither is none, and (one is a total or both share a team)
    flags (in this order):
        DEF_BLOCK_OVER_2, OPPOSED_PAIR_SAME_GAME, BOOSTER_SHARES_GAME_WITH_PLAYER_LEG,
        MULTI_BOOSTER_SAME_GAME, WIDE_QUOTE, RUNG1_NO, YES_PLAYER_NOT_PROT,
        HIGH_BLOCK_GAME_WATCH, S1_LEAKY_LOW_BLOCK_LOG, NO_DEF_HISTORY
    action = "log_only"
```

`(sum sqrt(o))^2 − sum o`, halved, is the sum of `sqrt(o_i × o_j)` over pairs.

Not in the stage: I5 (pre-game check; many December 26 receipt legs carry no start time), E2 (slate dollars; computed in a separate pass, `res_slate_exposure.jsonl`), M1 (needs two live quotes).

## 8. Shadow-output schema `cla335.rules.v1`

One row per ticket.

| Field | Type | Meaning |
|---|---|---|
| `schema`, `rule_set`, `action` | string | `cla335.rules.v1`, `cla335.v1`, always `log_only` |
| `slate_date`, `ticket_tag` | string | from the receipt |
| `stake`, `target_multiple`, `filled_mult`, `n_legs`, `protected_picks` | number, bool | from the receipt; `stake` in dollars |
| `nhl_legs` | int | NHL legs on the ticket |
| `def_blocks[]` | array | `game`, `team`, `opp`, `dir`, `k`, `opp_label`, `s1`, `opp_idx`, `prod_mid`, `dep_factor`, `block_p` |
| `games[]` | array | `game`, `gidx`, `legs`, `player`, `boosters`, `opposed_pairs` |
| `flags[]` | array of string | section 5.3 and 7.2 |
| `legs[]` | array | `t` ticker, `ser`, `side`, `ask`, `bid`, `mid`, `width`, `prot`, `game`, `cls`, `team`, `th`, `dir`, `opp`, `gidx`, `opp_idx`, `opp_sfa`, `opp_label`, `s1` |

Fields to add when this is wired to the placer's pre-bet snapshot (not produced today): `quote_ts`, `start_utc_schedule`, `pre_game`, `copies_on_slate`, `dollars_on_game`, `dollars_on_block`, `requote_ratio`, `m1_bar`.

## 9. Pre-bet audit and post-mortem use

Pre-bet, per ticket:

1. Run the lint on the immutable pre-bet snapshot. Print each flag as a warning line. Nothing blocks until Blaine approves a flag as a gate.
2. For the chance of a clean ticket, replace the product over NHL player legs by the product of `block_p` over same-defence groups (D2).
3. Print dollars per NHL game and per group against the E2 caps once Blaine sets them.
4. Check `protected_picks` is true and every YES player prop is `*PROT`.

Post-mortem, per slate:

1. For each missed NHL player leg, record its group, the group's size on offer, how many legs in that group missed across all tickets, the team's goals, and the opposing label and S1 state.
2. Tag the miss `TEAM_BIG_NIGHT` when the shooter's team scored 5 or more (72% hit rate in that state against 95%+ at 3 or fewer). That is variance of the class, not a selection error.
3. Tag `OPPOSED_PAIR` and `WIDE_QUOTE` misses separately: those are construction errors the lint would have caught.
4. Append the slate's label and S1 gaps to the running table for leads L1–L3. Do not read a single slate (6.2).

## 10. Promotion criteria

Nothing moves to live tickets, Dabble slips or model code without Blaine's yes. Forward tests use only dates after December 26 and are read once, when the pre-set sample is reached.

| Item | Pre-registered claim | Test | Sample needed | Retire when |
|---|---|---|---|---|
| Lint flags V1–V4 as audit warnings | structural, not statistical | lint output matches receipts on 5 straight slates, zero false flags on hand review | 5 slates | a false flag recurs after a fix |
| D2 group pricing | teammates' same-direction points legs correlate at 0.13 | forward residual correlation on tracked pairs, date-clustered, t ≥ 3.0 against zero and within 2 SE of 0.13 | about 10 slate dates with a full board | forward estimate below 0.05 |
| L1 high-block NO lean | NO legs against a `high_block` defence beat their mid | hit minus mid, date-clustered t ≥ 3.0, then 1-contract paper test | about 55–60 slate dates if the true gap is the 1.9 points seen | gap under 1 SE after 30 dates |
| L2 stronger dependence against low-block defences | correlation low minus high > 0 | difference ≥ 3 SE on new dates | about 30 slate dates | difference under 1 SE after 30 dates |
| L3 NO Over 9.5 in high-`gidx` games | hit rate below the mid there | hit minus mid on real Kalshi quotes in flagged games, t ≥ 3.0 | roughly 150 flagged games with a tracked quote | first 60 flagged games within 1 SE of their mid |
| S1 flag | already failing | — | — | retire now as a candidate veto; keep the field for CLA-240 continuity |
| E1–E3 caps | policy | Blaine's decision | — | — |

Every item above is one entry in the multiple-testing ledger; section 4.10 lists the looks already spent.

## 11. What was verified, what was not, and limits

Verified by a run in this session: every table in section 4 except 4.7 and the Dabble real-leg line in 4.8; the lint stage on 64 receipts and two fixture tickets; the worked-example arithmetic (6.3 against the stage output, the rest by hand).

Not verified:

- `cla335_lint.py` has not been executed.
- The M1 re-quote test has never been run against a live quote; research workers may not send RFQs.
- The pre-game rule I5 is specified but not in the stage.
- The ticker parser was exercised only on December 26–27 tickers.

Limits:

- One season, 15 dates of real legs, one forward day (Dec 26). Jackknife errors on 15 dates are themselves noisy.
- The dependence figures come from legs on offer in the tracker, not from legs filled on tickets. Real tickets held at most one leg per group, so no stacked block has ever been graded.
- Group survival compares against the mean mid to the power `k`, an approximation to the product of the individual mids.
- Tail totals have no closing-total control; DraftKings totals on disk cover too few of these games to add one.
- The label cuts were set on the index distribution through December 21, so the first two walk-forward folds use cuts fixed slightly after their test dates. The cuts use no outcomes.
- The E-rule thresholds are proposals. The evidence says same-direction stacking does not lower a ticket's hit chance; the caps are about concentration and the maker's charge.

## 12. Files

All in `research/claude_architect/reports/CLA-335_scripts/`.

| File | Content |
|---|---|
| `README.md` | Run order and the inline programs |
| `stage_lint.jq` | The lint stage body (executed inline) |
| `cla335_lint.py` | Python port, not executed |
| `tickets335.jsonl` | 67 receipt rows, NHL legs with pre-bet fields only (3 undated dry-run rows are skipped by the stage) |
| `td_dec26_27.jsonl` | As-of team rows for the two slate dates |
| `shadow_cla335_tickets.jsonl` | 64 shadow rows, schema `cla335.rules.v1` |
| `tests/fixture_tickets.jsonl`, `tests/out_fixture.jsonl` | Two fixture tickets and the stage output on them |
| `games_tail.jsonl` | 442 games with as-of `gidx`, shots-allowed mean, total and margin |
| `res_rule_replay.json` | Sections 4.1 and 4.2 |
| `res_independence.json`, `res_independence_resid.json` | Section 4.3 (raw and price-adjusted) |
| `res_booster_dependence.json` | Sections 4.4 and 4.5 (rung gaps) |
| `res_tail_totals.json`, `res_tail_slopes.json` | Section 4.6 |
| `res_sog_dependence.json` | Section 4.8 |
| `res_slate_exposure.jsonl`, `res_dec26_postmortem.json` | Sections 4.9, 6.1 and 6.2 |
