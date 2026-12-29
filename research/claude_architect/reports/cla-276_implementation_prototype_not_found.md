# CLA-276 — Implementation prototype: "Not found" (discovery note of 2026-12-24)

Claude Architect, Worker 6. Written 2026-12-27, 09:33–10:00 AM PT. Research, specification and prototype only: no bets, no RFQs, no database opened, no production code edited, nothing committed.

## 1. Verdict

The topic is the "Not found" heading of `research/discovery/2026-12-24_discovery.md`. That section names no feature. It says the scout saw only generic tools (MAPIE, crepes, Kelly calculators). The validation brief for the same heading, CLA-186, tested the methods those tools implement and rejected all of them. It left one item for a shadow log: a "class certificate" flag, which marks 90–95c legs in a leg class that has no clean track record yet.

This brief builds that item as a working pipeline, runs it, and scores it on data CLA-186 did not have.

**The pipeline works and reproduces CLA-186 to the leg. The flag it computes should not be promoted.** Outside one leg class it carries no information, and under the exact definition CLA-186 registered it is slightly worse than taking the highest-priced legs.

| Question | Answer | Evidence |
|---|---|---|
| Does the prototype reproduce CLA-186? | Yes, exactly | Placed legs: 1,644 kept, 1,547 hits (94.10%), +7.0 legs at equal count. Tracked legs: 4,950 kept at 94.26%. Venn-Abers pair at mid 0.965 on Dec 10: 0.963964 and 0.966216 |
| Does the flag, as CLA-186 specified it (class split by sport, date-clustered bound), beat highest-price selection? | No | Placed: −4.0 legs in 1,224 (SE 5.6). Tracked: −5.5 legs in 4,950 (SE 6.4) |
| Do flagged legs miss more than their price says? | Only `*PROT` YES legs | Placed, non-`*PROT` flagged legs: 91.5% against a 92.0c ask. Tracked flagged legs: 92.7% against a 92.0c mid (above it) |
| Unseen day (Dec 26 placed legs, 393 legs) | Same split | Flagged `*PROT` YES: 57 of 65 (87.7% at 92.0c). Flagged other classes: 45 of 46 (97.8% at 91.6c) |
| Does a 2-point probability haircut on flagged legs improve the Brier score? | No | Placed −0.00011 (SE 0.00018); tracked +0.00009 (SE 0.00005, worse) |
| Does dropping flagged legs change a 16-leg slate? | No | 189 of 192 hits with or without the flag, 12 slates |
| Kelly calculator on December tickets | Still a veto, not a sizing tool | 253 tickets, $468.06 staked, 2 wins against 7.98 expected at the product of asks |

What survives is narrower than the flag and is already known from CLA-178, CLA-210 and CLA-269: **protected YES floors (`*PROT`) priced under 96c hit well below their ask.** This brief adds one new date to that evidence and a walk-forward calibration test:

| `*PROT` YES ask | Legs (7 dates) | Hits | Hit rate | Mean ask | Dec 26 alone |
|---|---:|---:|---:|---:|---|
| 85–89c | 209 | 175 | 83.7% | 87.0c | not split out (all asks under 90c: 75 of 94) |
| 90–94c | 263 | 223 | 84.8% | 92.1c | 57 of 65 |
| 95c | 28 | 25 | 89.3% | 95.0c | 9 of 11 |
| 96c and up | 89 | 89 | 100% | 97.5c | 40 of 40 |

Recommendations:

1. **Do not promote `flag_uncertified_sub95`.** Keep the feed running only because it costs one `jq` pass per slate and the registered 20-date check (section 7.5) can then be closed properly. Do not show the flag in the pre-bet audit for any class other than `*PROT` YES.
2. **Protected floors:** in ticket probability math, treat a `*PROT` YES leg asked at 90–94c as about 85%, not 92% (a 6c haircut lowered the Brier score from 0.1268 to 0.1227 on 167 walk-forward legs). When a player's protected floor is under 96c, the builder should switch to a different player whose protected floor is 96c or higher. It should not drop `*PROT` and should not take a tighter rung on the same player. This is a shadow recommendation; the supporting sample is 7 dates.
3. **Kelly and conformal layers:** stay rejected. Stakes stay flat dollar amounts.

Standing rules are untouched: Protected Picks stay enabled, `*PROT` stays mandatory on every YES player prop, Dabble slips stay at exactly 16 legs.

## 2. What the brief points at

The auto-replenisher makes one brief per heading of a discovery document. This heading reads, in full:

> - No new relevant subreddit or GitHub repo was verified this run. GitHub and prefetch hits were generic (MAPIE, crepes, Kelly calculators, small sports hobby repos). Low signal.
> - No new Kaggle winning-solution page was checked.

CLA-186 (written 01:35–02:00 AM PT today) is the walk-forward validation of the same heading. Its section 8 is the specification this brief implements:

- a class-certificate flag with a shadow schema and five promotion criteria (its sections 8.1 to 8.4);
- a Python file, `CLA-186_scripts/cla186_conformal_shadow.py`, that was never executed;
- an audit rule: any gate proposed for 90%+ legs must be compared, at equal leg count, with simply taking the highest-priced legs.

