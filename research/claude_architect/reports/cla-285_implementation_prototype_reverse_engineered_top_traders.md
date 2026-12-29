# CLA-285 — Implementation prototype: reverse-engineered top traders

Author: Claude Architect (Worker 7). Written 2026-12-27, 13:25–14:00 PT.
Reference: `research/discovery/external_models_gap_audit_2026-12-23.md`, section "Reverse-engineered top traders" (lines 47–50). Follows the CLA-195 walk-forward validation of the same section and the CLA-194 sharp-account study.
Scope: NBA, NFL, NHL, NCAAB, NCAAF, MLB only. Research, specification and shadow prototype only. No bets, no RFQs, no database opened, no production file edited, nothing committed. No result from Dec 27, 2026 or later was read.

---

## 1. Verdict

**Nothing is promoted. The prototype ships as a shadow sidecar that logs the trader-rule fields on every candidate leg and ticket and changes no decision.**

This run made two tests that CLA-195 could not make. They change the picture:

1. **The "sportsbook minus Kalshi" rule (Swisstony) is now tested on NBA player props**, using the sportsbook prop prices that sibling brief CLA-284 extracted from the Odds API parquet. On 3,842 tracked legs from Dec 21–26, a walk-forward-calibrated book number scores no better than the Kalshi mid (Brier +0.00031, SE 0.00040). At 90c+, legs where the book exceeds the ask by 3 pp or more hit 93.3% against a 92.1c ask (30 legs, SE 6.6). **Rejected on props, as it was on NCAAB game lines.**
2. **CLA-195's only surviving lead fails a test that uses only data available at quote time.** That lead was NCAAB tail totals 25+ points from the line, kept when the book number is at or above the ask. With the closing line (known after the Kalshi quote) the kept legs go 148 of 149 against a 95.1c ask, +4.2 pp. With the opening line (known before the quote) they go 189 of 202 against a 93.7c ask, **−0.1 pp (SE 2.3)**. The lead was look-ahead. **Closed.**

One new lead appears. It has the same look-ahead defect, so it is shadow only:

3. **Protected YES floors priced 90–96c, split by the sportsbook's closing alt-Over price.** Legs where the calibrated book price is at or above the Kalshi ask hit 81 of 85 (95.3% against a 92.4c ask). The rest hit 106 of 130 (81.5% against 93.2c). The split holds on each of the 4 in-sample dates and in all four stat families. On the Dec 26 forward slate, scored with every parameter frozen, it holds in direction but shrinks: 25 of 27 (92.6% against 93.7c) against 43 of 50 (86.0% against 93.9c). The book close is stamped about 3 hours after the median placement. Finding 2 shows how a close-line split of this size can disappear once only earlier data is used.

| # | Rule from the reference | Test in this run | Out-of-sample result | Verdict |
|---|---|---|---|---|
| R3 | Devigged book − Kalshi price ≥ 3 pp (Swisstony), **player props** | 3,842 NBA prop legs, calibration fitted Dec 15–20, scored Dec 21–26 | Book ties or loses to the mid; the 90c+ buy bucket is +1.2 pp (SE 6.6) on 30 legs | Reject |
| R3b | Tail totals: keep when book ≥ ask (CLA-195 lead) | 1,011 NCAAB tail legs, book from the **open** | −0.1 pp (SE 2.3) for kept legs; the close-line version is +4.2 | Close the lead (look-ahead) |
| R3c | *PROT YES 90–96c: keep when the book close ≥ ask (new) | 215 placed legs Dec 21–25 + 77 on Dec 26 | In-sample split +13.8 pp; Dec 26 split +6.6 pp, kept legs −1.1 pp against the ask | Shadow lead; look-ahead not yet ruled out |
| R1, R2, R4, R5, R6 | Band, under-30c, NO tilt, conviction stakes, probe-then-maker | Carried from CLA-195 (no new data) | Rejected or not testable there | Logged only, no promotion path |

Standing rules are unchanged: Protected Picks stays on for every Kalshi parlay, `*PROT` stays mandatory on every YES player prop, Dabble slips stay at exactly 16 legs, a capped safer ceiling rung is replaced by a different player and never by a tighter rung, and stakes stay flat in dollars. The Kalshi mid is still the leg probability of record.

