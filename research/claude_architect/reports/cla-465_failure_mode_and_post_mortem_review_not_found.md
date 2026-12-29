# CLA-465 — Failure-mode and post-mortem review: "Not found"

Claude Architect, Worker 8. Written 2026-12-27, 10:57–11:35 PM PT. This is research, specification and prototype work only. No bet, order, RFQ or cash-out was placed. No SQLite database was opened. No production code was edited, nothing was committed and nothing was pushed. No result from a game on Dec 27, 2026 or later was opened.

Every number comes from single-line inline `jq` programs. The runner refused `python3`, so the Python in section 8 **has not been executed**. Programs, extracts and output files are in `CLA-465_scripts/` (see its `README.md`).

---

## 1. Verdict

The topic is the "Not found" heading of `research/discovery/2026-12-24_discovery.md`. That heading names no source: the scout "verified no new subreddit or GitHub repo" and "checked no Kaggle page". Three earlier briefs covered the generic tools that heading mentions: CLA-186 (validation, all rejected), CLA-276 (prototype, null outside `*PROT` YES) and CLA-374 (leg rules). This brief does not repeat them.

It reads the topic as a failure mode instead: **what happened on placed tickets when evidence that should exist at bet time or audit time was not found?** That evidence is a leg's ask, bid or fill record, its model probability, a tracker quote before placement, a placement timestamp, the Protected Picks flag, a placer receipt, a settlement record, or a Dabble event id. I tagged every placed leg and ticket on Dec 3–26 (277 tickets, 10,953 legs, 1,648 misses) with each "not found" gap. I then ran two-sided counterfactuals against a random-drop control and checked the audit ledgers against Kalshi's own fill and close rows.

**Short answer:**

1. **Missing evidence does not mark losing legs.** On a walk-forward, class-matched baseline, legs with no recorded ask, fill row, bid, tracker quote or model probability hit as often as their class, or more often (+0.2 to +5.1 pp; section 3). Dropping them rescues exactly as many tickets as dropping the same number of legs at random, in both chronological folds (section 4). **No "not found" leg veto should be promoted to raise hit rates.**
2. **The real failures are in auditing and compliance, and four of them change numbers we report:**
   - **A. Returns are overstated by $74.03.** The CLA-269 audit replay's "$149.01 returned on $661.14" is exactly three cash-out tickets' *max* payouts ($31.91 + $14.00 + $96.44 = $142.35) plus the one settled win ($6.66). Those three tickets were sold on Dec 15 for $68.32. Realized return is **$74.98 (11.3% of stake), not $149.01 (22.5%)**. `settle.jsonl` shows them as `won: true, rev: 0.0`, which hides the sale.
   - **B. 45 of 277 tickets (16%, $215.03 of $661.14 staked) are untracked.** They have no placer row, receipt, leg ask or model probability. They were rebuilt afterwards from `GET /portfolio/fills`. No pre-bet audit could have run on them.
   - **C. Protected Picks was recorded `false` on 26 tickets ($101.66).** All are from Dec 23–26, mostly the Dec 26 W2/W3 waves. Those tickets hold **zero `*PROT` legs and 249 standard YES player props**, which breaks two standing orders at once. A further 203 tickets ($435.32) have no Protected Picks flag recorded at all. The CLA-457 extract folded `false` into "absent" (the jq `//` trap), so its "null on 106" count is wrong.
   - **D. Four tickets placed Dec 25–26 ($16.93) never reached the graded panel**, although every one of their legs is dated Dec 26 or earlier. A fifth fill row ($7.49, `D25W4_45_PROT`) carries no legs at all.