So "the features or logic for this topic" are: the class certificate, the Venn-Abers interval (logged for audit only), the equal-count check, and a Kelly fraction for tickets. I built all four, ran them on disk data, and tested the certificate under three definitions, because CLA-186 scored one definition (five classes, Wilson bound) and specified another (classes split by sport, date-clustered bound).

## 3. What was built

All files are in `research/claude_architect/reports/CLA-276_scripts/`.

| Stage | Program | Input | Output | Ran? |
|---|---|---|---|---|
| 1. Class ledger | `s1_ledger.jq` | Placed-leg panel, Dec 26 placed legs, tracked-leg panel | `ledger.jsonl`, 34,674 settled legs | Yes |
| 2. Certificate state | `s2_cert_state.jq` | `ledger.jsonl`, as-of dates | `cert_state.jsonl`, one row per source, class and as-of date | Yes |
| 3. Leg rows | `s3_leg_rows.jq` | `cert_state.jsonl`, candidate legs | `shadow_legs_<date>.jsonl` | Yes, for Dec 26 (graded) and Dec 27 (today) |
| 4. Scoring | `s4_scoring_programs.md` | Walk-forward leg files | Tables in section 6 | Yes |
| Python port | `cla276_class_cert.py`, `test_cla276_class_cert.py` | Same files | Same rows | **No** |

**What ran and what did not.** This runner refuses `python3`, `duckdb`, `jq -f` and `jq --arg`. Every number in this report comes from the `jq` programs pasted inline, one line each. The Python port and its unit tests were written against those programs and their saved fixture outputs, and have never been executed. Anyone with Python should run `python3 test_cla276_class_cert.py` before trusting the port. Because `--arg` is refused, the as-of date is a literal at the start of the stage 3 program.

## 4. Data

| Panel | Source file | Rows used | Dates | Price used as the score |
|---|---|---:|---|---|
| Placed Kalshi legs | `CLA-103_scripts/panel_plc.jsonl` | 7,628 (ask 0.50 to under 1.00) | 45 slates, Oct 21–Dec 25 | Ask at placement (no bid on file) |
| Placed Kalshi legs, Dec 26 | `CLA-274_scripts/replay_legs_dec.jsonl` | 393 unique legs from 38 tickets | Dec 26 | Ask at the earliest placement |
| Tracked Kalshi legs | `CLA-186_scripts/base.jsonl` | 26,653 (quote at most 5c wide) | 21 slates, Dec 3–26 | Mid of own-side bid and ask at the last pregame quote |
| Today's candidates | `CLA-272_scripts/stage_a_quotes_2026-12-27.jsonl` | 1,310 legs (last quote before tip) | Dec 27 | Mid |
| Placed tickets | `CLA-274_scripts/replay_tickets_dec.jsonl` | 253 fully priced of 299 | 18 slates, Dec 1–26 | Product of leg asks |

Notes:

- **Dec 26 placed legs are new to this idea.** CLA-186's placed panel ended on Dec 25. A sibling brief (CLA-274) extracted the Dec 26 tickets with leg results this morning. I took one row per leg (the earliest placement) and did not re-grade the results. 107 of those legs were placed at more than one ask during the day; using a different row moves a few legs across the 95c line (a first pass with another choice gave 56 of 63 at 90–94c and 51 of 53 at 95c+ for `*PROT` YES).
- **Tracked legs** are NBA player props, NCAAB game lines and NHL player points. The tracker logs base series only, so it holds no `*PROT` contract.
- **Sports.** Core six only. Placed legs cover NBA, NFL, NHL, NCAAB and NCAAF; there are no MLB legs in December. The stage 3 program drops any other sport.

## 5. Method

**Terms.** The *ask* is the price to buy the leg's side. The *mid* is the midpoint of that side's bid and ask. A `*PROT` contract is Kalshi's protected version of a YES player prop. A *leg class* is the group a leg is compared with (below). *Hit rate minus price* is the calibration gap, in percentage points. The *Brier score* is the mean squared error of a probability (lower is better). "SE" is a standard error clustered by slate date, because legs on one slate move together.

**Leg class.** `PROT_YES` for any `*PROT` contract. Otherwise a line leg (series name contains SPREAD, TOTAL, GAME or WIN) or a prop leg, by side: `LINE_yes`, `LINE_no`, `YES_PROP`, `NO_PROP`. The five-class version stops there. The sport-split version prefixes the sport, for example `nba|NO_PROP`.

**Walk-forward rule.** A class's state on slate date D uses only legs settled on dates strictly before D. For placed legs the first ten dates are fit-only, which leaves 35 test dates (Nov 8–Dec 25; 6,872 legs, 2,776 of them at 90c+). For tracked legs the first seven dates are fit-only, which leaves 14 test dates (Dec 10–26; 18,208 legs, 5,748 at mid 0.90+). Dec 26 placed legs are scored separately as an unseen day.

**Certificate.** For a class with at least three earlier dates, walk a price cut down from 97c in 1c steps. At each cut, take the class's earlier legs priced at or above the cut and compute a one-sided 90% lower bound on their hit rate. Stop at the first cut whose bound is under 0.90. The class is certified if the last passing cut is 90c or lower. Three definitions:

| Name | Classes | Lower bound | Origin |
|---|---|---|---|
| A | Five classes (placed) or sport and side (tracked) | Wilson (treats legs as independent) | The rule CLA-186 scored in its section 6.10 |
| B | Split by sport | Date-clustered | The rule CLA-186 specified in its section 8.1 and attached promotion criteria to. This is `flag_uncertified_sub95` |
| C | Split by sport | Date-clustered bound on the class's 90c+ legs directly, no walk-down | Mine. It removes a known defect: a walk that starts at 97c certifies nothing for a class with few 97c+ legs |

**Rule scored.** Legs in a certified class are allowed at 90c+. Legs in any other class are allowed only at 95c+. A leg is *flagged* if its class is not certified and it is priced 90c to under 95c.

**Equal-count comparison.** On each date, count the legs the rule allows and take the same number of legs by highest price, sharing ties. The difference in hits is what the rule adds beyond moving the price cut.

## 6. Results

### 6.1 Parity with CLA-186

| Check | CLA-186 | This prototype |
|---|---|---|
| Placed test legs | 6,872 | 6,872 |
| Placed, ask 0.90+ | 2,776 legs, 92.26% | 2,776 legs, 2,561 hits, 92.26% |
| Placed, definition A kept | 1,644 legs, 94.10%, +7 legs at equal count | 1,644 legs, 1,547 hits, +6.97 legs |
| Placed, legs A drops | 1,132 at 89.58% | 1,132, 1,014 hits, 89.58% |
| Placed, `*PROT` YES dropped | 198 at 83.8% | 198, 166 hits |
| Tracked, definition A kept | 4,950 legs, 94.26%, −5 legs | 4,950, 4,666 hits, −5.46 legs |
| Venn-Abers pair, mid 0.965, Dec 10 | 0.963964, 0.966216 | 0.963964, 0.966216 |

A second check is internal. Stage 2 (the as-of state that the live feed uses) and the walk-forward program behind sections 6.2 to 6.6 are separate programs. For Dec 26 they return identical states for all four tracked classes with test legs that day (dates, legs and hits at 90c+, both walk-down cuts and the lower bound).

### 6.2 Three definitions of the certificate

Legs at 90c+ on test dates. "Difference" is kept hits minus the hits of the same number of legs taken by highest price.

| Panel | Definition | Kept legs | Kept hit rate | Difference, legs (SE) | Flagged legs | Flagged: hit, price, gap (SE) | Unflagged 90–95c: hit, price, gap (SE) |
|---|---|---:|---:|---:|---:|---|---|
| Placed | A | 1,644 | 94.10% | +7.0 (9.8) | 1,132 | 89.58%, 92.04c, −2.46 (1.06) | 92.70%, 92.07c, +0.63 (0.85) |
| Placed | B | 1,224 | 94.44% | −4.0 (5.6) | 1,552 | 90.53%, 92.04c, −1.51 (0.77) | 92.45%, 92.09c, +0.36 (0.87) |
| Placed | C | 2,319 | 92.80% | +2.7 (7.8) | 457 | 89.50%, 92.11c, −2.61 (2.04) | 91.51%, 92.04c, −0.53 (0.65) |
| Tracked | A and B (identical) | 4,950 | 94.26% | −5.5 (6.4) | 798 | 92.73%, 92.03c, +0.71 (0.68) | 92.27%, 92.24c, +0.03 (0.33) |
| Tracked | C | 5,509 | 94.03% | −7.3 (4.5) | 239 | 94.56%, 91.96c, +2.60 (1.49) | 92.21%, 92.21c, +0.01 (0.30) |

No definition beats highest-price selection by more than one standard error. On tracked legs every definition is negative.

The flagged legs on the placed panel do miss more than their ask says. That is one class:

| Flagged class (placed) | A: legs, hits | B: legs, hits | C: legs, hits |
|---|---|---|---|
| `*PROT` YES | 198, 166 (83.8%) | 198, 166 | 198, 166 |
| Standard YES props | 419, 382 (91.2%) | 419, 382 | 5, 5 |
| NO props | 163, 148 (90.8%) | 597, 552 (92.5%) | 124, 116 (93.5%) |
| Line NO | 215, 200 (93.0%) | 203, 189 (93.1%) | 100, 95 (95.0%) |
| Line YES | 137, 118 (86.1%) | 135, 116 (85.9%) | 30, 27 (90.0%) |
| All except `*PROT` YES | 934, 848 (90.8%) | 1,354, 1,239 (91.5%) | 259, 243 (93.8%) |

Against an ask near 92.0c, flagged legs outside `*PROT` YES are 1.2 points low under A, 0.5 points low under B and 1.7 points high under C. On the tracked panel the flagged legs under A and B are NBA YES props (558 legs, 509 hits, 91.2% at a 92.0c mid, so 0.8 points low) and NHL NO points (240 legs, 231 hits, 96.3% at 92.1c, so 4.1 points high). The flag treats the best class in the panel and a mildly weak one the same way.

The "no history yet" trigger, taken alone, also finds nothing outside `*PROT`: placed 90–95c legs in a class with fewer than three earlier dates were 96 `*PROT` YES legs (80 hits) and 121 legs in seven other new classes (111 hits, 91.7% at about 92.0c).

### 6.3 Calibration and Brier score of the flag

