# CLA-171 — Walk-forward validation: "What can go into a Kalshi combo right now"

Claude Architect, Worker 7. Written 2026-12-27, 00:53–01:15 PT. Research only: no database opened, no production file edited, no order, RFQ, commit or push.

## 1. Verdict

The topic is section 1 of `research/discovery/all_sport_booster_universe.md` (GB-145): the list of collections, sports, YES-only events and `*PROT` series that a Kalshi combo can hold. I tested it three ways: as a structural check, as a selection rule, and as a calibration feature.

| # | What was tested | Result | Verdict |
|---|---|---|---|
| 1 | Eligibility class as a calibration feature on top of the price (class prior, fitted on strictly earlier dates) | Brier 0.07096 against 0.07101 for the raw ask on 2,776 placed test legs; 0.06193 against 0.06188 for the mid on 7,120 tracked test legs | **Reject** |
| 2 | Standing-rule filter (no standard YES player props; no NCAAB) as a way to raise hit rate at 90%+ | Kept legs hit 92.3%, dropped legs 92.4%; gap difference −0.2 pp (SE 1.1) | **Reject as an accuracy claim.** The rules stay; they are standing rules, not findings |
| 3 | Structural lint (YES-only sides, NHL YES props, NO on a `*PROT` series, series not listed) | 0 violations in 17,900 placed legs; no accuracy effect to measure | **Adopt as a pre-flight check in warn mode.** No hit-rate claim |
| 4 | Count a `*PROT` YES leg as "90%+" on its standard twin's mid, not on its own ask | Twin mid 0.90+: 125 of 135 hit (92.6%). Twin mid below 0.90: 85 of 106 (80.2%). Five slate dates, the last one a forward test | **Shadow.** Promotion criteria in section 10 |

The fourth row is the one finding that changes a ticket. A `*PROT` YES ask carries a protection premium of about 2.3–3.2c over the standard twin's mid. Legs that clear 90c only because of that premium hit 80.2%, against a posted 91.3c. On a $5 ticket, ten such legs return an expected $1.36; ten legs whose twin mid clears 90c return $4.07 (section 7.4).

What this does not show: a result for MLB (no series listed, no priced legs), a `*PROT` result outside five dates in late December, or any effect on Dabble slips, which have no `*PROT` twin and no NO side.

## 2. Scope, data and constraints

**Standing rules applied.** Six core sports only. Protected Picks stays on for every Kalshi parlay and `*PROT` stays mandatory on every YES player prop. Dabble slips are exactly 16 legs. A capped ceiling rung means another player, not a tighter rung. Nothing below proposes switching protection off.

**Tooling.** `python3` and DuckDB are refused in this runner, so every number comes from inline `jq` on JSON files. The Python prototype beside this report was not executed. Programs and golden values are in `CLA-171_scripts/README.md`.

| Panel | Source | Rows | Dates | Used for |
|---|---|---:|---|---|
| Placed legs | `CLA-057_scripts/dataset_a_dedup.jsonl` → `plc_cls.jsonl` | 9,751 unique settled contracts; 7,676 priced; 2,998 at ask 0.90+ | Sep 23 – Dec 25 (40 dates at 0.90+) | Bucket tables, rule replay, class prior |
| Tracked candidates | `CLA-103_scripts/panel_trk.jsonl` | 25,712 legs; 9,567 at ask 0.90+ | Dec 3 – 25 | Class prior against the mid (no selection by the placer) |
| Tickets | `CLA-101_scripts/tickets.jsonl` | 556 tickets, 528 graded, 17,900 legs | Sep 23 – Dec 26 | Structural audit, ticket replay |
| Dec 26 holdout | `data/real_kalshi_combos.jsonl`, latest grade per ticket | 40 tickets (38 fully graded at 22:25 PT), 465 graded legs, 181 at 0.90+ | Dec 26 | Forward test after all fitting data |
| Twin quotes | `CLA-090_scripts/legs_fl.jsonl`, `forward_tracker/log.jsonl` | 372 + 116 `*PROT` legs joined to a standard twin quote | Dec 21 – 26 | Protection premium, twin-mid rule |

The placed panel's ask is the ask logged at placement. Every table uses asks strictly below $1.00; three Dec 26 protected legs logged at exactly 100c are left out. The tracked panel has no `*PROT`, NFL, NCAAF or MLB legs.

**Leakage control.** Every fitted number uses only dates strictly before the test date. The rule tests in sections 5 and 7 have no fitted parameter; their thresholds (0.90 floor; bands at 0.93 and 0.96) were fixed before the tables were run.

## 3. The eligibility map, checked against files on disk

### 3.1 What the saved series table says

`research/discovery/gb145_rfq_experiments/series_table.json` (Dec 26, 5:00 PM PT) holds 167 series rows. The note quotes 187 series; I could not reconcile the 20-row difference from the file.

