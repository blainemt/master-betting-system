# CLA-284 — Implementation Prototype: Niche Models & Reverse-Engineered Sharp Accounts

**Author:** Claude Architect (Worker 3) · **Date:** 2026-12-27 (run 1:25–2:10 PM PT) · **Status:** research, spec and prototype only. No production code, bets, RFQs, databases or daemons touched.
**Reference:** `research/discovery/external_models_gap_audit_2026-12-23.md`, section "Niche Models & Reverse-Engineered Sharp Accounts" (lines 45–62), queue item EXT-003 (line 67)
**Predecessors:** CLA-194 (walk-forward validation of the same section), CLA-195 (top traders), CLA-196 (open repositories)
**Scope:** NBA, NFL, NHL, NCAAB, NCAAF, MLB only. Nothing here touches soccer, tennis or UFC, although the two reverse-engineered wallets trade those sports.

---

## 1. Verdict

**Ship the prototype as a shadow sidecar. Promote nothing.** The fresh Kalshi mid stays the probability of record for every leg.

This run adds the one test that CLA-194 could not run: **sportsbook player-prop prices against Kalshi NBA and NHL prop legs.** An earlier attempt of this brief (10:06 AM PT, serial runner, Python available) decoded the Odds API event-odds parquet into two tables of player-prop prices: 71,735 NBA rows and 15,280 NHL rows, covering the slates of Dec 15–26. I devigged those prices and joined them to 7,926 tight, graded Kalshi prop legs on 8 slates.

| # | Recipe (audit section) | Result on NBA and NHL props, this run | Verdict |
|---|---|---|---|
| 3 | **"Swisstony": buy when the devigged sportsbook fair beats the Kalshi price by 3+ points** | The book close is **worse** than the Kalshi mid on Brier: +0.00070 (SE 0.00029) on all legs and +0.00076 (SE 0.00026) at a mid of 90%+, even though that close was read **about 51 minutes after** the Kalshi quote. A walk-forward logit blend gains nothing: +0.00005 (SE 0.00008) on 6,046 scored legs. | **Reject** as a probability input |
| 3a | Buy zone (book − ask > 3 points) on NBA YES floors | 596 flagged floors hit 86.6% against an 82.2c mid. The unflagged floors hit 80.0% against 81.3c. The contrast is **+5.6 points (SE 1.8)**, positive in both halves of the sample. But the book price is look-ahead (the close comes after the Kalshi quote), and a walk-forward shift keyed on the flag improves Brier by only −0.00031 (SE 0.00036). At 90c+ the contrast is +2.9 (SE 2.8). | **Shadow flag, top forward-test priority**, needs time-stamped book reads |
| 3b | `BOOK_DISAGREES_90` (mid ≥ 90%, book < 90%) on props | 530 flagged against 1,451 others: contrast **+0.2 points (SE 0.6)** | **Reject** on props; the NCAAB-totals version from CLA-194 stays in shadow |
| 3c | Use a book alt-ladder price as a leg probability | The one-sided alt-over devig is **over-confident on floors** (a book fair of 96.3% hits 94.1%; a fair of 92.5% hits 90.1%) and **under-confident on ceilings** (book 92.3% → 95.7% hit). The Kalshi mid stays within about 1 point in the same bins. | Never use a book alt price as a floor probability |
| 1, 1b, 2, 4, 5 | Entry band, under-30c exclusion, probe-then-rest, NO-maker tilt, conviction sizing | Not re-tested. CLA-194 rejected all five on the same tracked panel; nothing on disk has changed since. | Carried forward unchanged as telemetry |
| 6 | Niche repositories (isotonic and EV selection, CLV tracking, shadow fills, five-gate risk lint) | Rejected for probability use in CLA-196. The prototype keeps CLV, the shadow-fill replay and a standing-rules lint as **audit telemetry only** | Telemetry |
| D | Dabble: rank on model minus Dabble-implied probability | CLA-194: the 86 legs flagged at 3+ points hit 51.2% against 71.5% for the rest | Do not rank on edge; log `p_rank_dabble = min(model, implied)` |

**The practical lesson for the right side of each leg.** On NBA floors, a sportsbook number above the Kalshi ask looked like a winner. It was only a winner when the book was quoted *after* our quote. That is late news reaching the book first. We already know Kalshi trails ESPN injury news by 10–20 minutes (CLA-114), and CLA-113 found steam passes through to Kalshi one for one. So the only version that could be real is **"the book moved and Kalshi has not yet."** The sidecar logs it with timestamps so the forward test can settle it.

---

## 2. What this brief asked for and what is new

The brief asks for a working prototype that computes this topic's features from data on disk, with unit-test examples and a shadow-output schema readable by three consumers: the Kalshi parlay builder, the Dabble 16-leg builder, and the pre-bet / post-mortem audit.

**What is new compared with CLA-194:**

1. **Sportsbook prop prices for NBA and NHL legs.** CLA-194 could score the book-versus-market gap only on NCAAB game lines, because the prop prices sat in parquet that its runner could not read. The earlier CLA-284 attempt had Python and wrote `build_book_props.py`, which slims the Odds API parquet into one row per (event, snapshot kind, stat family, player, rung). That made recipe 3 testable on the leg classes we actually place: YES floors (the protected star floors) and NO ceilings.
2. **A timing audit of the book snapshots.** The close snapshot turns out to be later than the last Kalshi quote on 7,921 of 7,926 legs. Every close-based number here is therefore an upper bound, the same trap CLA-194 found with the DraftKings NCAAB close.
3. **One module for all three consumers.** `sharp_recipes.py` replaces CLA-194's `cla194_sharp_recipe_shadow.py`. It adds the devig and join code for sportsbook props and ticket and slip audits that lint the standing rules.

