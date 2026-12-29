# CLA-089 — Dabble rare-event and tail-leg probability model for 16-leg slips

Claude Architect (Worker 7), 2026-12-26 PT. Research, specification and prototype only. No production code, daemon, live SQLite database, secret or git history was touched. No bet was placed or recommended and no RFQ was created or accepted.

**Standing rules kept throughout.** Scope is the six core sports (NBA, NFL, NHL, NCAAB, NCAAF, MLB); no soccer, tennis, UFC or other sport appears. A Dabble slip is always exactly 16 legs; when 16 cannot be built the output is `NO_SLIP` with a reason. True leg hit probability and calibration rank ahead of quote EV. Stakes are in dollars. Nothing here changes the Kalshi rules: every Kalshi parlay keeps Protected Picks enabled, *PROT stays mandatory on every YES player prop, and when a safer ceiling rung is at its exposure cap the builder switches to a different player instead of dropping to a tighter rung.

**How the numbers were produced.** `python3` and `duckdb` were denied in this runner, so every new number was computed with inline `jq` on JSON, JSONL and CSV files. Labels:

- **[M]** measured this session. Extracts are in `reports/CLA-089_scripts/`.
- **[C]** computed from a formula on measured inputs (state mixture, exact Poisson-binomial, Hedge table).
- **[Q]** quoted from a named report or file.
- **[P]** prior or design choice with no measurement behind it.

The Python prototype in `CLA-089_scripts/cla089_slip_calc.py` **has not been executed** (the runner refuses Python). Its arithmetic mirrors a `jq` program that was executed; the golden values in section 7.4 are from that run and are the acceptance test for the Python file.

All graded Dabble dates through Dec 25 have been inspected by outcome in earlier briefs. They are exposed data. The walk-forward tests in section 5 respect time order, but they are a check against stacking haircuts, not out-of-sample proof of the model. Section 9 gives the forward test.

---

## 0. Findings

1. **Rare events are large when they happen and already inside the market price on average.** On 9,704 Kalshi NBA legs priced at the market mid, YES (More-type) legs in 20+ point blowouts hit 6.6 ± 1.6 points below the mid and legs whose player logged half his projected minutes or less hit 52.9 ± 8.0 points below it. Legs in clean games hit 2.6 ± 0.7 points above the mid. The states sum to +0.4 points: the mid is calibrated because it already carries the rare-event cost (clean-game hit rate 83.9% against 81.6% overall, a 2.3-point gap) [M].
2. **Stacking an explicit haircut on a fresh anchor makes Dabble legs worse, not better.** Chronological walk-forward on 561 anchored Dabble legs (27 test dates, Nov 12–Dec 25): Brier 0.1977 for the plain anchor, 0.1981 with the full haircut table subtracted (+0.0004 ± 0.0011), 0.1989 with a walk-forward league-by-side offset (+0.0012 ± 0.0006). On 9,933 Kalshi NBA test legs a fitted pre-game blowout term changed Brier by +0.00002 ± 0.00004 and its sign flipped across refits (6 positive of 11) [M].
3. **So the haircut table has three legitimate uses, and "subtract it from the sharp anchor" is not one of them.** (a) Converting a clean-game model probability into an unconditional one when a leg has no anchor. (b) Re-mixing an anchored leg when the state probabilities changed after the anchor's timestamp (injury tag, line move, stale quote). (c) Building the joint distribution of the 16 legs, because legs in one game share its blowout, overtime and empty-net state.
4. **NBA haircut sizes [C from M].** For a starter at a clean-game probability of 0.60: More −3.3 points, Less +2.6 points (a credit). For a bench player: More −2.5, Less +1.6. The dominant term is a blowout loss (log-odds shift −1.05 ± 0.15 for starters, minutes ratio 0.88), then early exit (0.86% of starter games, 4.5% of bench games; More pseudo-legs hit 1 of 77 in that state).
5. **NHL: 3.7–4.3% of top-scorer Less legs lose only because of empty-net, six-on-five or overtime stats** (points 4.2%, assists 3.7%, shots over 2.5 4.3%; 21,600 skater-games, 600 games) [M]. On the graded Dabble legs the same count was 8 of 352 Less legs (2.3%) lost and 4 of 93 More legs (4.3%) won through those situations [M].
6. **Overtime and blowout base rates for all six sports are measured and tabulated by spread** (section 2.1). NHL games reach overtime or a shootout 22.8% of the time; NCAAB games with a spread of 3 or less go to overtime 9.5% of the time and those with a spread above 20 end 20+ apart 74.8% of the time; MLB games go to extra innings 8.6% of the time [M].
7. **Stat-recording differences are real but small and symmetric.** Two providers disagreed on NHL shots on goal in 1.19% of 2,184 skater-games (always by one shot), on assists in 0.18%, on goals never. Two captures of the same NBA box differed on rebounds in 0.95% of 840 player-games, assists 0.48%, points and threes never. With the share of legs decided by one unit, a recording difference flips at most 0.3% of NHL shot legs and 0.15% of NBA rebound legs [M, C]. This is a grading-process risk, not a probability haircut.
8. **Shared rare-event states explain only a small part of same-game dependence.** They imply a pair correlation of about ±0.02 for teammates and ±0.006 for NBA opponents. That moves 16-leg survival (5 or fewer misses) by at most 0.3 points and the Hedge table value by −9% to +10% [C]. CLA-055 and CLA-088 measured same-team residual correlations of +0.11 to +0.46, so the calculator keeps a residual game factor on top of the state mixture.
9. **Marginals still dominate.** One point of true probability on all 16 legs moves survival by 2.5–3.3 points and table value by about 24% (CLA-055 [Q]); the whole rare-event dependence structure is worth less than half a point of marginal. The practical value of this model is in items 3(a) and 3(b) and in three structural rules (section 6.4), not in a new correlation number.

**What to build:** the per-leg state model of section 4, the lookup tables of sections 2 and 3, the slip calculator of section 7 and the shadow log of section 8. The anchored-leg default is: no stacked haircut beyond CLA-055's 0.5-point reference-price allowance.

---

## 1. Evidence base