| Sport | Series | `*PROT` series | YES-only series | Note |
|---|---:|---:|---|---|
| NBA | 31 | 10 | `KXNBAGAME`, `KXNBA1H`, `KXNBA1Q` | Spreads, totals, props allow both sides |
| NFL | 37 | 8 | none | |
| NHL | 10 | 0 | none | No protected twin for any NHL prop |
| NCAAF | 11 | 0 | `KXNCAAFSF` | No player props listed |
| NCAAB / WCBB | 6 | 0 | `KXNCAAWBGAME` | Listed, but blocked on Kalshi by the audit |
| MLB | 0 | 0 | | Nothing listed (off-season) |

Three corrections to the note:

1. **Four more YES-only series sit in core sports**: `KXNCAAMB1H`, `KXNCAAF`, `KXNCAAFFINALIST`, `KXNCAAFSF`. The note names only the NBA ones, `KXNBARACE` and `KXNCAAWBGAME`.
2. **Seven core-sport series have a blank sport label** in the table (`KXNBARACE`, `KXNCAAF`, `KXNCAAFFINALIST`, `KXNCAAMB1H`, `KXNFLFIRSTTDTEAM`, `KXNHL1P`, `KXNHLF10G`). None had a tight 80–98c side, so the note's counts are unaffected.
3. **`*PROT` series list NO sides too.** On Dec 26 the NBA protected series showed 159 NO sides at 80–98c and the NFL ones 17. The protection clause pays the YES side when a player leaves in the first half (CLA-102, CLA-039), so a NO there is the same bet as the standard NO with an extra way to lose. CLA-102 already says never to route a NO leg to `*PROT`; nothing in the gate or the audit checks it.

### 3.2 Does history agree with the map?

