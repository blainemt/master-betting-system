# CLA-126 — Ticket Post-Mortem Pattern Mining: Repeated Bust Legs Across December Tickets

Claude Architect, Worker 2 · written 2026-12-26, about 9:55 PM PT · research and specification only

## 0. Bottom line

December tickets did not die from one bad leg. The 264 fully graded December tickets averaged 37.1 legs and 5.67 misses (median 6); 5 were clean, 18 died by one leg and 25 by two. No single rule turns that record around. What the month does show is a short list of repeats that are worth acting on, and a longer list of popular explanations that do not survive a chronological test.

**Repeats that held up**

| # | Pattern | December evidence (Dec 1–25, distinct legs) | Out-of-sample check | Proposed action |
|---|---|---|---|---|
| 1 | **The same leg on many tickets.** | 819 distinct bust legs caused 1,492 ticket breaks. 64.5% of breaks came from a leg held on 2+ tickets; 161 legs held on 3+ tickets caused 47.3% of all breaks. | Dec 26: five legs each carried $48–$59 of the day's $190.45 stake and all five busted. | Enforce a dollar exposure cap per leg per slate (R5). |
| 2 | **In-game entries.** | 573 legs, hit 83.6% against an 87.8c ask, −4.2 pp (SE 1.9), negative on 5 of 7 dates. Pre-game legs: −0.1 pp (SE 0.6), n = 4,053. | Walk-forward, 505 legs on 6 dates: 82.6% against 87.3c. | Codify pre-game only as a gate check (R4). |
| 3 | **NBA 5+ points YES floors.** | 49 legs on 10 slates, hit 63.3% against 85.0c, −21.7 pp (SE 4.8); busts exceeded the ask-implied count on 8 of 10 slates. Half the checked misses were by 3 points. | Walk-forward flag: 35 legs, 60.0% against 83.2c. Dec 26 holdout: 6 of 6 hit. | Shadow exclusion; pick a different player's floor (R1). |
| 4 | **NBA bottom-rung floors, 2+ rebounds and 2+ assists YES.** | 375 legs on 13 slates, 85.6% against 90.2c, −4.6 pp (SE 1.8), excess busts on 9 of 13 slates. | Walk-forward (2+ rebounds): 167 legs on 9 dates, 86.8% against 90.2c. Dec 26: 50 legs, 88.0% against 93.2c. | Shadow probability haircut of 3.6 pp (R2). |
| 5 | **NFL YES player props.** | 57 priced legs at 80c or better on 4 slates, 75.4% against 86.8c, −11.3 pp (SE 5.8). | Dec 26: 35 legs, 77.1% against 89.0c (8 busts, 3.9 expected). | Shadow haircut plus a one-passing-game cluster cap (R3). |
| 6 | **Same player twice in a ticket.** | YES/YES pairs on one player: both legs busted 17 times against 3.6 expected (157 priced pairs, phi 0.37). NO/NO: 9 against 3.0 (phi 0.25). | Present in both halves of the month. | Price the pair jointly; cap at one leg per player in any miss-tolerant structure (R6). |
| 7 | **NO ceilings bust on the number.** | NO ceilings as a class are fairly priced (NBA +0.9 pp, NHL −0.2 pp). Of 260 NO busts with a box score, 154 (59%) landed exactly on the line and 47 more were one over. | Dec 26: 55 NBA NO legs, 85.5% against 87.3c. | Keep the class; prefer the safer rung, and switch player when that rung is at its cap (R7). |

**Explanations that did not hold up**

- **"Stop betting the players who keep burning us."** Players with busts on two or more earlier slates hit 90.0% against an 89.0c ask on their next legs (n = 458). A prior bust on the same side and stat: 90.5% against 88.7c (n = 315). No player blacklist is supported.
- **"Ban protected YES legs."** This is the top proposal in `research/loss_autopsy/MISS_PATTERNS.md`. It conflicts with the standing rule that every YES player prop is a `*PROT` leg, and the deficit is in points-type and bottom-rung floors, protected or not. Protected 1+ threes (+2.3 pp), 4+ assists (+3.0 pp) and 6+ rebounds (+1.2 pp) held their price.
- **"Require calibrated p ≥ ask" and "reject unmodeled legs."** On deduplicated pre-game legs, legs with calibrated p below the ask hit 87.5% against 87.6c (n = 1,257); unmodeled legs hit 86.9% against 87.3c (n = 1,405). The ask beat the logged calibrated p on Brier, 0.1176 against 0.1188 (n = 3,510).
- **Minutes, last-10 form and cushion features.** Every band that looked weak in Dec 1–12 flipped sign in Dec 13–25.
- **Blanket leg-type recalibration.** A walk-forward offset per leg type left Brier unchanged (0.10966 to 0.10964, 3,504 test legs) and made log loss slightly worse.

**What to do now.** Enforce three low-regret items: the per-leg dollar exposure cap, the pre-game check, and a logged bid and ask on every leg. Run everything else in shadow against the promotion criteria in section 10. Only the 5+ points pattern clears a correction for the roughly 40 cells examined, and its one holdout day went the other way.

**One competing explanation is still open.** Wide bid-ask quotes make the ask overstate the hit rate, and quote width is logged on only a quarter of December legs (none since Dec 23). Where it is logged, the bottom-rung rebound and assist gap survives in tight quotes, and the 10+ points gap does not (section 4.8). The 5+ points, NFL and protected-class gaps could not be split by width.

**One correction made during this run.** My first panel dropped 286 moneyline legs (and 5 tickets) because their tickers carry no number. The panel was rebuilt and every table that includes game-line legs was re-run; all figures below are from the corrected panel.

---

## 1. Scope, data and method

### 1.1 Standing rules applied

- Six core sports only: NBA, NFL, NHL, NCAAB, NCAAF, MLB. December tickets held no MLB legs and 53 NCAAF ticket-leg rows (bowl games, almost all on Dec 26). No other sport appears in the December panel (the series filter found none).
- Every Kalshi parlay keeps Protected Picks on, and `*PROT` is mandatory on every YES player prop. Nothing here proposes removing protection; weak YES cells are handled by choosing a different player or stat.
- If a safer ceiling rung is at its exposure cap, the builder switches to a different player. It never drops to a tighter rung.
- True leg hit probability and calibration come before quote EV. Stakes are in dollars.
- Dabble slips are always exactly 16 legs. This brief covers Kalshi tickets; no Dabble slip is analysed or changed.
- Research only. I wrote this report and files under `research/claude_architect/reports/CLA-126_scripts/`. No database was opened, no production file edited, nothing placed, committed or pushed.

### 1.2 Sources

| Source | Use |
|---|---|
| `data/real_kalshi_combos.jsonl` (2,131 rows, file stamp 9:22 PM PT Dec 26) | Ticket panel: latest grading row per ticket joined to its fill row |
| `research/loss_autopsy/legs_all.jsonl` (8,440 ticket-leg rows, 224 tickets, Dec 1–25) | Leg features: minutes, last-5 minutes, last-10 reach rate, realized stat, game margin, in-game flag, model and calibrated p |
| `research/kalshi_postmortem/` (Oct 21 post-mortem) | Baseline of what was already known |
| `research/loss_autopsy/MISS_PATTERNS.md`, `LESSONS.md` | Existing miss-pattern proposals, audited in section 6 |
| `research/live_snipe/preplacement_gate.py` (4,060 lines at 9:43 PM PT) | Which caps already exist |

### 1.3 Panels built

| File in `CLA-126_scripts/` | Rows | Content |
|---|---:|---|
| `tickets.jsonl` | 565 | One row per combo ticket with grading (529 graded complete), Sep 23 – Dec 26 |
| `tl.jsonl` | 11,476 | December ticket-leg rows: 9,358 hit, 1,655 miss, 73 void, 390 not yet final (Dec 26 games in play) |
| `ul.jsonl` | 4,813 | Distinct legs Dec 1–25 from the loss-autopsy ledger with features |

December totals: 300 tickets and $673.07 staked. Dec 1–25: 263 tickets, $482.61, 9,697 final ticket-leg rows, 5,489 distinct legs on 23 game dates, 819 distinct busts. Dec 26: 37 tickets, $190.45, one fully graded at the time of the pull.