| Source | Used for | Label |
|---|---|---|
| `reports/CLA-088_scripts/legs_u.jsonl` (1,089 unique Dabble legs, 962 graded; 922 NBA and NHL) | Dabble leg outcomes, anchors, walk-forward | M |
| `reports/CLA-058_scripts/pg2.jsonl` (6,667 NBA player-games, 2026-27, with prior-10 minutes, margin, overtime) | NBA rare-event states and their effect on pseudo-legs | M |
| `reports/CLA-053_scripts/nba_panel_box.jsonl` (13,215 Kalshi NBA legs, Dec 3–25, ask, bid, projected and actual minutes, margin, periods) | State residuals against a market price; pre-game blowout test | M |
| `reports/CLA-073_scripts/nba27.jsonl` (344 NBA games with DraftKings spread), `nfl.jsonl` (nflverse games), `reports/CLA-061_scripts/feat.jsonl` (2,233 lined NCAAB games), `reports/CLA-062_scripts/gx.jsonl` (311 NCAAF games), `reports/CLA-063_scripts/games_pp.jsonl` (7,303 MLB games 2023–2025) | Overtime, blowout and extra-inning rates | M |
| `research/nhl/cos050_cos051_2026-12-22/phys/pbp/*.json` (600 NHL games, 2026-09-29 to 2026-12-22) | Empty-net, six-on-five and overtime attribution per skater | M |
| `reports/CLA-088_scripts/t_ev_*.jsonl`, `t_boxnov*.jsonl` (box rows from two providers or two captures) | Stat-recording differences | M |
| CLA-039 report and `CLA-039_scripts/cla039_lookup.json` | First-half exit rates: NBA, NFL, NHL proxy | Q |
| CLA-055, CLA-088, CLA-019 reports; `data/dabble_payouts.json` | Hedge table, void rule, payout law, measured pair correlations, slip-level record | Q |

Extracts written here: `nhl_pg.jsonl` (21,600 skater-game rows with empty-net, overtime and six-on-five splits), `dabble_nba_states.jsonl` (476 graded NBA legs with game state), `dabble_nhl_states.jsonl` (445 graded NHL legs with situation attribution).

**Limits.** `data/odds_api_historical/` is zstd parquet and could not be opened, so no sharp-book closing price enters any test here; the anchor on Dabble legs is Pinnacle or book no-vig where the slip recorded it, else Dabble's own no-vig (CLA-088's ladder). NFL, college and MLB legs are not in the graded leg table, so those sports have measured event frequencies and prior effect sizes. The leg table contains only legs a builder chose. Every state except the pre-game spread is defined by the outcome, and a blowout is partly caused by the same performances a leg is about (section 10).

---

## 2. Rare-event frequencies

### 2.1 Game-level states by sport and closing spread [M]

"Blowout" is a final margin of at least the threshold shown. Spread is the absolute closing spread.

| Sport (sample) | Spread bucket | Games | Overtime | Blowout | Threshold |
|---|---|---:|---:|---:|---|
| **NBA** 2026-27 | 0–3 | 86 | 1.2% | 19.8% | 20+ |
| | 3.5–6 | 103 | 4.9% | 20.4% | |
| | 6.5–9 | 76 | 5.3% | 18.4% | |
| | 9.5–12 | 42 | 7.1% | 16.7% | |
| | 12.5+ | 37 | 5.4% | 24.3% | |
| | **all** | **344** | **4.4%** | **19.8%** (25+: 12.2%) | |
| **NFL** 2017–2025 regular season | 0–3 | 882 | 5.2% | 14.1% | 21+ |
| | 3.5–6.5 | 803 | 6.8% | 13.2% | |
| | 7–10 | 443 | 5.9% | 19.2% | |
| | 10.5+ | 255 | 1.6% | 32.2% | |
| | **all** | **2,383** | **5.5%** | **16.7%** | |
| **NCAAB** 2026-27 | 0–3 | 443 | 9.5% | 9.5% | 20+ |
| | 3.5–7 | 552 | 7.8% | 10.3% | |
| | 7.5–12 | 398 | 5.3% | 18.8% | |
| | 12.5–20 | 347 | 2.9% | 36.9% | |
| | 20.5+ | 493 | 0.4% | 74.8% | |
| | **all** | **2,233** | **5.3%** | **30.0%** | |
| **NCAAF** 2026 | 0–3.5 | 97 | 4.1% | 11.3% | 28+ |
| | 4–10 | 113 | 7.1% | 12.4% | |
| | 10.5–20 | 78 | 3.8% | 23.1% | |
| | 20.5+ | 23 | 0.0% | 43.5% | |
| | **all** | **311** | **4.8%** | **17.0%** | |
| **NHL** 2026-27 | all | 600 | 15.0% overtime + 7.8% shootout | empty-net goal in 32.5% of games; six-on-five goal in 17.0% | |
| **MLB** 2023 / 2024 / 2025 | all | 2,437 / 2,432 / 2,434 | extra innings 8.3% / 8.9% / 8.6% (11+ innings 2.1% / 2.2% / 3.1%) | shortened below 9 innings 0.16% / 0.25% / 0.21% | |

Reading:

- NBA blowout frequency did not rise with the spread in this season's 344 games (16.7–24.3% across buckets, each ±4 to ±7 points). What the spread changes is which side is on the losing end. NBA overtime at 1.2% in the 0–3 bucket is 1 game of 86 and should be read as noise around the 4.4% pooled rate.
- NCAAB is the sport where the pre-game spread moves the state probabilities most: overtime from 9.5% to 0.4% and blowouts from 9.5% to 74.8%.
- NFL overtime is flat at 5–7% until the spread passes 10.

### 2.2 Player-level states

| Event | Rate | Sample | Label |
|---|---:|---|---|
| NBA starter: minutes at or below half of prior-10 mean (played) | 0.86% (12 of 1,389 played; 0.8% of 1,512 listed) | rotation regulars, prior-10 mean 20+ min, 2026-27 | M |
| NBA bench regular: same | 4.3% (30 of 702 listed) | same | M |
| NBA starter enters in first half, never returns | 1.11% (175 of 15,749) | 2025-26 and 2026-27 | Q, CLA-039 |
| NBA bench 18–24 min / 10–18 min: same | 3.6% / 8.5% | | Q, CLA-039 |
| NFL skill regular, weeks 1–16: first-half-only | 2.03% (QB 2.84, RB 2.20, WR 1.83, TE 1.51) | 2023–2025 | Q, CLA-039 |
| NFL skill regular, weeks 17–18 | 6.42% (Week 18 alone 10.7%) | | Q, CLA-039 |
| NHL top-minute skater gone after about one period | about 0.3% (time-on-ice proxy) | 2026-27 | Q, CLA-039 |
| NBA regular newly absent tonight (no game missed before) | 8.1% starters, 5.8% bench | schedule-based; includes absences announced before any lock | M |
| NBA rotation player not on the injury feed an hour before tip, sat out | 1.9% (36 of 1,854) | | Q, CLA-039 |
| Dabble leg rows recorded as void | 3 of 1,425 | all slip sources | M |

The two NBA exit measures agree: 0.86% by the minutes test here against 1.11% by play-by-play in CLA-039. The model uses CLA-039's values because the sample is ten times larger.

### 2.3 NBA minutes and pseudo-leg hit rate by state [M]

Rotation regulars (prior-10 mean of 20+ minutes, 10+ prior games, no game missed). Pseudo-leg: More at `floor(prior-20 mean) + 0.5`, for points (mean 8+), rebounds (3+) and assists (2+). State order when several apply: exit, overtime, blowout win, blowout loss, clean.

