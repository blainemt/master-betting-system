# CLA-670 — Live and sharp-market integration: follow-through on CLA-640 (marginal effect of adding one leg, best quote)

Claude Architect, Worker 3. Written 2026-12-28, starting 06:51 AM PT. Research only: no bets, no RFQs, no production edits, no SQLite database opened, no daemons touched. Every input is a saved extract of graded games dated Dec 25, 2026 or earlier, so the Dec 27+ holdout stays sealed. Python scripts are refused in this runner, so every number below comes from inline `jq` programs. Extracts, result files, programs and an unexecuted Python prototype are in `research/claude_architect/reports/CLA-670_scripts/` (see its `README.md`).

Personas: **Devon** built the joins and the revised gate. **Maya** red-teamed each result (*Maya:* inline, collected in §9). **Sora**'s exploration note is §10.

CLA-640 left four open items:
1. Its steam block rested on synthetic legs; it named a real-leg join of placed team tails × DraftKings open/close as the next step.
2. Its cost meter assumed a flat RFQ dollar floor `f = $0.0016`; Maya flagged that small tickets may price worse.
3. Sora's H640-2: big ladder rungs pay a "length tax".
4. Live and Protected Picks survival were untested.

This brief closes items 1–3 with real placed legs. Item 4 has no new data before the seal.

---

## 0. Bottom line

1. **On real placed legs, the sharp book adds nothing to the Kalshi ask.**
   - **Panel:** 568 unique pregame team total and spread legs (NBA 107, NCAAB 461 research-only; 179 games). Each is joined to the DraftKings open and close line and converted to a leg probability.
   - **Brier:** ask 0.1320, book close 0.1326, 50/50 blend 0.1320.
   - **Walk-forward** (train Dec 1–14, test Dec 15–25), test half: ask−1c 0.1196, trained blend 0.1198, `min(ask, book)` 0.1204 (Brier gain z −0.87).
   - This agrees with CLA-643 (the tail-total mid absorbs the DK move).
2. **CLA-640's steam block does not replicate on real legs. Demote it from BLOCK to REQUOTE.**
   - The real-leg version of "unabsorbed steam against" is: the book moved 2c or more against the leg and the ask still sits 4c or more above the book close. It fires on 27 unique legs.
   - Those legs hit 77.8%, and ticket-level lift was −25% vs −7.6% (z −1.51).
   - Walk-forward: train legs hit 75.0% at an 84.1c ask (n 16). Test legs hit 81.8% at an 81.6c ask (n 11). The test half is flat.
   - The synthetic upper bound (CLA-640 §3.3, z −3.39) still says a stale snapshot is dangerous. The action is to re-quote and hold, not to block or change p̂.
3. **The RFQ markup is multiplicative, not a flat dollar floor. This changes the cost meter.**
   - On 221 December tickets, paid price over ask product rose from 1.02 (under 10x posted) to 1.18 (10–30x), 1.38 (30–100x), 1.55 (100–300x) and 2.26 (300x+).
   - The markup grows as about `posted^e`, with e ≈ 0.10 up to 100x, 0.13 at 100–300x and 0.21 above 300x.
   - The marginal break-even for one added leg is therefore `need ≈ ask^(1−e)`. A 90c leg needs 91.0% on a 30x base and 92.0% on a 1,000x base, not CLA-640's 96.0%.
   - Re-scored on 8,382 December ticket-legs, mean need falls from 92.4 to 89.1. Realized hit minus need is −4.0 pp (z −2.78), not −7.2. The shortfall is now flat across posted bands (−2.6 to −5.0 pp), instead of the steep slope CLA-640 reported.
4. **Length tax confirmed (H640-2).** The test replays every December ticket with 4 or more legs (220 tickets, $299.28 of stake), split deterministically into two half-stake tickets of half the legs each, priced on the empirical curve.
   - **Modelled EV:** $205.39 split vs $122.86 as placed (+67%).
   - **Realized:** $183.73 vs $8.55.
   - It held in both walk-forward halves: train EV +52% and realized $86.13 vs $1.89; test EV +80% and $97.60 vs $6.66.
   - Mean credit was 0.62 per ticket as placed vs 0.86 per half. The 600x+ tickets lose the most (credit 0.39).
   - Both versions are still EV-negative at ask−1c. Splitting loses less; it does not create an edge.
   - Ladder rungs are Blaine's call, so this is a finding to show him, not a promotion.
5. **The corrected meter is calibrated on classes now allowed on live tickets.** These are tail NO, team YES and `*PROT` YES at 96c+, with NCAAB excluded.
   - Test half: predicted cost 3.1% vs realized 3.7% (n 418, 63 tickets, z −0.17).
   - `*PROT` YES 96c+ hit 118 of 118 ticket-legs (19 tickets, 3 days).
   - One leak repeats in both halves: legs in the meter's 5%+ cost band (mean ask about 81c) hit 73.4% and 75.7% against a p̂ of 80. That suggests a shadow 4c haircut for asks of 80–85c.