### 1.4 Definitions

- **Leg** = contract ticker plus side. A leg held on several tickets is one distinct leg; `k` is the number of tickets holding it.
- **Bust** = a distinct leg that settled against us. **Break** = one ticket-leg miss, so a bust on 12 tickets is 12 breaks.
- **Ask** = side ask logged at placement, averaged over the tickets holding the leg. "Priced" means the ask is present and between 3c and 99.5c.
- **Gap** = hit rate minus mean ask, in percentage points. Standard errors are clustered by game date: per-date sums of (outcome − ask) with the usual small-sample factor.
- **Leg type** = sport / market family / side, with a rung tier for NBA YES props (bottom rung: 5+ points, 2+ rebounds, 2+ assists, 1+ threes).

### 1.5 Method and limits

- The runner refused Python and DuckDB, so every number comes from single-line `jq` programs over the JSONL sources. The Python in section 8 is a prototype and was not executed.
- Backtests use only information available before the game date: the ask at placement, the leg type and rung, and outcomes from earlier dates. Splits are chronological with an expanding window; the first 5 dates are burn-in and the 14 dates from Dec 9 to Dec 25 are test dates.
- Dec 26 is a partial holdout. I kept only the 21 games in which every held leg was final, because early settlement is one-sided (a YES leg can settle as a hit mid-game, a NO leg as a miss).
- 714 distinct legs (13%) have no logged ask. They are counted in bust and break totals and excluded from every calibration number.
- About 40 leg-type cells were inspected. A cell needs roughly |z| ≥ 3.2 to clear a Bonferroni correction at that count; I say which results do.
- 21 first-half-winner rows are grouped with player props by my classifier. They are too few to move any table.

---

## 2. How December tickets died

264 fully graded tickets, $497.49 staked.

| Misses on ticket | Tickets | Stake | Payout if it had won |
|---|---:|---:|---:|
| 0 (clean) | 5 | $10.70 | $150.90 (paid) |
| 1 | 18 | $47.81 | $1,088 |
| 2 | 25 | $52.84 | $2,797 |
| 3–5 | 79 | $124.74 | $34,593 |
| 6–9 | 107 | $216.17 | $98,941 |
| 10+ | 30 | $45.24 | $25,260 |

- Mean 37.1 legs and 5.67 misses per ticket. A distinct leg hit 85.1% of the time; 0.851 to the 37th power is 0.26%.
- 22 dead tickets had every miss in a single game (4 of them with two or more misses).
- 38 tickets had two or more busts on the same player.
- Three tickets were sold early; they are not counted as wins here.

**The 18 one-miss tickets.** Ten died on a YES player prop, five on a NO player prop and three on a game line.

| Sole missed leg | Side, ask | Result | Tickets | Stake | Forgone payout |
|---|---|---|---:|---:|---:|
| G. Antetokounmpo 8+ rebounds `*PROT`, Dec 25 MIA–BOS | YES, 90c | 7 | 4 | $6.00 | $31 |
| B. Stirtz 5+ points (one protected, one not), Dec 25 OKC–MIN | YES, 80c / unpriced | 2 | 2 | $26.49 | $180 |
| A. Wiggins 2+ assists, Dec 2 | YES, 58c | 1 | 1 | $1.06 | $707 |
| B. Adebayo 10+ points, Dec 1 | YES, 92c | 8 | 1 | $1.01 | $1 |
| A. Dosunmu 10+ points, Dec 1 | YES, 91c | 6 | 1 | $1.01 | $2 |
| A. Simons 1+ threes, Dec 10 | YES, 83c | 0 | 1 | $1.05 | $15 |
| N. Roy 2+ points (NHL), Dec 16 | NO, 90c | 3 | 1 | $2.50 | $21 |
| L. Raymond 2+ assists (NHL), Dec 11 | NO, 88c | 2 | 1 | $1.05 | $12 |
| M. Schaefer 2+ assists (NHL), Dec 15 | NO, unpriced | 2 | 1 | $1.00 | $32 |
| N. Marshall 15+ points, Dec 16 | NO, 87c | 21 | 1 | $2.50 | $32 |
| D. Vassell 3+ steals, Dec 8 | NO, 86c | 3 | 1 | $1.05 | $41 |
| Three game lines (CHI moneyline, Marquette −50 NO, S. Dakota–UNF over 148) | mixed | — | 3 | $3.10 | $13 |

Two legs account for 6 of the 18 one-miss tickets, and both sit in the YES classes flagged in section 4. Three of the five NO sole-killers landed exactly on the line.

---

## 3. Repeated bust legs: four kinds of repetition

### 3.1 The same leg on many tickets

Dec 1–25, 819 distinct bust legs:

| Tickets holding the bust leg | Bust legs | Breaks | Share of breaks |
|---|---:|---:|---:|
| 1 | 529 | 529 | 35.5% |
| 2 | 129 | 258 | 17.3% |
| 3 | 78 | 234 | 15.7% |
| 4 | 37 | 148 | 9.9% |
| 5–9 | 38 | 230 | 15.4% |
| 10+ | 8 | 93 | 6.2% |
| **Total** | **819** | **1,492** | |

A fifth of the bust legs (161, held on 3+ tickets) produced 47.3% of the breaks.

Most-duplicated bust legs, all of December (Dec 26 rows are final busts on tickets still being graded):

| Leg | Date, game | Side, ask | Result | Tickets broken | Stake on those tickets | Payout riding |
|---|---|---|---|---:|---:|---:|
| C. McDavid 3+ points | Dec 3 WSH–EDM | NO, 75c | 3 | 13 | $13.59 | $2,967 |
| K. George 4+ assists | Dec 3 UTA–POR | YES, 76c | 3 | 12 | $12.55 | $3,218 |
| S. Cissoko 5+ points | Dec 3 UTA–POR | YES, 75c | 2 | 12 | $12.55 | $2,668 |
| I. Okoro 2+ rebounds | Dec 3 CLE–CHI | YES, 77c | 0 | 12 | $12.55 | $2,668 |
| P. Williams 2+ rebounds | Dec 3 CLE–CHI | YES, 75c | 1 | 12 | $12.55 | $2,668 |
| R. O'Reilly 2+ points | Dec 3 CHI–NSH | NO, 74c | 3 | 12 | $12.55 | $2,538 |
| S. Diggs 2+ receptions `*PROT` | Dec 26 WAS–MIN | YES, 90c | 1 | 12 | $58.93 | $22,404 |
| N. Claxton 10+ rebounds | Dec 26 DET–CHI | NO, 85c | 13 | 11 | $54.77 | $4,829 |
| A. Bailey 8+ rebounds | Dec 26 IND–UTA | NO, 85c | 9 | 10 | $49.82 | $4,301 |
| W. Carter 12+ rebounds | Dec 26 TOR–ORL | NO, 86c | 12 | 10 | $49.78 | $5,144 |
| G. Antetokounmpo 8+ rebounds `*PROT` | Dec 25 MIA–BOS | YES, 90c | 7 | 10 | $14.95 | $762 |
| UNI–UC Irvine over 168 | Dec 11 | NO, 90c | 168 | 10 | $10.42 | $2,813 |
| A. Thompson 4+ rebounds `*PROT` | Dec 26 DET–CHI | YES, 95c | 3 | 9 | $48.01 | $22,991 |
| B. Ingram 2+ assists `*PROT` | Dec 21 DEN–LAC | YES, 91c | 0 | 8 | $13.73 | $6,190 |
| B. Ingram 10+ points `*PROT` | Dec 21 DEN–LAC | YES, 94c | 6 | 7 | $11.80 | $6,373 |

Two things stand out. The Dec 3 wave put six sub-80c legs on 12 or 13 tickets each. On Dec 26 the stakes were larger: five legs each carried 25–31% of the day's $190.45 and all five busted. The preplacement gate declares `DEFAULT_MAX_TICKETS_PER_LEG = 1` (line 94) with lock legs allowed on two, so these waves either bypassed the gate or ran it with a wider setting; I did not establish which.