**Not redone.** CLA-194 already scored the entry band, probe-then-rest, the NO tilt, conviction sizing and the Dabble read-across on the same tracked panel, which has no new graded dates since. Section 6 quotes those results.

---

## 3. Data and method

### 3.1 Panels

| Panel | Rows | Dates | Content | Source |
|---|---:|---|---|---|
| NBA sportsbook props | 71,735 (61,692 close, 10,043 open) | Tips Dec 16 01:11 UTC to Dec 27 03:40 UTC (PT slates Dec 15–26), 85 events | Points, rebounds, assists, threes; main and alternate markets; up to 10 US books per row. Close: median 7 books. Open: 60% single-book, median 12.1 h before tip. | `CLA-284_scripts/book_props_nba.jsonl` (earlier attempt) |
| NHL sportsbook props | 15,280 (14,011 close, 1,269 open) | Same window, 76 events | Points, SOG, goals, assists. The open covers only points and SOG, about 24 h before the tip | `CLA-284_scripts/book_props_nhl.jsonl` |
| Tracked Kalshi legs | 17,742 NBA and NHL legs; 9,472 on the 8 slates inside the book window | Dec 16, 17, 18, 21, 22, 23, 25, 26 | Last pre-tip quote (ask, bid, mid), first quote, last-logger-run time, result | `CLA-185_scripts/featx.jsonl` |
| **Joined scoring panel** | **7,926 legs** (5,065 NBA NO ceilings, 2,715 NBA YES floors, 143 NHL NO ceilings, 3 NHL YES) | 8 slates | Tight quote (5c or less), graded, matched to a book close, player key unambiguous | `CLA-284_scripts/stages/joined.jsonl` |

Join accounting: 8,596 of 9,472 in-window legs (90.8%) matched a close row and 654 matched an open row. 340 were dropped as ambiguous, because two different book players produced the same Kalshi-style code on one date. Only 975 of the 7,926 scored legs had a **two-way** book price at that exact rung. The rest are one-sided alternate prices.

The tracked panel has no NFL, NCAAF or MLB prop legs, and the book tables have no MLB, NFL or NCAAF props. Those sports are covered only by the prototype's lint and telemetry, not by any new scored result.

### 3.2 Feature definitions (exact)

| Feature | Definition |
|---|---|
| `implied(a)` | American price to implied probability: `100/(a+100)` for `a > 0`, `−a/(−a+100)` otherwise |
| Two-way devig | `p_over = implied(over) / (implied(over) + implied(under))` |
| One-sided devig | `p_over = σ(logit(implied(over)) − logit(1.07/2))`, which shifts by 0.1402 in log-odds. A 50/50 market with a 7% overround maps back to 0.5. The 7% comes from the measured median two-way overround on 65,659 NBA book quotes: **6.78%** (IQR 6.51–7.11%). |
| `book_fair` | Median across books of the per-book `p_over` at rung N. Rung N means "stat ≥ N", the book's Over (N − 0.5). For a NO leg the fair is `1 − p_over`. |
| `book_n_books`, `book_n_two_way` | Number of books, and how many of them posted both sides |
| Join key | `sport | PT slate date of tip | player code | stat family | N | snapshot kind`. The player code is the first initial plus the last name in capitals with accents folded, generated with and without the suffix (Jr., II…). The Kalshi code is the ticker's player segment with the team prefix (3, then 2, then 4 letters, matched against the game code) and the jersey number removed. |
| `kalshi_info_ts` | `tip − look·3600`: the last logger run before tip. The tracker's last row is the last *change*, so the quote is known to hold until this time. |
| `book_age_min` | `(kalshi_info_ts − book_snap) / 60`. **Negative means the book was read after the Kalshi quote (look-ahead).** |
| `book_gap` | `book_fair − ask`, own side |
| `BOOK_EDGE_GT3` | `book_gap > 0.03` |
| `BOOK_DISAGREES_90` | `mid ≥ 0.90` and `book_fair < 0.90` |

### 3.3 Timing: the close is look-ahead

| Quantity | p10 | p25 | Median | p75 | p90 |
|---|---:|---:|---:|---:|---:|
| `book_age_min` for the close (minutes; negative = book later) | −58.1 | −53.3 | **−51.4** | −26.1 | −22.1 |
| Book close minus tracker tip (minutes) | +5.6 | | +5.6 | | +5.6 |

Only **5 of 7,926** legs have a close read before the Kalshi information time. The Kalshi logger's last run is a median 0.78 h before tip (quartiles 0.29 h and 0.79 h). The close snapshot lands about 5.6 minutes after the tracker's tip time. It is a pre-game line in the Odds API's own clock, but it is later than anything our Kalshi record knows.

The **open** snapshot is clean: about 12 h (NBA) or 24 h (NHL) before tip, earlier than every last Kalshi quote. It covers mostly main lines, so only 527 scored legs have one.

**So the close-based tests are an upper bound on what the book can add.** If the book cannot beat the Kalshi mid while it can see 50 minutes into the future, a clean book read cannot either. Where the close *does* look good (section 4.4), it may be the future it can see.

### 3.4 Walk-forward design