| Role | State | Rows | Share of played | Minutes ÷ prior-10 | Points More | Rebounds More | Assists More |
|---|---|---:|---:|---:|---:|---:|---:|
| Starter | Clean | 1,125 | 81.0% | 1.04 | 52.8% (1,043) | 47.2% (1,010) | 49.2% (883) |
| | Blowout win | 102 | 7.3% | 0.89 | 47.4% (95) | 33.7% (89) | 55.1% (78) |
| | Blowout loss | 97 | 7.0% | 0.88 | 25.0% (88) | 23.9% (88) | 28.8% (73) |
| | Overtime | 53 | 3.8% | 1.19 | 55.3% (47) | 54.2% (48) | 55.3% (38) |
| | Exit | 12 | 0.9% | 0.37 | 0 of 9 | 1 of 10 | 0 of 7 |
| Bench | Clean | 499 | 75.5% | 1.04 | 48.5% (392) | 41.3% (317) | 42.7% (246) |
| | Blowout win | 48 | 7.3% | 0.99 | 62.9% (35) | 41.2% (34) | 52.4% (21) |
| | Blowout loss | 57 | 8.6% | 0.98 | 48.8% (41) | 31.7% (41) | 31.3% (32) |
| | Overtime | 27 | 4.1% | 1.11 | 50.0% (20) | 61.5% (13) | 29.4% (17) |
| | Exit | 30 | 4.5% | 0.31 | 0 of 16 | 0 of 18 | 0 of 17 |

Starters lose 11–12% of their minutes in a blowout either way. In a blowout loss their More legs fall to about half the clean hit rate; in a blowout win points and rebounds fall and assists do not. Bench players keep their minutes and gain in blowout wins.

### 2.4 NHL late-game situations [M]

All 21,600 skater-games; "top scorers" are the 5,920 rows of players with 15+ games and 0.6+ points per game over the sample; "shot tier" is the 3,798 rows of players with 2.2+ shots per game. The tiers use the whole sample to define the player and so are descriptive, not as-of.

**Flip rate** = share of skater-games in which the stat cleared the line only because of stats recorded in that situation. It is the probability mass a regulation, goalie-in-net model omits.

| Leg | Tier | Clears line | Empty-net (scoring into it) | Six-on-five (own goalie pulled) | Overtime | Total flip |
|---|---|---:|---:|---:|---:|---:|
| Points over 0.5 | top scorers | 58.6% | 1.28% | 1.91% | 1.03% | 4.2% |
| Assists over 0.5 | top scorers | 42.1% | 1.15% | 1.59% | 0.98% | 3.7% |
| Goals over 0.5 | top scorers | 28.0% | 1.10% | not computed | 0.86% | 2.0% + |
| Shots over 2.5 | shot tier | 49.8% | 2.92% (both pulled-goalie situations) | | 1.40% | 4.3% |
| Shots over 1.5 | shot tier | 74.2% | 2.19% | | 1.26% | 3.5% |
| Points over 0.5 | all skaters | 35.2% | 1.02% | 0.90% | 0.46% | 2.4% |
| Assists over 0.5 | all skaters | 24.5% | 0.78% | 0.69% | 0.40% | 1.9% |
| Shots over 2.5 | all skaters | 21.4% | 1.19% | | 0.58% | 1.8% |

The three situation columns can overlap in one game; the overlap is small and the totals are simple sums.

**State-conditional rates, top scorers.** States are per team-game: overtime or shootout; own team scored into an empty net; opponent scored into an empty net; other regulation.

| State | Share | Points 1+ | Assists 1+ | Goals 1+ | Shots 3+ |
|---|---:|---:|---:|---:|---:|
| Other regulation | 44.8% | 57.0% | 41.3% | 26.7% | 38.2% |
| Own team scored into empty net | 17.0% | 71.9% | 53.2% | 39.1% | 41.8% |
| Opponent scored into empty net | 15.6% | 45.8% | 29.5% | 20.0% | 39.1% |
| Overtime or shootout | 22.6% | 60.5% | 43.9% | 28.0% | 44.6% |
| All | 100% | 58.6% | 42.1% | 28.0% | 40.4% |

### 2.5 Starter-goalie pulls and goalie legs

CLA-039 measured the starter's time on ice on 936 starts from `data/raw/nhl_box` [Q]; this session did not re-derive a pull rate. Goalie-stat legs (saves, goals against) stay excluded until the starter is confirmed (CLA-055 C9), so no haircut row is fitted for them. The skater-side effect of the opposing goalie being pulled for an extra attacker is the empty-net column above.

### 2.6 Stat-recording differences [M]

| Check | Rows | Result |
|---|---:|---|
| Dabble ledger result against its own recorded stat, line and side | 704 | 704 agree (CLA-088 [Q]) |
| Play-by-play recount (this session) against the ledger stat, NHL legs | 445 | 443 agree; 2 differ (0.45%) |
| ESPN box against NHL API box, same skater-game | 2,184 | goals 0 differ; assists 4 (0.18%); shots on goal 26 (1.19%), all by one shot (15 lower on ESPN, 11 higher) |
| Two captures of the same NBA box (grading-time evidence file against the season file) | 840 | points 0; threes 0; rebounds 8 (0.95%); assists 4 (0.48%); steals 2; blocks 1; any stat 15 (1.8%) |

Share of graded Dabble legs whose stat finished within half a unit of the line (so one unit decides it): NHL assists 95% and points 77% (lines of 0.5), NHL shots 49%, NBA threes 56%, NBA rebounds 32%, NBA assists 31%, NBA points 13% [M].

Flip probability from a one-unit recording difference = difference rate × one-unit share × 0.5 for direction [C]:

| Leg type | Flip probability |
|---|---:|
| NHL shots on goal | 0.29% |
| NHL assists | 0.09% |
| NBA rebounds | 0.15% |
| NBA assists | 0.07% |
| NBA points, threes | 0 observed in 840; upper 95% bound 0.02% and 0.10% |

The differences run in both directions, so they do not shift the expected hit probability. They matter for process: grade from the venue's settled result, and do not treat a box read within minutes of the final horn as final for rebounds, assists and NHL shots.

---

## 3. What a rare event does to a leg

### 3.1 Against a market price: 9,704 Kalshi NBA legs [M]

Legs with a projected-minutes value of 20+ and both sides quoted; anchor = (ask + bid) / 2; residual = hit − anchor; standard errors clustered by game. "Exit" = actual minutes at or below half of projected. `mar` in this panel is unsigned, so blowout wins and losses are pooled.

| Side | State | Legs | Games | Mean anchor | Hit | Residual |
|---|---|---:|---:|---:|---:|---:|
| YES | Clean | 2,899 | 73 | 0.812 | 83.9% | +2.6 ± 0.7 |
| YES | Blowout (20+) | 489 | 13 | 0.816 | 75.1% | −6.6 ± 1.6 |
| YES | Exit | 58 | 16 | 0.788 | 25.9% | −52.9 ± 8.0 |
| YES | Overtime | 66 | 2 | 0.803 | 81.8% | +1.6 ± 3.7 |
| YES | **All** | 3,512 | 88 | 0.812 | 81.6% | **+0.4 ± 0.7** |
| NO | Clean | 5,120 | 73 | 0.830 | 82.8% | −0.3 ± 0.6 |
| NO | Blowout (20+) | 834 | 13 | 0.828 | 88.0% | +5.2 ± 1.4 |
| NO | Exit | 118 | 16 | 0.846 | 98.3% | +13.7 ± 1.9 |
| NO | Overtime | 120 | 2 | 0.828 | 80.0% | −2.8 ± 3.4 |
| NO | **All** | 6,192 | 88 | 0.830 | 83.7% | **+0.7 ± 0.6** |