---

## 2. What is new since CLA-195

| CLA-195 limit | What this run did |
|---|---|
| "No readable sportsbook prop prices, so the book-gap rule is untested on protected floors and NO ceilings" | Joined `CLA-284_scripts/book_props_nba.jsonl` (71,735 open and close rows, 85 NBA games, tips Dec 15–26 PT, 4 stat families) to 7,849 tracked and 1,600+ placed Kalshi NBA prop legs |
| "The book close is later than the Kalshi quote; the tail-total lead may not survive a same-time book line" | Re-ran the lead with the opening line from `CLA-194_scripts/ncaab_bk.jsonl` (`pbo`), which predates every Kalshi quote |
| Prototype never ran | Still true: Python is refused in this runner. All numbers come from inline `jq` stages saved beside this report. The Python port is written against them and has not been executed (section 7) |

---

## 3. Data and joins

### 3.1 Sources

| File | Rows | Dates | Role |
|---|---:|---|---|
| `CLA-284_scripts/book_props_nba.jsonl` | 71,735 (open 10,043; close 61,692) | tips Dec 15–26 PT | Sportsbook player-prop prices by book, rung "stat ≥ N" |
| `CLA-053_scripts/nba_panel_box.jsonl` | 13,215 | Dec 3–25 | Tracked Kalshi NBA prop legs: ticker, side, last pregame bid/ask, quote time, result |
| `CLA-274_scripts/panel_trk26.jsonl` (Dec 26 NBA rows with ticker) | 972 | Dec 26 | Tracked legs on the forward day |
| `CLA-177_scripts/tl.jsonl` | 16,603 ticket-legs | Sep 23–Dec 25 | Placed ticket legs with ask, outcome, stake, placement time |
| `CLA-283_scripts/in_placed26.jsonl` | 465 (288 NBA props, 155 of them NBA `*PROT` YES) | Dec 26 | Placed legs on the forward day |
| `CLA-194_scripts/ncaab_bk.jsonl` + `ncaab_bk_ref.json` | 13,094 legs (6,837 totals) | Dec 3–26 | NCAAB legs with book probability from the open (`pbo`) and close (`pbc`) |

### 3.2 Book probability

- American odds to implied: `−A → A/(A+100)`, `+A → 100/(A+100)`.
- **Two-sided** (a book lists Over and Under at the rung): power devig. Solve `io^k + iu^k = 1` by bisection on k ∈ [0.3, 4] (40 steps) and take `p_over = io^k`. Median across books.
- **One-sided** (alt rungs list only the Over): `raw = io` (median across books). For calibration, see 4.1.
- Our side: `p = p_over` for YES, `1 − p_over` for NO.

Two-sided prices exist only near the main line. At 90c+ every matched leg is one-sided: books post alt Overs and no alt Unders. Our NO ceilings are therefore priced from the complement of a longshot Over, and our protected floors from a favourite alt Over.

### 3.3 Join key and its traps

Key: game date (PT) | stat family | rung N | player key. Kalshi ticker `KXNBAREBPROT-26DEC21DENLAC-DENJMURRAY27-8` → family rebounds, protected, 2026-12-21, code `denjmurray` (numbers removed), N = 8. Book player key: first initial + last name (`jmurray`), and first initial + all later names joined. Suffixes jr, sr, ii, iii and iv are dropped. The Kalshi code has a team prefix of 2–4 letters, so the matcher tries `code[2:]`, `code[3:]` and `code[4:]`.

**Trap found and fixed.** The first join matched Davion Mitchell (CLE) and Donovan Mitchell (MIA) to the same key `dmitchell` on Dec 16. The book price then belonged to the wrong player: a 93c Kalshi leg was given a 40% book number. The final join drops any key that maps to two or more distinct book players on the same date: 372 of 7,849 tracked legs (4.7%) and 11 of 288 Dec 26 placed legs.

### 3.4 Coverage (tracked legs, tight quotes of 5c or less, graded, Dec 15–26)

| Item | Legs |
|---|---:|
| Tight tracked legs | 7,849 |
| Dropped as ambiguous | 372 |
| With a book close | 7,208 |
| … of which two-sided | 772 |
| With a book open | 461 |
| Book open stamped before the Kalshi quote | 409 |
| Book close stamped before the Kalshi quote | **5** |