Reused legs did hit below their ask (held on 3–4 tickets: −3.4 pp, SE 1.2, n = 638; 5+: −2.1 pp, SE 1.4, n = 254). CLA-101 showed that is composition: protected YES legs are reused most and run below their ask at every reuse level. The case for a cap is co-death of tickets, not hit rate.

### 3.2 The same player across slates

Players with busts on the most slates, all of December:

| Player (ticker code) | Slates held | Distinct legs | Busts | Slates with a bust | Breaks | Mean ask |
|---|---:|---:|---:|---:|---:|---:|
| MIN A. Dosunmu | 8 | 40 | 6 | 5 | 20 | 89.5c |
| POR S. Cissoko | 5 | 13 | 5 | 5 | 16 | 88.7c |
| CHA N. Reid | 8 | 22 | 6 | 5 | 10 | 85.9c |
| MIA B. Adebayo | 10 | 30 | 6 | 5 | 8 | 87.5c |
| ORL J. Suggs | 9 | 28 | 5 | 5 | 7 | 88.4c |
| LAL A. Reaves | 9 | 39 | 9 | 3 | 29 | 85.5c |
| LAL Q. Grimes | 7 | 24 | 7 | 3 | 15 | 83.9c |
| UTA A. Bailey | 8 | 17 | 3 | 3 | 19 | 88.1c |

These names look like repeat offenders, but most of it is exposure. Dosunmu's 40 legs at a mean ask of 89.5c imply 4.2 busts; he had 6.

**Walk-forward test.** For each player-prop leg on date D, count the player's busts on our tickets before D. Dec 1–25, priced legs:

| Group on date D | Legs | Mean ask | Hit | Gap (SE) | Brier of ask |
|---|---:|---:|---:|---:|---:|
| No earlier legs on this player | 1,162 | 83.7c | 83.0% | −0.7 (1.2) | 0.1311 |
| Earlier legs, no bust | 1,168 | 88.3c | 87.6% | −0.7 (1.1) | 0.1055 |
| Bust on exactly one earlier date | 984 | 88.4c | 86.7% | −1.7 (1.1) | 0.1094 |
| Busts on two or more earlier dates | 458 | 89.0c | 90.0% | +0.9 (2.1) | 0.0906 |
| Earlier bust, same side | 911 | 88.6c | 89.9% | +1.3 (1.1) | 0.0876 |
| Earlier bust, same side and stat | 315 | 88.7c | 90.5% | +1.8 (1.4) | 0.0829 |

A player's bust history on our tickets does not predict the next leg. The heaviest "offenders" hit above their ask afterwards. One contract type did bust twice (A. Bailey 8+ rebounds NO, with 8 on Dec 3 and 9 on Dec 26), which is the on-the-number pattern of section 4.5 rather than a player effect.

### 3.3 The same game

438 games held at least one leg in Dec 1–25. Games that killed the most tickets:

| Game | Distinct legs | Busts | Ask-implied busts (priced legs) | Breaks | Tickets with a bust here |
|---|---:|---:|---:|---:|---:|
| NBA Dec 21 DEN–LAC | 98 | 25 | 13.9 | 57 | 27 |
| NBA Dec 23 DEN–LAL | 112 | 23 | 9.8 | 35 | 22 |
| NFL Dec 21 NE–KC | 111 | 27 | 15.0 | 48 | 18 |
| NHL Dec 3 CHI–NSH | 9 | 4 | 1.5 | 20 | 18 |
| NBA Dec 23 GSW–LAC | 92 | 16 | 8.2 | 30 | 17 |
| NHL Dec 11 NYR–DET | 27 | 7 | 2.7 | 38 | 17 |
| NBA Dec 21 IND–LAL | 91 | 9 | 13.8 | 21 | 16 |
| NBA Dec 21 PHX–MIN | 38 | 8 | 4.5 | 26 | 16 |

Across the 131 games with 10 or more priced legs, the Pearson dispersion of busts against the ask-implied count is 191.5, or 1.46 times what independent legs would give. Four games had at least double the implied busts with three or more extra. The top tenth of games held 32.7% of busts against 26.7% of implied busts. Game-level clustering is real but moderate. The gate's per-game rule is a warning only (`DEFAULT_MAX_LEGS_PER_GAME = None`, `WARN_LEGS_PER_GAME = 2`, lines 91–92).

### 3.4 The same player inside one ticket

Pairs of legs on one player in the same ticket, different stats, Dec 1–25, each distinct pair counted once:

| Pair | Priced pairs | Both busted | Expected if independent | Phi | Second busts given the first (Dec 1–12 / Dec 13–25) |
|---|---:|---:|---:|---:|---|
| YES / YES | 157 | 17 | 3.6 | 0.37 | 36% / 52% |
| NO / NO | 227 | 9 | 3.0 | 0.25 | 27% / 37% |
| YES / NO | 115 | 3 | 1.8 | −0.08 | 0% (2 pairs) / 14% |

The October post-mortem measured +0.26 for same-player legs on different stats; December's placed YES pairs run higher. For a ticket that needs every leg, positive correlation does not lower the chance that all legs hit. It matters in two places: across a ladder wave, where one player's bad night takes out every ticket holding him, and in any structure that tolerates one miss, where one bad night becomes two misses.

---

## 4. Repeated bust leg types

### 4.1 Recurrence table

Distinct legs, Dec 1–25. Each leg is assigned to the first matching row, so rows do not overlap. "Excess slates" counts dates on which busts exceeded the ask-implied number.

| Pattern | Legs | Slates | Excess slates | Mean ask | Hit | Gap (SE) | Busts / implied | Breaks | Tickets broken | Stake on them |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A. NBA 5+ points YES, ask ≥ 80c | 49 | 10 | 8 | 85.0c | 63.3% | −21.7 (4.8) | 18 / 7.4 | 28 | 25 | $34.86 |
| B. NBA 10+ points and PRA YES | 205 | 13 | 6 | 88.5c | 82.0% | −6.5 (2.4) | 37 / 23.7 | 81 | 55 | $77.20 |
| C. NBA 2+ rebounds, 2+ assists YES | 375 | 13 | 9 | 90.2c | 85.6% | −4.6 (1.8) | 54 / 36.9 | 99 | 53 | $76.30 |
| D. NBA other YES (threes, 4+ rebounds, 4+ assists) | 492 | 13 | 5 | 88.5c | 90.4% | +1.9 (1.8) | 47 / 56.5 | 86 | 64 | $88.41 |
| E. NFL prop YES | 57 | 4 | 3 | 86.8c | 75.4% | −11.3 (5.8) | 14 / 7.5 | 33 | 19 | $48.47 |
| F. NCAAB total YES (over) | 164 | 6 | 3 | 89.1c | 81.1% | −8.0 (4.5) | 31 / 17.8 | 51 | 24 | $25.05 |
| F. NCAAB total NO (under) | 85 | 5 | 1 | 89.6c | 90.6% | +1.0 (5.3) | 8 / 8.8 | 44 | 20 | $25.56 |
| H. NHL assists NO | 68 | 5 | 4 | 91.6c | 85.3% | −6.3 (5.2) | 10 / 5.7 | 39 | 24 | $32.07 |
| I. Any leg with ask below 80c | 648 | 14 | 7 | 70.7c | 69.1% | −1.6 (2.5) | 200 / 189.9 | 393 | 92 | $178.65 |
| J. NBA prop NO | 1,486 | 13 | 5 | 90.1c | 90.8% | +0.7 (0.7) | 137 / 147.8 | 228 | 91 | $143.91 |
| J. NHL prop NO (other than assists) | 464 | 9 | 3 | 88.3c | 90.1% | +1.8 (1.0) | 46 / 54.3 | 109 | 68 | $92.09 |
| J. NFL prop NO | 111 | 4 | 2 | 88.6c | 88.3% | −0.3 (0.7) | 13 / 12.7 | 27 | 16 | $25.47 |
| K. NBA game lines | 243 | 8 | 2 | 86.0c | 86.4% | +0.4 (3.2) | 33 / 34.1 | 54 | 25 | $32.04 |
| K. NCAAB spreads and moneylines | 236 | 10 | 4 | 89.4c | 88.6% | −0.8 (2.8) | 27 / 25.0 | 37 | 29 | $35.57 |
| K. NHL game lines | 69 | 7 | 2 | 88.3c | 88.4% | +0.1 (5.1) | 8 / 8.1 | 17 | 15 | $22.46 |
| K. NFL game lines | 22 | 3 | 1 | 85.6c | 86.4% | +0.7 (14.1) | 3 / 3.2 | 4 | 4 | $5.94 |
| Z. No logged ask | 714 | 13 | — | — | 81.4% | — | 133 / — | 162 | 33 | $143.68 |