6. **Live and injury layers:** no new pre-seal data. CLA-640's L1 shadow (live p̂ = live mid − 4c), the own-news re-quote and the injury-edition freshness gate stand unchanged.
7. **Promotions: 0.** §6 gives revised gate G670: the empirical price curve replaces f, steam becomes REQUOTE, plus a length-tax display and a sub-85c shadow. §7 has the shadow schema; §8 the promotion criteria and the testing ledger (about 90 looks). Nothing reaches forward t ≥ 3.0.

---

## 1. Scope, data, method

**Sports.** Core six only. The real-leg steam join covers NBA and NCAAB placed legs. NCAAB is research-only and stays off live tickets. NHL was not joined: `games_nhl.jsonl` has no team codes, and 36 of 103 December NHL rows have no close-capture line (`src = espn_last`). NFL has only 31 full-game total and spread ticket-legs. The ticket-economics tables (§3) cover NBA, NHL, NFL and NCAAB placed tickets. No soccer, tennis or UFC row appears.

**Inputs** (saved extracts; no new pull from any live feed or database):

| Input | Rows | Used for |
|---|---:|---|
| `CLA-640_scripts/t640.jsonl` | 8,382 ticket-legs, 221 tickets, Dec 1–25 | price curve, need, split replay |
| `CLA-113_scripts/games_nba.jsonl` | 134 December NBA games (none on Dec 22–23) | DK open/close total and home spread, final |
| `CLA-044_scripts/analysis_2027.jsonl` | NCAAB games, 2026-27 | DK open/close total (`tot_open`, `ou`), home spread (`sp_h_open`, `spread`), final |
| `CLA-643_scripts/nc643.jsonl` | 7,246 | Kalshi NCAAB game code → ESPN id map |
| `data/raw/nba_v2/summary/*.json` → `gm670.jsonl` | 344 games | ESPN id → `AWAY@HOME` (wider than CLA-602 `gm.jsonl`, which covers 117) |
| `CLA-641_scripts/tl_lead.jsonl` | 9,761 | minutes from placement to tip (`lead`; ≤ 0 = live) |