Timing: the book open is a median 12.1 hours before tip. The book close is a median 4 minutes before tip. The Kalshi tracked quote is a median 1.0 hour before tip, and placed tickets a median 3.1 hours before tip. **Every close-based number in this report uses a book price that came after the Kalshi decision.**

---

## 4. Results

Windows: calibration fitted on W1 = Dec 15–20 tracked legs; scored on W2 = Dec 21–26. Dec 26 placed legs are a forward day, scored with every parameter frozen from earlier dates. SE is clustered by slate date unless marked otherwise.

### 4.1 Is the book a better leg probability than the Kalshi mid? (R3 on props)

| Book number | Legs | Dates | Hit % | Mid | Book | Hit − book (SE) | Brier, mid | Brier, book − mid (SE) |
|---|---:|---:|---:|---:|---:|---|---:|---|
| Two-sided, proportional devig, close | 772 | 8 | 65.8 | 66.4 | 64.5 | +1.3 (1.6) | 0.22176 | −0.00020 (0.00085) |
| Two-sided, power devig, close | 772 | 8 | 65.8 | 66.4 | 66.0 | −0.2 (1.6) | 0.22176 | −0.00032 (0.00106) |
| Two-sided, power devig, **open (as-of)** | 461 | 8 | 70.9 | 67.4 | 66.2 | +4.7 (1.8) | 0.20403 | +0.00263 (0.00333) |
| One-sided, `io / 1.07`, close | 6,436 | 8 | 85.4 | 84.5 | 82.3 | +3.0 (0.5) | 0.12042 | +0.00092 (0.00023) |
| One-sided, walk-forward calibrated, close, W2 | 3,842 | 5 | 84.7 | 84.5 | 86.3 | −1.6 (0.3) | 0.12520 | +0.00031 (0.00040) |
| Same, ask 90c+ | 1,334 | 5 | 92.8 | 92.4 | 93.1 | −0.3 (0.9) | — | +0.00024 (0.00042) |

Calibration of the one-sided price: `p_over = sigmoid(logit(io) + δ_side)`, where δ is fitted by moment matching on W1 (2,594 legs) separately for legs on our YES side (low rungs) and our NO side (high rungs). Frozen values: δ_yes = −0.2698, δ_no = −0.4890. A raw alt Over at 80% implied becomes 75.3% for a YES rung. A longshot alt Over at 10% implied becomes 6.4%, so its NO complement rises from 90.0% to 93.6%.

Reading:

- At the main line, a power-devigged consensus ties the mid even with a 1-hour look-ahead. At the open, the book is 12 hours stale and loses (not significantly).
- An uncalibrated alt price under-states our side by 3 pp. This is the favourite-longshot loading of one-sided alt prices; CLA-188 found the same for totals. Calibrated walk-forward, it still does not beat the mid at any price level.

**The book number is not a better leg probability than the Kalshi mid, so p_leg stays the mid.**

### 4.2 The buy rule on props, W2, ask 90c+

| Calibrated book − ask | Legs | Hit % | Ask | Mid | Book | Hit − ask (SE) | Hit − mid (SE) |
|---|---:|---:|---:|---:|---:|---|---|
| ≥ +3 pp (Swisstony buy) | 30 | 93.3 | 92.1 | 91.5 | 95.6 | +1.2 (6.6) | +1.9 (6.6) |
| 0 to +3 | 545 | 92.5 | 92.0 | 91.2 | 93.1 | +0.5 (0.9) | +1.3 (0.9) |
| −3 to 0 | 727 | 93.1 | 94.3 | 93.2 | 93.2 | −1.2 (1.2) | −0.1 (1.2) |
| ≤ −3 pp (veto direction) | 32 | 90.6 | 95.7 | 93.8 | 90.3 | −5.1 (3.5) | −3.2 (3.4) |

The buy rule fires on 2.2% of 90c+ legs, and those legs are not distinguishable from the rest. The veto direction leans the expected way but sits under one standard error from the mid.

By class, tracked W2, ask 90c+:

| Class | Book ≥ ask | Legs | Hit % | Ask | Hit − mid (SE) |
|---|---|---:|---:|---:|---|
| NO ceiling | yes | 252 | 94.8 | 91.7 | +3.8 (1.4) |
| NO ceiling | no | 721 | 93.3 | 94.5 | 0.0 (1.2) |
| Standard YES | yes | 323 | 90.7 | 92.2 | −0.6 (1.0) |
| Standard YES | no | 38 | 86.8 | 92.6 | −4.3 (5.2) |

The NO-ceiling "agree" cell (z ≈ 2.7 against the mid) does **not** replicate on placed NO ceilings in the same window: 91 legs, 89.0% against a 92.0c ask (−3.0, SE 0.9). Placed Dec 15–20 legs went +1.0 (69 legs), and the Dec 26 forward day went 15 of 15 against 7 of 7. Treated as noise.

### 4.3 The protected-floor split (R3c, the new lead)

Unique placed `*PROT` YES legs, NBA, ask 90c+, matched to a one-sided book close, calibrated with the frozen δ_yes.

| Sample | Book ≥ ask | Legs | Dates | Hits | Hit % | Ask | Book | Hit − ask (date SE) |
|---|---|---:|---:|---:|---:|---:|---:|---|
| Dec 21–25 | yes | 85 | 4 | 81 | 95.3 | 92.4 | 93.4 | +2.9 (0.8) |
| Dec 21–25 | no | 130 | 3 | 106 | 81.5 | 93.2 | 91.7 | −11.6 (0.3) |
| … book 0–3 pp under the ask | — | 114 | 3 | 95 | 83.3 | 93.1 | 92.2 | −9.8 (1.1) |
| … book 3+ pp under the ask | — | 16 | 3 | 11 | 68.8 | 93.6 | 88.6 | −24.8 (12.8) |
| **Dec 26 forward** | yes | 27 | 1 | 25 | 92.6 | 93.7 | 94.5 | −1.1 |
| **Dec 26 forward** | no | 50 | 1 | 43 | 86.0 | 93.9 | 90.3 | −7.9 |
| Dec 26, book 3+ under | — | 13 | 1 | 13 | 100 | 96.7 | 85.3 | +3.3 |
| Pooled | yes | 112 | 5 | 106 | 94.6 | 92.7 | 93.6 | +1.9 (1.2) |
| Pooled | no | 180 | 4 | 149 | 82.8 | 93.4 | 91.3 | −10.6 (1.0) |
| Ask 96c+ only | yes / no | 8 / 40 | 4 | 8 / 40 | 100 / 100 | 96.6 / 97.4 | — | +3.4 / +2.6 |

Consistency checks, in-sample, all bands:

| Date | Agree legs, hit vs ask | Other legs, hit vs ask |
|---|---|---|
| Dec 21 | 85, 89.4% vs 88.1 | 151, 77.5% vs 86.5 |
| Dec 22 | 5, 100% vs 85.6 | 4, 75.0% vs 85.3 |
| Dec 23 | 41, 97.6% vs 90.5 | 109, 78.9% vs 90.3 |
| Dec 25 | 24, 95.8% vs 89.4 | 25, 80.0% vs 87.3 |

| Family (ask 90c+) | Agree | Other |
|---|---|---|
| Assists | 23 legs, 95.7% vs 93.0 | 21, 71.4% vs 92.9 |
| Points | 15, 86.7% vs 91.8 | 19, 68.4% vs 92.8 |
| Rebounds | 27, 96.3% vs 92.2 | 71, 87.3% vs 93.4 |
| Threes | 20, 100% vs 92.2 | 19, 84.2% vs 93.1 |

Inside the 93–96c ask band: agree 34 legs, 91.2% against 93.9c; other 48 legs, 77.1% against 93.7c.

What this shows and what it does not:

- **The split explains much of the known protected-floor haircut.** CLA-178, CLA-205, CLA-210, CLA-274 and CLA-276 all found `*PROT` YES under 96c running 4–10 pp under the ask. Here the haircut sits almost entirely in legs whose book price is below the ask.
- **The book average does not explain it.** All 215 in-sample legs hit 87.0% against a calibrated book mean of 92.4%. The book is as wrong as the ask on average; only the ranking carries information.
- **It is not monotone.** On Dec 26 the 13 legs with the book 3+ pp under the ask all hit. A real veto signal would show its worst results there.
- **Look-ahead is the main risk.** The close is stamped a median 3.1 hours after placement, and finding 4.4 shows the same design losing its whole effect once the earlier line is used. Starting-lineup news, minutes restrictions and late scratches reach the book close but not a placement 3 hours earlier. `*PROT` protects against a DNP, not against a minutes cap, so the split may be measuring late minutes news.
- **An as-of test is not possible on disk.** The book open covers only main lines: 54 placed legs match an open price, 12 of them protected, and all sit far from their open line (book 53–58% against asks of 81–86%). They are legs whose line moved, and too few to read.
- **Multiple comparisons.** This is one of about 24 cells examined in this run. Its in-sample z is above 3, unclustered, but the clustered SE rests on 3–4 dates.

### 4.4 As-of re-test of the tail-total lead (R3b)

NCAAB total legs with the rung 25+ points from the line. Same legs universe, two book stamps.

| Book stamp | Filter | Legs | Games | Hits | Hit % | Ask | Hit − ask (game SE) |
|---|---|---:|---:|---:|---:|---:|---|
| Close (after the quote) | book ≥ ask | 149 | 101 | 148 | 99.3 | 95.1 | +4.2 (0.7) |
| Close | book < ask | 838 | 397 | 795 | 94.9 | 97.0 | −2.2 (1.1) |
| **Open (before the quote)** | book ≥ ask | 202 | 122 | 189 | 93.6 | 93.7 | **−0.1 (2.3)** |
| Open | book < ask | 809 | 358 | 774 | 95.7 | 97.0 | −1.3 (1.0) |
| Open, Dec 3–13 | book ≥ ask | 108 | 64 | 102 | 94.4 | 93.6 | +0.8 (3.2) |
| Open, Dec 14–26 | book ≥ ask | 94 | 58 | 87 | 92.6 | 93.7 | −1.1 (3.5) |

(The close row differs slightly from CLA-195's 103 of 105 because the distance here is measured on the CLA-194 table and from each game's own line. The sign and size agree.)

With only information available before the quote, the filter selects nothing. The close version works because the close line has moved toward the result. **Any book-agreement filter must be stamped before the Kalshi decision, and the prototype enforces this with `tt_book_asof`.**

### 4.5 Rules carried from CLA-195 without new data

| Rule | CLA-195 result | Prototype handling |
|---|---|---|
| R1, 50–70c entry band | Sign flips by sport and window | `tt_band` logged; no effect |
| R2, never buy under 30c | Already satisfied (12 of 7,670 placed legs) | `tt_under30` audit line |
| R4, NO over YES | Side offset loses to the mid in NBA, NCAAB, NHL | `tt_side_no` logged |
| R5, conviction stakes | Model 3+ pp above the ask is the weakest bucket | `tt_conviction_pp` logged; stakes stay flat in dollars |
| R6, probe then maker cascade | Not testable; research workers may not send RFQs | No field; the owner-run experiment in CLA-195 §5.5 stands |

---

## 5. Impact on the brief's priorities

| Priority | What this run says |
|---|---|
| Protected star floors | The only new lead. A protected YES floor at 90–96c whose calibrated book alt-Over price is below the ask hit 81.5% (in-sample) and 86.0% (Dec 26). Protected floors at 96c+ went 48 of 48 regardless of the flag. Shadow warning only |
| Right-tail breakouts | No book prices for Kalshi breakout rungs beyond the alt ladders; nothing new |
| Independent tail-total / spread boosters | CLA-195's tail-total book filter is closed as look-ahead. Distance from the line is still priced by the mid (CLA-119) |
| Dabble 16-leg accuracy | No Dabble legs overlap the book window (Dec 15–26). The CLA-195 finding stands: rank by no-vig or mid, never by edge or conviction, never use a 50–70% band. The prototype's 16-leg picker encodes this |
| Combo multiplier efficiency | κ = ln(ask)/ln(p_leg) per leg is logged. With p_leg = mid it sits near 1 by construction; CLA-195's table stands |
| Pre-bet and post-mortem audit | New audit lines `tt_prot_book_warn` and `tt_book_asof`; the scorecard grades every flag by date |