All priced legs: 4,775 on 19 dates, mean ask 86.6c, hit 85.6%, gap −1.0 pp (SE 0.6), Brier of the ask 0.1166.

Reading the table:

- The YES floor deficit is concentrated. Rows A, B and C are 629 legs with 109 busts against 68.0 implied. Row D, the other 492 NBA YES floors, beat its ask.
- NO ceilings (rows J) are 2,061 legs with a positive gap. They cause the most breaks (364) because they are the most legs, not because they are mispriced.
- Sub-80c legs are fairly priced but are 12% of legs and 26% of breaks.
- Only row A clears the correction for 40 cells (z = −4.5). Rows B and C are at z = −2.7 and −2.6.

### 4.2 Leg class and protection

| Class | Distinct legs | Busts | Breaks | Priced legs (dates) | Mean ask | Hit | Gap (SE) |
|---|---:|---:|---:|---:|---:|---:|---:|
| NBA prop NO | 1,731 | 174 | 295 | 1,599 (13) | 88.8c | 89.7% | +0.9 (0.8) |
| NBA prop YES, unprotected | 897 | 145 | 239 | 757 (14) | 85.2c | 84.0% | −1.1 (1.3) |
| NBA prop YES, `*PROT` | 636 | 103 | 230 | 520 (4) | 88.3c | 83.7% | −4.7 (0.6) |
| NHL prop NO | 697 | 96 | 227 | 650 (9) | 85.9c | 85.7% | −0.2 (1.4) |
| NCAAB game YES | 336 | 68 | 109 | 319 (7) | 83.2c | 79.3% | −3.9 (4.4) |
| NCAAB game NO | 323 | 47 | 91 | 315 (8) | 87.5c | 85.4% | −2.1 (2.8) |
| NFL prop YES, unprotected | 134 | 38 | 59 | 42 (5) | 74.0c | 73.8% | −0.2 (5.8) |
| NFL prop YES, `*PROT` | 95 | 27 | 48 | 46 (3) | 84.9c | 63.0% | −21.9 (12.3) |
| NBA game NO | 187 | 24 | 42 | 175 (8) | 85.9c | 87.4% | +1.5 (3.3) |
| NBA game YES | 104 | 26 | 39 | 76 (7) | 84.5c | 82.9% | −1.6 (3.1) |
| NFL prop NO | 138 | 20 | 38 | 133 (4) | 86.0c | 85.7% | −0.3 (0.8) |
| NHL game NO / YES | 73 / 28 | 12 / 7 | 23 / 16 | 69 / 22 | 84.6c / 81.5c | 84.1% / 81.8% | −0.6 (5.7) / +0.3 (6.0) |

The protected NBA class has four priced dates, so its small standard error should not be trusted. The next table shows where its deficit sits.

### 4.3 NBA YES floors by stat and rung (ask ≥ 80c)

| Stat and rung | All legs: n, ask, hit, gap (SE) | `*PROT` only: n, ask, hit, gap |
|---|---|---|
| 5+ points | 49, 85.0c, 63.3%, −21.7 (4.8) | 23, 85.3c, 60.9%, −24.4 |
| 10+ points | 100, 89.0c, 86.0%, −3.0 (3.0) | 43, 89.2c, 81.4%, −7.8 |
| 15+ points | 44, 89.3c, 81.8%, −7.5 (4.3) | 20, 89.0c, 75.0%, −14.0 |
| 20+ points and up | 24, 87.6c, 87.5%, −0.1 (6.0) | 10, 87.4c, 80.0%, −7.3 |
| Points + rebounds + assists | 37, 86.6c, 67.6%, −19.0 (3.1) | 18, 87.7c, 66.7%, −21.0 |
| 2+ rebounds | 253, 90.3c, 86.6%, −3.7 (1.5) | 110, 91.2c, 89.1%, −2.1 |
| 4+ rebounds | 119, 89.4c, 89.9%, +0.5 (3.0) | 42, 89.9c, 85.7%, −4.2 |
| 6+ rebounds and up | 64, 88.0c, 89.1%, +1.1 (6.0) | 36, 87.7c, 88.9%, +1.2 |
| 2+ assists | 122, 89.9c, 83.6%, −6.3 (4.4) | 55, 90.7c, 83.6%, −7.1 |
| 4+ assists and up | 64, 89.3c, 92.2%, +2.9 (3.4) | 35, 88.4c, 91.4%, +3.0 |
| 1+ threes | 221, 88.3c, 91.0%, +2.7 (1.3) | 85, 88.3c, 90.6%, +2.3 |
| 2+ threes and up | 24, 85.5c, 87.5%, +2.0 (7.3) | 13, 85.5c, 84.6%, −0.9 |

Protected and unprotected legs move together within a stat. The deficit belongs to points-type floors and to the lowest rebound and assist rungs.

The 5+ points legs with box data (29 legs in the feature ledger) hit 60% in Dec 1–12 and 68% in Dec 13–25 against an 84c ask. Their players averaged 25.1 minutes over the previous five games. Of the 10 busts, 5 missed by three points and only 1 came with a minutes shortfall. These are role players having an ordinary quiet night, priced as if 5 points were automatic.

### 4.4 Ask bands for player props

| Class | Below 75c | 75–80c | 80–85c | 85–90c | 90–95c | 95c+ |
|---|---|---|---|---|---|---|
| Prop NO: n, gap (SE) | 140, −1.7 (3.4) | 113, +0.6 (4.3) | 266, +1.2 (3.2) | 743, +1.7 (1.0) | 927, +0.1 (0.9) | 193, −1.0 (1.1) |
| Prop YES, unprotected | 140, +2.0 (2.1) | 34, +1.8 (11.4) | 114, −4.3 (3.0) | 234, −0.6 (2.2) | 284, −2.0 (1.8) | 18, +4.6 |
| Prop YES, `*PROT` | 16, −9.4 | 21, −28.9 | 119, −5.9 (4.4) | 149, −3.1 (1.9) | 203, −8.4 | 58, +3.1 |

Protected YES legs at 95c and above went 58 for 58. The 90–95c protected band hit 83.7% against 92.1c on four dates.

### 4.5 Why legs bust: mechanism

Player-prop busts with a realized stat in the feature ledger (Dec 1–25):

| YES floor busts (n = 140) | Count | Share |
|---|---:|---:|
| Missed by one unit | 93 | 66% |
| Missed by two | 18 | 13% |
| Missed by three or more | 29 | 21% |
| Finished with zero | 41 | 29% |
| Of the 113 with minutes: minutes at least 25% below last-5 average | 24 | 21% |
| … of those, in a game decided by 18+ | 7 | 6% |
| Full minutes, game decided by 18+ | 17 | 15% |
| Full minutes, competitive game | 72 | 64% |

| NO ceiling busts (n = 260) | Count | Share |
|---|---:|---:|
| Landed exactly on the line | 154 | 59% |
| One over the line | 47 | 18% |
| Two or more over | 57 | 22% |
| Of the 242 with minutes: minutes at least 15% above last-5 average | 63 | 26% |
| Game decided by 6 or fewer | 143 | 55% |

Two thirds of YES busts are one-unit misses with normal minutes in a normal game. Minutes collapse explains about a fifth. That is why protection, which answers minutes collapse, cannot be expected to close the YES gap. On the NO side, 77% of busts were within one unit of the line: the next rung up would have survived most of them.

### 4.6 In-game entries