If the flag held information, lowering the probability of flagged legs should improve the Brier score. I subtracted 2 points (the size the promotion criteria ask for) from the price of each flagged leg.

| Panel | Definition | Legs at 90c+ | Flagged | Brier, price | Brier, price with haircut | Change (SE) |
|---|---|---:|---:|---:|---:|---:|
| Placed (ask) | A | 2,776 | 1,132 | 0.07101 | 0.07077 | −0.00024 (0.00017) |
| Placed (ask) | B | 2,776 | 1,552 | 0.07101 | 0.07090 | −0.00011 (0.00018) |
| Placed (ask) | C | 2,776 | 457 | 0.07101 | 0.07090 | −0.00011 (0.00014) |
| Tracked (mid) | A and B | 5,748 | 798 | 0.05545 | 0.05555 | +0.00009 (0.00005) |
| Tracked (mid) | C | 5,748 | 239 | 0.05545 | 0.05551 | +0.00006 (0.00003) |

The placed-panel gains are within 1.4 standard errors and come from the `*PROT` rows. On tracked legs the haircut makes calibration worse.

### 6.4 Unseen day: Dec 26 placed legs

393 unique placed legs; 186 at 90c+. Class states use legs settled through Dec 25.

| Group | Legs | Hits | Hit rate | Mean ask |
|---|---:|---:|---:|---:|
| All legs 90–95c | 135 | 125 | 92.6% | 91.8c |
| All legs 95c+ (all `*PROT` YES) | 51 | 49 | 96.1% | 97.1c |
| **Definition B** flagged | 111 | 102 | 91.9% | 91.8c |
| — of which `*PROT` YES | 65 | 57 | 87.7% | 92.0c |
| — of which every other class | 46 | 45 | 97.8% | 91.6c |
| Definition B unflagged 90–95c (NBA NO props) | 24 | 23 | 95.8% | 91.7c |
| Definition A flagged | 90 | 81 | 90.0% | 92.0c |
| — other than `*PROT` YES | 25 | 24 | 96.0% | 92.2c |
| Definition C flagged | 71 | 63 | 88.7% | 92.0c |
| — other than `*PROT` YES | 6 | 6 | 100% | 92.3c |

At equal count on this day: A kept 96 legs with 93 hits against 91.0 by highest ask; B kept 75 with 72 against 72.3; C kept 115 with 111 against 107.0. The gains under A and C are the `*PROT` 90–94c legs being dropped. Under B, the registered definition, there is no gain.

The 46 flagged legs outside `*PROT` YES include 21 NHL NO points (21 hits), which definition B flags because that class's walk-down stops at 97c. One day is a small sample, but it points the same way as the tracked panel: the flag marks good legs as often as bad ones.

### 6.5 Protected floors by price

All placed `*PROT` YES legs on file: 7 dates (Nov 10, Nov 27, Dec 21, 22, 23, 25, 26); 246 of the 263 legs at 90–94c are NBA and 17 are NFL.

| Ask | Legs | Hits | Hit rate | Mean ask | Gap, points (SE) |
|---|---:|---:|---:|---:|---:|
| 85–89c | 209 | 175 | 83.7% | 87.0c | −3.3 (1.3) |
| 90–94c | 263 | 223 | 84.8% | 92.1c | −7.3 (1.2) |
| 95c | 28 | 25 | 89.3% | 95.0c | −5.7 (5.3) |
| 96c+ | 89 | 89 | 100% | 97.5c | +2.5 (0.2) |

By cent: 90c 39 of 45; 91c 44 of 52; 92c 57 of 68; 93c 39 of 47; 94c 44 of 51; 95c 25 of 28; 96c 25 of 25; 97c 16 of 16; 98c 28 of 28; 99c 20 of 20.

By date at 90–94c: Dec 21 79 of 95; Dec 22 3 of 4; Dec 23 62 of 74; Dec 25 21 of 24; Dec 26 57 of 65. Every date with more than four legs is under 90%.

Other classes on the same dates, 90–94c: standard YES props 40 of 45 (88.9% at 92.0c, gap −3.1, SE 2.8); NO props 389 of 418 (93.1% at 92.0c, gap +1.0, SE 1.3). YES floors in general ran a little under price on these dates. Protected floors ran much further under. I did not establish why; the placed ledger has no bid for these contracts, so I cannot tell a wide one-sided quote from a mispriced one.

**Walk-forward haircut.** For each date, the haircut is the mean of (ask minus result) over all earlier `*PROT` YES legs at 90–94c, used once at least 30 exist. That leaves four test dates (Dec 22, 23, 25, 26) and 167 legs with 143 hits (85.6%).

| Probability used | Mean | Hit minus mean, points (SE) | Brier | Change from ask (SE) |
|---|---:|---:|---:|---:|
| Ask | 92.0% | −6.4 (1.5) | 0.12676 | — |
| Ask minus walk-forward haircut (8.3c to 9.1c) | 83.3% | +2.3 (1.2) | 0.12307 | −0.00369 (0.00241) |
| Ask minus a fixed 6c (the CLA-269 figure) | 86.0% | −0.4 | 0.12267 | −0.00409 (0.00175) |