- **Blend (section 4.3).** `logit p = logit(mid) + λ·(logit(book) − logit(mid))`, with one λ per class (floors, ceilings). λ is fitted by Newton steps on strictly earlier dates. The first two dates only train, so 6 dates are scored (6,046 legs).
- **Flag shift (section 4.4).** `p = mid + s_flag`, where `s_flag = Σ(y − mid) / (n + 200)` over earlier dates within the flag cell, fitted separately for flagged and unflagged floors. 6 scored dates.
- **Contrasts.** Flagged minus unflagged `hit − mid`, with standard errors clustered by slate date (8 clusters). Brier differences are paired per leg and date-clustered.
- Nothing from Dec 27 onward is used. Backtest 05's priority is untouched; this run uses only saved extracts.

### 3.5 Tooling

`python3` was refused in this runner, so every number comes from single-line `jq` programs, saved in `CLA-284_scripts/stages/*.jq` with their outputs. The Python module and its tests are written against those jq outputs as fixtures. Section 7 says exactly what ran.

---

## 4. Results — sportsbook fair against the Kalshi mid on props

### 4.1 Brier score: the mid wins even against a later book

Brier of the mid, and the paired change when the mid is replaced (date-clustered SE in brackets; positive = worse than the mid):

| Set | Legs | Hit | Mid | Book close | Brier, mid | Book close | min(mid, close) | Two-way close only | Book open (clean) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| All | 7,926 | 83.2% | 82.4c | 82.0% | 0.13189 | **+0.00070** (0.00029) | +0.00065 (0.00013) | −0.00015 (0.00074), 975 legs | +0.00484 (0.00315), 527 legs |
| Mid 90%+ | 1,981 | 94.1% | 93.1c | 92.1% | 0.05553 | **+0.00076** (0.00026) | +0.00064 (0.00028) | — | 1 leg |
| NBA NO ceilings | 5,065 | 84.5% | 83.2c | 81.2% | 0.12268 | +0.00091 (0.00021) | +0.00101 (0.00019) | +0.00022 (0.00141), 627 | +0.00334 (0.00272), 376 |
| … mid 90%+ | 1,505 | 94.6% | 93.5c | 91.1% | 0.05152 | +0.00082 (0.00037) | +0.00083 (0.00036) | — | — |
| NBA YES floors | 2,715 | 81.4% | 81.5c | 84.3% | 0.14501 | +0.00027 (0.00063) | −0.00006 (0.00010) | −0.00219 (0.00245), 202 | +0.01027 (0.00744), 122 |
| … mid 90%+ | 476 | 92.6% | 92.1c | 95.1% | 0.06820 | +0.00055 (0.00039) | +0.00005 (0.00004) | — | — |
| NHL NO ceilings | 143 | 69.9% | 69.2c | 67.5% | 0.20935 | +0.00076 (0.00130) | +0.00110 (0.00108) | same 143 | +0.00054 (0.00530), 28 |

Reading:

- The book close is worse than the mid overall (z = 2.4) and at 90%+ (z = 2.9).
- `min(mid, book)`, the conservative anchor that won for model probabilities in CLA-184 and CLA-181, is also worse than the mid on props. The exception is floors, where it is level (−0.00006, SE 0.00010).
- Where the book posts both sides (975 legs, nearly all near 50%), the book and the mid tie.
- The clean open read is worse still (+0.0048), as expected for a 12-hour-old line.

### 4.2 Calibration: book alt ladders are tilted in opposite directions for floors and ceilings

Reliability by forecast bin (mean forecast → hit rate, legs):

| Bin | Floors, Kalshi mid | Floors, book close | Ceilings, Kalshi mid | Ceilings, book close |
|---|---|---|---|---|
| 50–70% | 65.7 → 67.8 (152) | 65.7 → 64.7 (116) | 64.0 → 63.0 (500) | 64.5 → 66.7 (718) |
| 70–80% | 74.8 → 74.5 (982) | 75.7 → 73.5 (781) | 75.0 → 78.4 (1,327) | 75.3 → 79.3 (1,427) |
| 80–90% | 85.1 → 84.6 (1,107) | 85.2 → **81.2** (974) | 85.2 → 85.6 (1,858) | 85.2 → **88.1** (2,061) |
| 90–95% | 91.9 → 92.5 (456) | 92.5 → **90.1** (577) | 92.3 → 93.5 (1,042) | 92.3 → **95.7** (901) |
| 95%+ | 95.9 → 95.0 (20) | 96.3 → **94.1** (269) | 96.2 → 97.0 (463) | 95.6 → 96.3 (82) |

The book's one-sided alternate "Over" prices carry more margin than a flat 7% at the extremes:

- **Floors.** A high-probability Over is overpriced, so the devigged fair is too high: 2 to 4 points of over-confidence from 80% up.
- **Ceilings.** A long-shot Over is also overpriced, so `1 − p_over` is too low and the book under-rates our NO by 3 points at 80–95%.

This is the favourite–longshot shape that CLA-188 found and that a power devig corrects. A power devig cannot be fitted here, because the other side is not posted.

**For protected star floors:** never read a sportsbook alternate-Over price as a floor probability. A book "96%" floor hit 94.1% on 269 legs. That is the same direction as the roughly 6c `*PROT` haircut that CLA-269 and CLA-277 measured.

### 4.3 Walk-forward blend: λ is near zero or negative where it matters

6,046 legs scored on 6 dates (Dec 18–26), λ refitted per class on earlier dates:

| Scored set | Legs | Brier change vs mid (SE) |
|---|---:|---:|
| All | 6,046 | +0.00005 (0.00008) |
| Mid 90%+ | 1,525 | +0.00002 (0.00009) |
| Floors | 2,076 | +0.00002 (0.00032) |
| Floors, mid 90%+ | 381 | −0.00005 (0.00028) |
| Ceilings | 3,970 | +0.00006 (0.00007) |
| Ceilings, mid 90%+ | 1,144 | +0.00004 (0.00006) |