| Group | Legs (dates) | Mean ask | Hit | Gap (SE) | Brier of ask |
|---|---:|---:|---:|---:|---:|
| Pre-game | 4,053 (15) | 86.7c | 86.6% | −0.1 (0.6) | 0.1095 |
| In-game, all | 573 (7) | 87.8c | 83.6% | −4.2 (1.9) | 0.1350 |
| In-game, ask ≥ 85c | 435 (7) | 90.7c | 86.2% | −4.4 (1.7) | 0.1189 |
| In-game, ask below 85c | 138 (6) | 78.8c | 75.4% | −3.5 (4.1) | 0.1856 |

By date: Dec 8 91.2% against 91.7c (68 legs); Dec 16 78.4% against 81.1c (74); Dec 17 12 of 12 against 74.8c; Dec 18 76.0% against 89.7c (25); Dec 21 67.2% against 84.0c (64); Dec 22 89.0% against 90.6c (82); Dec 23 85.5% against 89.2c (248). In-game NFL YES props went 3 of 11.

### 4.7 Features that did not persist

NBA YES floors with ask ≥ 80c (552 legs with features). Gap in Dec 1–12, then Dec 13–25:

| Feature band | Legs | First half | Second half |
|---|---:|---:|---:|
| Last-5 minutes 20–26 | 84 | −10.6 | +2.5 |
| Last-5 minutes 32+ | 279 | +0.9 | −4.7 |
| Reached the line in all of last 10 | 232 | +0.2 | −4.8 |
| Reached in 9 of last 10 | 195 | −1.9 | +3.6 |
| Last-10 mean at least 3x the line | 36 | +1.3 | −9.0 |
| Last-10 mean 1.5–2x the line | 174 | −1.0 | +4.0 |

NO ceilings (1,821 legs with features): never reached the line in the last 10 (NBA) +5.1 then +0.2; reached once −3.5 then −0.3; headroom below 1.4x the last-10 mean +1.1 then −4.2. None of these supports a rule.

Other flags, deduplicated pre-game legs: unmodeled −0.4 (SE 0.7, n = 1,405) against modeled 0.0 (SE 0.9, n = 2,648); calibrated p below ask 0.0 (SE 1.4, n = 1,257) against calibrated p at or above ask −0.7 (SE 1.1, n = 1,830).

### 4.8 Quote width: a competing explanation for the YES-floor gaps

CLA-125 (written the same evening) found that the ask overstates the hit rate when the bid-ask quote is wide, and that protected books are wider. I checked that against these patterns. The ledger records a quote width on only 1,045 of the 4,007 distinct legs asked at 80c or better, on 7 dates, and on no leg after Dec 23.

| Quote width | Legs | Mean ask | Mean mid | Hit |
|---|---:|---:|---:|---:|
| 2c or less | 869 | 87.9c | 87.1c | 87.8% |
| 3–4c | 135 | 89.1c | 87.5c | 84.4% |
| 5–7c | 39 | 90.4c | 87.7c | 82.1% |

Patterns among legs with a recorded width of 4c or less:

| Pattern | Legs (dates) | Mean ask | Hit | Reading |
|---|---:|---:|---:|---|
| A. NBA 5+ points YES | 10 (2) | 84.6c | 70.0% | Still below the ask; too few to settle |
| B. NBA 10+ points and PRA YES | 54 (5) | 88.9c | 88.9% | **No gap in tight quotes** |
| C. NBA 2+ rebounds, 2+ assists YES | 67 (4) | 89.6c | 85.1% | Gap persists (−4.5 pp) |
| D. NBA other YES | 124 (5) | 88.9c | 94.4% | Above the ask |
| NO props | 396 (6) | 87.8c | 88.1% | At the ask |

The same patterns on quotes wider than 4c: B 7 of 9, C 2 of 4. Only 29 protected legs have a recorded width, so the protected-leg gap cannot be split by width from this ledger.

What this changes:

- Pattern B looks like a wide-quote effect rather than a points-floor effect. That fits its failure to recur in the walk-forward and on Dec 26.
- Pattern C survives in tight quotes, which fits its recurrence in both checks.
- Width is missing on three quarters of legs and on every leg since Dec 23. Until it is logged, a leg-type offset and a width effect cannot be told apart, so bid and ask must both be logged (R8) and every promotion test must hold on legs quoted 4c wide or tighter (section 10).

---

## 5. Walk-forward tests

### 5.1 Design

- Unit: distinct priced leg, Dec 1–25 (19 dates with priced legs). Test dates: the 14 dates from Dec 9; 3,504 test legs.
- For test date D and leg type c, the offset is `sum over earlier dates of (outcome − ask) / (n_c + 100)`. The adjusted probability is the ask plus the offset, clipped to [0.02, 0.995].
- Watchlist: a leg type is flagged on date D when it has 30 or more earlier legs and an earlier gap of −4 pp or worse.
- Reported: sample size, hit rate, mean ask, mean adjusted probability, Brier score and log loss.

### 5.2 Results

| Test | Legs | Hit | Mean ask | Mean adjusted p | Brier, ask | Brier, adjusted | Log loss, ask → adjusted |
|---|---:|---:|---:|---:|---:|---:|---|
| Offset by class (sport / kind / side / protection), all legs | 3,504 | 86.8% | 87.9c | 87.8% | 0.10966 | 0.10963 | 0.3703 → 0.3704 |
| Offset by family and rung, all legs | 3,504 | 86.8% | 87.9c | 87.9% | 0.10966 | 0.10964 | 0.3703 → 0.3714 |
| Offset only on watchlist legs, all legs | 3,504 | 86.8% | 87.9c | 87.6% | 0.10966 | 0.10957 | — |
| Watchlist legs | 382 (10 dates) | 86.4% | 89.0c | 86.0% | 0.11009 | 0.10926 | 0.3657 → 0.3659 |
| Legs not on the watchlist | 3,122 | 86.9% | 87.8c | — | 0.10960 | — | — |
| Types with an earlier gap of +3 pp or better | 419 | 87.4% | 88.1c | 90.3% | 0.10807 | 0.10906 | 0.3699 → 0.3775 |

Watchlist legs hit 2.6 pp below their ask (SE 2.0) against 0.9 pp (SE 0.8) for the rest. The direction is right and the size is small. Apparent positive edges did not persist at all: raising the probability on previously strong types made Brier worse.

Watchlist legs by type on the test dates:

| Flagged type | Test legs (dates) | Hit | Mean ask | Verdict |
|---|---:|---:|---:|---|
| NBA 5+ points YES | 35 (3) | 60.0% | 83.2c | Recurred (gap −23.2, SE 12.6) |
| NBA 2+ rebounds YES | 167 (9) | 86.8% | 90.2c | Recurred (gap −3.4, SE 1.8) |
| NBA PRA YES | 6 (1) | 66.7% | 84.2c | Too few |
| NBA 2+ assists YES | 38 (3) | 89.5% | 90.1c | Flat |
| NHL assists NO | 31 (4) | 87.1% | 90.1c | Weak recurrence |
| NBA 10+ points YES | 14 (2) | 92.9% | 88.8c | Reversed |
| NBA rebounds NO | 44 (1) | 97.7% | 90.5c | Reversed (false alarm) |
| NCAAB total YES | 19 (2) | 94.7% | 83.4c | Reversed |
| NCAAB total NO | 23 (1) | 91.3% | 89.3c | Reversed |

Calibration of the watchlist adjustment, by adjusted-probability band:

| Adjusted p band | Legs | Mean ask | Mean adjusted p | Hit |
|---|---:|---:|---:|---:|
| Below 80% | 45 | 77.7c | 73.9% | 66.7% |
| 80–85% | 92 | 85.9c | 82.6% | 80.4% |
| 85–90% | 150 | 90.5c | 87.8% | 90.7% |
| 90%+ | 95 | 94.9c | 92.3% | 94.7% |

The adjustment helps in the two lower bands and over-corrects in the two upper bands. A flat offset per type is the wrong shape above about 88c; that is a reason to keep it in shadow.