Decomposition of the YES row [C]: clean 82.5% × +2.6, blowout 13.9% × −6.6, exit 1.65% × −52.9, overtime 1.9% × +1.6 gives +2.15 − 0.92 − 0.87 + 0.03 = +0.4. The price is right on average because the overall hit rate (81.6%) sits 2.3 points below the clean-game hit rate (83.9%). That 2.3 points is the explicit rare-event haircut for a YES leg near 0.81, read directly from real legs. The overtime rows rest on two games.

By pre-game spread the residuals show nothing usable: every one of ten side-by-spread cells is within two standard errors of zero (largest: YES legs on 10+ point favourites, +1.9 ± 1.0, 9 games) [M].

### 3.2 On graded Dabble legs [M]

NBA legs joined to the game table (344 of 476; the Nov 18–25 games are not in that table):

| Side | State | Legs | Hit | Minutes ÷ prior-10 |
|---|---|---:|---:|---:|
| Less | Clean | 178 | 56.7% | 1.09 |
| Less | Blowout | 81 | 61.7% | 0.98 |
| Less | Exit | 6 | 6 of 6 | 0.32 |
| Less | Overtime | 3 | 2 of 3 | 1.15 |
| More | Clean | 70 | 68.6% | 1.07 |
| More | Blowout | 4 | 0 of 4 | 0.86 |
| More | Exit | 1 | 0 of 1 | 0.41 |
| More | Overtime | 1 | 1 of 1 | — |

Less legs in blowout or exit games hit 64.4% (56 of 87) against 56.7% clean, +7.7 ± 6.3 points, the same sign and size as the Kalshi NO rows. More legs in those states went 0 for 5.

NHL legs matched to play-by-play (445 of 446):

| Side | Game | Legs | Hit | Anchored legs: anchor → hit | Flipped by empty-net / overtime / six-on-five |
|---|---|---:|---:|---|---|
| Less | Regulation | 282 | 68.1% | 224: 0.712 → 71.9% | 3 / 0 / 2 lost |
| Less | Overtime or shootout | 70 | 74.3% | 58: 0.721 → 75.9% | 0 / 1 / 2 lost |
| More | Regulation | 77 | 67.5% | 65: 0.603 → 66.2% | 1 / 0 / 2 won |
| More | Overtime or shootout | 16 | 62.5% | 15: 0.588 → 60.0% | 0 / 1 / 0 won |

By stat, Less legs lost only through those situations: assists 5 of 129 (3.9%), points 2 of 72 (2.8%), goals 0 of 35, shots 1 of 116 (0.9%). Overtime games did not hurt Less legs in this sample (74.3% against 68.1%): a game that reaches overtime was low-scoring in regulation more often than not, which offsets the extra five minutes. That is why the model conditions on the state jointly with the leg and does not apply an "overtime penalty" by itself.

### 3.3 Fitted state shifts in log-odds [C from M]

`delta_s = logit(hit | state s) − logit(hit | clean)`, for the More side; a Less leg uses `−delta_s`. Standard errors by the delta method, not clustered by game (true uncertainty is roughly 1.5–2 times larger).