---

## 6. Prototype design

Two layers, both in `research/claude_architect/reports/CLA-285_scripts/`:

- **jq stages (executed).** `stage_a_book_rows.jq` (devig every book row), `stage_b_join_legs.jq` (join to Kalshi legs with the ambiguity drop and as-of flags), `stage_b26_join_placed26.jq` (forward day), and the analysis programs that produced every table above.
- **Python port `tt_shadow.py` (written against the jq, not executed)** with the four shadow schemas below and a `unittest` file. Standard library only.

### 6.1 Feature definitions (frozen 2026-12-27)

| Field | Definition |
|---|---|
| `leg_class` | `prot_yes` (series contains `PROT`, side YES), `std_yes`, `no_ceiling` (side NO), `game_line`, `tail_total` |
| `tt_mid`, `tt_width` | (bid + ask)/2 and ask − bid; null without a bid |
| `p_leg` | `tt_mid` if present, else ask. The leg probability of record |
| `tt_band` | ask band: `lt30`, `30-50`, `50-70`, `70-90`, `90-95`, `95+` |
| `tt_under30` | ask < 0.30 |
| `tt_side_no` | side is NO |
| `tt_book_p` | our-side book probability: two-sided power devig median; else one-sided calibrated `sigmoid(logit(io) + δ_side)`, δ_yes = −0.26979, δ_no = −0.48899 |
| `tt_book_src` | `two_way_power` or `one_sided_cal`; `tt_book_n` books used |
| `tt_book_ts`, `tt_book_asof`, `tt_book_age_min` | book snapshot time; true only if the snapshot is at or before the Kalshi quote or placement time; age in minutes |
| `tt_edge_pp` | 100 × (`tt_book_p` − ask) |
| `tt_edge_buy` | `tt_edge_pp` ≥ 3 (Swisstony) |
| `tt_book_agree` | `tt_book_p` ≥ ask |
| `tt_book_disagree` | `tt_edge_pp` ≤ −3 |
| `tt_prot_book_agree` | `leg_class == prot_yes` and ask ≥ 0.90 and `tt_book_agree` |
| `tt_prot_book_warn` | `leg_class == prot_yes` and 0.90 ≤ ask < 0.96 and book present and not `tt_book_agree` |
| `tt_conviction_pp` | 100 × (model p − ask) |
| `tt_tail25` | total leg with rung ≥ 25 points from the line (NCAAB scale) |
| `kappa` | ln(ask)/ln(`p_leg`) when 0 < `p_leg` < 1 |

### 6.2 Pseudocode

```
for each candidate leg L at build time t:
    P = parse_kalshi_prop_ticker(L.ticker)          # family, protected, date, code, rung
    B = match_book(book_index, P)                    # None if no key or key is ambiguous
    if B and B.snapshot_ts <= t:                     # as-of only; a later snapshot is logged but flagged
        p_over, src = power_devig(B) if B.two_sided else calibrate(B.raw_over, L.side)
        book_p = p_over if L.side == "yes" else 1 - p_over
    row = tt_leg(L, book_p, src, asof=(B.snapshot_ts <= t))
    row.decision_effect = "none"
    append row to shadow/tt_leg_<slate>.jsonl

for each candidate ticket T:
    lint: PROTECTED_PICKS_OFF, YES_PROP_NOT_PROT, NCAAB_ON_KALSHI, NON_CORE_SPORT, UNDER30_LEG
    counts: n tt_prot_book_warn, n tt_book_disagree
    p_all_mid = prod(p_leg); posted_multiple = 1 / prod(ask); stake_usd in dollars
    verdict = "SHADOW_ONLY"

Dabble 16: one leg per game ranked by p_leg (no-vig or mid), fill to exactly 16, else NO_SLIP.
```

### 6.3 Shadow-output schemas

Leg row (`cla285.tt_leg.v1`), one JSON line per candidate leg per build:

```json
{
  "schema": "cla285.tt_leg.v1",
  "built_ts_utc": "2026-12-28T00:10:00Z",
  "slate_date": "2026-12-27",
  "sport": "nba",
  "ticker": "KXNBAREBPROT-26DEC27DENLAC-DENJMURRAY27-4",
  "side": "yes",
  "leg_class": "prot_yes",
  "ask": 0.93, "bid": null, "quote_ts_utc": "2026-12-28T00:05:12Z",
  "tt_mid": null, "tt_width": null, "p_leg": 0.93,
  "tt_band": "90-95", "tt_under30": false, "tt_side_no": false,
  "tt_book_p": 0.912, "tt_book_src": "one_sided_cal", "tt_book_n": 3,
  "tt_book_ts_utc": "2026-12-27T23:58:40Z", "tt_book_asof": true, "tt_book_age_min": 6.5,
  "tt_edge_pp": -1.8, "tt_edge_buy": false, "tt_book_agree": false, "tt_book_disagree": false,
  "tt_prot_book_agree": false, "tt_prot_book_warn": true,
  "tt_conviction_pp": null, "tt_tail25": false, "kappa": 1.0,
  "placed": false, "ticket_id": null, "stake_usd": null,
  "decision_effect": "none",
  "result": null, "settled_ts_utc": null
}
```

Ticket row (`cla285.tt_ticket.v1`): `ticket_id`, `slate_date`, `n_legs`, `stake_usd`, `protected_picks`, `product_of_asks`, `posted_multiple`, `p_all_mid`, `exp_hits_mid`, `lint` (list of codes), `n_prot_book_warn`, `n_book_disagree`, `n_book_asof`, `kappa_mean`, `verdict: "SHADOW_ONLY"`, `decision_effect: "none"`.

Dabble row (`cla285.tt_dabble16.v1`): `slate_date`, `status` (`OK` or `NO_SLIP`), `legs` (exactly 16 when OK, each with `p_leg`, `game_id`, `tt_book_p`), `one_per_game_count`, `exp_hits`, `p_all`, `rank_key: "p_leg"`.

Scorecard row (`cla285.tt_scorecard.v1`): per flag and date window, `n`, `hits`, `hit_rate`, `mean_ask`, `mean_p_leg`, `hit_minus_ask_pp`, `se_date_pp`, `brier_p_leg`, `brier_book`, `n_asof`.

### 6.4 Consumers

| Consumer | Reads | Uses |
|---|---|---|
| Kalshi parlay builder | `tt_leg` rows | Display only: `tt_prot_book_warn` beside each protected floor. No ranking or gating change |
| Dabble 16-leg builder | `tt_dabble16` | Comparison slip ranked by p_leg; checks the 16-leg count |
| Pre-bet audit | `tt_ticket.lint`, warn counts | Informational lines. Existing blocks (protected picks, `*PROT`, NCAAB) are restated, not replaced |
| Post-mortem | `tt_scorecard` | Monthly table by flag and class; the as-of and close versions of each flag side by side |

---

## 7. Prototype status and tests

- jq stages: executed; outputs `book_rows_nba.jsonl` (71,735 rows), `legs_book_nba.jsonl` (21,366), `legs_book_nba_p26.jsonl` (288). Check values are in the scripts `README.md`.
- `tt_shadow.py` and `test_tt_shadow.py`: written against the jq stages, **never executed** (every `python3` form is refused in this runner). The first job for anyone with Python: run `python3 test_tt_shadow.py`, then reproduce the in-sample row "85 legs, 81 hits, ask 92.4" from `legs_book_nba.jsonl`.
- Unit-test examples cover: odds conversion (−110 → 0.5238), power devig of −110/−110 (0.5), one-sided calibration, ticker parse, name keys with suffixes, the ambiguity drop (two `dmitchell` players on one date return no match), ticket lint (non-`*PROT` YES prop, NCAAB leg, protected picks off), the Dabble picker (15 candidates → `NO_SLIP`; 20 candidates over 10 games → 16 legs with one per game first), and the scorecard.

---

## 8. Promotion criteria (fixed now, before any shadow row is graded)

Only `tt_prot_book_warn` has a path. Every other `tt_*` field is logged for the post-mortem and has no promotion path unless a pre-declared 60-day window shows the same sign in both halves with z ≥ 3.