The learned haircut overshoots because the first date (Dec 21) was the worst. The fixed 6c figure, set in an earlier brief, is close to calibrated here. Four test dates is a small number of clusters, so treat the standard errors as optimistic.

### 6.6 Sixteen-leg slates

One leg per game, 16 highest by mid, on the 12 tracked test slates with at least 16 games (192 legs).

| Selection | Hits of 192 | Perfect slates of 12 | Lowest mid used |
|---|---:|---:|---:|
| Highest mid | 189 | 9 | 94.5c |
| Highest mid, flagged legs (definition B) removed first | 189 | 9 | 89.5c |

Only one flagged leg ever entered a top-16 slate, so the flag cannot matter for a 16-leg build drawn from the best legs. This is a ranking exercise on Kalshi legs. It is not a replay of real Dabble slips, and I ran no Dabble backtest in this brief; CLA-186 section 6.7 covers the Dabble calibration test and its null.

### 6.7 Ticket-level Kelly check

For a ticket with win probability `P` and payout multiple `M`, the Kelly fraction is `(P × M − 1) / (M − 1)`. CLA-186 found that honest inputs make it negative on nearly every ticket. Its panel ended Dec 25; this one is December only and adds Dec 26.

| Tickets | Count | Staked | Paid | Wins | Expected wins, product of asks | Expected wins, CLA-274 anchor | Kelly above 0 at asks | Kelly above 0 at anchor |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Dec 1–26, fully priced | 253 | $468.06 | $8.55 | 2 | 7.98 | 6.32 | 15 | 0 |
| Dec 1–25 | 219 | $298.22 | $8.55 | 2 | 7.25 | 5.83 | 14 | 0 |
| Dec 26 only | 34 | $169.85 | $0.00 | 0 | 0.73 | 0.49 | 1 | 0 |

Tickets average 39 legs. The mean of `ln(product of asks × M)` is −0.641, so tickets paid 53% of the multiple the product of asks would call fair (60% on Dec 26). The 15 Kelly-positive tickets would take $61.28 on a $1,000 bankroll.

Both probability inputs still overstate ticket wins by a factor of three to four. CLA-186's condition for re-opening Kelly sizing was a joint probability whose expected wins fall within 20% of actual on at least 300 tickets. That is not met. The prototype's `ticket_kelly_audit` therefore returns the two fractions for the audit log and always returns the action `flat_stake_only`.

### 6.8 Today's slate (Dec 27)

`shadow_legs_2026-12-27.jsonl` holds 1,310 legs in 19 games (NBA props and NHL points), from quotes logged 6:08–9:05 AM PT. Tips run from 12:00 PM to 6:00 PM PT. Results are not known.

| Class | Legs | At 90c+ | 90–95c | 95c+ | Certified A / B / C | State (earlier dates; hit rate at 90c+; lower bound) |
|---|---:|---:|---:|---:|---|---|
| NBA NO props | 755 | 179 | 146 | 33 | yes / yes / yes | 18 dates; 93.5%; 0.929 |
| NBA YES props | 446 | 93 | 81 | 12 | no / no / yes | 18 dates; 92.0%; 0.912; walk-down cannot start at 97c |
| NHL NO points | 106 | 24 | 21 | 3 | no / no / yes | 15 dates; 93.3%; 0.913; walk-down stops at 92c |
| NHL YES points | 3 | 0 | 0 | 0 | no / no / no | no 90c+ history |

- Flagged under the registered definition B: 102 legs on 78 player units, predicted hits at the mid 93.7. Unflagged 90–95c: 146 legs, predicted 134.4. At 95c+: 48 legs, predicted 46.1. Under definition C nothing is flagged.
- Every YES prop row carries a `prot_twin` block. The tracker has no `*PROT` quotes, so the block gives the `PROT_YES` class state (8 dates; 337 of 380 at 90c+; 114 of 117 at 95c+; walk-down passes to 94c) and the shadow floor of 95c. The builder has to apply it to the `*PROT` ask it fetches.
- Venn-Abers interval width on the 296 legs at mid 0.90+: mean 0.09 points, largest 0.26. As CLA-186 found, it says only that the sample is large.
- These quotes will be stale by tip. The file shows the layout and gives a count for the forward test; it is not a pick list.
- One slate cannot settle the flag. For 102 legs near 92c the standard deviation of the hit count is about 2.7 before allowing for legs that share a game, so a 2-point shortfall (2 legs) is inside one standard deviation. The count is recorded so that the 20-date check in section 7.5 starts from a stated prediction.

## 7. Specification

### 7.1 Feature definitions