**NBA** (section 2.3 rows; "team" states are relative to the leg's own team):

| Cell | Blowout win | Blowout loss | Overtime |
|---|---:|---:|---:|
| Starter, pooled | −0.19 ± 0.13 | **−1.05 ± 0.15** | +0.21 ± 0.18 |
| Starter, points | −0.22 ± 0.21 | −1.21 ± 0.25 | +0.10 ± 0.30 |
| Starter, rebounds | −0.56 ± 0.23 | −1.05 ± 0.26 | +0.28 ± 0.30 |
| Starter, assists | +0.24 ± 0.24 | −0.87 ± 0.27 | +0.24 ± 0.33 |
| Bench, pooled | +0.30 ± 0.22 | −0.29 ± 0.20 | +0.06 ± 0.29 |

Cross-check: the Kalshi YES rows give logit(0.751) − logit(0.839) = −0.55 for pooled blowouts, between the starter win (−0.19) and loss (−1.05) values.

**NHL**, top scorers (section 2.4 rows; baseline is "other regulation"; unclustered standard error about 0.07–0.08):

| Leg | Own team scored into empty net | Opponent scored into empty net | Overtime or shootout |
|---|---:|---:|---:|
| Points 1+ | +0.66 | −0.45 | +0.14 |
| Assists 1+ | +0.48 | −0.52 | +0.11 |
| Goals 1+ | +0.57 | −0.38 | +0.07 |
| Shots 3+ | +0.15 | +0.04 | +0.26 |

The empty-net states are mostly "this team won a close game" and "this team lost a close game", so their shifts mix the situation itself with who was ahead. They are the right quantities for a joint model anchored to a market marginal and the wrong ones for a causal claim.

---

## 4. Per-leg probability model

### 4.1 Formulas

For leg `i` in game `g` with state probabilities `pi_g(s)`, state shifts `delta_i(s)` (zero for the clean state), player exit probability `e_i` and exit outcome `x_i`:

```
p_i(s; theta) = (1 − e_i) · sigmoid(theta + delta_i(s)) + e_i · x_i            # hit probability in state s
p_i(theta)    = Σ_s pi_g(s) · p_i(s; theta)                                     # unconditional

x_i = c_i        for a More leg   (share of exits with the line already cleared; CLA-039 §2.3: points 6–24%)
    = 1 − c_i    for a Less leg
    default c_i = 0 (conservative for More, generous for Less; use the CLA-039 curve when the line ratio is known)
```

`theta` is the leg's clean-game log-odds. It is set in one of two ways.

**Anchored leg (default).** Solve `theta_i` so that the mixture reproduces the anchor at the state probabilities the market had when the anchor was read:

```
solve  Σ_s pi0_g(s) · p_i(s; theta_i | e0_i) = a_i − h_ref          (bisection on theta in [−12, 12], 50 steps)
then   p_i = Σ_s pi1_g(s) · p_i(s; theta_i | e1_i)                  with current state probabilities
haircut_i = a_i − p_i
```

`a_i` is the anchor from CLA-088's ladder (sharp book no-vig, else consensus, else Dabble no-vig). `h_ref = 0.005` is CLA-055's reference-price allowance. When nothing has changed since the anchor was read, `pi1 = pi0`, `e1 = e0` and the haircut is exactly `h_ref`. This is deliberate: section 5 shows that subtracting more is not supported.

**Unanchored leg.** When the only probability is a model's and the model projects a normal-minutes regulation game, set `theta_i = logit(m_i)` and take `p_i = Σ_s pi_g(s) · p_i(s; theta_i)`. The difference `m_i − p_i` is the full table haircut `H` of section 4.3. Unanchored legs remain ineligible for entry under CLA-088's registry; this path exists so they can be scored in shadow on the same scale.

### 4.2 Inputs and exact feature definitions

| Feature | Definition | Source at prediction time |
|---|---|---|
| `sport` | one of nba, nfl, nhl, ncaab, ncaaf, mlb; anything else is rejected | board |
| `spread_abs`, `fav_side` | absolute closing-side spread and which team is favoured, read with the anchor | odds snapshot |
| `pi_g` | state probabilities from section 2.1 by sport and spread bucket; blowout mass split between the two teams by `w_fav` | lookup |
| `w_fav` | share of blowouts won by the favourite: `clip(0.5 + 0.035·spread_abs, 0.5, 0.95)` | P |
| `role` | NBA: starter if started 70%+ of the previous 10 played, else bench. NFL: regular if prior-4 snap share 60%+. NHL: top scorer if 0.6+ points per game over the previous 15+ games | box history |
| `stat_family` | NBA points, rebounds, assists (threes and combos use pooled); NHL points, assists, goals, shots | leg |
| `side_sign` | +1 More, −1 Less; multiplies `delta` | leg |
| `e_i` | exit rate: NBA starter 0.0111, bench by minutes tier 0.019–0.085; NFL by position 0.0151–0.0284 (weeks 17–18: 0.0642); NHL 0.003. Multiplier 1.46 for an NBA starter who missed the previous 1–2 team games | Q, CLA-039 |
| `news_state` | none, questionable, returning, line moved 2+ points since anchor, quote older than 30 min | injury feed, board |

State-probability changes that create a non-trivial haircut on an anchored leg:

| Trigger after the anchor timestamp | Change |
|---|---|
| Spread moved across a bucket edge | `pi1` from the new bucket |
| Player tagged questionable and still listed | void probability 0.175 for NBA (CLA-039: 7 of 40 such players sat) goes to `void_scenarios`; `e1 = 2 · e0` for limited-minutes risk [P]; the leg is ineligible under CLA-055 C9 and this only prices it in shadow |
| NBA starter missed the previous 1–2 team games | `e1 = 1.46 · e0` |
| NFL weeks 17–18 | `e1 = 0.0642` |
| Dabble quote older than 30 minutes and no book anchor | add `h_stale = 0.01` [P] |

### 4.3 Fitted haircut table

`H = p_clean − p_unconditional`, in probability points; negative values are credits. NBA rows are computed exactly from the state mixture with `pi = (clean 0.758, blowout win 0.099, blowout loss 0.099, overtime 0.044)` (a pick'em game), pooled shifts from section 3.3 and `e = 0.0086` for starters, `0.043` for bench [C from M].

| Clean-game probability | NBA starter More | NBA starter Less | NBA bench More | NBA bench Less |
|---:|---:|---:|---:|---:|
| 0.55 | +3.2 | −2.9 | +2.3 | −1.8 |
| 0.60 | +3.3 | −2.6 | +2.5 | −1.6 |
| 0.70 | +3.3 | −2.1 | +3.0 | −1.1 |
| 0.80 | +3.0 | −1.5 | +3.5 | −0.7 |
| 0.90 | +2.3 | −0.8 | +3.9 | −0.3 |

The NBA starter More value at 0.80 (+3.0) is close to the 2.3 points read from real Kalshi legs in section 3.1.

A first-order form reproduces the exact values to within 0.1 point and is what the table generator uses for other cells:

```
H_more ≈ p(1−p) · Σ_s pi(s) · (−delta(s))  +  e · (p − c)
H_less ≈ p(1−p) · Σ_s pi(s) · (+delta(s))  −  e · ((1 − c) − p)
```

Rows by sport. "Basis" says what is measured and what is prior.

| Sport | Leg | Situation | H (points) at p = 0.60 | Basis |
|---|---|---|---:|---|
| NBA | starter More | pick'em | +3.3 | M |
| NBA | starter More, underdog by 10+ (blowout loss 0.16, win 0.04) | | +4.5 | M shifts, P split |
| NBA | starter More, favourite by 10+ (win 0.16, loss 0.04) | | +2.0 | M shifts, P split |
| NBA | starter Less | pick'em | −2.6 | M |
| NBA | bench More / Less | pick'em | +2.5 / −1.6 | M |
| NHL | top-scorer Less: points / assists / shots 2.5 / goals | any | +4.2 / +3.7 / +4.3 / +2.0 | M flip rates; applies to a regulation, goalie-in-net model |
| NHL | top-scorer More: same legs | any | −4.2 / −3.7 / −4.3 / −2.0 | M |
| NHL | other skaters Less: points / assists / shots 2.5 | any | +2.4 / +1.9 / +1.8 | M |
| NFL | skill regular More, weeks 1–16 | any | +0.6 | Q exit 2.03%; overtime 5.5% M; overtime shift +0.25 P; blowout shift 0 P; cleared share c = 0.15 P |
| NFL | skill regular More, weeks 17–18 | any | +2.6 | Q exit 6.42% |
| NFL | skill regular Less, weeks 1–16 | any | −0.2 | same |
| NCAAB | starter More | spread 0–3 | +1.6 | M frequencies; NBA shifts and exit rate as prior |
| NCAAB | starter More, favourite | spread 12.5–20 | +2.6 | same |
| NCAAB | starter More, underdog | spread 12.5–20 | **+9.5** | same |
| NCAAF | skill regular More | any | +0.6 | NFL row as prior; overtime 4.8% M |
| MLB | batter More (hits, total bases) | any | −0.4 | extra innings 8.6% M; shift +0.20 P |
| MLB | batter Less | any | +0.4 | same |
| MLB | pitcher legs | any | 0 | extra innings do not extend a start; early-hook risk is CLA-031's subject |

Rows marked P are placeholders until the shadow log supplies leg outcomes for those sports. The NCAAB underdog row is the largest number in the table and rests on NBA shifts; it is a reason to avoid starter More legs on double-digit college underdogs, not a calibrated price.

---

## 5. Walk-forward backtests

### 5.1 Anchored Dabble legs [M]

Population: graded NBA and NHL legs with an anchor. For each test date, anything fitted uses earlier dates only; testing starts once 80 anchored legs exist. 561 test legs on 27 dates, Nov 12–Dec 25.

| Model | Mean probability | Hit rate | Brier | Brier − anchor (date-clustered SE) |
|---|---:|---:|---:|---:|
| M0: anchor | 0.676 | 69.9% | **0.1977** | — |
| M1: anchor + walk-forward league-by-side offset (shrunk mean residual, prior weight 50) | 0.685 | 69.9% | 0.1989 | +0.0012 ± 0.0006 |
| M2: anchor − full section 4.3 table (NHL Less −4.2/−3.7/−4.3/−2.0, NHL More +3.0, NBA More −3.0, NBA Less +2.0) | 0.665 | 69.9% | 0.1981 | +0.0004 ± 0.0011 |

Calibration of the anchor by band:

| Anchor band | Legs | Mean anchor | Hit | M2 mean |
|---|---:|---:|---:|---:|
| below 0.55 | 82 | 0.514 | 57.3% | 0.505 |
| 0.55–0.65 | 193 | 0.599 | 63.2% | 0.596 |
| 0.65–0.75 | 115 | 0.684 | 68.7% | 0.670 |
| 0.75+ | 171 | 0.835 | 84.2% | 0.817 |

By cell (hit against anchor): NBA Less 70.8% against 0.675 (168); NBA More 61.8% against 0.575 (68); NHL Less 72.6% against 0.724 (252); NHL More 65.8% against 0.604 (73).

Reading: legs hit 2.3 points above the anchor overall (about 1.2 standard errors). Subtracting the table moves the forecast further from the outcome in all four bands. The table's NHL Less haircut is the clearest double count: those legs hit 72.6% against an anchor of 72.4% and a haircut forecast of 68.7%.

### 5.2 Pre-game blowout term on Kalshi NBA legs [M]

11,709 legs with a production blowout probability `bp`; test on dates 5–15 (9,933 legs, 11 dates). Model: `logit(p) = logit(mid) + w · (bp − 0.27) · sign`, sign −1 for YES and +1 for NO, `w` refit on all earlier dates.

| | Value |
|---|---:|
| Hit rate / mean mid | 82.07% / 82.06% |
| Brier, mid | 0.1372 |
| Brier, fitted blowout term | 0.1372 (difference +0.00002 ± 0.00004) |
| Brier, fixed `w = 1.5` | 0.1373 |
| Fitted `w` across 11 refits | −0.63 to +0.64; positive in 6 |

The market mid already prices pre-game blowout risk. A blowout veto or haircut on a priced NBA leg has no support here.

### 5.3 What the backtests do and do not establish

They establish that (i) the anchor is calibrated on these legs at the 2-point level, (ii) a rare-event haircut subtracted from it does not improve Brier, and (iii) realized states move leg outcomes by the amounts in section 3. They do not test the state mixture as a joint model: that needs slips or same-game pairs in numbers this leg table does not have (section 9, endpoints E3 and E4).

---

## 6. Within-slip dependence

### 6.1 State mixture

Legs in different games are independent given their marginals (CLA-055 measured −0.019 ± 0.021 across games [Q]). Legs in one game share its state:

```
block_g(k)  = Σ_s pi_g(s) · PoissonBinomial_k( { p_i(s) : i in g } )        k = misses among the legs of game g
slip(k)     = convolution over games of block_g
```

For teammates the blowout-win and blowout-loss states coincide; for opponents they are swapped. NHL uses the four states of section 2.4 the same way.

### 6.2 What the states imply [C]

Eight games with two legs each, all legs at the same marginal `p`. `phi` is the pair correlation of hit indicators implied by the shared state. `G` is the Hedge table value per $1 at the standard table (10,000 / 250 / 20 / 8 / 3 / 1 / 0.5).

| p | Pair structure | phi | P(0 misses) | S5 = P(≤5 misses) | G | G against independent |
|---:|---|---:|---:|---:|---:|---:|
| 0.563 | independent | 0 | 0.010% | 22.81% | 2.11 | — |
| | NBA teammates, More + More | +0.024 | 0.012% | 23.11% | 2.33 | +10% |
| | NBA teammates, Less + Less | +0.020 | 0.012% | 23.07% | 2.30 | +9% |
| | NBA teammates, More + Less | −0.022 | 0.009% | 22.53% | 1.93 | −9% |
| | NBA opponents, More + More | +0.007 | 0.011% | 22.90% | 2.17 | +3% |
| | NBA opponents, More + Less | −0.007 | 0.010% | 22.73% | 2.06 | −3% |
| 0.632 | independent | 0 | 0.065% | 42.96% | 9.78 | — |
| | NBA teammates, More + More | +0.025 | 0.073% | 43.10% | 10.74 | +10% |
| | NBA teammates, More + Less | −0.021 | 0.059% | 42.84% | 9.06 | −7% |
| | NHL teammates, Less + Less | +0.024 | 0.072% | 43.09% | 10.68 | +9% |
| | NHL teammates, More + Less | −0.023 | 0.058% | 42.83% | 8.99 | −8% |
| | NHL opponents, Less + Less | −0.021 | 0.059% | 42.84% | 9.04 | −8% |
| 0.70 | independent | 0 | 0.332% | 65.98% | 42.47 | — |
| | NBA teammates, More + More | +0.025 | 0.362% | 65.84% | 45.79 | +8% |
| | NBA teammates, More + Less | −0.019 | 0.311% | 66.08% | 40.13 | −6% |
| 0.80 | independent | 0 | 2.815% | 91.83% | 316.6 | — |
| | NBA teammates, More + More | +0.022 | 2.943% | 91.59% | 329.9 | +4% |
| | NBA teammates, More + Less | −0.015 | 2.734% | 91.99% | 308.2 | −3% |

The independent rows reproduce CLA-055 §2.1 and §4.2 (22.8%, 43.0%, 66.0%; G 2.11, 9.8, 42.5).

### 6.3 Residual game factor

The shared states imply `phi` near ±0.02. Measured residual correlations on delivered slips are several times larger: NBA same-team same-side +0.11 and NHL +0.19 (CLA-088 [Q]); NHL same-team Less + Less +0.46 ± 0.15 and NHL opponents Less + Less +0.22 ± 0.13 (CLA-055 [Q]). Two consequences:

- Rare events explain roughly a tenth to a fifth of same-game dependence. The rest is ordinary shared scoring (one goal credits a scorer and two assists; a high-total night beats every Less).
- For NHL opponents the empty-net state alone implies a **negative** Less + Less correlation (−0.021), while the measured value is positive. The state mixture must not be used as the only dependence term.

The calculator therefore nests CLA-055's game-factor Gaussian copula inside each state:

```
p_i(s, z) = (1 − e_i) · Phi( (PhiInv(sigmoid(theta_i + delta_i(s))) − sign_i·sqrt(rho_g)·z) / sqrt(1 − rho_g) ) + e_i·x_i
block_g(k) = Σ_s pi_g(s) · ∫ PoissonBinomial_k({p_i(s, z)}) · phi(z) dz           (41 nodes on [−6, 6])
```

with `rho_g` taken from CLA-055 §4.3 less the part the states already supply (subtract 0.03 latent from same-team same-direction cells, add 0.03 to opposed cells [P]), and scored at the band low, design and band high as in CLA-055 §6.2.

### 6.4 Structural rules that follow

1. **No two starter More legs on the same underdog team when the spread is 7 or more** (NBA, NCAAB). Both carry the blowout-loss shift of −1.05 in the same state.
2. **A More leg and a Less leg on teammates is the one same-game structure the states penalize on every metric at every price** (−3% to −9% of table value). This agrees with CLA-055's C3.
3. **Less legs are the natural rare-event hedge.** Exit and blowout both help them (Kalshi NO +13.7 and +5.2 points in those states). A slip that is mostly Less is short overtime and long blowouts; a slip that is mostly starter More is the reverse. CLA-055's C6 (at most 12 of 16 on one side) already bounds this.

---

## 7. Slip-level probability calculator

### 7.1 Pipeline

```
input : 16 legs (assert), each with sport, game_id, team, side, stat_family, role, anchor a (or model m),
        anchor_ts, spread at anchor_ts and now, news_state; Hedge table; app all-hit total if quoted
step 1: reject any leg whose sport is not in {nba, nfl, nhl, ncaab, ncaaf, mlb}
step 2: pi0_g, pi1_g  <- state lookup (section 2.1) at anchor time and now; split blowout mass by w_fav
step 3: delta_i, e0_i, e1_i, x_i <- section 3.3, 4.2
step 4: theta_i <- bisection so the pi0 mixture equals a_i − h_ref   (or logit(m_i) if unanchored)
step 5: p_i(s)  <- state probabilities under e1;  p_i <- pi1 mixture;  haircut_i <- a_i − p_i
step 6: block pmf per game (state mixture, residual copula factor at rho low / design / high)
step 7: convolve blocks -> miss pmf;  report P0, S3, S5, S6, expected hits, table value, EV at the quoted total,
        each at the worst of the three rho settings, plus the independent Poisson-binomial for comparison
step 8: void scenario: for each leg with e1_i or late-scratch probability above 2%, recompute on the 15-pick table
output: shadow record (section 8)
```

Dollar outputs: for a stake of `$X`, expected return = `$X · EV`, and P(return ≥ `$X`) = MB from CLA-055 §2 under the regime set by CLA-019 ticket T01. Example at the standard table: a $2.00 entry on the golden slip below has table value 14.49 × $2.00 = $28.98 before any shield scaling; the scale factor `s` from the app total multiplies that and is not known until the betslip is read.

### 7.2 Prototype

`reports/CLA-089_scripts/cla089_slip_calc.py` (standard library only; not executed in this runner). Functions: `state_probs`, `leg_params`, `solve_theta`, `leg_state_probs`, `block_pmf`, `slip_pmf`, `metrics`, `score_slip`, `selftest`. It raises on any slip that is not exactly 16 legs or that contains a sport outside the six.

### 7.3 Reference implementation that was run

The `jq` program in `CLA-089_scripts/README.md` (section "Slip calculator") implements steps 4–7 without the residual factor. It produced every row of section 6.2 and the golden slip.

### 7.4 Golden slip (acceptance test for the Python file) [C]

Eight games, two legs each. NBA states `(0.758, 0.099, 0.099, 0.044)` = clean, home blowout win, away blowout win, overtime; NBA More shifts for a home player `(0, −0.1923, −1.0532, +0.205)`, for an away player `(0, −1.0532, −0.1923, +0.205)`; `e = 0.0086`. NHL states `(0.448, 0.17, 0.156, 0.226)` = other regulation, home scored into empty net, away scored into empty net, overtime; NHL More shifts home `(0, +0.658, −0.45, +0.144)`, away `(0, −0.45, +0.658, +0.144)`; `e = 0.003`. Less legs negate the shifts and use `x = 1`; More legs use `x = 0`. No residual factor, `h_ref = 0`.

| Game | Leg 1 | Leg 2 |
|---|---|---|
| NBA 1 | home Less 0.62 | home Less 0.58 |
| NBA 2 | home More 0.60 | away Less 0.66 |
| NBA 3 | home Less 0.71 | away Less 0.64 |
| NBA 4 | home More 0.57 | home More 0.61 |
| NHL 5 | home Less 0.72 | home Less 0.68 |
| NHL 6 | home Less 0.70 | away Less 0.66 |
| NHL 7 | home More 0.60 | home Less 0.74 |
| NHL 8 | away Less 0.63 | away Less 0.69 |

| Output | State mixture | Independent |
|---|---:|---:|
| Expected misses | 5.590 | 5.590 |
| P(0 misses) | 0.001012 | 0.000982 |
| S3 = P(≤3 misses) | 0.1343 | 0.1335 |
| S5 = P(≤5 misses) | 0.4919 | 0.4918 |
| S6 = P(≤6 misses) | 0.6904 | 0.6909 |
| Table value G per $1 | 14.4914 | 14.1510 |

Miss pmf, state mixture, k = 0..16: 0.001012, 0.008745, 0.035408, 0.089124, 0.156056, 0.201533, 0.198528, 0.152151, 0.091669, 0.043555, 0.016263, 0.004721, 0.001045, 0.000170, 0.000019, 0.000001, 0.000000.

Intermediate check for the first leg (NBA home Less 0.62): `theta = 0.3774`; state hit probabilities `(0.5968, 0.6418, 0.8087, 0.5469)`.

Second acceptance test: with one state per game and `rho_g > 0` the Python file must reproduce CLA-055 §4.2 (for example 8 × 2 same direction at latent 0.10 and p = 0.563: S5 23.6%, G 2.75).

---

## 8. Shadow output

One JSON line per scored slip, appended to `research/dabble_tracking/shadow/cla089_slip_scores.jsonl` (new file; nothing reads it in production).

```
{
  "schema": "cla089.slip.v1",
  "slip_id": "...", "built_at": "ISO-8601 UTC", "scored_at": "ISO-8601 UTC",
  "n_legs": 16,                                   # hard assertion
  "stake_usd": 2.00,
  "param_hash": "sha256 of the lookup tables",    # frozen before the first shadow date
  "legs": [{
      "leg_id": "...", "sport": "nba", "game_id": "...", "team": "...", "player": "...",
      "stat": "rebounds", "stat_family": "rebounds", "line": 7.5, "side": "less", "role": "starter",
      "anchor": 0.612, "anchor_src": "pinnacle|book_consensus|dabble_novig|model", "anchor_ts": "...",
      "spread_abs_anchor": 6.5, "spread_abs_now": 8.0, "fav_side": "home|away",
      "news_state": "none|questionable|returning|line_moved|quote_old",
      "e0": 0.0111, "e1": 0.0111, "x": 1.0,
      "delta": [0, 0.19, 1.05, -0.21], "pi0": [0.76, 0.14, 0.06, 0.04], "pi1": [0.78, 0.13, 0.05, 0.04],
      "theta": 0.41, "p_state": [0.60, 0.64, 0.81, 0.55],
      "p_final": 0.607, "haircut": 0.005, "haircut_parts": {"ref": 0.005, "remix": 0.0, "stale": 0.0},
      "table_H": -0.026,                          # full clean-to-unconditional value, information only
      "start_utc": "..."
  }],
  "games": [{"game_id": "...", "sport": "nba", "n_legs": 2, "rho_low": -0.2, "rho_design": -0.05, "rho_high": 0.05}],
  "miss_pmf": {"mixture_design": [...17 values...], "mixture_worst": [...], "independent": [...]},
  "metrics": {"exp_hits": 10.41, "P0": 0.0010, "S3": 0.134, "S5": 0.492, "S6": 0.690, "table_value": 14.49},
  "app_all_hit_x": null, "ev_h_prop": null, "ev_h_top": null, "mb_usd_prob": null,
  "void_scenarios": [{"leg_id": "...", "p_void": 0.019, "table_value_15": 9.8}],
  "decision": "SHADOW_ONLY", "reason": "..."
}
```

Grading record, appended two days after the slate from the venue's settled results: `slip_id`, per-leg `hit`, `actual`, realized `state` (clean, blowout win, blowout loss, overtime, exit, and for NHL the empty-net state), `void`, `box_source`, `box_read_at`, and `stat_recheck` (true when a second read of the box differs from the first).

---

## 9. Validation plan and promotion criteria

Protocol as CLA-019 §7.1 and CLA-055 §8.3: parameters frozen and hashed before the first date, first pre-game row only, chronological scoring, event-clustered intervals, grading two days after. Paper only.

| ID | Endpoint | Population | Pass | Sample |
|---|---|---|---|---|
| E1 | Leg calibration of `p_final` | all shadow legs with an anchor | mean(hit − p_final) within ±2 points; reliability slope 0.9–1.1; Brier no worse than the anchor's (one-sided 95% bound on the difference below +0.001) | 3,000 legs |
| E2 | Re-mix value | legs with a non-zero `remix` part | Brier of `p_final` below Brier of the raw anchor on these legs, one-sided 95% | 300 such legs; if fewer than 300 in eight weeks, report and keep in shadow |
| E3 | State frequencies | all shadow games | realized blowout, overtime and empty-net shares inside the binomial 95% band of `pi1`, by sport and spread bucket | 400 games per sport |
| E4 | State shifts | legs by realized state | each fitted `delta` within 2 standard errors of the table value; table then refit on shadow data | 150 legs per state cell |
| E5 | Joint forecast | same-game pairs on the board (not only selected legs) | log score of pair outcomes under mixture-plus-residual better than independent, by cell | 6,400 pairs per cell (CLA-055 E3) |
| E6 | Slip forecast | daily shadow slips | log score of the miss count under `mixture_worst` no worse than independent; observed S5 and S6 inside the forecast band | monitoring; 60 slips minimum before any statement |
| E7 | Unanchored path | legs with model only | mean(hit − p_final) within ±3 points after the table haircut | 600 legs; gates CLA-088's registry, not entry |
| E8 | Recording differences | every graded leg | `stat_recheck` rate by stat reported; any venue settlement that disagrees with both box reads is logged with evidence | all legs |

Promotion ladder:

1. **Shadow → calculator of record for slip probability** when E1, E3 and E6 pass. The calculator then replaces the independent Poisson-binomial in the builder's report. It still does not change which legs are picked.
2. **Calculator → selection input** (the three rules of section 6.4 as hard constraints, `p_final` as the ranking probability) when E4 and E5 also pass.
3. **Non-zero stacked haircut on fresh anchored legs** only if E1 shows mean(hit − anchor) below −2 points with a one-sided 95% bound below zero in a named sport-by-side cell. Today's evidence points the other way.
4. **Demotion:** any four-week window in which Brier(`p_final`) exceeds Brier(anchor) by more than 0.002 returns the calculator to shadow.

Slip outcomes cannot certify the model: separating two survival rates a few points apart takes on the order of a thousand slips (CLA-055 §8.3). Certification rests on legs, pairs and state frequencies.

---

## 10. What is not established

- **Causality of the blowout shifts.** A starter's poor night helps cause a blowout loss. The −1.05 shift is the right number for a joint model tied to a market marginal; it overstates what a pre-game benching forecast could capture. Section 5.2 is the evidence that the pre-game part is already priced.
- **NFL, NCAAB, NCAAF and MLB effect sizes.** Frequencies are measured; shifts are priors (NBA values for college basketball, +0.25 for football overtime, +0.20 for extra innings).
- **The favourite's share of blowouts (`w_fav`)** is a formula, not a fit.
- **NBA overtime shifts** rest on 53 starter rows and, on real legs, two games.
- **NHL tiers** are defined on the full sample. An as-of tier would move the flip rates slightly.
- **Six-on-five flips for goals legs** were not computed.
- **No sharp-book closing price was readable**, so "anchor" in section 5.1 is mostly Dabble's own no-vig. CLA-088 found Dabble and the books within 0.65 points on the 143 legs where both exist.
- **Standard errors** are clustered by game or date where stated and unclustered elsewhere; no bootstrap was run.
- **The Python prototype is untested.** Run `python3 cla089_slip_calc.py --selftest` first and expect `PASS`.
- **Void handling by the app for shielded slips** remains unknown (CLA-055 §2.2).

---

## 11. Tickets

| ID | Pri | Owner | Work | Done when |
|---|---|---|---|---|
| T1 | P0 | OpenCode | Run `cla089_slip_calc.py --selftest`; fix until it reproduces section 7.4 and CLA-055 §4.2 | `PASS` on both golden sets; property test: one state and zero residual equals Poisson-binomial to 1e-9 |
| T2 | P1 | OpenCode | Shadow writer: score every built Dabble slip, append the section 8 record; no change to selection | Records present for seven consecutive slates; `n_legs == 16` on all |
| T3 | P1 | Freebuff | State lookup refresh from box scores weekly; add 2025-26 NBA and NHL seasons; fit `w_fav` | Section 2.1 table regenerated with at least 1,500 NBA games |
| T4 | P1 | Freebuff | Leg outcomes for NFL, NCAAB, NCAAF and MLB from the CoS-038 panel (24,721 graded legs, not readable here) joined to game state | Section 4.3 prior rows replaced by measured rows or kept with a stated reason |
| T5 | P1 | OpenCode | Grading sidecar: second box read 24 hours later, `stat_recheck` flag, venue-settlement comparison | E8 reportable |
| T6 | P2 | Freebuff | Pre-registration and scoring of E1–E7 | Verdicts with clustered intervals |
| T7 | P2 | Dabble Picks | Add the three section 6.4 rules to the builder as logged warnings (not blocks) until E4 and E5 pass | Warnings visible in the build report |

## Appendix A. Files written

- `research/claude_architect/reports/cla-089_dabble_rare_event_and_tail_leg_probability_model_for_16_leg.md` (this report)
- `research/claude_architect/reports/CLA-089_scripts/README.md` (files, fields, programs)
- `research/claude_architect/reports/CLA-089_scripts/cla089_slip_calc.py` (prototype, not executed)
- `research/claude_architect/reports/CLA-089_scripts/nhl_pg.jsonl`, `dabble_nba_states.jsonl`, `dabble_nhl_states.jsonl` (extracts)