**Definitions.**
- **Leg probability from the book.** NBA and NCAAB scoring residuals are taken as normal, with σ fitted on games before Dec 1 only: NBA total σ = 18.0, NBA home margin σ = 14.55, NCAAB total σ = 16.9, NCAAB margin σ = 11.87.
  - For a Kalshi total rung `k` (YES = total ≥ k): `P_yes = 1 − Φ((k − 0.5 − line)/σ)`.
  - For a spread rung `TEAMn` (YES = that team's margin ≥ n): the line is that team's expected margin.
  - `po` and `pc` are the leg-side probabilities at the DK open and close; `mv = pc − po` (positive = toward the leg).
- **Parse check.** The rung parse reproduced the settled outcome on 1,148 of 1,151 joined ticket-legs. Three rows on one NCAAB spread ticker disagree and are dropped.
- **Unique leg:** one `ticker:side`, at its earliest placement. Accuracy is reported on unique legs; need and lift on ticket-legs.
- **z:** game-clustered `Σr_g / sqrt(Σr_g²)` for leg tables; day-clustered for ticket tables.
- **Walk-forward:** Dec 1–14 train, Dec 15–25 test. σ values and the empirical price-curve knots were fixed before any outcome table was computed. Bucket edges (±2c, ±4c, 120 min) are CLA-640's, set on round numbers.

*Maya:* the normal conversion is crude at the tails. NBA legs hit 90.7% against a book probability of 83.6%, so the normal model under-rates NBA tail legs by about 7 pp (z 1.96). Any rule that compares the ask with this book number inherits that bias. That is one more reason the anchor tests in §2.3 are a fair fight only for the *change* in book probability, not its level.

---

## 2. Real-leg sharp-book test (closes CLA-640 open item 1)

### 2.1 Calibration of three anchors (`r1_calib_mv.json`; unique pregame legs, 50–99.5c)

| Panel | n | Games | Hit | Ask | Book open | Book close | z vs ask | z vs book close | Brier ask / close / blend |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| All | 568 | 179 | 83.3 | 85.4 | 83.6 | 83.9 | −1.12 | −0.33 | 0.1320 / 0.1326 / 0.1320 |
| NBA | 107 | 25 | 90.7 | 86.0 | 83.8 | 83.6 | 1.40 | 1.96 | 0.0845 / 0.0875 / 0.0858 |
| NCAAB (research) | 461 | 154 | 81.6 | 85.3 | 83.6 | 84.0 | −1.66 | −1.08 | 0.1430 / 0.1431 / 0.1428 |

By family (unique pregame legs):

| Family | n | Games | Hit | Ask | Book close | z vs ask |
|---|---:|---:|---:|---:|---:|---:|
| NBA spread NO | 51 | 21 | 92.2 | 86.9 | 84.1 | 1.23 |
| NBA total NO | 34 | 19 | 91.2 | 86.8 | 85.6 | 0.81 |
| NBA total YES | 17 | 13 | 94.1 | 84.8 | 82.1 | 1.32 |
| NBA spread YES | 5 | 4 | 60.0 | 76.8 | 70.9 | −0.89 |
| NCAAB spread NO | 191 | 130 | 85.3 | 87.0 | 86.2 | −0.64 |
| NCAAB total NO | 65 | 47 | 80.0 | 87.7 | 86.2 | −1.34 |
| NCAAB total YES | 179 | 97 | 78.2 | 83.0 | 81.1 | −1.02 |
| NCAAB spread YES | 26 | 21 | 80.8 | 82.0 | 82.5 | −0.15 |

Placed NBA team tails beat their ask by 4.7 pp. That agrees with CLA-640 §2.2 (tail NO +0.5 pp vs need at high credit) and CLA-643 (tail NO 75/81 pregame). Placed NCAAB tails fell 3.7 pp short, which fits the standing NCAAB exclusion.

### 2.2 Book move buckets (unique pregame legs)

| Sport | Book move (close − open, leg side) | n | Games | Hit | Ask | Open | Close | z vs ask |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| NBA | ≤ −4c | 13 | 9 | 92.3 | 83.6 | 86.6 | 79.9 | 0.99 |
| | −4 to −2c | 18 | 10 | 83.3 | 88.1 | 89.2 | 86.2 | −0.43 |
| | flat | 50 | 18 | 90.0 | 87.3 | 85.0 | 84.9 | 0.55 |
| | ≥ +2c | 26 | 14 | 96.2 | 83.5 | 76.1 | 81.2 | 2.77 |
| NCAAB | ≤ −4c | 28 | 21 | 71.4 | 80.7 | 84.0 | 78.1 | −0.90 |
| | −4 to −2c | 72 | 55 | 83.3 | 85.2 | 85.9 | 83.2 | −0.30 |
| | flat | 235 | 123 | 83.8 | 87.3 | 85.8 | 85.8 | −1.35 |
| | ≥ +2c | 126 | 75 | 78.6 | 82.7 | 78.1 | 82.5 | −0.86 |

Reading:
- In the ≤ −4c cells the ask sat **below** the book open (NBA 83.6 vs 86.6; NCAAB 80.7 vs 84.0). On average Kalshi had already moved with the book by the time we paid.
- "Toward" steam is sport-inconsistent: NBA +12.7 pp (z 2.77, 14 games) vs NCAAB −4.1 pp. That matches CLA-640's fragile boost (MLB 2025 reversal). Keep `SHADOW_STEAM_FOR` as a tag that never raises p̂.

### 2.3 Unabsorbed gap and placement lead (`r2_gap_lead.json`, `r3_wf_anchor.json`)

The lead split separates two cases:
- **Late placements** (lead ≤ 120 min): the DK close is close to the book price at placement, so `pc − ask` is nearly the gap the gate would see.
- **Early placements:** most of the move came after we paid, so it measures drift risk, not a gate input.

| Lead | Book moved ≥ 2c against | n | Games | Hit | Ask | Hit − ask (pp) | z |
|---|---|---:|---:|---:|---:|---:|---:|
| > 120 min | no | 277 | 116 | 85.6 | 85.3 | +0.2 | 0.09 |
| > 120 min | yes | 72 | 49 | 79.2 | 82.5 | −3.3 | −0.62 |
| ≤ 120 min | no | 160 | 89 | 80.6 | 86.4 | −5.7 | −1.76 |
| ≤ 120 min | yes | 59 | 45 | 84.7 | 86.9 | −2.2 | −0.34 |

**Adverse flag** `ADV = (mv ≤ −0.02) and (pc − ask ≤ −0.04)`: the book moved against the leg and Kalshi still sits 4c or more above it.

| Cut | n | Hit | Ask | Hit − ask (pp) | z |
|---|---:|---:|---:|---:|---:|
| ADV, early | 18 | 77.8 | 80.6 | −2.8 | −0.28 |
| ADV, late | 9 | 77.8 | 88.0 | −10.2 | −0.71 |
| ADV, NBA | 7 | 85.7 | 81.9 | +3.9 | 0.29 |
| ADV, NCAAB | 20 | 75.0 | 83.5 | −8.5 | −0.71 |
| ADV ticket-legs, lift `y/need − 1` (CLA-640 need) | 40 | | | −25.0% | −1.51 |
| Not ADV ticket-legs | 1,034 | | | −7.6% | −2.60 |

**Walk-forward** (unique legs; train 363, test 205 from 76 games):

| Arm | Test Brier | Gain vs ask−1c (game-clustered z) |
|---|---:|---:|
| ask − 1c | 0.1196 | — |
| ask−1c + w·(book − ask + 1c), w = 0.25 (best on train grid 0–1) | 0.1198 | worse |
| min(ask − 1c, book close) | 0.1204 | −0.87 |
| ADV → p̂ = book close, else ask − 1c | 0.1196 | −0.01 |
| ADV legs, train | n 16: hit 75.0 vs ask 84.1 | |
| ADV legs, test | n 11: hit 81.8 vs ask 81.6 | |

**Verdict.** The synthetic panel's −8.3% (CLA-640 §3.3) is an upper bound on a stale-snapshot loss. On real fills, Kalshi had usually absorbed the move, and the residual cell did not hold walk-forward. The gate stays, but as a **freshness trigger**: re-quote Kalshi and the book, hold the add for one 5-minute poll, and log it. It does not block the leg or shift p̂. This is the CLA-643/CLA-653 pattern: time and steam inputs are hold/re-quote gates, not accuracy terms.

*Maya:* 27 flagged legs across 2 sports, 11 in the test half. The test could not detect anything smaller than about a 10 pp loss. A future forward panel with real `book_last_update` stamps (CLA-643 found 171 of 171 pool legs lack one) is the only way to measure the minute-scale window.

---

## 3. RFQ price curve and the corrected cost meter (closes CLA-640 open item 2)

### 3.1 Paid price vs ask product (unique tickets, Dec 1–25)

`P = stake / contracts`, `A = Π asks`, `fobs = P − A`.

| Posted (1/A) | Tickets | Median A | Median `fobs` | Median P/A | Credit A/P | Dec 1–14 `fobs` | Dec 15–25 `fobs` | Median stake |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| < 10x | 15 | 0.3032 | $0.0054 | 1.023 | 0.98 | $0.0131 | $0.0049 | $1.50 |
| 10–30x | 12 | 0.0737 | $0.0107 | 1.176 | 0.85 | $0.0107 | $0.0129 | $1.05 |
| 30–100x | 42 | 0.0150 | $0.0062 | 1.381 | 0.72 | $0.0062 | $0.0064 | $1.06 |
| 100–300x | 52 | 0.0061 | $0.0029 | 1.545 | 0.65 | $0.0031 | $0.0028 | $1.05 |
| ≥ 300x | 100 | 0.00098 | $0.0011 | 2.255 | 0.44 | $0.0011 | $0.0012 | $1.05 |

The dollar markup is not constant: it is $0.006–0.011 between 10x and 100x and $0.0011 above 300x. CLA-640's flat $0.0016 gave credit 0.93 at 50x and 0.86 at 100x; the fills say 0.72–0.85. At 1,000x it gave 0.38; the fills say 0.44. The 300x+ median of $0.0011 is close to $0.0016, which is why CLA-640's check ("median $0.00172") looked fine: 100 of the 221 tickets sit there. The early and late halves agree within each band from 30x up.

### 3.2 Marginal need from the curve

Write `r(A) = P/A`. Adding leg `a` to base `A_b` multiplies the payout by `r(A_b)/(a·r(A_b·a))`. The break-even probability is therefore

`need = a · r(A_b·a) / r(A_b) = a · exp(ln r(A_b·a) − ln r(A_b))`.

`ln r` is piecewise linear in `ln(posted)` through the five band medians: (ln posted, ln r) = (1.19, 0.023), (2.61, 0.162), (4.20, 0.323), (5.09, 0.435), (6.93, 0.813), with slope 0.206 beyond the last knot. The local slope `e` gives `need ≈ a^(1−e)`:

| Ask | e = 0.10 (base under 100x) | e = 0.13 (100–300x) | e = 0.21 (300x+) | CLA-640 c = 0.86 (100x) | CLA-640 c = 0.385 (1,000x) |
|---|---:|---:|---:|---:|---:|
| 0.30 (right-tail breakout) | 0.338 | 0.351 | 0.386 | 0.398 | 0.731 |
| 0.85 | 0.864 | 0.868 | 0.880 | 0.871 | 0.942 |
| 0.90 | 0.910 | 0.912 | 0.920 | 0.914 | 0.962 |
| 0.92 | 0.928 | 0.930 | 0.936 | 0.931 | 0.969 |
| 0.96 (`*PROT` floor) | 0.964 | 0.965 | 0.968 | 0.966 | 0.985 |
| 0.98 | 0.982 | 0.983 | 0.984 | 0.983 | 0.992 |

The two models agree near 100x. At big bases the flat floor made every add look ruinous, but the market's markup grows slowly once a ticket is long. Most of the markup is paid in the *first* legs, not the last (see §4).

### 3.3 Realized hit vs corrected need (`r6_need_empirical.json`; ticket-legs 50–99.5c)

| Posted | Ticket-legs | Tickets | Ask | Need (CLA-640) | Need (curve) | Hit | Hit − need (curve) | z | Lift (CLA-640) | Lift (curve) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| < 50x | 884 | 38 | 90.3 | 90.6 | 91.2 | 88.6 | −2.6 | −1.87 | −2.2% | −2.8% |
| 50–200x | 2,177 | 70 | 86.5 | 88.2 | 88.1 | 85.3 | −2.7 | −2.15 | −3.4% | −3.2% |
| 200–600x | 1,853 | 43 | 87.5 | 91.7 | 89.9 | 85.6 | −4.3 | −2.93 | −6.9% | −5.0% |
| ≥ 600x | 3,468 | 70 | 86.3 | 95.8 | 88.9 | 83.9 | −5.0 | −2.48 | −12.5% | −5.8% |
| All | 8,382 | 221 | 87.0 | 92.4 | 89.1 | 85.1 | −4.0 | −2.78 | −7.8% | −4.6% |
| Train Dec 1–14 | 3,573 | 107 | 86.2 | 91.0 | 88.3 | 84.5 | −3.8 | −2.11 | −7.3% | −4.6% |
| Test Dec 15–25 | 4,809 | 114 | 87.7 | 93.3 | 89.7 | 85.7 | −4.1 | −1.95 | −8.2% | −4.7% |

Most of the December shortfall is that the legs hit 1.9 pp below their asks (85.1 vs 87.0), mostly in now-banned classes. The add itself is a smaller cost than CLA-640 showed on long tickets.

### 3.4 Walk-forward calibration of the corrected meter (`r7_meter_wf_allowed.json`; 80–99.5c, NCAAB excluded, p̂ = ask − 1c)

| Era | Subset | n | Tickets | Predicted cost | Realized cost | p̂ | Hit | z (hit − p̂) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Train | allowed classes | 127 | 24 | 2.5% | −7.5% | 90.1 | 99.2 | 1.31 |
| Test | allowed classes | 418 | 63 | 3.1% | 3.7% | 87.7 | 87.3 | −0.17 |
| Train | now-banned classes | 1,981 | 87 | 3.1% | 2.1% | 87.9 | 88.8 | 0.72 |
| Test | now-banned classes | 3,832 | 111 | 3.1% | 4.4% | 88.4 | 87.2 | −1.41 |
| Train | cost < 2% | 268 | 29 | 1.7% | 2.9% | 92.5 | 91.4 | −0.56 |
| Train | 2–5% | 1,731 | 81 | 3.1% | 0.5% | 87.9 | 90.1 | 1.79 |
| Train | ≥ 5% | 109 | 20 | 5.4% | 13.2% | 80.0 | 73.4 | −1.59 |
| Test | cost < 2% | 634 | 52 | 1.6% | 3.0% | 94.1 | 92.9 | −0.86 |
| Test | 2–5% | 3,336 | 105 | 3.2% | 4.1% | 87.9 | 87.1 | −0.82 |
| Test | ≥ 5% | 280 | 37 | 5.4% | 10.5% | 80.0 | 75.7 | −1.10 |

Allowed classes (all eras):
- `*PROT` YES 96c+: 118 ticket-legs, 19 tickets, 3 days. Hit 100%; predicted cost 1.5%.
- Tail NO: 401 ticket-legs, 77 tickets. Hit 87.5% vs p̂ 86.2.
- Team YES: 26 ticket-legs. Hit 84.6% vs p̂ 83.6.

The meter ranks cost correctly in both halves. The **≥ 5% band** is the one repeat leak. These legs have a mean ask near 81c and hit 4–7 pp under ask − 1c in both halves (z −1.59, −1.10). That supports shadow rule **U85**: for asks of 80–85c, set p̂ = ask − 4c. It agrees with the standing preference for 85%+ legs.

---

## 4. Length tax: one long ticket vs two half tickets (closes H640-2)

**Method.** Each December ticket with 4 or more legs is split deterministically. Legs are sorted by ticker and cut at the midpoint, with no reference to outcomes. Each half gets half the stake and is priced at `A_half · r(A_half)` from §3.1. EV uses p̂ = ask − 1c and independent legs. Realized payout uses the graded legs.
- Neither side counts Protected Picks one-miss payouts or cash-outs. The extracts do not carry them, and CLA-465 showed cash-outs overstate ledger returns.
- The comparison is like for like: same legs, same total stake, same day.

| Posted (whole ticket) | Tickets | Stake | Credit one / half | Mean half posted | EV one | EV split | Realized one | Realized split | Winning tickets one / split | Days split won |
|---|---:|---:|---|---:|---:|---:|---:|---:|---|---:|
| < 50x | 37 | $54.75 | 0.85 / 0.98 | 4x | $36.24 | $46.74 | $8.55 | $36.26 | 2 / 17 | 10 |
| 50–200x | 70 | $86.18 | 0.73 / 0.90 | 11x | $42.99 | $64.20 | $0 | $59.97 | 0 / 16 | 6 |
| 200–600x | 43 | $60.29 | 0.60 / 0.84 | 20x | $22.14 | $39.35 | $0 | $47.94 | 0 / 4 | 4 |
| ≥ 600x | 70 | $98.07 | 0.39 / 0.75 | 52x | $21.50 | $55.11 | $0 | $39.56 | 0 / 2 | 2 |
| **All** | 220 | $299.28 | 0.62 / 0.86 | 25x | **$122.86** | **$205.39** | **$8.55** | **$183.73** | 2 / 39 | 13 |
| Train Dec 1–14 | 106 | $120.36 | 0.67 / 0.86 | 21x | $56.15 | $85.59 | $1.89 | $86.13 | 1 / 25 | 8 |
| Test Dec 15–25 | 114 | $178.92 | 0.57 / 0.85 | 28x | $66.71 | $119.80 | $6.66 | $97.60 | 1 / 14 | 5 |

Reading:
- **EV per dollar** rises from 0.41 to 0.69, and the gain is largest on the 600x+ rungs (0.22 → 0.56). It holds in both halves.
- **Both forms are EV-negative** at ask − 1c. The split cuts the RFQ tax; it does not turn the December leg mix into a winner.
- **Realized wins are lumpy.** 39 split wins came on 13 days, and a few slates carry most of the dollars. The realized difference is a consistency check, not a second test.
- **This bears on Blaine's 50–1,000x ladder.** Rung choice is his. The research result is: for the same legs and stake, two ~25x tickets keep about 0.86 of each ask as payout, while one 500x+ ticket keeps 0.39–0.60.

*Maya:*
1. The half tickets are priced on a curve fitted from fills at those sizes (54 tickets under 100x), not on real RFQ quotes for these exact legs. Same-game structure differs between halves, and GB-145 found same-game adds paid 92–96%.
2. Protected Picks changes the comparison. A one-miss payout is worth more on a long ticket, where a single miss is likely. Splitting moves some of that value into two smaller protection pools. The direction of this effect is unmeasured.
3. Before Blaine sees this as a recommendation, it needs a forward paper split on real RFQ quotes (§8, G670-T).

---

## 5. Impact on each leg family (revised from CLA-640 §5)

| Family | Cost of one add (curve meter, p̂ = ask − 1c) | Live / sharp / news gate | Change from CLA-640 |
|---|---|---|---|
| **`*PROT` YES star floors (96c+)** | 0.4–0.8 pp of need over ask at any base (0.964–0.968 at 96c), so the cost is about 1% from the 1c ask offset alone; 118/118 hit in December allowed-class panel | Own status changed after quote → REQUOTE; injury edition > 15 min old inside T−90 → REQUOTE (CLA-114) | Long-base cost was overstated (CLA-640 said 2.8% at 500x) |
| **Right-tail breakouts (20–50c)** | A 30c leg needs 33.8% on a base under 100x and 38.6% above 300x; still needs a real edge estimate | No live chase (CLA-640 §4.2: λ ≈ 0.18) | Need on big bases far lower than CLA-640's 61–73% |
| **Independent tail totals and spreads** | 90c leg: 1.0–2.0 pp over ask. NBA placed tails hit +4.7 pp over ask (n 107 unique) | Steam: ADV → REQUOTE and hold one poll; no p̂ shift (§2.3). Book snapshot ≤ 600 s; Kalshi quote ≤ 300 s | BLOCK demoted to REQUOTE on real-leg evidence |
| **Sub-85c legs of any family** | Meter under-predicts cost by 5–8 pp | Shadow U85: p̂ = ask − 4c | New |
| **Dabble 16-leg slips** | No RFQ curve (fixed payout table), so pick the 16th leg by highest p̂ | Same REQUOTE triggers; NHL waits for goalie reports (about 2:30 PM PT); exactly 16 legs | Unchanged |
| **Combo multiplier efficiency** | Show `r(A)` and EV per $ for the ticket, and the split alternative | Re-quote after each add; maker flight check `c_obs < c_curve − 0.15` | Curve replaces f; length-tax display new |
| **Pre-bet / post-mortem audit** | Log `need_curve`, `r_hat`, `ev_per_dollar` per ticket in the immutable pre-bet snapshot | Post-mortem scores `y/need_curve − 1` by tag | Meter re-based |

---

## 6. Gate G670 (revision of G640)

### 6.1 Timing with the Odds API 5M feed and live state

| Time to start | Action |
|---|---|
| Morning to T−3 h | Build candidates. Record `book_p_open` (first 5M snapshot of the day, power devig) and the Kalshi mid at the same time. Place early when every freshness check passes: early placement cost +0.2 pp vs ask on 277 unflagged legs (§2.3). |
| T−3 h to T−90 min | Each 5M poll: recompute `u` and `ADV`. ADV → REQUOTE + HOLD one poll. If ADV persists after the re-quote, log `SHADOW_ADV_PERSIST` and keep p̂ = mid. |
| T−90 min to tip | Freshness tightens: injury edition ≤ 900 s, book ≤ 600 s, Kalshi quote ≤ 300 s, width ≤ 5c. NHL tail boosters wait for goalie confirmation. |
| In game | Live adds blocked unless Blaine asks. If asked: p̂ = live mid − 4c (CLA-640 L1, shadow). Recompute phase at submit (CLA-651). |
| After every add | Re-quote, take the best quote, compute `c_obs` vs the curve. |

### 6.2 Feature definitions (new or changed)

| Feature | Definition |
|---|---|
| `r_hat(A)` | `exp(ln r)` from the piecewise-linear `ln r` vs `ln(1/A)` curve through walk-forward band medians of `P/A` on fills from earlier days only (`data/real_kalshi_combos.jsonl`), refreshed weekly, at least 10 tickets per band |
| `need_curve` | `ask · r_hat(A_b·ask) / r_hat(A_b)` |
| `cost_pct` | `1 − p̂/need_curve` |
| `ev_per_dollar` | `Π p̂_i / (A · r_hat(A))` for the whole ticket |
| `split_ev_per_dollar` | the same for the two-half split (legs sorted by ticker, cut at the midpoint) |
| `ADV` | `(book_p_now − book_p_open ≤ −0.02)` and `(book_p_now − ask ≤ −0.04)` |
| `u` | CLA-640: `(book_p_now − book_p_open) − (mid − kalshi_mid_open)` (logged) |

### 6.3 Thresholds

| Name | Value | Basis |
|---|---|---|
| Kalshi quote age | 300 s | CLA-607/629 |
| Width | 5c | CLA-125 |
| Book snapshot age | 600 s | two missed 5M polls |
| Injury edition age inside T−90 | 900 s | CLA-114 |
| ADV / `u ≤ −0.04` | REQUOTE + HOLD one poll; no p̂ change | §2.3 (real-leg walk-forward null) |
| `u ≥ +0.02` | tag only | §2.2, CLA-640 §3.3 |
| U85 (shadow) | asks 0.80–0.85: p̂ = ask − 0.04 | §3.4, both halves |
| Live haircut (shadow) | 4c | CLA-640 §4 |
| Cost budget τ | 2% per add unless Blaine's rung needs more | CLA-640 |
| Maker flight | `c_obs < c_curve − 0.15` → drop | GB-145 |

### 6.4 Pseudocode (`CLA-670_scripts/cla670_gate.py`, unexecuted)

```
for leg L in candidates by descending mid, base ticket B:
    hard standing orders (core 6, no NCAAB live, *PROT on YES props, *PROT YES >= 96c,
      no player NO ceilings, Protected Picks on, switch player when safer rung capped,
      no live unless Blaine asked)                           -> BLOCK
    freshness (quote > 300 s, width > 5c, own status after quote, injury edition
      > 900 s inside T-90, book > 600 s)                     -> REQUOTE
    if ADV or u <= -0.04: REQUOTE + HOLD one poll; tag ADV   # was BLOCK in G640
    p = mid
    if 0.80 <= ask < 0.85: shadow p_u85 = ask - 0.04         # logged, not used
    if phase == LIVE: p -= 0.04                              # shadow L1
    need = ask * r_hat(A_B * ask) / r_hat(A_B)
    cost = 1 - p / need
    ADD if p >= need; ADD_COSTED if cost <= tau (show cost in $); else REJECT_COST
after the ticket is built:
    report r_hat(A), ev_per_dollar, split_ev_per_dollar     # display only
```

---

## 7. Shadow-output schema (`cla670.marginal_add_live.v2`, one JSON line per candidate decision)

| Field | Type | Meaning |
|---|---|---|
| `schema` | str | `cla670.marginal_add_live.v2` |
| `ticker`, `side`, `sport`, `cls`, `ticket_label` | str | identity |
| `t`, `tip`, `phase` | int, int, str | decision epoch, start epoch, `PRE`/`LIVE` |
| `ask`, `mid`, `width`, `quote_age_s` | float, float, float, int | Kalshi at `t` |
| `book_p_open`, `book_p_now`, `book_age_s`, `book_last_update` | float/null, float/null, int/null, int/null | Odds API 5M, power devig |
| `u`, `adv` | float/null, bool | §6.2 |
| `A_base`, `r_hat_base`, `r_hat_with`, `need_curve`, `need_flat_f` | float | curve meter; CLA-640 flat-f need kept for comparison |
| `p_hat`, `p_hat_u85`, `p_hat_live` | float/null | used p̂ and shadow arms |
| `cost_pct`, `cost_dollars` | float | `1 − p̂/need_curve`, `stake × cost` |
| `ev_per_dollar_ticket`, `split_ev_per_dollar` | float | written once per finished ticket |
| `tags` | list | `ADV`, `ADV_PERSIST`, `STEAM_FOR`, `U85`, `LIVE_HAIRCUT`, `SAME_GAME_ADD`, block reasons |
| `action` | str | `ADD`, `ADD_COSTED`, `REQUOTE`, `HOLD`, `BLOCK`, `REJECT_COST` |

Post-settlement join (outside the sealed window only): `y`, `realized_ratio = y/need_curve`, `c_obs`, `split_realized`.

---

## 8. Promotion criteria and multiple testing

**Looks counted for the ledger:** r1 32 cells, r2 18, r3 6 arms, r4/r5 15, r6 7, r7 13. That is about 91 looks, on top of CLA-640's about 150 in the same family. With Holm across them, no cell here survives the forward bar. The strongest results are the price curve (descriptive, n 221 tickets) and the split replay (EV, both halves).

| Gate | Shadow minimum | Promote to Blaine if |
|---|---|---|
| G670-P (curve meter, display) | 10 forward slates of new fills | Median absolute error of `r_hat` vs realized `P/A` ≤ 10% in every band with 10+ tickets; then it replaces CLA-640's flat-f meter as a display item |
| G670-T (length-tax display) | 15 slates; on each real ticket, also request an RFQ for the two halves (quote only, never accept) | Split EV per $ above single EV per $ in each of 3 weeks, measured on real quotes; realized split minus single return, day-clustered t ≥ 3.0. Blaine decides rung structure. |
| G670-S (ADV REQUOTE/HOLD) | 10 slates with real `book_last_update` stamps; at least 100 ADV events in 3+ core sports | Keep as a hold if re-quotes move the mid 2c or more in at least 15% of ADV events. Re-promote to BLOCK only if ADV-persisting legs show `y/need − 1` ≤ −3% at forward t ≤ −3.0. |
| U85 (shadow) | 300 forward legs at 80–85c in allowed classes | Hit − (ask − 1c) ≤ −3 pp with t ≤ −3.0 |
| L1 live haircut | unchanged from CLA-640 (300 live legs, 40 games) | unchanged |

Holdout: Dec 27+ stays sealed. On the first unseal, score G670-P and the split replay once, as pre-registered here, before any curve refit.

---

## 9. Maya's red-team summary

1. **The normal book conversion is biased at NBA tails** (book 83.6 vs hit 90.7). The anchor tests compare changes and blends, and every one came out null. A better conversion would need the CLA-113 empirical residual quantiles per sport.
2. **ADV n is 27 unique legs** (11 in test). "Null" here means "no evidence of a loss larger than about 10 pp", not "no loss".
3. **The DK close is an end-of-window number.** For early placements it carries look-ahead relative to the decision. That is why the gate tests use the ≤ 120-minute split, and why the early cells are labelled drift risk.
4. **The price curve pools ticket types.** Protected Picks status, same-game share and leg count all differ by band. A band can hold as few as 12 tickets, and the 10–30x band's `fobs` is non-monotone ($0.0107 vs $0.0062 at 30–100x).
5. **The split replay excludes Protected Picks partial payouts and cash-outs on both sides**, and assumes independent legs for EV. The realized dollars are lumpy (39 wins, 13 days).
6. **No NHL or NFL real-leg steam test.** `games_nhl.jsonl` lacks team codes; NFL placed team legs number 31.
7. **No new live legs before the seal**; L1 is unchanged.

---

## 10. Sora: exploration note (for `research/alpha_scanner/EXPLORATION_LOG.md`)

- **H670-1 (for Maya):** the RFQ markup elasticity `e` rises with ticket length (0.10 → 0.21). If makers price the joint variance of long tickets, `e` should rise with same-game share at a fixed posted multiplier. Test it by regressing `ln(P/A)` on `ln(posted)`, same-game share and leg count on 2026 fills, walk-forward by week.
- **H670-2:** the optimal ticket count for a fixed stake and a fixed leg list is a partition problem. It maximises `Σ_k (S/K)·Π p̂ / (A_k·r(A_k))`, and the split replay shows K = 2 already beats K = 1 by 67%. Next, try K = 3 and 4 and a same-game-aware partition on December legs, scoring EV per $ and P(at least one ticket wins).
- **Dead end:** using the DK move to shift leg probability on placed team tails. Three arms were null or worse out of sample. Kalshi had already moved.
- **Join still to build:** NHL team map for `games_nhl.jsonl` from `data/raw/nhl_v2/espn/*.json` (event id → abbreviations, as in the CLA-113 program), to extend §2 to NHL tail NO legs.

---

## 11. Files (`CLA-670_scripts/`)

- `gm670.jsonl`: 344 NBA games, ESPN id → `AWAY@HOME`, start time.
- `j670_nba.jsonl` (172 ticket-legs) and `j670_ncaab.jsonl` (979): placed team total and spread legs × DK open/close, with `po`, `pc`, `mv`, `lead`, `need`, `real` parse check.
- Results: `r1_calib_mv.json`, `r2_gap_lead.json`, `r3_wf_anchor.json`, `r4_split_replay.json` (flat f, superseded), `r5_split_replay_empirical_f.json`, `r6_need_empirical.json`, `r7_meter_wf_allowed.json`.
- `README.md`: programs as run.
- `cla670_gate.py`: prototype (not executed).