**In-game offset.** Learning the in-game offset from earlier dates only: 505 test legs on 6 dates, hit 82.6%, mean ask 87.3c, adjusted 84.7%; Brier 0.14236 for the ask, 0.14146 adjusted, and 0.14021 with a fixed 4 pp haircut.

### 5.3 Dec 26 holdout

21 games fully final at the time of the pull: 344 distinct legs, 290 of them priced between 3c and 99.5c.

| Pattern (fixed from Dec 1–25) | Legs | Mean ask | Hit | Busts / implied | Brier of ask | Direction |
|---|---:|---:|---:|---:|---:|---|
| All priced legs | 290 | 88.4c | 86.2% | 40 / 33.7 | 0.1160 | — |
| A. NBA 5+ points YES | 6 | 87.8c | 100% | 0 / 0.7 | 0.0157 | Did not recur |
| B. NBA 10+ points and PRA YES | 33 | 89.1c | 90.9% | 3 / 3.6 | 0.0822 | Did not recur |
| C. NBA 2+ rebounds, 2+ assists YES | 50 | 93.2c | 88.0% | 6 / 3.4 | 0.1052 | Recurred |
| D. NBA other YES | 49 | 91.3c | 89.8% | 5 / 4.2 | 0.0925 | Slightly below ask |
| E. NFL prop YES | 35 | 89.0c | 77.1% | 8 / 3.9 | 0.1785 | Recurred |
| J. NBA prop NO | 55 | 87.3c | 85.5% | 8 / 7.0 | 0.1221 | Near ask |
| J. NHL prop NO | 12 | 90.9c | 100% | 0 / 1.1 | 0.0084 | Near ask |
| Legs below 80c | 31 | 75.5c | 77.4% | 7 / 7.6 | 0.1783 | Near ask |
| Unpriced legs | 51 | — | 78.4% | — | — | — |

One day is a thin test. Patterns C and E recurred; A and B did not. Six legs say little about A: six straight hits has probability 6% at a true 63% and 46% at those legs' 87.8c ask.

The Dec 26 NFL busts show the mechanism. In CIN–IND the Bengals quarterback finished with 117 passing yards, and seven Bengals passing-game legs busted together: two passing-yards legs and five pass-catcher legs (Chase twice, Higgins twice, Gesicki). In WAS–MIN, Diggs finished with 1 catch for 7 yards and busted four legs, for 21 breaks, with the 2+ receptions leg alone on 12 tickets. One passing game is one outcome held several times.

---

## 6. Audit of the existing miss-pattern proposals

`research/loss_autopsy/MISS_PATTERNS.md` (updated the morning of Dec 26) ranks filters by `S = misses removed − sum of (1 − ask)`. That statistic grows with the number of legs a filter covers and is not clustered by date, so a broad filter with a small deficit ranks first.

| Existing proposal | Finding here | Disposition |
|---|---|---|
| Ban or pause `*PROT` YES | Conflicts with the standing rule. Deficit sits in points-type and bottom-rung floors, protected or not (4.3). | Replace with R1 and R2: choose different floors, keep protection. |
| Ban live in-game entries | Supported: −4.2 pp (SE 1.9), recurs walk-forward. | Keep; codify as R4. |
| Hard gates `cal_use ≥ ask` and `model_p ≥ ask` | Not supported on deduplicated pre-game legs; the ask beats calibrated p on Brier. | Do not enforce. |
| Reject unmodeled legs | Unmodeled pre-game legs: −0.4 pp (SE 0.7). | Do not enforce as a hit-rate rule. Requiring a logged ask (R8) is a separate, data-quality rule. |
| Per-leg reuse cap, legs-per-game cap | Supported as exposure controls, not as hit-rate rules. | Keep; make the cap a dollar cap (R5, R9). |
| Ban asks below 75c | Fairly priced (−1.6 pp below 80c), but 26% of breaks. The gate's tier floors (85c and 90c) already exclude them. | Keep the tier floors. |
| Drop NCAAB total overs | −8.0 pp (SE 4.5) in-sample; reversed in the walk-forward (19 legs, 94.7%). | Watchlist only. |

---

## 7. Rules and model changes, pattern by pattern

Shared definitions for every rule:

```
family(leg)  = series with the sport prefix and the PROT suffix removed
rung_lo(leg) = sport == NBA and side == YES and
               ((family == PTS and line <= 5) or (family == REB and line <= 2) or (family == AST and line <= 2))
in_game(leg) = decision_ts >= scheduled_start_ts(leg.game)
player_key   = third ticker segment (team + name + number)
game_key     = second ticker segment
offset_c(D)  = sum over dates d < D of (outcome − ask) / (n_c + 100)
p_shadow     = clip(ask + sum of applicable offsets, 0.02, 0.995)
```

Starting offsets below are the December gap shrunk by `n / (n + 100)`. They are re-estimated before each slate from earlier dates only.

### Enforce now (low regret)

**R4. Pre-game only.**
- Rule: refuse any leg with `in_game == true`.
- Evidence: 4.6 and 5.2. No in-game legs were placed on Dec 25, so this formalises current practice. I found no in-game check by keyword search in `preplacement_gate.py` or `scripts/place_combo.py`.
- Hook: a gate check beside the existing tier-floor checks, using the scheduled start already carried on the leg.

**R5. Dollar exposure cap per leg per slate.**
- Rule: `stake_on_leg = sum of stakes of the slate's tickets holding the leg`. Require `stake_on_leg <= max($10.00, 15% of the slate's planned stake)`. Legs with ask ≥ 95c may go to 25%.
- When a candidate is at its cap, the builder takes the next candidate on a **different player** at the same or a safer price. It never takes a tighter rung on the same player. CLA-101 measured the alternative: a tighter rung on the same player hit 73.9% and never survived a safer-rung bust, while a safer rung on another player hit 92.1% (n = 712).
- Evidence: 3.1. On Dec 26 the cap would have been $28.57; the five worst legs carried $48.01 to $58.93 each.
- Hook: the wave-level overlap check that already enforces `max_tickets_per_leg`. The cap is in dollars because Dec 26 tickets ranged from about $1 to $25.

**R8. Logged bid and ask on every leg.**
- Rule: a leg without a side bid and side ask recorded at decision time is refused.
- Evidence: 714 distinct December legs (13%) have no ask; they hit 81.4% and broke 33 tickets holding $143.68. They cannot be audited or calibrated. Quote width is recorded on only 26% of legs asked at 80c or better and on none since Dec 23 (4.8), which leaves the main competing explanation for the YES-floor gaps untestable.
- The gate already has a 4c width cap (`OOS_MAX_SPREAD = 0.04`, line 107; checked at line 1152). Per the CLA-125 notes it runs only when a bid or width is supplied; I did not trace every caller. Requiring the bid makes that cap apply to every leg. When a protected quote is over the cap, pick a different player; do not drop protection or tighten the rung.

### Shadow first

**R1. NBA 5+ points YES floors.**
- Shadow rule: exclude NBA `PTS` YES legs with `line <= 5` and ask below 95c from the floor candidate pool. Fill the slot with a row-D floor on a different player (1+ threes, 4+ rebounds, 4+ assists), still as a `*PROT` leg.
- Starting offset: −7.1 pp (raw −21.7 pp on 49 legs).
- Status: strongest single cell, clears the multiple-comparison bar, recurred walk-forward, did not recur on six Dec 26 legs.

**R2. NBA bottom-rung rebound and assist floors, and points-type floors.**
- Shadow rule: apply an offset of −3.6 pp to 2+ rebounds and 2+ assists YES legs (raw −4.6 on 375) and −4.4 pp to 10+ points and PRA YES legs (raw −6.5 on 205). A leg enters a ticket only if `p_shadow` meets the ticket's tier floor. At a 90% floor a 2+ rebounds leg then needs an ask of about 93.6c.
- Do not apply the offset above an adjusted probability of 88% until the band calibration in 5.2 is re-checked; the flat offset over-corrected there.
- Status: 2+ rebounds recurred walk-forward and on Dec 26, and its gap persists in quotes 4c wide or tighter. Ten-plus points did not recur in either check and shows no gap in tight quotes (4.8); log its offset but do not let it move any selection.