**Step 0, a data prerequisite.** The current Odds API capture stores only an open (main lines, about 12 hours before tip) and a close (about 4 minutes before tip). A valid test needs a **book alt-prop snapshot stamped at or before the Kalshi placement time**, for example a capture 60–90 minutes before tip, or at the time of each prewarm run. Until such rows exist, `tt_book_asof` is false on nearly every protected leg and the flag cannot be graded. Adding the capture is an owner decision. This brief changes no production code.

**Step 1, a paper test on single contracts.** Grade only rows with `tt_book_asof = true` and the book stamped at most 30 minutes before the Kalshi quote. Promote `tt_prot_book_warn` from display-only to a **swap suggestion** (replace the flagged floor with a different player, never a tighter rung) only if all of these hold:

1. At least 300 flagged and 300 unflagged protected YES legs at 90–96c, from at least 20 slate dates.
2. Flagged legs hit at least 5.0 pp below unflagged legs, date-clustered z ≥ 3.0 (the standing forward t-stat bar).
3. Unflagged legs hit at or above their ask (difference ≥ 0 pp, z ≥ 1). This makes sure the swap moves the leg toward a winning side and not just toward a smaller loss.
4. The sign of criterion 2 holds in each chronological half and in at least 3 of 4 stat families.
5. The same split, re-run with the close book on the same rows, is reported beside the as-of version. If the as-of gap is under half the close gap, look-ahead is the main driver: stop.
6. The version count in the multiple-testing ledger is updated (this run: about 24 cells), and one untouched holdout of at least 5 slates is kept until the end.

**Stop rule.** Close the idea if, at 300 flagged as-of legs, the flagged-minus-unflagged gap is under 2.0 pp.

**Never.** No flag may block a ticket, change a stake, change p_leg, or remove Protected Picks or `*PROT`. Promotion needs Blaine's explicit yes after he has seen the forward results.

---

## 9. Limits

- **Look-ahead in every close-based number.** The book close is a median 4 minutes before tip, after every Kalshi quote and placement. Section 4.4 shows a close-based filter with z ≈ 6 dropping to zero with an earlier stamp.
- **Short window.** Book props cover 12 slates (Dec 15–26). Protected floors with a book price cover 5 dates; the date-clustered SE rests on 3–5 clusters.
- **One sport for props.** NBA only. `CLA-284_scripts/book_props_nhl.jsonl` exists (15,280 rows), but only 21 placed NHL point legs fall on Dec 26, so NHL was not run. NFL, NCAAF and MLB have no book prop extract.
- **One-sided calibration.** δ is a single log-odds shift per side, fitted on 6 dates. It removes the mean bias, not any rung-dependent bias.
- **Join losses.** 4.7% of tracked legs were dropped as ambiguous. Legs whose ticker code does not end in initial + last name (for example nicknames) do not match. The matched set may not be random.
- **Duplicates.** Placed legs were reduced to unique (ticker, side). Legs on the same player in one game are not independent, and no game-level clustering was applied to the protected split.
- **Tools.** All arithmetic was done in inline `jq`. The Python port has not run.

---

## 10. Files

All under `research/claude_architect/reports/CLA-285_scripts/`:

| File | Content |
|---|---|
| `book_rows_nba.jsonl` | Stage A: one row per book prop row, proportional and power devig, one-sided raw, player keys |
| `legs_book_nba.jsonl` | Stage B: 21,366 Kalshi NBA prop legs (tracked Dec 3–26, placed Sep–Dec 25) with book open/close probabilities of our side, ambiguity and as-of flags |
| `legs_book_nba_p26.jsonl` | Dec 26 placed NBA prop legs joined the same way |
| `stage_*.jq`, `analysis_*.jq` | The programs, run inline (`jq -f` is refused here) |
| `tt_shadow.py`, `test_tt_shadow.py` | Python port and unit tests, not executed |
| `README.md` | Inputs, outputs, row counts, check values |

Inputs reused, not copied: `CLA-284_scripts/book_props_nba.jsonl`, `CLA-053_scripts/nba_panel_box.jsonl`, `CLA-274_scripts/panel_trk26.jsonl`, `CLA-177_scripts/tl.jsonl`, `CLA-283_scripts/in_placed26.jsonl`, `CLA-194_scripts/ncaab_bk.jsonl`, `CLA-194_scripts/ncaab_bk_ref.json`.