| Field | Definition |
|---|---|
| `score_type`, `score_c` | `mid` if a bid exists and the quote is at most 5c wide, else `ask`; the score in whole cents, `floor(p × 100 + 0.000001)` |
| `class5`, `leg_class` | Five-class and sport-split leg class (section 5) |
| `state_src` | Ledger the class state came from: tracked (`trk`) for mid-scored legs, placed (`plc`) for ask-only legs; the other ledger is used if the first has fewer than three earlier dates for the class |
| `n_class_dates`, `n_class_legs_ge90`, `class_hit_ge90` | Earlier slate dates with a settled leg of the class; earlier legs at 90c+; their hit rate |
| `class_lb90_cluster` | Hit rate of earlier 90c+ legs minus 1.2816 × date-clustered SE (ratio estimator with a D/(D−1) factor); 0 with fewer than two dates |
| `cert_lambda_wilson_c`, `cert_lambda_cluster_c` | Lowest passing cut of the walk-down from 97c to 80c under each bound; null if the 97c step fails |
| `cert_ok_v0`, `cert_ok_v1`, `cert_ok_v2` | Definitions A, B, C: three or more dates and (A, B) the cut is 90 or lower, or (C) `class_lb90_cluster` is 0.90 or more |
| `cert_reason` | For B: `ok`, `sparse` (under three dates) or `lb_below_target`. The last also covers "the walk could not start at 97c"; tell them apart by `cert_lambda_cluster_c` being null while `class_lb90_cluster` is 0.90 or more |
| `flag_uncertified_sub95`, `flag_v0`, `flag_v2` | Class not certified (B, A, C) and `score_c` from 90 to 94 |
| `min_price_c` | 90 if `cert_ok_v1`, else 95 |
| `prot_twin` | On non-`*PROT` YES props only: the `PROT_YES` class state from the placed ledger and its `min_price_c` |
| `p_ref` | Mid for two-sided quotes; ask minus 1c otherwise |
| `va_p0`, `va_p1`, `va_p`, `va_width` | Venn-Abers pair from all earlier tracked legs in half-cent bins, the point value `p1 / (1 − p0 + p1)` and `p1 − p0`. Mid-scored legs only. Audit only |
| `dabble_key` | `sport|player (letters only, lower case)|market|threshold|side`, for joining a Dabble leg to its Kalshi twin |

Every input comes from legs settled before the slate date. Core six sports only.

### 7.2 Pseudocode

```
ledger = settled legs with (source, date, class5, leg_class, score_c, result)      # stage 1

for each as-of date D, source S, class C:                                          # stage 2
    H = ledger rows of S and C with date < D
    cum[date][cut] = (legs, hits) of H priced at or above cut, cut = 80..99
    lam_w = walk_down(cum, 0.90, wilson)      if dates(H) >= 3 else null
    lam_c = walk_down(cum, 0.90, clustered)   if dates(H) >= 3 else null
    lb90  = clustered_lower_bound(cum at 90)  if dates(H) >= 2 else null
    write state row

for each candidate leg L on D (core sports, ask present):                          # stage 3
    two_sided = bid exists and ask - bid <= 0.05
    p   = mid if two_sided else ask;   ct = cents(p)
    s1  = state(leg_class) from the matching ledger, else the other if < 3 dates
    ok_B = s1.dates >= 3 and s1.lam_c is not null and s1.lam_c <= 90
    flag = (not ok_B) and 90 <= ct < 95
    if L is a non-PROT YES prop: attach the PROT_YES state as prot_twin
    write shadow row; change no selection, sizing or gate

walk_down(cum, target, bound):
    lam = null
    for cut in 97, 96, ..., 80:
        if bound(legs and hits at cut, by date) >= target: lam = cut
        else: break
    return lam
```

### 7.3 Shadow-output schema

One JSON object per candidate leg per slate, schema `cla276.class_cert.leg.v1`. This is a real row from today's file:

```json
{"schema":"cla276.class_cert.leg.v1","shadow_only":true,"asof_date":"2026-12-27",
 "leg_id":"KXNBA3PT-26DEC27ATLSAS-SASJCHAMPAGNIE30-1:yes",
 "ticker":"KXNBA3PT-26DEC27ATLSAS-SASJCHAMPAGNIE30-1","side":"yes","sport":"nba",
 "family":"KXNBA3PT","player":"Julian Champagnie","market":"player_threes","threshold":1,
 "game_id":"401910202","tip":1798416000,"quote_t":1798391152,
 "is_prot":false,"leg_class":"nba|YES_PROP","class5":"YES_PROP",
 "ask":0.93,"bid":0.92,"mid":0.925,"width_c":1,"score_type":"mid","score_c":92,
 "p_ref":0.925,"cal_p":0.9246,
 "state_src":"trk","n_class_dates":18,"n_class_legs_ge90":774,
 "class_hit_ge90":0.92,"class_lb90_cluster":0.912,
 "cert_lambda_wilson_c":null,"cert_lambda_cluster_c":null,
 "cert_ok_v0":false,"cert_ok_v1":false,"cert_ok_v2":true,
 "cert_reason":"lb_below_target",
 "flag_uncertified_sub95":true,"flag_v0":true,"flag_v2":false,"min_price_c":95,
 "prot_twin":{"leg_class":"PROT_YES","n_class_dates":8,"n_ge90":380,"k_ge90":337,
              "n_ge95":117,"k_ge95":114,"cert_lambda_cluster_c":94,
              "cert_ok_v1":false,"min_price_c":95},
 "va_p0":0.918692,"va_p1":0.919531,"va_p":0.91876,"va_width":0.000838,
 "dabble_key":"nba|julianchampagnie|player_threes|1|yes",
 "consumers":{"parlay_builder":"log_only","dabble16":"log_only","prebet_audit":"info_line"},
 "y":null,"settled_ts":null}
```