Fitted λ by fold: floors 0.36 to 0.61 (full sample 0.28), ceilings −0.47 to −0.06 (full sample −0.10). On ceilings the learned weight on the book is *negative*: the book is pointed the wrong way, which section 4.2 explains. On floors the weight is positive but buys nothing out of sample.

### 4.4 The "Swisstony" 3-point rule, and the one cell that looks alive

Gap = book close − last Kalshi ask, own side, tight legs:

| Set | Gap | Legs | Hit | Ask | Mid | Book | Hit − ask (SE) | Hit − mid (SE) | Hit − book (SE) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| All | below −3 | 2,366 | 85.1% | 86.4c | 85.3c | 82.1% | −1.3 (0.9) | −0.2 (0.8) | +3.1 (0.8) |
| All | −3 to 0 | 2,890 | 82.4% | 81.8c | 81.0c | 79.9% | +0.6 (0.8) | +1.4 (0.8) | +2.5 (0.8) |
| All | 0 to +3 | 2,059 | 81.1% | 81.8c | 80.9c | 83.5% | −0.8 (0.8) | +0.1 (0.8) | −2.5 (0.8) |
| All | **above +3** | 611 | **86.4%** | 82.8c | 82.0c | 86.8% | **+3.6 (1.6)** | +4.4 (1.6) | −0.4 (1.6) |
| Ask 90c+ | above +3 | 151 | 93.4% | 91.8c | 91.0c | 95.3% | +1.6 (2.5) | +2.3 (2.5) | −2.0 (2.5) |
| Floors | −3 to 0 | 250 | **70.8%** | 77.8c | 76.7c | 76.8% | **−7.0 (2.4)** | −5.9 (2.5) | −6.0 (2.4) |
| Floors | above +3 | 596 | 86.6% | 83.1c | 82.2c | 87.0% | +3.5 (1.5) | +4.3 (1.5) | −0.4 (1.5) |
| Ceilings | above +3 | 15 | 80.0% | 73.5c | 72.7c | 78.5% | +6.5 (12) | +7.3 (12) | +1.5 (12.3) |
| Open (clean), all | above +3 | 33 | 72.7% | 56.8c | 56.1c | 62.9% | +16 (14) | +16.7 (14) | +9.8 (13.5) |

The buy zone is almost entirely **NBA YES floors** (596 of 611 legs). Floors are where the book's devigged fair runs high, so a gap above 3 points is common there.

**Floor buy-zone contrast (flagged minus unflagged floors, hit − mid):**

| Split | Flagged | Other | Hit / mid, flagged | Hit / mid, other | Contrast (SE) |
|---|---:|---:|---|---|---:|
| All floors | 596 | 2,122 | 86.6 / 82.2 | 80.0 / 81.3 | **+5.6 (1.8)** |
| Dec 16–21 | 368 | 1,129 | 87.5 / 81.5 | 79.7 / 81.4 | +7.8 (2.4) |
| Dec 22–26 | 228 | 993 | 85.1 / 83.5 | 80.4 / 81.1 | +2.3 (2.1) |
| Ask 80–90c | 253 | 807 | 88.9 / 84.2 | 82.3 / 83.5 | +5.9 (1.2) |
| Ask 90c+ | 151 | 502 | 93.4 / 91.0 | 90.8 / 91.4 | +2.9 (2.8) |
| Points | 186 | 539 | 85.5 / 82.9 | 75.1 / 79.4 | +6.8 (1.5) |
| Rebounds | 129 | 735 | 90.7 / 81.5 | 80.8 / 82.5 | +10.9 (1.7) |
| Assists | 108 | 391 | 87.0 / 83.6 | 84.7 / 82.6 | +1.3 (3.3) |
| Threes | 173 | 457 | 84.4 / 81.2 | 80.5 / 80.4 | +3.0 (5.8) |

**Walk-forward shift keyed on the flag:** the learned shift was +2.1 to +4.1 points for flagged floors and −0.7 to −1.5 for the rest. Brier change against the mid: **−0.00031 (SE 0.00036, z = −0.86)** on 2,076 floors, +0.00002 (SE 0.00063) at 90c+, and −0.00127 (SE 0.00148) on the flagged legs alone.

**Why this is not promotable:**

1. **Look-ahead.** Every flagged leg's book price was read after the Kalshi quote, a median 51 minutes later. A floor whose book line rose in that hour is one where news broke for the player: a teammate ruled out, a minutes bump. Kalshi would have repriced too, after our tracker stopped. The mirror cell agrees: floors where the book fell to within 3 points below the ask hit 70.8% against a 77.8c ask.
2. **It fades.** The contrast is +7.8 in the first half and +2.3 (SE 2.1) in the second.
3. **It is weakest where we bet.** At 90c+ it is +2.9 (SE 2.8). Kalshi tickets anchor on 90c+ legs, and `*PROT` YES legs need about 96c (CLA-210, CLA-276).
4. **It does not survive as a forecast.** The walk-forward shift's Brier gain is under one standard error.
5. **Multiple testing.** About 45 cells were read in sections 4.1–4.5 (ledger entry in section 8.4). One cell at z = 3.1 is about what that many looks produce by chance once correlation between cells is allowed for.

**What would make it real:** a sportsbook read taken *before* the Kalshi quote, with the book above the ask, followed by the floor hitting above its mid. That is the forward test in section 8. The sidecar stamps both times so no look-ahead row can be scored by mistake.

### 4.5 `BOOK_DISAGREES_90` on props: null

Legs at a mid of 90% or more, flagged when the book close is below 90%:

| Split | Flagged | Other | Hit / mid, flagged | Hit / mid, other | Contrast (SE) |
|---|---:|---:|---|---|---:|
| All | 530 | 1,451 | 92.5 / 91.4 | 94.7 / 93.8 | +0.2 (0.6) |
| Ceilings | 529 | 976 | 92.4 / 91.3 | 95.7 / 94.6 | +0.0 (0.5) |
| Floors | 1 | 475 | — | — | — |
| Dec 16–21 | 287 | 799 | 93.4 / 91.3 | 95.0 / 93.9 | +0.9 (0.5) |
| Dec 22–26 | 243 | 652 | 91.4 / 91.4 | 94.3 / 93.7 | −0.6 (1.2) |

The flag fires almost only on ceilings, where the book is biased low (section 4.2), and those legs hit their mid. **Reject on props.** CLA-194's NCAAB-totals version stays in shadow under its own criteria.

---

## 5. What the reverse-engineered accounts teach, after both briefs

| Account / source | Mechanic | Our data (CLA-194 + this run) | What the prototype keeps |
|---|---|---|---|
| "Swisstony" | Devigged book − market > 3 points, hold to settlement | NCAAB lines: buy zone 7–8 points below the book's claim. NBA and NHL props: book worse than the mid; the floor cell is look-ahead | `book_fair`, `book_gap`, `book_age_min`, `BOOK_EDGE_GT3`, `BOOK_AFTER_QUOTE` |
| "88M" wallet | 50–70c entry band; nothing under 30c | 50–70c: −0.4 points against the ask (2,533 legs). Under 30c: takers lose the spread | `entry_band`, `ENTRY_BELOW_30C`, `ENTRY_50_70C` |
| "88M" wallet | Taker probe, then a cascade of maker orders | Resting fills 29% of 90c+ legs and saves 1.7c, but filled legs hit 91.4% against 93.2% unfilled (−1.84 points, SE 0.76) | `rest_px`, `shadow_fill`, `ASK_FELL_TO_REST_PX` (a warning) |
| "88M" wallet | Conviction-weighted sizing | Our largest 5% of tickets ($273.97 of $1,030.16) won 0 of 15 and had the worst legs | `stake_concentration()` in the audit, no sizing rule |
| Becker / CEPR | Maker NO against YES-biased taker flow | The sign flips between 90–95c and 95c+ | `opp_longshot_px` |
| Open repositories | Isotonic plus EV, CLV, shadow-fill replay, five-gate lint | Rejected for selection (CLA-196) | `clv_points`, ticket and slip lint |

The wallets' edge came from **stale exchange prices against a sharp external line**, in sports outside our scope. On our six sports the Kalshi mid already reflects the books on props. Where the books seem to know more, they knew it later.

---

## 6. The prototype

### 6.1 Files

| File | Role |
|---|---|
| `CLA-284_scripts/sharp_recipes.py` | The sidecar: devig, book join, `leg_row()`, `ticket_audit()`, `slip_audit()`, `stake_concentration()`, scoring helpers. JSONL in, JSONL out. Opens no database and calls no API. |
| `CLA-284_scripts/build_book_props.py` | Parquet → `book_props_<sport>.jsonl` (earlier attempt; ran under the serial runner) |
| `CLA-284_scripts/stages/*.jq` | The executed reference programs: stage A (book fair), stage B (join), the analysis passes, `ref_leg_row.jq` |
| `CLA-284_scripts/fixtures/*.jsonl` | Real-data and synthetic fixtures with jq-computed expected outputs |
| `CLA-284_scripts/test_sharp_recipes.py` | `unittest` suite asserting the Python equals the jq fixtures |
| `CLA-284_scripts/README.md` | Run status of every file, check values, traps |

### 6.2 Data flow

```
Odds API event-odds parquet ──build_book_props.py──▶ book_props_<sport>.jsonl
        (read-only)                                   (event, kind, fam, player, rung N, books{o,u})
                                                            │
                                         book_row_fair()  ◀─┘  stage A: devig, median, codes
                                                            │
Kalshi candidate legs (pool / tracker) ──join_book()──▶ legs + book_fair + book_ts
                                                            │
                                    book_as_of(): quote_ts = Kalshi info time
                                                            │
                         leg_row()  ──▶ cla284.sharp_recipes.leg  (one row per leg)
                         ticket_audit() ──▶ …ticket  (Kalshi parlay, pre-bet and post-mortem)
                         slip_audit()   ──▶ …slip    (Dabble 16-leg)
```

### 6.3 Pseudocode (what `leg_row` does)

```
row = leg fields; sport must be one of the six core sports, else drop
mid = (ask + bid) / 2 if bid > 0;  tight = ask − bid ≤ 0.0501
p_leg = mid if tight else None          # probability of record, never changed here

flags:
  NO_TIGHT_QUOTE                         if not tight
  ENTRY_BELOW_30C / ENTRY_50_70C         ask band (telemetry)
  ASK_FELL_TO_REST_PX                    min ask since first look ≤ first bid + 1c  (adverse-selection warning)
  BOOK_AFTER_QUOTE                       book read later than the Kalshi info time → never score
  BOOK_STALE                             book older than 20 min, or no timestamp
  BOOK_THIN                              fewer than 2 books
  BOOK_EDGE_GT3                          book_fair − ask > 0.03
  BOOK_DISAGREES_90                      mid ≥ 0.90 and book_fair < 0.90
  DABBLE_MODEL_EDGE_GT3                  model_p − 1/decimal > 0.03  (Dabble; a warning, CLA-194)
  YES_PROP_WITHOUT_PROT                  YES player prop that is not a *PROT market (standing rule)
  PROT_YES_UNDER_96C                     *PROT YES with ask < 0.96 (inherited note, CLA-210/CLA-276)
advice:
  SWAP_PLAYER_SAME_RUNG                  safer rung at its cap → change player, never a tighter rung
book_scorable = 0 ≤ book_age_min ≤ 20 and n_books ≥ 2
action = "NONE"                          # the sidecar never blocks or re-prices
```