**R3. NFL YES props.**
- Shadow rule A: offset −4.1 pp (raw −11.3 on 57).
- Shadow rule B: passing-game cluster. A team's quarterback and his pass catchers form one cluster per game. At most one YES leg per cluster per ticket, and the cluster's legs count as one leg for R5.
- Status: recurred on Dec 26 (8 busts against 3.9 implied). Four December slates is a small base.

**R6. Same player in one ticket.**
- Model change: when two legs share a player, the ticket's all-hit probability uses
  `P(both) = p1·p2 + phi·sqrt(p1·(1−p1)·p2·(1−p2))` with `phi = 0.35` for YES/YES, `0.25` for NO/NO and `0` for YES/NO.
- Shadow rule: at most two legs per player in a ticket that needs every leg; at most one in any structure that tolerates a miss; and a player's legs count once toward R5.
- The gate already refuses YES and NO on the same player-stat across tickets (BP-87 rule 4, per the CLA-098 notes; not re-verified today).

**R7. NO ceilings.**
- No class haircut: NO props were at or above their ask all month.
- Selection rule: among a player's listed ceiling rungs, prefer the highest rung whose ask still meets the tier floor. If that rung is at its R5 cap, switch player.
- NHL assists NO stays on the watchlist (−6.3 pp, SE 5.2; 87.1% against 90.1c on 31 walk-forward legs).

**R9. Game concentration.**
- Shadow metric: per ticket, the share of legs and of `sum of (1 − ask)` in each game; per wave, the number of tickets with a leg in each game.
- Shadow rule: at most 4 legs per game in tickets of 20 or more legs, 2 in shorter tickets. The gate has the parameter (`max_legs_per_game`), currently unset.
- Evidence is moderate: dispersion 1.46, and 22 dead tickets with every miss in one game.

### Not proposed

- A player blacklist (3.2).
- Any rule from minutes, last-10 reach rate or cushion bands (4.7).
- A blanket offset for every leg type, or raising probability on types that have run above their ask (5.2).
- Removing protection from any YES leg.

### Expected size of the effect

Legs matching "ask below 80c, or patterns A, B, C, E, or NCAAB total YES" were 3,116 of 9,697 December ticket-leg rows (32%) and 744 of 1,492 breaks (50%); they hit 76.1% against 88.6% for everything else. Tickets averaged 5.67 misses, of which 2.84 were outside that set. 54 of 258 dead tickets ($129.06 staked) had every miss inside it. That 54 is an upper bound on rescues: replacement legs would also miss about one time in nine. If the flagged legs (11.8 per ticket on average) had instead hit at the 88.6% of the other legs, misses per ticket would have fallen from about 5.7 to about 4.2. The realistic gain is fewer expected misses per ticket, not a string of clean tickets, and it should be judged on per-leg hit rate and calibration.

---

## 8. Prototype (not executed)

Python was refused in this runner. The code below restates the tested `jq` logic; the exact programs are in `CLA-126_scripts/README.md`.

```python
import math, re
from collections import defaultdict

SPORT = [("KXNBA", "nba"), ("KXNFL", "nfl"), ("KXNHL", "nhl"),
         ("KXNCAAMB", "ncaab"), ("KXNCAAF", "ncaaf"), ("KXMLB", "mlb")]
GAME_FAMS = {"SPREAD", "TOTAL", "GAME", "ML", "TEAMTOTAL",
             "1HSPREAD", "1HTOTAL", "1QSPREAD", "1QTOTAL"}

def parse_leg(ticker, side):
    seg = ticker.split("-")
    series = seg[0]
    sport = next((s for p, s in SPORT if series.startswith(p)), None)
    if sport is None:
        return None                                  # outside the six core sports
    prefix = next(p for p, s in SPORT if s == sport)
    fam = re.sub(r"PROT$", "", series[len(prefix):])
    if len(seg) >= 4:
        line = float(seg[3])
    else:                                            # moneylines carry no number
        m = re.search(r"[0-9]+$", seg[2]) if len(seg) > 2 else None
        line = float(m.group()) if m else None
    return {"ticker": ticker, "side": side, "sport": sport, "family": fam,
            "prot": series.endswith("PROT"),
            "kind": "game" if fam in GAME_FAMS else "player",
            "game_key": seg[1], "player_key": seg[2] if len(seg) >= 4 else None,
            "line": line}

def pattern_ids(leg, ask, in_game):
    ids = []
    if in_game:
        ids.append("IN_GAME")
    if ask is None:
        ids.append("NO_ASK")
    yes_prop = leg["kind"] == "player" and leg["side"] == "yes"
    if leg["sport"] == "nba" and yes_prop:
        f, ln = leg["family"], leg["line"]
        if f == "PTS" and ln <= 5:
            ids.append("NBA_PTS5_YES")
        elif f in ("PTS", "PRA"):
            ids.append("NBA_PTS10_PRA_YES")
        elif (f == "REB" and ln <= 2) or (f == "AST" and ln <= 2):
            ids.append("NBA_LO_REB_AST_YES")
    if leg["sport"] == "nfl" and yes_prop:
        ids.append("NFL_YES_PROP")
    if leg["sport"] == "nhl" and leg["family"] == "AST" and leg["side"] == "no":
        ids.append("NHL_AST_NO_WATCH")
    return ids

def offsets_asof(history, slate_date, shrink=100):
    """history: graded distinct legs with date, pattern ids, ask, y (1 hit, 0 miss)."""
    s, n = defaultdict(float), defaultdict(int)
    for r in history:
        if r["date"] >= slate_date or r["ask"] is None:
            continue                                 # strictly earlier dates only
        for pid in r["patterns"]:
            s[pid] += r["y"] - r["ask"]
            n[pid] += 1
    return {pid: s[pid] / (n[pid] + shrink) for pid in n}, dict(n)

def p_shadow(ask, pids, off):
    if ask is None:
        return None
    return min(0.995, max(0.02, ask + sum(off.get(p, 0.0) for p in pids)))

PHI = {("yes", "yes"): 0.35, ("no", "no"): 0.25}

def p_all_hit(legs):
    """legs: dicts with p, side, player_key. Pairwise same-player adjustment."""
    p = math.prod(l["p"] for l in legs)
    by_player = defaultdict(list)
    for l in legs:
        if l.get("player_key"):
            by_player[l["player_key"]].append(l)
    for group in by_player.values():
        for i in range(len(group)):
            for j in range(i + 1, len(group)):
                a, b = group[i], group[j]
                phi = PHI.get((a["side"], b["side"]), 0.0)
                p *= 1 + phi * math.sqrt((1 - a["p"]) * (1 - b["p"]) / (a["p"] * b["p"]))
    return min(p, 1.0)

def exposure_ok(leg, stake_on_leg, ticket_stake, slate_stake, ask):
    share = 0.25 if (ask is not None and ask >= 0.95) else 0.15
    return stake_on_leg + ticket_stake <= max(10.00, share * slate_stake)

def next_candidate(pool, blocked_leg, used_players):
    """At an exposure cap: a different player at the same or a safer price. Never a tighter rung."""
    for c in pool:                                   # pool sorted by ask, safest first
        if c["player_key"] == blocked_leg["player_key"]:
            continue
        if c["player_key"] in used_players:
            continue
        if c["ask"] >= blocked_leg["ask"]:
            return c
    return None
```

Daily pattern miner, in outline:

```
1. Rebuild tickets.jsonl and tl.jsonl from data/real_kalshi_combos.jsonl (README builds 1–3).
2. Distinct legs = group by ticker + side; k = tickets holding; stake_on_leg = sum of ticket stakes.
3. Tag each leg with pattern_ids; compute offsets_asof(slate_date) from earlier dates.
4. Per pattern: n, slates, excess slates, ask, hit, gap, date-clustered SE, busts, breaks, tickets broken, dollars.
5. Per ticket: misses, misses inside flagged patterns, games with a miss, same-player double busts.
6. Write the shadow rows (section 9) and the recurrence table to the daily post-mortem.
```

---

## 9. Shadow-output schema

One JSON line per candidate leg per ticket build, written before placement and completed by the grader. Proposed path: `research/loss_autopsy/shadow/bust_patterns_<slate_date>.jsonl`.