`tip` and `quote_t` are Unix seconds (here a 5:00 PM PT tip and a 6:25 AM PT quote). This row also shows the defect in the registered definition: the class hit 92.0% at 90c+ on 18 dates with a lower bound of 0.912, yet it is "not certified" because too few NBA YES props trade at 97c+ for the walk-down to start.

How each reader uses it, all in shadow:

| Reader | Fields read | Action |
|---|---|---|
| Parlay builder | `leg_id`, `leg_class`, `score_c`, `min_price_c`, `flag_uncertified_sub95`, `prot_twin.min_price_c` | None. Log which chosen legs were flagged. If the `*PROT` floor in recommendation 2 is ever adopted and a 96c+ protected rung is at its exposure cap, the response is a different player, not a tighter rung |
| Dabble 16-leg builder | `dabble_key`, `p_ref`, `flag_uncertified_sub95` | None. `p_ref` is the Kalshi mid of the twin leg. The slip stays at exactly 16 legs |
| Pre-bet audit | Rows with `consumers.prebet_audit` equal to `info_line`; `leg_class`, `score_c`, `class_hit_ge90`, `n_class_dates`, `cert_reason`, `prot_twin` | Print one information line for a flagged `PROT_YES` leg, and for a YES prop whose fetched `*PROT` ask is under `prot_twin.min_price_c`. Flagged legs of other classes are logged and not printed, because section 6 shows the flag has no content there. Not a warning, not a veto |
| Post-mortem | `y`, `settled_ts` (filled by the existing grading pass), all flags | Group misses by flag and class; this is how the promotion check gets its data |

Ticket rows from `ticket_kelly_audit` (Python port) carry `prod_ask`, `prod_p_ref`, `multiple`, `kelly_ask`, `kelly_p_ref` and `action` (always `flat_stake_only`); stakes are in dollars and are never raised by this module.

### 7.4 Unit-test examples

Fixtures are in `CLA-276_scripts/tests/`. `fx_ledger.jsonl` is a synthetic ledger of 304 settled legs on five dates (2026-01-01 to 2026-01-05), built by a deterministic `jq` generator. `fx_cand.jsonl` holds 14 candidate legs for 2026-01-06. The golden files were produced by running stages 2 and 3 inline on those fixtures; `test_cla276_class_cert.py` asserts that the Python port returns the same rows (floats within 1e-9).

Class states the fixture is built to produce (`golden_cert_state.jsonl`):

| Source, class | Dates | 90c+ legs, hits | Walk-down cut (clustered) | Lower bound | Certified A / B / C | Case shown |
|---|---:|---|---:|---:|---|---|
| Placed, `nba\|NO_PROP` | 5 | 65, 64 | 87 | 0.965 | yes / yes / yes | Clean class |
| Placed, `PROT_YES` | 5 | 90, 80 (95c+: 40 of 40) | 95 | 0.857 | no / no / no | Weak below 95c, clean above |
| Placed, `nfl\|YES_PROP` | 2 | 6, 6 | none | 1.000 | no / no / no | Sparse: perfect record, too few dates |
| Tracked, `nba\|NO_PROP` | 5 | 55, 54 | 87 (Wilson 89) | 0.959 | yes / yes / yes | Clean class, bounds differ by 2c |
| Tracked, `nhl\|NO_PROP` | 5 | 30, 29 | none | 0.924 | no / no / yes | No 97c+ legs, so the walk cannot start |
| Tracked, `nba\|YES_PROP` | 3 | 18, 14 | none | 0.707 | no / no / no | Fails on the record |

Candidate legs and the expected row (`golden_shadow_legs.jsonl`, 12 rows from 14 candidates):

| Candidate | Expected |
|---|---|
| NBA NO prop, two-sided, mid 92c | `score_type` mid, state from tracked, `cert_reason` ok, not flagged, `min_price_c` 90, Venn-Abers pair 0.888889 and 0.928571 |
| `*PROT` YES, ask only, 92c | State from placed, `lb_below_target`, flagged under A, B and C, `min_price_c` 95 |
| `*PROT` YES, ask only, 96c | Same class state, not flagged (outside the 90–94c band) |
| NBA YES prop, two-sided, mid 93c | Flagged; `prot_twin` present with `min_price_c` 95 |
| NHL NO prop, two-sided, mid 92c | Flagged under B (`flag_uncertified_sub95` true), not under C (`flag_v2` false) |
| NFL YES prop, ask only, 91c | `sparse`, flagged, `prot_twin` present |
| NBA NO prop, quote wider than 5c | `score_type` ask, state from placed, not flagged |
| NBA NO prop, mid 89c | Certified class, below the band, not flagged |
| NHL YES prop, mid 91c (no class history in either ledger) | `state_src` null, `sparse`, flagged |
| NBA total NO, mid 93c (no line history in the fixture) | `nba\|LINE_no`, `sparse`, flagged |
| Row with `sport` "soccer" | Dropped (not a core sport) |
| Row with `ask` null | Dropped |

Direct function tests in the same file:

- `wilson_lb(90, 100)` is about 0.8549.
- `venn_abers({180: [100, 90], 190: [100, 95]}, 185)` returns `p0 <= p1`.
- `kelly_fraction(0.02, 40)` is negative; `kelly_fraction(0.05, 40)` equals 1/39. Worked example: a ticket whose product of asks is 0.02 at a 40x payout has a Kelly fraction of (0.02 × 40 − 1) / 39 = −0.0051, so the audit logs it and the stake stays at the flat dollar amount.
- `equal_count_top_n` shares ties: with prices 0.97, 0.95, 0.95 and results 1, 1, 0, the top two legs count 1.5 hits.

Golden values on real data, for anyone re-running the stages: the parity rows in section 6.1, and stage 2 as of Dec 27 giving `PROT_YES` 8 dates, 337 of 380 at 90c+, cut 94, lower bound 0.870.

### 7.5 Promotion criteria

**The general flag.** CLA-186's five criteria stand as registered, on dates after 2026-12-27: at least 20 slate dates and 400 flagged legs; flagged legs at least 2.0 points below their reference with a clustered z of −2.0 or lower; unflagged 90–95c legs within 1.0 point; at least +0.5 points at equal count with a paired clustered z of 2.0 or higher; and the second and fourth conditions holding in two classes other than `PROT_YES`.

Measured against history, the registered definition already fails three of them: flagged legs are 1.5 points low on placed legs (z −2.0) and 0.7 points high on tracked legs; it is negative at equal count on both panels; and no class other than `PROT_YES` shows the pattern. I recommend an early stop as well: end the log if, after 10 further dates, flagged legs outside `PROT_YES` are not at least 1.0 point below their reference.

**The protected-floor line.** Promote "`*PROT` YES under 96c" from shadow to a pre-bet audit warning only if all of these hold on dates after 2026-12-27:

1. At least 10 further slate dates and 300 further `*PROT` YES legs at 90–95c.
2. Those legs hit at least 3.0 points below their ask, clustered z of −2.0 or lower.
3. `*PROT` YES legs at 96c+ hit within 1.5 points of their ask.
4. With the ask minus 6c as the probability for 90–95c legs, the Brier score is lower than with the ask on at least 8 of the 10 dates.

Retire the line if, over that window, 90–95c protected floors come within 2.0 points of their ask. These thresholds are mine, set after seeing the table in 6.5.

**Kelly and conformal layers.** Not promoted and not logged beyond the audit fields. The re-open conditions in CLA-186 section 8.5 are unchanged.

## 8. Limits

- **The Python port has not run.** Only the `jq` stages produced numbers. The saved `.jq` files hold the program text as executed; they were run by pasting, not from disk. One formatting point is unchecked between the two: how a decimal threshold such as 2.5 is written inside `dabble_key`.
- **One unseen day.** Dec 26 placed legs are the only data CLA-186 had not used, and 116 of the 186 legs at 90c+ are `*PROT` YES.
- **Dec 26 results are second-hand.** They come from a sibling extract of the ledger's leg grades. I did not check how a protected leg is recorded when its player does not play; if such legs are stored as misses the `*PROT` hit rates here are too low.
- **Protected-floor evidence is 7 dates,** nearly all NBA, with 4 dates in the walk-forward haircut test. Clustered standard errors on so few dates are too small.
- **Placed legs have no bid.** Their class states and gaps are against the ask, and `p_ref` for them is the ask minus 1c, which is a stand-in.
- **Definition C is mine and was chosen after seeing A and B.** It is logged for comparison and has no promotion path.
- **Today's file uses tracker quotes from the morning** and has no `*PROT` quotes.
- **Three sports have little or no priced history here** (NFL and NCAAF thin, MLB none), so their classes are sparse by construction.
- **Brief generation.** This is the second brief made from a heading that records an absence. CLA-186 section 8.6 proposed a one-line filter in the replenisher for such headings; I did not open or edit that file.

## 9. Files

| Path (under `research/claude_architect/reports/`) | Content |
|---|---|
| `cla-276_implementation_prototype_not_found.md` | This report |
| `CLA-276_scripts/README.md` | Commands, fixture design, check values |
| `CLA-276_scripts/s1_ledger.jq`, `s2_cert_state.jq`, `s3_leg_rows.jq` | Stage programs as executed (paste inline) |
| `CLA-276_scripts/s4_scoring_programs.md` | Scoring programs behind section 6 |
| `CLA-276_scripts/ledger.jsonl` | 34,674 settled legs: 8,021 placed (46 dates through Dec 26), 26,653 tracked (21 dates) |
| `CLA-276_scripts/cert_state.jsonl` | Class states as of Dec 10, Dec 26 and Dec 27, plus the Venn-Abers histogram |
| `CLA-276_scripts/cand_2026-12-26.jsonl`, `cand_2026-12-27.jsonl` | Candidate legs (393 and 1,310) |
| `CLA-276_scripts/shadow_legs_2026-12-26_graded.jsonl` | Forward-day shadow rows with results |
| `CLA-276_scripts/shadow_legs_2026-12-27.jsonl` | Today's shadow rows, ungraded |
| `CLA-276_scripts/wf_plc_cert.jsonl`, `wf_trk_cert.jsonl` | Walk-forward test legs with all three certificate states (6,872 and 18,208) |
| `CLA-276_scripts/cla276_class_cert.py`, `test_cla276_class_cert.py` | Python port and unit tests, not executed |
| `CLA-276_scripts/tests/` | Fixture ledger, fixture candidates and golden outputs |