| Structural claim | Placed legs that test it | Violations |
|---|---:|---:|
| NO side cannot be a leg on a YES-only event | 172 YES legs on YES-only series | 0 NO legs |
| No NHL `*PROT` series | 3,671 NHL legs | 0 on a `PROT` ticker |
| NO on a `*PROT` series | 17,900 legs | 0 |
| Core sports only | 17,900 legs | 4 (women's college basketball, Nov 28–29) |
| Tickets in the one-miss collection | 556 tickets | 0 (`fast_parlay_placer.py:54` sets `COLLECTION = "KXMVECROSSCATEGORY-R"`) |

The YES-only row covers six series (`KXNBAGAME`, `KXNBA1H`, `KXNBA1Q`, `KXNBARACE`, `KXNCAAWBGAME`, `KXNCAAMB1H`). The map is consistent with every placed leg. That is weak evidence, since the exchange rejects an impossible leg before it can reach the ledger.

When each class first appears in the placed ledger: standard NBA props Oct 20–21; NBA `*PROT` Nov 10 (sparse until Dec 21); NFL `*PROT` Dec 20; NBA first-half and first-quarter spreads Dec 23.

### 3.3 Two conflicts in the reference material

- **"Protected Picks" has two meanings.** The note equates it with the `-1MISS-R` collection. The gate (`preplacement_gate.py:939`) and the audit equate it with `*PROT` leg series, and production places only into the standard collection. CLA-122 reached the same reading. I use the `*PROT` meaning.
- **NCAAB.** This brief lists NCAAB as a core sport. The note excludes it from Kalshi parlays, and `prebet_audit.py:1093` blocks it (`zero_ncaab_on_kalshi`, CoS-037). I report every rule test with and without NCAAB. Owner's decision; the data in section 4.3 supports keeping NCAAB totals out.

### 3.4 What is usable on a slate under the standing rules

Market sides at 80–98c with size 5+ and spread 5c or less, event date Dec 26, from the series table.

| Sport | Listed | `*PROT` YES (90%+) | Standard prop NO | Spread NO | Total YES / NO | Blocked: standard prop YES | Avoid: `*PROT` NO | Usable |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA | 1,127 | 76 (31) | 366 | 126 | 128 / 161 | 111 | 159 | 857 |
| NHL | 429 | 0 (none exist) | 318 | 36 | 32 / 41 | 0 | 0 | 429 |
| NFL (one game) | 253 | 21 (6) | 126 | 30 | 13 / 21 | 23 | 17 | 213 |
| NCAAF (two bowls) | 65 | 0 | 0 | 39 | 7 / 17 | 0 | 0 | 65 |
| NCAAB | 0 | | | | | | | 0 |
| MLB | 0 | | | | | | | 0 |
| Total | 1,874 | 97 (37) | 810 | 231 | 180 / 240 | 134 | 176 | 1,564 |

Six moneyline sides (NHL 2, NFL 2, NCAAF 2) are included in "usable". The standing rules remove 310 of 1,874 sides (17%), almost all in the NBA. YES floors are the scarce class: 37 protected YES sides at 90%+ against several hundred NO ceilings and tail lines.

## 4. Realized hit rate by eligibility class, ask 0.90+

Classes are defined in section 8. "Gap" is hit rate minus mean ask. SE is clustered by date; with five or fewer dates it is not a usable interval.

### 4.1 Placed legs, Sep 23 – Dec 25

| Class | n | Dates | Hit | Mean ask | Gap | SE | Brier |
|---|---:|---:|---:|---:|---:|---:|---:|
| All | 2,998 | 40 | 92.33% | 92.97% | −0.64 | 0.48 | 0.0705 |
| A: `*PROT` YES floor | 264 | 5 | 87.50% | 93.25% | −5.75 | (0.76) | 0.1107 |
| B: standard YES prop | 656 | 31 | 92.38% | 92.85% | −0.47 | 0.90 | 0.0702 |
| C: NO ceiling (prop NO) | 1,607 | 24 | 93.28% | 93.10% | +0.18 | 0.64 | 0.0624 |
| D: total YES (floor) | 191 | 19 | 89.01% | 92.61% | −3.60 | 3.18 | 0.0987 |
| E: total NO (ceiling) | 88 | 10 | 90.91% | 92.21% | −1.30 | 1.80 | 0.0818 |
| F: spread YES | 20 | 7 | 95.00% | 92.55% | +2.45 | 5.94 | 0.0479 |
| G: spread NO | 144 | 14 | 94.44% | 92.53% | +1.91 | 1.68 | 0.0533 |
| H: moneyline YES | 17 | 8 | 94.12% | 91.88% | +2.24 | 6.24 | 0.0576 |
| I: moneyline NO | 11 | 3 | 100% | 94.27% | +5.73 | | 0.0039 |

### 4.2 By ask band

| Class | 0.90–0.93 | 0.93–0.96 | 0.96+ |
|---|---|---|---|
| A: `*PROT` YES | 104 / 123 = 84.6% (ask 91.2) | 78 / 92 = 84.8% (ask 93.9) | 49 / 49 = 100% (ask 97.3) |
| B: standard YES | 90.7% of 322 (ask 91.0) | 94.5% of 253 (ask 93.9) | 92.6% of 81 (ask 96.9) |
| C: NO ceiling | 92.1% of 723 (ask 91.1) | 93.6% of 625 (ask 93.8) | 95.8% of 259 (ask 97.1) |
| D: total YES | 85.9% of 92 (ask 91.3) | 91.2% of 91 (ask 93.6) | 8 / 8 |
| E: total NO | 90.2% of 51 (ask 91.0) | 90.6% of 32 (ask 93.6) | 5 / 5 |
| G: spread NO | 94.3% of 70 (ask 91.0) | 93.9% of 66 (ask 93.7) | 8 / 8 |

### 4.3 By sport

| Sport and class | n | Dates | Hit | Mean ask |
|---|---:|---:|---:|---:|
| NBA NO ceilings | 1,064 | 21 | 93.14% | 93.14% |
| NHL NO ceilings | 354 | 14 | 93.22% | 92.54% |
| NFL NO ceilings | 189 | 6 | 94.18% | 93.91% |
| NBA `*PROT` YES | 250 | 5 | 88.00% | 93.26% |
| NFL `*PROT` YES | 14 | 2 | 78.57% | 93.07% |
| NBA standard YES | 640 | 31 | 92.34% | 92.81% |
| Tail totals and spreads, NBA + NHL + NFL + NCAAF | 190 | 19 | 92.63% | 92.46% |
| NCAAB spreads (YES and NO) | 120 | | 96.67% | 92.7% |
| NCAAB totals (YES and NO) | 133 | | 84.96% | 92.4% |

Inside the tail group: NBA total NO 25 / 25, NBA total YES 59 / 64, NHL total NO 16 / 17, NHL spread NO 12 / 13, NCAAF total YES 20 / 22, NFL total YES 7 / 7. NCAAF and NFL cells are too small to read alone. MLB has no priced leg.

### 4.4 Tracked candidates, Dec 3 – 25 (no placer selection)

| Sport and class | n | Dates | Hit | Ask | Gap to ask (SE) | Mid | Gap to mid (SE) |
|---|---:|---:|---:|---:|---|---:|---|
| NBA standard YES | 955 | 17 | 91.10% | 92.51% | −1.41 (0.68) | 91.64% | −0.54 (0.66) |
| NBA NO ceilings | 2,676 | 17 | 93.05% | 93.75% | −0.70 (0.52) | 92.80% | +0.25 (0.51) |
| NHL NO ceilings (points) | 516 | 14 | 92.05% | 92.39% | −0.34 (1.15) | 91.49% | +0.56 (1.18) |
| NCAAB total YES | 1,238 | 19 | 91.84% | 93.58% | −1.74 (1.04) | 92.26% | −0.42 (1.03) |
| NCAAB total NO | 1,262 | 18 | 92.23% | 93.61% | −1.38 (0.98) | 92.20% | +0.04 (1.00) |
| NCAAB spread NO | 2,455 | 19 | 94.87% | 95.93% | −1.07 (0.43) | 94.80% | +0.07 (0.41) |
| NCAAB spread YES | 339 | 18 | 97.05% | 95.67% | +1.38 (1.38) | 94.72% | +2.33 (1.41) |

**Reading.** Every class is calibrated to its own mid within about one SE; NCAAB spread YES, at 1.7 SE above, is the widest. No class carries information the mid lacks. The placed `*PROT` class is the outlier, and section 7 shows why: its ask is not a price for the same event as the others.

## 5. Does the standing-rule filter raise hit rate at 90%+?

Rule 1 drops class B (standard YES props). Rule 2 also drops NCAAB. The filter has no fitted parameter, so every date is out of sample; the fold split checks stability.

| Set, ask 0.90+ | Kept: n, hit, gap | Dropped: n, hit, gap | Kept minus dropped gap (paired date-clustered SE) |
|---|---|---|---|
| Rule 1, all dates | 2,342; 92.31%; −0.69 | 656; 92.38%; −0.47 | −0.22 pp (1.06) |
| Rule 2, all dates | 2,066; 92.50%; −0.57 | 932; 91.95%; −0.80 | +0.24 pp (1.00) |
| Rule 1, October | 26; 96.2%; +1.7 | 74; 93.2%; +0.3 | |
| Rule 1, November | 595; 94.0%; +0.7 | 280; 94.3%; +0.5 | |
| Rule 1, Dec 1–14 | 595; 91.9%; −0.6 | 147; 89.8%; −2.0 | |
| Rule 1, Dec 15–25 | 1,126; 91.6%; −1.6 | 155; 91.0%; −1.2 | |

**Top 16 per slate by ask** (the closest test to a 16-leg slip), on the 18 slates from Nov 8 where rule 2 still leaves 16 legs:

| Selection | Slates | Hit | Mean ask | Perfect slates | One miss or none |
|---|---:|---:|---:|---:|---:|
| All placed legs | 18 | 95.14% | 95.58% | 7 | 15 |
| Rule 2 legs | 18 | 95.49% | 95.32% | 10 | 14 |

Slate by slate, rule 2 had more hits on 3 slates, fewer on 1 and the same on 14. On the 10 slates with 16 legs in both groups, NO ceilings alone hit 96.9% (7 perfect) and YES props alone 93.8% (4 perfect). On the tracked panel (NBA and NHL, top 16 by mid, 12 slates) all legs and NO ceilings both hit 95.3%; standard YES props hit 92.6% on 11 slates at a mean mid 2 points lower.

**Reading.** The filter does not move hit rate or calibration at 90%+ by an amount this sample can see. Dropped standard YES props were as well calibrated as the legs kept. The rule's case rests on first-half-exit insurance (CLA-102, CLA-039), not on leg accuracy.

**Ticket replay.** Of 528 graded tickets, 296 held a standard YES prop (3,806 legs, 80.0% hit, against 83.7% for the other 12,797 legs at higher asks). 518 tickets died; on 96 of them every missed leg was a standard YES prop. Swapping those legs to their `*PROT` twins would not have saved them: in 123 ledger pairs where the same player, rung and date was placed on both series, the outcomes agreed 123 times.

**Compliance on Dec 26.** Seventeen automated tickets placed between 09:16 and 13:56 PT carried standard NBA YES props (124 legs in total). One manual ticket at 13:47 carried 9 standard NFL YES props beside 23 protected legs. One ticket at 11:45 and the seven protected-ladder tickets from 14:16 PT carried none. All were placed before the audit check `prot_mandatory_yes_player_prop` landed that evening (17:38 PT per the CLA-090 notes; I did not re-verify the landing time).

## 6. Does the eligibility class improve calibration? (walk-forward)

Method: for each test date, take every earlier 0.90+ leg; a class's shift is `logit(shrunk hit rate) − logit(shrunk mean price)`, shrunk with 200 pseudo-legs toward the pooled values; prediction is `sigmoid(logit(price) + shift)`. Brier differences use a paired date-clustered SE.

### 6.1 Placed legs, test window Nov 8 – Dec 25 (31 dates, n = 2,776, hit 92.26%)

| Predictor | Mean p | Gap | Brier | Log loss | Brier minus ask (SE) |
|---|---:|---:|---:|---:|---|
| Ask | 92.95% | −0.69 | 0.07101 | 0.26877 | |
| Ask + global shift | 93.17% | −0.91 | 0.07102 | 0.26895 | +0.00001 (0.00005) |
| Ask + sport shift | 93.37% | −1.12 | 0.07108 | 0.26943 | +0.00007 (0.00007) |
| Ask + class shift | 93.15% | −0.89 | 0.07096 | 0.26882 | −0.00005 (0.00013) |
| Ask + sport-by-class shift | 93.22% | −0.97 | 0.07099 | 0.26902 | −0.00002 (0.00012) |

By class, class shift against ask:

| Class | n | Dates | Brier ask | Brier class | Difference (SE) |
|---|---:|---:|---:|---:|---|
| A: `*PROT` YES | 264 | 5 | 0.11072 | 0.10921 | −0.00151 (0.00096) |
| B: standard YES | 521 | 24 | 0.07033 | 0.07052 | +0.00019 (0.00016) |
| C: NO ceiling | 1,589 | 22 | 0.06250 | 0.06259 | +0.00009 (0.00008) |
| D: total YES | 135 | 15 | 0.11854 | 0.11887 | +0.00033 (0.00064) |
| E: total NO | 88 | 10 | 0.08183 | 0.08220 | +0.00037 (0.00043) |
| G: spread NO | 144 | 14 | 0.05326 | 0.05308 | −0.00018 (0.00028) |
| Rule-eligible legs (no B, no NCAAB) | 1,989 | 26 | 0.06927 | 0.06914 | −0.00013 (0.00016) |

### 6.2 Tracked candidates, test window Dec 8 – 25 (15 dates, n = 7,120, hit 93.29%)

| Predictor | Mean p | Brier | Log loss | Difference (SE) |
|---|---:|---:|---:|---|
| Ask | 94.19% | 0.06200 | 0.24088 | |
| Mid | 93.14% | 0.06188 | 0.23943 | −0.00012 (0.00006) against ask |
| Ask + class shift | 93.08% | 0.06201 | 0.24058 | +0.00002 (0.00007) against ask |
| Mid + class shift | 93.11% | 0.06193 | 0.23983 | +0.00005 (0.00005) against mid |
| Mid + sport-by-class shift | 93.11% | 0.06194 | 0.23990 | +0.00006 (0.00005) against mid |

NBA and NHL alone (n = 3,270, 13 dates): mid 0.06899, mid + class 0.06902 (+0.00003, SE 0.00002).

### 6.3 Dec 26 holdout (one date, 21 games, n = 181; shifts fitted on 2,998 legs through Dec 25)

| Predictor | Mean p | Hit | Brier | Log loss |
|---|---:|---:|---:|---:|
| Ask | 93.25% | 93.92% | 0.05702 | 0.22463 |
| Ask + global shift | 92.64% | | 0.05720 | 0.22555 |
| Ask + class shift | 91.38% | | 0.05652 | 0.22218 |

By class on Dec 26: `*PROT` YES 101 / 110 = 91.8% against a 94.3% ask; NO ceilings 45 / 46 against 91.3%; totals, spreads and moneylines 18 / 18. Fitted class shifts through Dec 25, in logit units: A −0.455, B −0.074, C +0.014, D −0.277, E −0.119, G +0.066.

**Reading.** The class prior is null. On the tracked panel it makes the mid slightly worse. The only class where it helps is `*PROT` YES, on every date that had a trained cell:

| Date | n | Hit | Ask | Class-shift p | Brier ask → class |
|---|---:|---:|---:|---:|---|
| Dec 21 (3 training legs; shift near zero) | 111 | 85.6% | 92.6% | 92.5% | 0.12826 → 0.12822 |
| Dec 23 | 108 | 88.9% | 93.9% | 91.5% | 0.09691 → 0.09396 |
| Dec 25 | 37 | 89.2% | 93.2% | 89.8% | 0.09808 → 0.09683 |
| Dec 26 (holdout) | 110 | 91.8% | 94.3% | 91.4% | 0.07373 → 0.07273 |
| Dec 23, 25, 26 pooled | 255 | 90.2% | 94.0% | 91.2% | −0.00186 |

That is a price-definition effect, not a class effect, and section 7 replaces the fitted shift with a direct measurement.

## 7. Why `*PROT` YES legs run under their ask, and the rule that follows

### 7.1 The ask on a protected leg is not the ask on the same event

A `*PROT` YES contract pays when the player clears the line, and also when he exits in the first half. The second part is priced into the ask. CLA-038 measured the screen premium at about +3.2c per NBA leg; CLA-102 valued the insurance on deep starter floors at 0.3–0.4c.

Joining placed `*PROT` YES legs to the standard twin's tracker quote (ticker with `PROT-` replaced by `-`):

| Window | Joined legs | `*PROT` ask | Twin ask | Twin mid | Premium over twin mid | Hit |
|---|---:|---:|---:|---:|---:|---:|
| Dec 21–25, all asks | 372 of 584 | 87.77% | 86.41% | 85.43% | +2.34c | 83.33% |
| Dec 21–25, `*PROT` ask 0.90+ | 165 | 92.84% | 91.28% | 90.26% | +2.58c | 86.67% |
| Dec 26, `*PROT` ask 0.90+ | 76 of 110 | 93.70% | 91.51% | 90.53% | +3.16c | 88.16% |

The twin quote is the last pregame tracker quote with a spread of 5c or less. It can be later than the ticket's placement, so the premium is not a same-second figure.

### 7.2 Was it just a bad week for YES floors?

Partly. Tracked standard NBA YES legs at 0.90+ hit 90.8% against a 91.7% mid on Dec 21–25 (n = 303), against 91.6% and 91.7% on Dec 3–14 (n = 438). That is about 0.9 pp of weakness. On the same dates, placed NO ceilings hit 94.1% against a 94.1% ask (n = 357) and placed standard YES props 90.7% against 92.5% (n = 43). The remaining shortfall on `*PROT` legs is the premium plus the legs described next.

By stat, NBA `*PROT` YES at 0.90+ through Dec 25: rebounds 105 / 116 (ask 93.5), threes 37 / 40 (92.7), assists 42 / 49 (93.7), points 28 / 36 (92.6).

### 7.3 Twin-mid rule: test

Rule, fixed before the table: a `*PROT` YES leg belongs to the 90%+ set only if its standard twin's mid is 0.90 or more.

| Window | Twin last mid 0.90+ | Twin last mid below 0.90 | Twin first mid 0.90+ | Twin first mid below 0.90 |
|---|---|---|---|---|
| Dec 21 | 27 / 30 | 27 / 34 | | |
| Dec 22 | 1 / 1 | | | |
| Dec 23 | 43 / 44 | 27 / 35 | | |
| Dec 25 | 11 / 13 | 7 / 8 | | |
| Dec 21–25 | 82 / 88 = 93.2% (ask 94.4, mid 92.0) | 61 / 77 = 79.2% (ask 91.1, mid 88.2) | 77 / 86 = 89.5% | 66 / 79 = 83.5% |
| Dec 26 (forward) | 43 / 47 = 91.5% (ask 94.8, mid 92.5) | 24 / 29 = 82.8% (ask 91.9, mid 87.4) | 43 / 46 = 93.5% | 24 / 30 = 80.0% |
| Pooled | 125 / 135 = 92.6% (ask 94.5, mid 92.2) | 85 / 106 = 80.2% (ask 91.3, mid 88.0) | 120 / 132 = 90.9% | 90 / 109 = 82.6% |

Pooled difference on the last mid: 12.4 pp. A naive binomial SE is 4.5 pp, and the real one is wider because legs share games and dates. The direction held on three of the four dates that had both groups (Dec 25 reversed on 8 legs). The first-quote variant, which is nearer to what a placer sees, separates less on Dec 21–25 (6.0 pp) and more on Dec 26 (13.5 pp).

Legs kept by the rule are calibrated to the twin mid (92.6% against 92.2%). Legs it removes miss their own twin mid by 9.0 pp on Dec 21–25 and 4.6 pp on Dec 26, which a premium cannot explain. I have no tested reason for that extra shortfall.

The split shows in all four stats (pooled, last mid):

| Stat | Twin mid 0.90+ | Twin mid below 0.90 |
|---|---|---|
| Rebounds | 54 / 58 = 93.1% | 41 / 49 = 83.7% |
| Assists | 33 / 35 = 94.3% | 13 / 18 = 72.2% |
| Points | 16 / 18 = 88.9% | 19 / 24 = 79.2% |
| Threes | 22 / 24 = 91.7% | 12 / 15 = 80.0% |

A cruder rule that needs no twin quote: `*PROT` ask 0.96 or more hit 49 / 49 through Dec 25 and 39 / 39 on Dec 26. The 0.90–0.96 band hit 244 / 286 = 85.3% at a mean ask near 92.4c.

Not covered: 34 Dec 26 protected legs at 0.90+ had no twin quote on the tracker (NFL, and NBA stats the tracker does not follow). All 34 hit. The rule cannot score them; the prototype gives them the `prot_ask_minus_3c` anchor and passes only the 0.96+ band.

### 7.4 What it is worth on a ticket

Independent-leg arithmetic at the pooled rates above, $5 stake, ten protected YES legs, posted price taken as the product of asks:

| Ten legs from | Hit per leg | Mean ask | Ticket survives | Posted multiple | Expected return on $5 |
|---|---:|---:|---:|---:|---:|
| Twin mid below 0.90 | 80.2% | 91.3c | 11.0% | 2.48x | $1.36 |
| Twin mid 0.90+ | 92.6% | 94.5c | 46.3% | 1.76x | $4.07 |

Both sit below $5 because the ask includes the spread and the premium. The point is the ratio: the weak legs buy 41% more posted payout and cost three quarters of the ticket's survival.

## 8. Feature definitions

All from the ticker and the side; no model input.

| Feature | Definition |
|---|---|
| `series` | Ticker up to the first hyphen, upper case |
| `sport` | Prefix map: `KXNCAAMB` ncaab, `KXNCAAWB` wcbb, `KXNCAAF` ncaaf, `KXNBA` nba, `KXNFL` nfl, `KXNHL` nhl, `KXMLB` mlb, else other |
| `is_prot` | `series` ends in `PROT` |
| `fam` | `series` minus `KX`, minus the sport prefix, minus `PROT` |
| `kind` | `total` if `fam` contains `TOTAL`; `spread` if it contains `SPREAD` or `WINMARGIN`; `ml` if `fam` is `GAME`, `1H`, `1Q`, `1P`; else `prop` |
| `elig_class` | prop YES protected = A; prop YES standard = B; prop NO = C; total YES / NO = D / E; spread YES / NO = F / G; moneyline YES / NO = H / I |
| `struct_status` | BLOCK if: sport not core; NCAAB on Kalshi (while the audit ban stands); series absent from the open collection; NO side on a YES-only series; class B. WARN if NO side on a `PROT` series |
| `twin_ticker` | For class A: the ticker with `PROT` removed from the series |
| `twin_mid` | `(twin ask + twin bid) / 2`, read in the same request cycle as the leg's own quote; valid if spread ≤ 5c and age ≤ 120 s |
| `prot_premium` | `ask − twin_mid` (class A only) |
| `p_anchor` | Class A: `twin_mid`; without a valid twin quote, `ask − 0.03`, labelled as such. Other classes: own mid; without a bid, `ask − 0.01` |
| `floor90_anchor` | Class A: `twin_mid ≥ 0.90` or `ask ≥ 0.96`. Without a twin quote: `ask ≥ 0.96` only. Other classes: `p_anchor ≥ 0.90` |

YES-only series as of Dec 26: `KXNBAGAME`, `KXNBA1H`, `KXNBA1Q`, `KXNBARACE`, `KXNCAAWBGAME`, `KXNCAAMB1H`, `KXNCAAF`, `KXNCAAFFINALIST`, `KXNCAAFSF`. This list is a snapshot; refresh it from the collection listing each slate rather than hard-coding it.

## 9. Prototype, pseudocode and shadow schema

Prototype: `CLA-171_scripts/cla171_combo_eligibility.py` (`elig_class`, `struct_check`, `twin_ticker`, `prot_anchor`, `shadow_row`, and a self-test). **Not executed**; the first step for whoever picks this up is `--selftest`.

```
for leg in ticket.legs:
    sc = struct_check(leg.ticker, leg.side, open_series=series_open_today)
    if leg.class == A_PROT_YES:
        twin = quote(twin_ticker(leg.ticker))          # same request cycle, read-only
    an = prot_anchor(leg, twin)
    write shadow_row(leg, twin, sc, an)                # never blocks, never edits the ticket
# report per ticket: n legs with would_drop_from_90_set, and the survivors' product of p_anchor
```

Where it would attach, if promoted: next to the standing-rules block in `research/preflight/prebet_audit.py` (lines 1083–1107 as read at 01:00 PT Dec 27; file was 1,567 lines). In the gate, `_validate_low_oos_leg` (`preplacement_gate.py:1219–1221`, file 4,060 lines, BP-85) looks a protected YES leg up in the standard series' cell, keyed by the protected leg's own ask band. The twin mid is the matching price for that cell. I did not trace the gate's other tiers. No production file was changed.

**Shadow output**, one JSON line per leg per ticket build, in `research/claude_architect/shadow/cla171_eligibility_YYYY-MM-DD.jsonl`:

| Field | Type | Meaning |
|---|---|---|
| `v` | int | Schema version, 1 |
| `ts_utc`, `slate_date`, `ticket_tag`, `leg_index` | str, str, str, int | Build time and identity |
| `ticker`, `side`, `series`, `sport` | str | Leg identity |
| `elig_class`, `is_prot` | str, bool | Section 8 |
| `struct_status`, `struct_reasons` | str, list | PASS / WARN / BLOCK and why |
| `ask`, `bid` | float | Leg's own quote at build |
| `twin_ticker`, `twin_ask`, `twin_bid`, `twin_age_s` | str, float, float, float | Standard twin quote; null outside class A |
| `prot_premium` | float | `ask − twin_mid`; null without a valid twin |
| `p_anchor`, `p_anchor_source` | float, str | `twin_mid`, `prot_ask_minus_3c`, `own_mid`, `own_ask_minus_1c` |
| `floor90_ask`, `floor90_anchor` | bool | 90% test on the ask and on the anchor |
| `would_drop_from_90_set` | bool | Passed on the ask, failed on the anchor |
| `outcome`, `graded_at` | str, str | Filled at grading |

## 10. Promotion criteria

**Structural lint (row 3 of the verdict).** Run in warn mode beside the audit. Move the two new checks (NO on a YES-only series; NO on a `PROT` series) to BLOCK after three slates in which every flagged leg was confirmed against the collection listing and no valid leg was flagged. The class B, NCAAB and core-sport blocks already exist in the audit and need no change.

**Twin-mid floor for `*PROT` YES (row 4).** Promote from shadow to a gate input only if all of these hold on data collected after today:

1. At least 10 more slate dates and 400 graded `*PROT` YES legs with a protected ask of 0.90+ and a twin quote taken in the same cycle as the leg quote (age ≤ 120 s).
2. Hit rate of legs with twin mid 0.90+ exceeds that of legs below it by 5 pp or more, with a date-clustered z of 2 or more, and the sign holds in both halves of the dates.
3. Kept legs are calibrated to the twin mid within ±2 pp.
4. Kept legs are at least 40% of protected 0.90+ candidates per slate on the median slate, so a ticket can still be built. In this sample the share was 56% (135 of 241).
5. Rebounds, assists, points and threes each show the same sign with 50+ legs; if only one stat carries it, restrict the rule to that stat.
6. NFL has 100+ joined legs before the rule is applied to NFL at all. Today there are none.

Reject and close the shadow if, after criterion 1 is met, the difference is under 2 pp or changes sign between halves.

**Class prior and rule-as-accuracy (rows 1 and 2).** Rejected. Reopen only if a new class appears with its own price definition, as `*PROT` did.

## 11. Combo multiplier efficiency by class

Placed legs at ask 0.90+. "Value ratio" is hit rate over mean ask (1.00 = the leg returns what it costs). "Boost per miss" is the mean log payout a leg adds divided by its miss rate.

| Class | n | Hit | Ask | Value ratio | Log boost per leg | Boost per miss |
|---|---:|---:|---:|---:|---:|---:|
| A: `*PROT` YES | 264 | 87.5% | 93.3% | 0.938 | 0.070 | 0.56 |
| B: standard YES | 656 | 92.4% | 92.9% | 0.995 | 0.075 | 0.98 |
| C: NO ceiling | 1,607 | 93.3% | 93.1% | 1.002 | 0.072 | 1.07 |
| D: total YES | 191 | 89.0% | 92.6% | 0.961 | 0.077 | 0.70 |
| E: total NO | 88 | 90.9% | 92.2% | 0.986 | 0.081 | 0.89 |
| G: spread NO | 144 | 94.4% | 92.5% | 1.021 | 0.078 | 1.40 |
| Rule-eligible, all | 2,066 | 92.5% | 93.1% | 0.994 | 0.072 | 0.96 |

GB-145 measured that makers pay independent legs 99–101% of their standalone odds and same-game legs 92–96%. Combined with this table: NO ceilings, spread NOs and non-NCAAB tail totals from games not already on the ticket are the efficient boosters. A protected YES floor in the 0.90–0.96 band is the least efficient eligible leg unless its twin mid clears 90c. Total YES is dragged down by NCAAB (75 / 88); outside NCAAB it hit 95 / 103.

## 12. Coverage of the brief's priorities

| Priority | What this report adds |
|---|---|
| 90%+ legs | Class tables (4.1–4.4); class prior null (6) |
| Protected star floors | Protected ask overstates by the premium; twin-mid floor in shadow (7) |
| NO ceilings | Calibrated in all three sports at 0.90+ (93.1–94.2% against 92.5–93.9c); the most plentiful usable class (3.4) |
| Tail-total and spread boosters | Calibrated outside NCAAB (176 / 190 against 92.5c); NCAAB totals 85.0% against 92.4c |
| Right-tail breakouts | Not addressed; the eligibility map has no bearing on them beyond listing which NO sides exist |
| Dabble 16-leg accuracy | Only the top-16-per-slate test (5). Dabble has no `*PROT` twin, NO side or collection, so nothing here transfers directly |
| Multiplier efficiency | Section 11 |
| Pre-bet and post-mortem audit | Lint and shadow row (8–10); Dec 26 compliance and ticket replay (5) |

## 13. Limits

- **Five dates.** Every protected-leg number comes from Dec 21, 22, 23, 25 and 26, about 28 NBA games and a handful of NFL games. Date-clustered SEs on five clusters are shown in brackets or omitted.
- **Twin quote timing.** The twin mid is the last (or first) pregame tracker quote, not the quote at placement. The shadow run fixes this; until then read the 12-point separation as an upper estimate and the first-quote 8 points (90.9% against 82.6%) as the nearer one.
- **Selection.** Placed legs were chosen by the placer. The tracked panel removes that, but it has no protected, NFL, NCAAF or MLB legs.
- **Small sports.** NFL has 14 + 11 protected legs at 0.90+, NCAAF 22 total-YES legs, MLB none. No verdict is offered for MLB; the map shows no MLB series until the season opens.
- **One snapshot.** The series table is a single evening. YES-only flags and `*PROT` listings change; the lint must read them fresh.
- **Dec 26 grading.** 38 of 40 tickets were fully graded at 22:25 PT; two legs were void.
- **Not executed.** The Python prototype has a self-test that has not been run.
- **Not investigated.** 24 tickets carry the prefix `KXMVECROSSCATEGORY0`; the 20-series gap between the note and the saved table.

## 14. Files

| File | Content |
|---|---|
| `CLA-171_scripts/README.md` | Programs, class definitions, golden values, traps |
| `CLA-171_scripts/plc_cls.jsonl` | Placed-leg panel with eligibility class |
| `CLA-171_scripts/wf_plc_cls.jsonl`, `wf_trk_cls.jsonl` | Walk-forward predictions |
| `CLA-171_scripts/dec26_legs.jsonl`, `dec26_holdout.json`, `trk_dec26_yes.jsonl` | Dec 26 holdout and twin quotes |
| `CLA-171_scripts/cla171_combo_eligibility.py` | Prototype, not executed |