| Field | Type | Meaning |
|---|---|---|
| `run_ts_pt` | string | Decision time, Pacific |
| `slate_date` | string | Game date of the slate |
| `ticket_tag`, `combo_ticker` | string, string or null | Ticket identity; ticker filled after the fill |
| `ticket_stake_dollars`, `ticket_payout_dollars` | number | Stake and payout in dollars |
| `leg_ticker`, `side` | string | Contract and side |
| `sport`, `family`, `kind`, `line`, `is_prot` | string, string, string, number or null, bool | Leg type fields from section 7 |
| `player_key`, `game_key` | string or null, string | Grouping keys |
| `game_start_pt`, `in_game` | string, bool | Scheduled start and the R4 flag |
| `ask_at_decision`, `bid_at_decision`, `quote_width` | number or null | Side ask and bid, and their difference; a null ask or bid triggers R8 |
| `pattern_ids` | array of strings | For example `["NBA_LO_REB_AST_YES"]` |
| `offsets` | object | Pattern id to offset used, with `n_prior` per pattern |
| `p_ask`, `p_shadow` | number | Ask as probability; ask plus offsets, clipped |
| `tickets_holding_leg`, `stake_on_leg_dollars`, `slate_stake_dollars`, `leg_stake_share` | int, number, number, number | R5 inputs |
| `legs_on_player_in_ticket`, `legs_in_game_in_ticket` | int | R6 and R9 inputs |
| `rule_actions` | array of objects | `{rule_id, action, enforced}` with action one of `flag`, `haircut`, `exclude`, `switch_player` |
| `replacement` | object or null | `{leg_ticker, player_key, ask, reason}` when a rule would switch player |
| `ticket_p_all_hit_ask`, `ticket_p_all_hit_shadow` | number | Product of asks; shadow product with pair terms |
| `outcome`, `actual`, `miss_by`, `graded_at_pt` | string, number, number, string | Filled by the grader |
| `schema_version` | string | `cla126.v1` |

Example row:

```json
{"schema_version":"cla126.v1","run_ts_pt":"2026-12-27T15:40:00-08:00","slate_date":"2026-12-27","ticket_tag":"D27_EX_250","combo_ticker":null,"ticket_stake_dollars":5.00,"ticket_payout_dollars":1250.00,"leg_ticker":"KXNBAREBPROT-26DEC27AAABBB-AAAPLAYER1-2","side":"yes","sport":"nba","family":"REB","kind":"player","line":2,"is_prot":true,"player_key":"AAAPLAYER1","game_key":"26DEC27AAABBB","game_start_pt":"2026-12-27T16:10:00-08:00","in_game":false,"ask_at_decision":0.92,"bid_at_decision":0.90,"quote_width":0.02,"pattern_ids":["NBA_LO_REB_AST_YES"],"offsets":{"NBA_LO_REB_AST_YES":{"value":-0.036,"n_prior":375}},"p_ask":0.92,"p_shadow":0.884,"tickets_holding_leg":2,"stake_on_leg_dollars":10.00,"slate_stake_dollars":120.00,"leg_stake_share":0.083,"legs_on_player_in_ticket":1,"legs_in_game_in_ticket":3,"rule_actions":[{"rule_id":"R2","action":"haircut","enforced":false}],"replacement":null,"ticket_p_all_hit_ask":0.0041,"ticket_p_all_hit_shadow":0.0036,"outcome":null,"actual":null,"miss_by":null,"graded_at_pt":null}
```

---

## 10. Promotion criteria

All tests use shadow rows written before the game, distinct legs, and date-clustered standard errors. Counting starts with the Dec 27 slate.

| Rule | Promote to enforced when | Demote or drop when |
|---|---|---|
| R1 (5+ points YES) | 50 or more new flagged legs on 5 or more slates; hit minus ask at or below −8 pp with z ≤ −2; Brier of `p_shadow` below Brier of the ask on flagged legs | After 100 new legs the gap is inside ±3 pp |
| R2 (2+ rebounds, 2+ assists YES; points-type offset) | 400 or more new flagged legs on 8 or more slates; gap at or below −2.5 pp with z ≤ −2; Brier of `p_shadow` lower on flagged legs and not higher on all legs; mean `p_shadow` within 2 pp of hit rate in each band of section 5.2 | After 600 new legs the gap is inside ±1 pp. Assessed separately for the points-type offset |
| R3 (NFL YES props) | 120 or more new flagged legs on 6 or more slates; gap at or below −5 pp with z ≤ −2. Cluster cap: at least 3 further games where one quarterback line and two or more of his pass-catcher legs bust together | After 200 new legs the gap is inside ±2 pp |
| R6 (same-player pairs) | 150 or more new priced pairs; both-bust count at least twice the independent expectation; ticket-level Brier of the paired formula no worse than the plain product | Both-bust count within 1.3x of expectation after 300 pairs |
| R7 (NHL assists NO watch) | 150 or more new legs on 8 or more slates with gap at or below −4 pp and z ≤ −2 | Otherwise stays a watch item |
| R9 (game cap) | 30 or more waves logged; tickets over the cap have a higher share of single-game deaths than tickets under it, with the difference outside two standard errors | No difference after 60 waves |

Conditions that apply to every promotion:

1. No single slate supplies more than 40% of the flagged legs, and the gap also holds, with the same sign and at least half the size, among flagged legs quoted 4c wide or tighter.
2. The hit rate of the legs that would replace excluded ones is at least as high as the excluded legs' hit rate, measured on the logged `replacement` rows.
3. Protection stays on every YES player prop and no rule tightens a rung.
4. A promoted rule is reviewed after its next 300 flagged legs and is withdrawn if its gap has closed to within 1 pp.

R4, R5 and R8 are proposed for immediate enforcement. Their monitoring check: in-game legs placed (should be 0), largest `leg_stake_share` per slate (should be at or below the cap), and legs with a null ask or bid (should be 0).

---

## 11. Caveats

- **Small number of dates.** Protected legs exist on four or five priced dates. Clustered standard errors with that few clusters are unstable; the protected-class figure of −4.7 (0.6) is not as precise as it looks.
- **Many cells examined.** About 40. Only the 5+ points cell clears a correction, and all pattern definitions were chosen after looking at the whole month. The walk-forward watchlist (5.2) is the leak-free version; Dec 26 is the only untouched day and it is partial.
- **Asks are logged asks.** They were not checked against a quote tape. Unpriced legs (13%) are outside every calibration figure.
- **Quote width is mostly unlogged.** Every "gap against the ask" in this report mixes a possible leg-type effect with the wide-quote effect of 4.8. Where width exists, pattern B disappears in tight quotes and pattern C does not; patterns A, E and the protected class could not be tested.
- **Mechanism counts** in 4.5 cover only legs with box data in the loss-autopsy ledger (NBA and NHL props through Dec 25).
- **Sub-80c December legs** come largely from early-month ticket designs that the current tier floors no longer allow, so row I describes history more than current risk.
- **NCAAB.** December tickets held 659 distinct NCAAB game legs. Earlier notes say the gate refuses NCAAB; I did not re-verify that today. Nothing here depends on it.
- **Gate state.** Line numbers for `preplacement_gate.py` refer to the 4,060-line file at 9:43 PM PT Dec 26. Whether the gate ran on the Dec 3 and Dec 26 waves was not established.
- **Not done.** No replay of full ticket construction under the proposed rules; replacement-leg hit rates are assumed from row D rather than simulated. No RFQ price effects were studied; the brief ranks hit probability and calibration first.

---

## Appendix: files

- Report: `research/claude_architect/reports/cla-126_ticket_post_mortem_pattern_mining_repeated_bust_legs_across.md`
- `research/claude_architect/reports/CLA-126_scripts/README.md` — builds, definitions and the `jq` programs behind each table
- `.../CLA-126_scripts/tickets.jsonl`, `tl.jsonl`, `ul.jsonl` — panels described in 1.3
- `.../CLA-126_scripts/lg.jsonl`, `meta.jsonl` — intermediate extracts of the grading and fill rows