3. **The only measured lever that beats random is still `*PROT` YES under 96c.** It rescued 26 tickets against 8.85 expected at random, all in fold B. Combining it with any "not found" veto adds nothing beyond that.
4. **Time-to-tip at placement** (the discovery note's second paper) is null on 4,994 tracked legs. Legs placed after tip ran −2.8 pp against price (SE 2.2) and legs placed 2–6 h before ran −2.3 pp (SE 1.1). No horizon gate is supported.
5. **Dabble:** the 38 selected legs whose event id was not found hit 26 against 23.5 expected. That is not a failure mode, but the event-cap logic must key those legs by player (CLA-269 already does).

What to implement (research → Blaine review; nothing goes live without his yes):

| ID | Fix | Type | Evidence |
|---|---|---|---|
| F1 | **FOUND gate** before any live order: refuse a ticket unless every leg has an ask, bid, timestamp and model-or-mid probability, and the order request carries `protected_picks: true` | Pre-bet audit | B, C; 26 + 45 tickets |
| F2 | **Protected Picks read-back:** after the fill, read the flag from the order or fill response and write it into the receipt. If it is `false` or missing, alert | Post-bet audit | C |
| F3 | **Cash-out-aware settlement:** a `close` row with `result: sold` overrides `settle.jsonl`. Report realized and max payout separately | Post-mortem ledger | A |
| F4 | **Panel completeness check:** every fill with all legs dated before the seal must appear in the graded panel, or carry a reason code | Post-mortem ledger | D |
| F5 | **Untracked-fill sweep:** each evening, diff `GET /portfolio/fills` against placer receipts and file any untracked fill with `untracked: true` and the unknown fields named | Post-mortem ledger | B |
| — | Not-found leg vetoes (no ask, no tracker quote, no model) | **Rejected** for hit rate | Sections 3–4 |

Standing rules are unchanged. Protected Picks stays on for every Kalshi parlay. `*PROT` stays mandatory on every YES player prop. Dabble slips are exactly 16 legs. A capped safer rung means switching player, not moving to a tighter rung. No NCAAB legs go on live tickets. Stakes are plain dollars.

---

## 2. Data, definitions and method

### 2.1 Sources (all read-only, all graded data from Dec 26 or earlier)

| Source | Rows used | What it supplies |
|---|---:|---|
| `reports/CLA-453_scripts/legs453.jsonl` | 10,953 | Placement quote class (`qc`), fill-row ask and bid, model `mp`/`cp` from the fill row |
| `reports/CLA-457_scripts/legs457.jsonl`, `tk457.jsonl` | 10,953 / 277 | Engine module (`mod`), tier, ticket flags (`PROT_LT96`, `UNIT_DUP`, …), ticket fill fields |
| `research/forward_tracker/log.jsonl` (grep on the 5,521 placed tickers) | 17,944 rows | Tracker ask, bid, model and cal p, `tip`, `logged_at` for each leg, used to find quotes from before placement |
| `data/real_kalshi_combos.jsonl` (fill, accept and close events only) | 377 rows, 348 ids | Cost, contracts, Protected Picks flag, placer, close or cash-out revenue |
| `reports/CLA-456_scripts/settle.jsonl` | 277 matched | Kalshi settlement `won`/`rev` |
| `reports/CLA-269_scripts/shadow_dabble16_replay.jsonl` | 30 built slates | Dabble 16-leg replay with event ids |

Sports in the panel: NBA 6,903 legs, NHL 2,018, NCAAB 1,162, NFL 857, NCAAF 13. There is no soccer, tennis or UFC. A check on ticker date tokens found 0 legs dated Dec 27 or later.

### 2.2 "Not found" flags (exact definitions, per leg unless noted)

| Flag | Definition | Legs (tickets) |
|---|---|---:|
| `NF_ASK` | no ask in the audit row **and** none in the fill row (`a == null`) | 1,472 (45) |
| `NF_FILLROW` | no placement fill row holds this leg (`qc == "NO_FILL_ROW"`) | 1,347 (39) |
| `NF_BID` | an ask was found but no bid above 0 (`qc == "NO_BID"`) | 450 (15) |
| `NF_QUOTE` | any of the three above | 1,797 (54) |
| `NF_TRK` | no tracker row with `logged_at` before the ticket's placement time (`tpre == 0`) | 6,026 (199) |
| `NF_MOD` | no booster-engine module covers the leg class (`mod == "none"`) | 1,655 (203) |
| `NF_ANYMODEL` | no model p in the fill row, no cal p in the fill row, and no tracker cal p before placement | 2,016 (88) |
| `NF_TS` | the ticket has no placement timestamp | 181 (4) |
| `NF_PP` (ticket) | Protected Picks flag not recorded as `true` in any fill row | see §5.3 |
| Untracked (ticket) | every leg is `NF_ASK` (`np == 0`); the ledger note reads "no placer jsonl row or receipt found" | 45 tickets |

Price for scoring (`px`) is the placement ask. If that is missing, it is the last tracker ask before placement. 9,764 legs have one.

### 2.3 Method

- **Leg calibration (pass 1):** hit rate minus `px`, standard errors clustered by date (sandwich: the square root of the sum of squared per-date residual sums times D/(D−1), divided by n), and the Brier score against `px`.
- **Walk-forward class baseline (pass 2):** each flagged leg on date *d* is compared with the hit rate of unflagged legs of the same sport × class on dates before *d*, provided at least 30 such legs exist. Only data from before the leg's date are used.
- **Ticket counterfactual (pass 3):** drop every leg carrying the rule's flags. A ticket is **rescued** if it had at least one miss and every miss was dropped. **Passed winners** are the hits dropped. The **random-drop control** is the expected number rescued if the same number of legs *k* were dropped uniformly at random from each ticket: ∏_{i<m} (k−i)/(n−i) for m misses in n legs. Folds are chronological: A = Dec 3–17 (133 tickets), B = Dec 18–26 (144 tickets).
- **Ticket fill calibration (pass 4):** the implied ticket probability is the fill's YES price, `cost / contracts` (fees excluded). It is compared with clean tickets.
- **Horizon (pass 5):** hours from placement to the tracker's `tip`, for the 4,994 legs that have both in PT format.

---

## 3. Leg-level results: missing evidence is not a loss signal

### 3.1 Calibration against price (pass 1, `p1_flag_cells.json`)

| Flag | On: n | Hit | n priced | Price | Gap (pp) | SE | Brier | Off: hit | Off gap (pp) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| All legs | 10,953 | 0.850 | 9,764 | 0.878 | −2.3 | 0.5 | 0.1188 | — | — |
| `NF_ASK` | 1,472 | 0.814 | 283 | 0.868 | −0.6 | 1.7 | 0.1218 | 0.855 | −2.3 |
| `NF_FILLROW` | 1,347 | 0.804 | 521 | 0.879 | −1.9 | 2.3 | 0.1187 | 0.856 | −2.3 |
| `NF_BID` | 450 | 0.878 | 87 | 0.874 | −0.1 | 2.4 | 0.1093 | 0.848 | −2.3 |
| `NF_TRK` | 6,026 | 0.848 | 4,837 | 0.888 | −2.8 | 0.9 | 0.1163 | 0.851 | −1.7 |
| `NF_MOD` | 1,655 | 0.789 | 1,302 | 0.853 | −3.0 | 2.5 | 0.1351 | 0.860 | −2.1 |
| `NF_ANYMODEL` | 2,016 | 0.822 | 827 | 0.869 | −1.9 | 2.0 | 0.1185 | 0.856 | −2.3 |
| `NF_TS` | 181 | 0.823 | 176 | 0.893 | −6.9 | — (1 date) | 0.1400 | 0.850 | −2.2 |

The raw hit rates of `NF_ASK` and `NF_MOD` legs are low (81.4% and 78.9%), but that is mix, not miscalibration. `NF_ASK` legs are 121 moneyline YES and 351 standard YES props among others. `NF_MOD` legs are cheaper on average (85.3c). Where a price exists, every flag's gap to price is within about one SE of the off-flag gap. The one exception, `NF_TS`, is four tickets whose priced legs all fall on a single date, so it has no clustered SE.

### 3.2 Walk-forward class baseline (pass 2, `p2_asof_class_ref.json`)

| Flag | Scored legs | Observed hits | Expected (as-of class) | O − E (pp) | SE (date-clustered) | Dates |
|---|---:|---:|---:|---:|---:|---:|
| `NF_ASK` | 944 | 814 | 777.9 | **+3.8** | 2.4 | 11 |
| `NF_FILLROW` | 804 | 690 | 662.0 | +3.5 | 2.5 | 9 |
| `NF_BID` | 425 | 373 | 351.3 | +5.1 | 3.6 | 5 |
| `NF_TRK` | 1,923 | 1,706 | 1,619.2 | +4.5 | 1.3 | 15 |
| `NF_ANYMODEL` | 1,255 | 1,072 | 1,038.4 | +2.7 | 2.4 | 12 |
| `NF_TS` | 161 | 136 | 135.6 | +0.2 | — | 1 |
| `NF_MOD` | 0 | — | — | — | — | — |

`NF_MOD` cannot be scored this way because "no module" is a property of the class itself: no unflagged leg shares its sport × class.

By class, `NF_ASK` legs beat their as-of class rate in six of eight classes: `*PROT` YES 175 vs 164.7, standard YES 158 vs 148.1, ceiling NO 343 vs 328.2. The exception is alternate spread NO, 41 vs 45.9 on 50 legs. The `NF_TRK` excess of +4.5 pp (SE 1.3) is partly a price effect. The tracker logs only NBA points, rebounds, assists and threes, NHL points, and NCAAB game lines. Untracked series (NBA and NHL game lines, NFL legs, `*PROT` series and others) have a higher mean price (88.8c vs 86.8c), and the class baseline is built mostly on the tracked series. It is not evidence that untracked legs are better. It is evidence that they are not worse.

**Conclusion for leg selection:** "no evidence found" is an audit defect, not a predictor of misses. A veto on it would throw away passed winners at the base rate.

---

## 4. Ticket-level two-sided counterfactuals (pass 3, `p3_ticket_cf.json`)

Base: 277 tickets, 10,953 legs, 1,648 misses (miss share 0.150), 20 tickets at one miss or fewer, 4 clean.

| Rule (drop legs with …) | Tickets hit | Legs dropped | Misses dropped | Passed winners dropped | Miss share of dropped | Rescued | Random control | ≤1 miss after |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `NF_ASK` | 45 | 1,472 | 274 | 1,198 | 0.186 | 42 | 42.00 | 59 |
| `NF_FILLROW` | 39 | 1,347 | 264 | 1,083 | 0.196 | 39 | 39.00 | 57 |
| `NF_BID` | 15 | 450 | 55 | 395 | 0.122 | 9 | 9.19 | 28 |
| `NF_QUOTE` | 54 | 1,797 | 319 | 1,478 | 0.178 | 48 | 48.19 | 65 |
| `NF_TRK` | 199 | 6,026 | 914 | 5,112 | 0.152 | 90 | 83.54 | 124 |
| `NF_MOD` | 203 | 1,655 | 349 | 1,306 | 0.211 | 20 | 18.35 | 44 |
| `NF_ANYMODEL` | 88 | 2,016 | 359 | 1,657 | 0.178 | 43 | 42.40 | 71 |
| **`PROT_LT96`** (reference) | 85 | 1,877 | 337 | 1,540 | 0.180 | **26** | **8.85** | 46 |
| `NF_QUOTE` + `PROT_LT96` | 133 | 3,530 | 629 | 2,901 | 0.178 | 73 | 56.02 | 90 |
| `NF_ANYMODEL` + `PROT_LT96` | 159 | 3,708 | 657 | 3,051 | 0.177 | 67 | 50.04 | 95 |
| `UNIT_DUP` + `PROT_LT96` | 136 | 2,576 | 458 | 2,118 | 0.178 | 27 | 9.94 | 54 |

Read this carefully:

- **`NF_ASK` and `NF_FILLROW` "rescue" 42 and 39 tickets, and the random control predicts exactly the same.** The legs come as whole tickets: all 45 `NF_ASK` tickets are fully unpriced. Dropping the legs deletes the ticket. This is the same as *not placing* the untracked tickets, which is fix F1, not a leg rule.
- **`NF_TRK`, `NF_MOD` and `NF_ANYMODEL` are null** (90 vs 83.5, 20 vs 18.4, 43 vs 42.4). The passed-winner cost is large: `NF_TRK` drops 5,112 hits to remove 914 misses.
- **`PROT_LT96` is the only rule above random** (26 vs 8.85, about 2.9 times). Every combined rule's excess over random is that rule's excess: 73 − 56.0 = 17.0 and 67 − 50.0 = 17.0, against 26 − 8.85 = 17.2.

Fold check (A = Dec 3–17, B = Dec 18–26):

| Rule | A: rescued / random | B: rescued / random |
|---|---:|---:|
| `NF_QUOTE` | 15 / 15.19 | 33 / 33.00 |
| `NF_TRK` | 17 / 19.42 | 73 / 64.11 |
| `NF_MOD` | 10 / 9.85 | 10 / 8.50 |
| `NF_ANYMODEL` | 15 / 14.45 | 28 / 27.95 |
| `PROT_LT96` | 0 / 0 (no such legs) | 26 / 8.85 |

`NF_TRK` in fold B (73 vs 64.1) is the largest "not found" gap. The fold-A sign is the opposite, so it does not replicate. The multiple-testing ledger counts 33 rule × fold cells, so this is noise.

---

## 5. The failures that are real: audit and compliance

### 5.1 Failure A — cash-outs are booked at max payout (−$74.03 of reported return)

| Ticket (tag) | Date | Legs | Games | Stake | Max payout | Realized (sold) | Forfeited by cashing out |
|---|---|---:|---:|---:|---:|---:|---:|
| `U15_W2OOXWOEE` | Dec 15 | 38 | 1 | $4.68 | $96.44 | $36.48 | $59.96 |
| `U15_352PKOKQD` | Dec 15 | 22 | 2 | $1.00 | $14.00 | $12.16 | $1.84 |
| `U15_EF3OT736F` | Dec 15 | 28 | 3 | $1.50 | $31.91 | $19.68 | $12.23 |
| **Total** | | | | **$7.18** | **$142.35** | **$68.32** | **$74.03** |

- `settle.jsonl` marks all three `won: true, rev: 0.0`. Revenue is 0 because the position had been sold, and the sale appears only as an `event: "close", result: "sold"` row in `data/real_kalshi_combos.jsonl`.
- The CLA-269 audit replay's "$149.01 returned" equals $142.35 + $6.66 to the cent, so it booked max payout. Realized return over the panel is **$74.98 on $661.14 (11.3%)**. Later post-mortems that quote $149.01 (CLA-269 and anything citing it) overstate return by a factor of two.
- **Two-sided reading.** All legs of all three tickets eventually hit. Holding to settlement would have paid $74.03 more. That is one slate and three tickets, so it is no evidence for or against cash-out as a policy. Live auto-cash-out stays locked OFF. These were manual sales on untracked fills, recorded by the Dec 15 Results & Grading check.

### 5.2 Failure B — untracked tickets (no placer row, receipt, ask or model)

| | Tracked | Untracked |
|---|---:|---:|
| Tickets | 232 | 45 |
| Stake | $446.11 | $215.03 |
| Legs per ticket (mean) | 40.9 | 32.7 |
| Games per ticket (mean) | 11.2 | 8.9 |
| Legs per game | 5.1 | 5.7 |
| Misses per ticket (mean) | 5.92 | 6.09 |
| Clean tickets | 1 | 3 (all cashed out, §5.1) |
| ≤ 1 miss | 14 | 6 |
| Realized return | $6.66 | $68.32 |
| Tickets with a fill price (`cost/contracts`) | 153 | 14 |
| Sum of fill-implied P(win) on those | 3.199 | 0.617 |
| Clean among those | 1 | 3 |
| Median fill-implied multiple | 163.9x | 66.7x |
| Tag families | placer waves (`D21_…`, `D26W3_…`) | `U_…`, `U14–U17_…`, `untracked_2026122x_…`, `blaine_manual_2026122x_…`, `J7A2Q2TVG`, `Q5COT2EIU`, `D23N_100` |

- These tickets were rebuilt afterwards from `GET /portfolio/fills` and the public combo legs. Per the ledger note, "placement-time asks and model probabilities were not recorded". **No pre-bet audit, `*PROT` check, NCAAB exclusion check or duplicate check could have run on 16% of tickets and 33% of stake.**
- Untracked tickets did *not* lose more. Misses per ticket were 6.09 against 5.92, and the clean count was 3 against 1. The three clean ones are deep same-game stacks (22–38 legs on 1–3 games) from one Dec 15 slate, so they are one correlated event, not three. Taken alone, 3 wins against 0.617 expected gives a Poisson tail of about 0.025. Clustered by slate, it is a single draw. **Hypothesis for Maya (H-465-1, not a rule):** few-game, near-certain deep stacks (fill price ≥ 0.04, at most 3 games) win more than the fill price implies. This needs more slates. It overlaps CLA-456's finding that short tickets win.

### 5.3 Failure C — Protected Picks recorded `false`, or not recorded

Fill-row Protected Picks status per panel ticket (`p6_pp_status.json`):

| Status | Tickets | Stake |
|---|---:|---:|
| `true` | 45 | $120.92 |
| **`false`** | **26** | **$101.66** |
| Not recorded (fill row exists, no flag) | 203 | $435.32 |
| No fill row | 3 | $3.24 |

Dec 23–26 detail (the only dates where the flag is ever recorded):

| Status | Tickets | Legs | `*PROT` share of legs | Standard YES props | Misses | Expected misses (priced) | Clean | ≤ 1 miss | Stake |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `true` | 45 | 2,239 | 0.580 | 75 | 261 | 207.0 (44 tickets) | 0 | 5 | $120.92 |
| **`false`** | **26** | 803 | **0.000** | **249** | 123 | 117.2 | 0 | 1 | $101.66 |
| Not recorded | 20 | 709 | 0.464 | 54 | 158 | 53.3 (9 priced) | 0 | 1 | $103.70 |

- The 26 `false` tickets (tags `D26W2_80_250X`, `D26W3_80_MAX`, `D26W2B_F80_17X`, `D26_COS089_20`, `D26_80_100X`, `D26W3_85_MAX`, …) break **both** standing orders: Protected Picks on every parlay, and `*PROT` on every YES player prop. They carried 249 standard YES props and no `*PROT` legs at all.
- On hit rate, those tickets ran close to their asks (123 misses against 117.2 expected). The protected-floor drag (CLA-452: `PROT_LT96` accounts for 58% of the drag) shows up instead on the `true` tickets: 254 against 207.0 on the 44 priced ones. The compliance breach is still a breach. Protected Picks is the protection against a scratched player turning a leg into a loss. That case cannot be measured here because the panel carries no DNP field.
- **Ledger trap:** `tk457.jsonl` (CLA-457 pass 2) maps `false` to `"absent"`, because jq `//` treats `false` as missing. CLA-457's "Protected Picks null on 106, absent on 124" should read: 26 `false`, 203 not recorded, 3 no fill row (45 or 47 `true` depending on the join).

### 5.4 Failure D — fills that never reached the graded panel

Of 307 fill ids dated on or before Dec 26, 271 are in the panel. Of the 36 missing, 28 are from before Dec 3 (outside the panel window, as designed), 3 carry sealed legs (`BOWL20_ML`, `BOWL20_SPREAD80` and `D26LATE_BIG_PROT_5`, with legs dated Dec 27 or later; correctly ungraded), and 5 are defects:

| Tag | Placed (PT) | Legs | Leg date tokens | Stake |
|---|---|---:|---|---:|
| `D25W4_45` | Dec 25, 4:40 PM | 45 | 26DEC25 | $2.33 |
| `D25W5_90PLUS` | Dec 25, 5:06 PM | 50 | 26DEC25 | $4.68 |
| `D26_COS089_10` | Dec 26, 9:17 AM | 10 | 26DEC26 | $5.00 |
| `D26_80_250X` | Dec 26, 9:19 AM | 27 | 26DEC26 | $4.93 |
| `D25W4_45_PROT` (two `accept_fill` rows) | Dec 25, 4:52 PM | **0 legs recorded** | — | $7.49 |

That is $24.43 of stake with no grade in any post-mortem panel. Every December post-mortem built on `audit_legs_replay.jsonl` (CLA-450 through CLA-457) inherits the gap.

### 5.5 Failure E — no placement time (181 legs), and placement after tip

- Four tickets (181 legs: the three `D26LIVE_PROT_*` waves and the untracked `J7A2Q2TVG`) have no placement timestamp, so their pregame or live phase cannot be checked from the ledger. Another 85 legs carry a non-ISO `… PT` timestamp.
- Among the 4,994 legs where the tracker gives a tip time, **390 legs on 43 tickets were placed after tip**. The standing order prefers pregame tickets. These legs are 8% of the measurable subset. The true live share is unknown for the 54% of legs with no tracker row.

---

## 6. Time-to-tip calibration (the discovery note's horizon paper), pass 5

| Placement to tip | Legs | Tickets | Dates | Hit | Price | Gap (pp) | SE | Brier |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 6 h or more | 510 | 71 | 7 | 0.824 | 0.847 | −2.3 | 5.0 | 0.1520 |
| 2–6 h | 1,954 | 169 | 14 | 0.838 | 0.862 | −2.3 | 1.1 | 0.1284 |
| 30 min–2 h | 1,618 | 141 | 13 | 0.855 | 0.867 | −1.2 | 1.4 | 0.1146 |
| 0–30 min | 522 | 59 | 12 | 0.893 | 0.890 | +0.3 | 2.3 | 0.0947 |
| After tip (live) | 390 | 43 | 8 | 0.869 | 0.898 | −2.8 | 2.2 | 0.1130 |

There is no monotone horizon effect, and every cell is within about 2 SE of the panel's −2.3 pp. This agrees with CLA-185 and CLA-187. The arXiv result (calibration changes in the last 10 minutes before expiry) concerns contract expiry, not tip, and moneylines, not props, so this panel cannot test it. **No horizon gate.**

---

## 7. Dabble 16-leg check

From the CLA-269 replay (30 built slates, every slip exactly 16 legs):

| Legs | n | Hits | Expected |
|---|---:|---:|---:|
| Event id found | 442 | 305 | 298.6 |
| Event id **not found** | 38 | 26 | 23.5 |

Three slates had missing ids: Nov 3 (11 of 23 candidates), Nov 10 (25 of 39) and Nov 11 (42 of 42). Legs with a missing id were not worse. The only risk is mechanical. If an empty id is keyed as one pseudo-event, the per-event cap blocks the slate. The rule is to key a missing event by player, as CLA-269 stage 5 does. One audit note: Dec 9 was blocked as `fewer_than_16_candidates` with exactly 16 candidates, which suggests the event or player cap removed one. That is worth one line in the slate log, but it is not a hit-rate issue.

---

## 8. Specification

### 8.1 F1 — FOUND gate (pre-bet; would run inside the pre-placement audit, *not* implemented)

Per leg, all must hold. Each failure emits a reason code:

| Code | Condition | Action |
|---|---|---|
| `NF_ASK` | `side_ask` is null, or outside 0.01–0.99, in the pre-bet snapshot | BLOCK the ticket |
| `NF_BID` | `side_bid` is null or 0 | BLOCK if the leg is `*PROT` YES or a standard YES prop. Otherwise WARN (game lines often show a one-sided book) |
| `NF_TS` | the snapshot has no ISO-8601 timestamp with an offset | BLOCK |
| `NF_PHASE` | `tip_utc` unknown, or `now ≥ tip_utc` while the ticket is labelled pregame | BLOCK |
| `NF_PROB` | neither a model p nor a mid is available | BLOCK (`p_leg = min(model, mid)` per CLA-184/374 needs one) |
| `NF_PROT` | a YES player prop whose series does not end in `PROT` | BLOCK (standing order) |

Per ticket:

| Code | Condition | Action |
|---|---|---|
| `NF_PP_REQ` | the order body lacks `protected_picks: true` | BLOCK |
| `NF_RECEIPT` | no immutable pre-bet snapshot file was written before the order call | BLOCK |

Pseudocode (unexecuted Python; the field names follow `fast_parlay_placer.py` pool legs and are not checked against current code):

```python
from datetime import datetime, timezone

BLOCK, WARN = "BLOCK", "WARN"

def found_gate(ticket, legs, now_utc=None):
    """Return (verdict, reasons). verdict is PASS unless a BLOCK reason exists."""
    now_utc = now_utc or datetime.now(timezone.utc)
    reasons = []
    for lg in legs:
        t = lg.get("ticker", "")
        series = t.split("-")[0]
        is_yes_prop = lg.get("side", "yes") == "yes" and lg.get("kind") == "player_prop"
        ask, bid = lg.get("side_ask"), lg.get("side_bid")
        if ask is None or not (0.01 <= ask <= 0.99):
            reasons.append((BLOCK, "NF_ASK", t))
        if not bid:
            sev = BLOCK if is_yes_prop else WARN
            reasons.append((sev, "NF_BID", t))
        ts = lg.get("snapshot_ts")
        try:
            ts_ok = ts is not None and datetime.fromisoformat(ts).tzinfo is not None
        except ValueError:
            ts_ok = False
        if not ts_ok:
            reasons.append((BLOCK, "NF_TS", t))
        tip = lg.get("tip_utc")
        if tip is None:
            reasons.append((BLOCK, "NF_PHASE", t))
        elif ticket.get("phase", "pregame") == "pregame" and now_utc >= datetime.fromisoformat(tip):
            reasons.append((BLOCK, "NF_PHASE", t))
        mid = (ask + bid) / 2 if (ask and bid) else None
        if lg.get("model_p") is None and mid is None:
            reasons.append((BLOCK, "NF_PROB", t))
        if is_yes_prop and not series.endswith("PROT"):
            reasons.append((BLOCK, "NF_PROT", t))
    if ticket.get("order_body", {}).get("protected_picks") is not True:
        reasons.append((BLOCK, "NF_PP_REQ", ticket.get("label")))
    if not ticket.get("prebet_snapshot_path"):
        reasons.append((BLOCK, "NF_RECEIPT", ticket.get("label")))
    verdict = BLOCK if any(r[0] == BLOCK for r in reasons) else ("WARN" if reasons else "PASS")
    return verdict, reasons
```

### 8.2 F2 — Protected Picks read-back (post-bet)

After each fill, read the flag from the order or fill response and write `protected_picks_readback` as `true`, `false` or `"missing"` into the receipt and into the `combo_fill` row. Store the literal value, and never coalesce `false` to missing (the jq `//` trap). If it is not `true`, write `alerts/pp_readback_<label>.json`. Do not send any external message unless Blaine asks.

### 8.3 F3 — cash-out-aware settlement (post-mortem ledger)

```
realized_return(ticket) =
    close.revenue                  if a close row with result == "sold" exists for ticket
    settle.rev                     otherwise
max_payout(ticket) = contracts     (always reported separately)
won_flag_for_hit_rate = (graded misses == 0)   # leg grading, independent of cash-out
```

Golden values on this panel: realized $74.98, max payout of winners $149.01, stake $661.14.

### 8.4 F4 / F5 — completeness and untracked-fill sweeps

```
for fill in fills(slate_date <= seal_date - 1):
    if fill.id not in graded_panel:
        reason = "SEALED_LEGS" if any(leg_date >= seal_date) else
                 "NO_LEGS_RECORDED" if not fill.legs else
                 "MISSING_GRADE"
        emit(fill.id, reason)
for f in GET /portfolio/fills (read-only):
    if f.order_id not in placer_receipts: emit_untracked(f)   # fields unknown: ask, model_p, pp
```

### 8.5 Shadow-output schema (`cla465.found_audit.v1`, one JSON line per ticket)

```json
{
  "schema": "cla465.found_audit.v1",
  "ticket_id": "S2026…", "label": "D28_…", "slate_date": "2026-12-28",
  "placed_ts": "2026-12-28T10:05:00-08:00",
  "verdict": "PASS|WARN|BLOCK",
  "reasons": [{"sev": "BLOCK", "code": "NF_ASK", "ticker": "KX…"}],
  "n_legs": 18, "n_legs_nf": {"NF_ASK": 0, "NF_BID": 1, "NF_TS": 0, "NF_PHASE": 0, "NF_PROB": 0, "NF_PROT": 0},
  "pp_requested": true, "pp_readback": "true|false|missing",
  "receipt_path": "data/real_bets/2026-12-28_D28.json",
  "tracked": true,
  "settlement": {"realized_return": null, "max_payout": null, "closed_by_sale": false},
  "in_graded_panel": null, "panel_reason": null
}
```

### 8.6 Promotion criteria

These are audit and compliance gates. They change which tickets *exist* and how returns are *booked*, not which legs win, so the t ≥ 3.0 hit-rate bar does not apply to them. Promotion still needs Blaine's explicit yes. Before asking:

1. **Shadow replay:** run F1 over the Dec 3–26 receipts. It must BLOCK all 45 untracked tickets, all 26 `pp = false` tickets, and the four no-timestamp tickets (181 legs). It must PASS at least 90% of tickets whose receipts are complete. A higher block rate means a field-name fault, like the CLA-099 loader alias, not a real gap.
2. **Seven forward slates in shadow** (no blocking): count reason codes. Any `NF_PP_REQ` or `NF_PROT` hit on a ticket that was then placed is a compliance incident to report to Blaine.
3. **F3 golden test:** realized $74.98, max $149.01, on this panel.
4. **F4:** zero `MISSING_GRADE` rows older than 36 hours.

No "not found" leg veto is proposed. If one is ever retried, it must beat the random-drop control at t ≥ 3.0 on forward tickets. Here every one sat at 0.9 to 1.1 times random.

---

## 9. Multiple-testing ledger (this brief)

| Family | Versions tested | Result |
|---|---:|---|
| Leg flags vs price (pass 1) | 9 | 0 below off-flag at 2 SE (`NF_TS` has 1 date) |
| Walk-forward class baseline (pass 2) | 7 | 0 negative; `NF_TRK` +4.5 (SE 1.3) is a price-mix effect |
| Ticket counterfactual rules × folds (pass 3) | 11 × 3 = 33 | Only `PROT_LT96` above random (known since CLA-276/452) |
| Horizon bins (pass 5) | 5 | Null |
| Dabble event-id split | 1 | Null |
| Ticket fill calibration, tracked vs untracked | 1 | 3 vs 0.617 on one slate; logged as H-465-1 only |
| **Total** | **56** | **0 new promotions** |

Holdout: no Dec 27+ result was opened. `BOWL20_*` and `D26LATE_BIG_PROT_5` were left ungraded on purpose.

---

## 10. Maya's red-team notes on this report

- **The random-drop control assumes exchangeable legs within a ticket.** Flagged legs cluster on a few tickets, which inflates `affected` but not `rescued − random`, so the null holds.
- **`NF_TRK` is only partly measurable.** The tracker covers only the series it logs (NBA points, rebounds, assists and threes; NHL points; NCAAB moneyline, spread and total). "Not found in tracker" is largely "series not tracked", which is why it confounds with class and price.
- **The fill-implied P(win) includes Kalshi's combo markup** (CLA-452: about 0.49 of fair). The untracked 3-of-0.617 contrast is therefore *more* surprising at fair, but it is still one slate.
- **The Protected Picks `false` rows could be a recording artifact** (a placer writing a default). Fix F2 settles this by reading the flag back from Kalshi's response instead of the request.
- **Line numbers and field names** for `fast_parlay_placer.py` and the pre-placement audit were **not** re-read for this brief. Section 8 is a spec against the receipt schema, not a patch.

---

## 11. Files

`research/claude_architect/reports/CLA-465_scripts/`:

| File | Content |
|---|---|
| `README.md` | Every program as run, plus check values |
| `placed_tickers.txt` | 5,521 unique placed tickers (grep keys) |
| `trk_rows.jsonl` | 17,944 tracker rows for placed tickers (quotes, model, tip; no results) |
| `legs465.jsonl`, `legs465b.jsonl` | 10,953 placed legs with every not-found field and as-of tracker quote |
| `horizon465.jsonl` | 4,994 legs with hours from placement to tip |
| `fills465.jsonl`, `fillmeta465.jsonl` | Fill and close rows per ticket id |
| `tickets465.jsonl` | 277 tickets with fill price, close and settle fields |
| `p1_flag_cells.json` … `p6_pp_status.json` | Pass outputs quoted above |
| `multiple_testing_ledger.jsonl` | Section 9 |