`ticket_audit` (Kalshi parlay) adds:

- **Standing-rule violations:** `PROTECTED_PICKS_OFF`, `YES_PROP_WITHOUT_PROT`, `NON_CORE_SPORT_LEG`, and `NCAAB_LEG_ON_KALSHI_TICKET` (the standing order bars CBB legs from live tickets).
- **Pricing summary:** `p_all_hit_indep` (the product of the leg mids), `expected_misses`, the offered and fair multipliers, `mult_efficiency = p_all_hit_indep / ticket price`, the three weakest legs, and flag counts.

`slip_audit` (Dabble) adds `NOT_EXACTLY_16_LEGS`, `NON_CORE_SPORT_LEG`, `expected_hits`, `p_16_of_16_indep`, the count of legs with a model edge above 3 points, and the three weakest legs by `p_rank_dabble`.

Stakes are passed through in dollars (`stake_usd`). No stake is suggested.

### 6.4 How each consumer reads it

| Consumer | Reads | Uses it for | Must not |
|---|---|---|---|
| Kalshi parlay builder | `leg_row`: `p_leg`, `flags`, `advice`, `book_*` | Logging beside each candidate. Ranking stays on the Kalshi mid. On `SWAP_PLAYER_SAME_RUNG`, pick a different player at the safer rung | Raise any leg on `BOOK_EDGE_GT3`, or admit a `*PROT` YES leg because a book likes it |
| Dabble 16-leg builder | `slip_audit`: `p_rank_dabble`, `n_model_edge_gt3`, `NOT_EXACTLY_16_LEGS` | A shadow rank (`min(model, implied)`) logged beside the current rank. The 16-leg check | Rank on model-minus-price edge |
| Pre-bet audit | `ticket_audit`: `standing_rule_violations`, `mult_efficiency`, weakest legs, `book_age_min` | Writing the row into the immutable pre-bet snapshot. A violation is a reason to stop and look; the sidecar does not block | Use a `BOOK_AFTER_QUOTE` row as evidence |
| Post-mortem | Leg and ticket rows joined to results on `leg_id` | Tagging misses by flag. Scoring flags only on `book_scorable` rows | Use CLV as a selection signal (CLA-196) |

---

## 7. Shadow-output schema

### 7.1 Leg row (`cla284.sharp_recipes.leg.v1`)

| Field | Type | Meaning |
|---|---|---|
| `schema` | string | `cla284.sharp_recipes.leg.v1` |
| `leg_id` | string | Kalshi ticker plus `:yes`/`:no`, or a Dabble leg id |
| `sport`, `market`, `side`, `is_prot` | string, string, string, bool | Sport is one of the six core codes (aliases folded); `is_prot` is true for a `*PROT` series |
| `ask`, `bid`, `mid`, `width`, `tight` | float ×4, bool | Own side, dollars per contract |
| `p_leg`, `p_leg_source` | float or null, string | The mid when tight, `kalshi_mid`; never altered |
| `entry_band`, `opp_longshot_px`, `taker_fee` | string, float, float | `00-30 … 95+`; `1 − bid`; `0.07·p·(1−p)` |
| `first_ask`, `first_bid`, `rest_px`, `shadow_fill`, `rest_saving`, `maker_fee` | float, float, float, bool, float, float | Probe-then-rest replay |
| `book_fair`, `book_gap`, `book_age_min`, `book_n_books`, `book_kind`, `book_scorable` | float, float, float, int, string, bool | Sportsbook comparison; `book_kind` is `open`, `close` or `live` |
| `dabble_implied`, `dabble_model_edge`, `p_rank_dabble` | float ×3 | Dabble legs only |
| `prot_required` | bool | YES player prop |
| `clv_points` | float | (close mid − entry price) × 100, post-mortem only |
| `flags`, `advice` | list of strings | See section 6.3 |
| `action` | string | Always `NONE` |

### 7.2 Ticket row (`cla284.sharp_recipes.ticket.v1`)

`ticket_id`, `venue` (`kalshi`), `n_legs`, `stake_usd`, `protected_picks`, `standing_rule_violations` (list), `standing_rules_ok`, `legs_without_p`, `p_all_hit_indep`, `expected_misses`, `ticket_price`, `mult_offered`, `mult_fair_indep`, `mult_efficiency`, `weakest_legs` (3 × {`leg_id`, `p_leg`}), `flag_counts`, `advice`, `action` (`NONE`), `legs` (leg rows).

### 7.3 Slip row (`cla284.sharp_recipes.slip.v1`)

`slip_id`, `venue` (`dabble`), `n_legs`, `stake_usd`, `standing_rule_violations`, `standing_rules_ok`, `legs_without_p`, `expected_hits`, `p_16_of_16_indep` (null unless exactly 16 priced legs), `n_model_edge_gt3`, `weakest_legs`, `action`, `legs`.

The post-settlement join on `leg_id` adds `y` (1 hit, 0 miss, null void), the slate date and the game id.

### 7.4 Unit-test examples

See `CLA-284_scripts/README.md` and section 10 for the fixture counts and run status. Hand-checkable cases:

| Input | Expected |
|---|---|
| `devig_two_way(−110, −110)` | 0.5 |
| `devig_one_sided(0.5)` (7% margin) | σ(−0.1402) = 0.46500 |
| Book row: one book, Over −115 / Under −115 at Over 5.5 | `n = 6`, fair 0.5, `n2 = 1` |
| `kalshi_player_code("KXNBAPTS-26DEC03UTAPOR-PORJHOLIDAY5-25")` | `JHOLIDAY` |
| `name_codes("Jaren Jackson Jr.")` | {`JJACKSONJR`, `JJACKSON`} |
| `leg_row` with ask 0.92, bid 0.91, book 0.96 read 50 min after the quote | `p_leg` 0.915; flags `BOOK_AFTER_QUOTE`, `BOOK_EDGE_GT3`; `book_scorable` false |
| Ticket with `protected_picks: false` and one NCAAB leg | violations `PROTECTED_PICKS_OFF`, `NCAAB_LEG_ON_KALSHI_TICKET` |
| Dabble slip of 15 legs | `NOT_EXACTLY_16_LEGS`; `p_16_of_16_indep` null |

---

## 8. Promotion criteria (frozen 2026-12-27, before any later data)

### 8.1 General

- No flag may change a probability. A promoted flag can only act as a **veto that swaps in a different player or game at the same rung**. It never drops to a tighter rung and never bumps a leg up.
- Score only slates after Dec 27, 2026, and only rows with `book_scorable = true`: the book read 0 to 20 minutes **before** the Kalshi quote, with at least 2 books.
- Paper-test on single contracts first. Count every tested version in the multiple-testing ledger. Keep one untouched holdout: every third new slate date, chosen by date order before any results are seen.
- Blaine must see the result and approve before anything enters live parlays, Dabble slips or model code.

### 8.2 Flag-specific bars

| # | Criterion | `BOOK_EDGE_GT3` on YES floors (the look-ahead cell) | `BOOK_DISAGREES_90`, NCAAB totals (CLA-194) | `ASK_FELL_TO_REST_PX` | `DABBLE_MODEL_EDGE_GT3` |
|---|---|---|---|---|---|
| 1 | Scorable flagged legs, new slates | 400+ at an ask of 90c+, 20+ dates | 600+ at mid 90%+, 30+ dates | 1,000+ at mid 90%+, 15+ dates | 150+, 30+ dates |
| 2 | Contrast in `hit − p_leg`, flagged minus unflagged | ≥ +2.0 points, **forward t ≥ 3.0** | ≤ −2.0 points, t ≤ −3.0 | ≤ −2.0 points, t ≤ −3.0 | ≤ −6.0 points against implied, t ≤ −3.0 |
| 3 | Same sign in both halves and in the holdout | required | required | required | required |
| 4 | Walk-forward shift keyed on the flag beats `p_leg` on Brier | paired z ≤ −2 | paired z ≤ −2 | paired z ≤ −2 | paired z ≤ −2 |
| 5 | Ticket replay: rebuilt tickets with the flag used as a swap rule | more all-hit tickets at equal leg count and Protected Picks on | same | same | more 16-of-16 slips |

The forward t-stat of 3.0 is Blaine's standing promotion bar. The CLA-194 thresholds of z ≤ −2.5 are raised here to match it.

**Kill rule.** After 30 new scorable dates, if criterion 2 sits inside ±1 point, delete the flag. If after 60 days fewer than 200 rows are scorable, because the book feed is not timed before the Kalshi quote, stop the test and record "untestable".

### 8.3 What must be built for the floor test to be scorable

The sportsbook snapshot must be taken **before** each Kalshi quote the builder uses. Two options:

- **(a)** Have the prewarm pool (`research/live_snipe/prewarm_pool.py`, which already uses the Odds API) write its sportsbook prop read time into the pool.
- **(b)** Run a shadow job that reads cached Odds API pulls at a fixed lead before tip.

Either needs Blaine's sign-off, because it touches a live-adjacent file. This brief does not change it. Until one exists, every book row is `book_kind = close` and `BOOK_AFTER_QUOTE`, and nothing is scored.

### 8.4 Multiple-testing ledger entry (to append; not appended by this run)

The runbook keeps the ledger append-only through its own tools. This research worker did not write to it. The proposed entry is in `CLA-284_scripts/ledger_entry_cla284.json`; in short:

```
id: CLA-284 | topic: sportsbook prop fair vs Kalshi mid (NBA, NHL), Dec 16–26, 8 slates
versions tested: 9 — (1) book close as probability, (2) book open, (3) two-way-only close,
  (4) min(mid, close), (5) walk-forward logit blend by class, (6) 3-point gap buckets
  (5 subsets), (7) BOOK_DISAGREES_90 (5 splits), (8) floor buy-zone contrast (9 splits),
  (9) walk-forward flag shift
cells read: about 45 | best cell: floor buy zone +5.6 pp (SE 1.8), look-ahead book
holdout: none used; forward holdout defined in section 8.1
related: CLA-194, CLA-195, CLA-196, CLA-113, CLA-114, CLA-188, FBQ-344
```

---

## 9. Impact on the brief's priorities

| Priority | Finding | Action |
|---|---|---|
| **Protected star floors** | Book alt-Over fairs are 2–4 points over-confident on floors from 80% up (a book 96% hit 94.1%). Floors with a later book line 3+ points above the ask hit +5.6 points over the mid; at 90c+, +2.9 (SE 2.8). | Never use a book price to admit or upgrade a `*PROT` YES floor. Keep the existing `*PROT` price floor. Forward-test the timed floor flag. |
| **Right-tail breakouts (NO ceilings)** | The book under-rates our NO ceilings by about 3 points at 80–95%. The blend weight on the book is negative. Ceilings hit their mid. | None. A book "disagreeing" with a 90%+ ceiling is not a warning. |
| **Tail-total and spread boosters** | No new data: the book tables hold props only. CLA-194's NCAAB-totals `BOOK_DISAGREES_90` hint (close-based, look-ahead) stays in shadow. | Same timing requirement as floors |
| **Dabble 16-leg accuracy** | Unchanged from CLA-194: model-over-price edge marks the worst legs | Log `p_rank_dabble`; lint 16 legs exactly |
| **Combo multiplier efficiency** | `mult_efficiency = Π mid / ticket price` is computed per ticket for the audit. Resting maker orders are not available on RFQ combos. | Audit field only |
| **Pre-bet and post-mortem auditing** | Standing-rule lint (Protected Picks, `*PROT` on YES props, no NCAAB on live Kalshi tickets, six sports, 16-leg Dabble) plus book timestamps | Add the ticket row to the pre-bet snapshot once approved |

---

## 10. Run status and verification

- **Executed (jq):**
  - Stage A (book fair), stage B (join) and every analysis table in section 4, with outputs in `CLA-284_scripts/stages/*.json`.
  - The jq references `ref_leg_row.jq` and `ref_audit.jq`, which produced the expected fixture outputs.
  - Fixture counts: 12 book rows with their stage-A outputs, 20 Kalshi codes, 24 join legs with 26 fair rows (byte-identical to the same legs in `joined.jsonl`), 35 legs (26 real, 9 synthetic), and 6 tickets plus 3 slips.
- **Written, not executed:**
  - `sharp_recipes.py` (716 lines). New functions: `book_row_fair`, `build_book_index`, `join_book`, `book_as_of`, `kalshi_info_ts`, `joined_to_leg_input` and `fit_logit_blend`. New violation: `NCAAB_LEG_ON_KALSHI_TICKET`. New record schema: `cla284.sharp_recipes.book_fair.v1`. The leg, ticket and slip schemas stay v1.
  - `test_sharp_recipes.py` (188 lines). `python3 -m unittest` was refused in this runner.
- **Desk-check defects found against the jq and fixed in the Python:**
  1. **Prefix order.** The Kalshi team-prefix order 4, 3, 2 gave a different player code on 456 of 17,742 legs: `PHIASIMONS` in `PHIATL` became `SIMONS`. It now tries 3, 2, 4, as stage B does.
  2. **Rounding.** Python's `round()` rounds halves to even; jq rounds them away from zero. A helper `_r` now matches jq.
  3. **Name folding.** NFKD leaves ø, ł, đ and ı alone, while the jq fold maps them, so a small pre-map was added. Upper-casing and splitting are now ASCII and single-space, as in jq.
  4. **Remaining divergence, documented.** Letters missing from the jq accent list (ő, ř, ș) survive in Python but are dropped in jq. No name in the data uses them.
- **First command to run where Python is allowed:** `python3 -m unittest /workspace/master-betting/research/claude_architect/reports/CLA-284_scripts/test_sharp_recipes.py`. Treat any failure as a port defect: the jq outputs are the reference.
- **Executed earlier (serial runner, 10:06 AM PT):** `build_book_props.py` produced the two book tables. Its row counts are re-derived here with jq (71,735 and 15,280).

---

## 11. Limitations

- **Look-ahead.** The close snapshot post-dates the Kalshi quote on 7,921 of 7,926 legs, so every close-based result is an upper bound, and the only positive cell is contaminated by it. The clean open snapshot reaches only 527 legs, mostly main lines near 50%.
- **Eight slates, two sports, two classes.** NBA floors and ceilings and NHL point ceilings only. No NFL, NCAAF or MLB props, and no tail totals.
- **One-sided devig.** A flat 7% margin was used for alternate Overs. A rung-dependent margin would reduce the calibration tilt in section 4.2, but it could not overturn the blend result, because the blend learns any monotone rescaling in log-odds.
- **Name join.** Codes are first initial plus surname. 340 ambiguous legs were dropped, and about 9% of in-window legs found no book row.
- **No wallet data.** The reverse-engineered returns are quoted from the audit note and were not re-verified. Web access is withheld in this runner, and the wallets trade out-of-scope sports.
- **Tooling.** Inline jq only in this run. The Python is unexecuted.

---

## 12. Files

| File | Content |
|---|---|
| `research/claude_architect/reports/CLA-284_scripts/README.md` | Every file, run status, check values, traps |
| `…/CLA-284_scripts/sharp_recipes.py` | Shadow sidecar prototype |
| `…/CLA-284_scripts/test_sharp_recipes.py` | Unit tests against the jq fixtures |
| `…/CLA-284_scripts/build_book_props.py`, `probe_parquet.py` | Parquet slimmer and probe (earlier attempt) |
| `…/CLA-284_scripts/book_props_nba.jsonl`, `book_props_nhl.jsonl` | Sportsbook player-prop prices, Dec 15–26 slates |
| `…/CLA-284_scripts/stages/bk_fair_nba.jsonl`, `bk_fair_nhl.jsonl` | Devigged fair per book row (stage A) |
| `…/CLA-284_scripts/stages/joined.jsonl` | 17,742 tracked NBA and NHL legs with open and close book fair (stage B) |
| `…/CLA-284_scripts/stages/t1_brier.json` … `t7_floor_flag_wf.json` | Section 4 tables |
| `…/CLA-284_scripts/stages/*.jq` | The programs |
| `…/CLA-284_scripts/fixtures/` | Test fixtures and expected outputs |

Reused unchanged: `CLA-185_scripts/featx.jsonl`, plus CLA-194's tables for section 5.
