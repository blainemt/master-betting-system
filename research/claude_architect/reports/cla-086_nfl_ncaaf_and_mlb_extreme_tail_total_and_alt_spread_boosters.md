# CLA-086 — NFL, NCAAF and MLB Extreme Tail-Total and Alt-Spread Boosters: Weather, Pace, Park and Bullpen Filters

**Author:** Claude Architect (Worker 2) · **Date:** 2026-12-26 (PT) · **Status:** research / spec / prototype only. No production code, database, RFQ, order, daemon or git action was taken.

**Evidence tags.** [M] measured in this run from files on disk · [R] taken from a repo document · [H] design choice or hypothesis, not measured · [U] unverified.

**Runner note.** `python3` and DuckDB were refused in this runner, so every number comes from single-line `jq` programs over JSON/CSV extracts. The Odds API parquet (alt-line prices) could not be read. The Python prototype in §11 is written but **has not been executed**. Extracts and the exact programs are in `research/claude_architect/reports/CLA-086_scripts/` (Appendix A).

---

## 0. Read this first

1. **The two rungs named in the brief are not boosters as absolute numbers. They become boosters only when restated relative to the sharp closing line.** [M]

   | Named leg | Hit rate, all games | Where it reaches about 95% | Where it fails |
   |---|---|---|---|
   | NFL NO Over 60.5 | 87.2% (1999–2019), 85.0% (2020–2026) | Closing total under 38: 94.7% / 95.1% | Total 48–50.5: 78–81%. Total 54+: 56–61% |
   | NFL NO favourite wins by 24.5+ | 90.8% / 92.1% | Spread 0–3: 94.7% / 95.6% | Spread 7.5–10: 87–89%. Spread 10.5–14: 77–82% |
   | NCAAF NO Over 60.5 (2026) | 70.4% | Nowhere. Total under 45: 87.7% (n = 57) | Total 58+: 34.9% |
   | NCAAF NO favourite by 24.5+ (2026) | 82.6% | Nowhere. Spread 0–14: 88–90% | Spread 14.5–21: 61%. 21.5+: 45% |
   | MLB NO Over 13.5 (2021–2025) | 85.5% | Nowhere. Total 7 or less: 92.2% | Total 9.5–10: 79.8%. Total 10.5+: 69.3%. Coors Field: 65.5% |

2. **Line-relative rungs are stable and well calibrated out of sample.** Expanding-window walk-forward, predictions from earlier seasons only [M]:

   | Sport (test span) | Legs / games | 90–95% bin: predicted → realized | 95–98% bin | 98%+ bin | Brier, table vs constant |
   |---|---|---|---|---|---|
   | NFL (2010–2026) | 68,865 / 4,591 | 93.05 → 93.46 (+0.41 ± 0.18) | 96.46 → 96.67 (+0.21 ± 0.13) | 98.66 → 98.38 (−0.28 ± 0.16) | 0.05362 vs 0.05483 |
   | MLB (2022–Aug 2025) | 155,970 / 8,665 | 92.61 → 92.73 (+0.12 ± 0.18) | 95.90 → 95.95 (+0.05 ± 0.17) | none in the tested rung set | 0.08740 vs 0.08997 |
   | NCAAF (Nov 15–Dec 26 2026) | 1,903 / 173 | all legs: own table 91.96 → 94.06 (+2.10 ± 0.78); NFL table 95.17 → 94.06 | | | 0.05624 own vs 0.05563 NFL table |

   Errors are game-clustered standard errors in points. The NFL 98%+ bin ran slightly under, so the engine caps every reported probability at 98.0%.

3. **The sharp total and spread do almost all of the filtering. Weather, pace, park, bullpen and starter filters add little once the rung is line-relative.** What survived, and what did not [M]:

   | Filter | Finding | Status |
   |---|---|---|
   | NFL wind 15+ mph (observed) | Floors lose: YES Over total−14 hit 83.6% vs a 86.4% prediction out of sample (n = 359); total−21 95.0% vs 95.7%. Ceilings gain: NO Over total+21 95.8% vs 92.6%; total+24 97.5% vs 94.8% | ENFORCE as a floor block. Ceilings: preference only; the probability is not raised |
   | NFL indoor | Ceilings 0.5–1.0 point lower than the table (NO Over +24: 94.2% vs 94.9%, n = 1,268), floors 1.2–1.5 higher | SHADOW |
   | NFL 25–39°F | NO Over +21: 90.9% (1999–2019) and 91.5% (2020–2026) vs about 93–94% in milder outdoor games; z ≈ 2.1, one of several cuts | SHADOW-DEMOTE |
   | NFL backup quarterback | No stable effect on line-relative rungs. With any non-primary starter NO Over +21 hit 93.9% vs 92.4% in 1999–2019 and 91.9% vs 93.3% in 2020–2026: the sign flips | No veto once the starter is confirmed and the anchor is fresh. Uncertain status = not emitted |
   | NFL play volume | Fast pairs (3+ plays over the prior-season mean) had more ceiling busts in 2021–23 (11.4% vs 6.3%) but not in 2024–26 (7.8% vs 7.0%) | SHADOW |
   | NFL rest, division game, scoring form vs the line | Nothing in either period | NOT SUPPORTED |
   | MLB closing-total band | The offset needed for a 95% hit rate rises from +8 runs at a total of 7 or less to +10 at 10.5 and above; on the lower bound it rises from +9 to beyond +11 | ENFORCE: banded tables |
   | MLB Coors Field | Floors fail: YES Over total−6 85.8% vs 95.0% elsewhere. Line-relative ceilings 92.4% vs 94.7% at +8 | ENFORCE: no floors, one band wider on ceilings |
   | MLB wind out 10+ mph | NO Over total+7: 90.9% in both splits vs about 93.1% otherwise (z ≈ 1.9); at +8 the gap is 1.1 points (z ≈ 1.1) | SHADOW-DEMOTE |
   | MLB bullpen (extra innings yesterday, team-level proxy) | Ceiling −0.9 point (not significant). Floor YES Over total−6: 96.7% vs 94.5% (z ≈ 2.6, same sign in both splits) | SHADOW |
   | MLB thin starter, roof, day or night, temperature (line-relative) | No stable effect | NOT SUPPORTED / log only |

4. **Same-game tail legs are not independent in MLB.** 42.8% of NO Over total+8 busts were also blowouts of 7+ (favourite) or 6+ (underdog); joint busts ran 2.6–2.9 times the independent rate. In the NFL a total ceiling and a favourite-margin ceiling bust together 1.2–1.4 times as often as chance. One booster per game, and never on a game that already has a leg on the ticket (§6).

5. **No price check was possible.** No pre-game Kalshi ask history for these rungs is readable here, and the Odds API parquet could not be opened. CLA-073 found nine of ten Dec 26 asks sitting above the line-matched hit rate. Treat every class below as a payout lever with a measured bust cost, not as edge.

6. **Deliverables.** Rung tables with lower bounds (§3–§5), independence evidence (§6), filter specification with exact features, gates, tiers and a veto register (§7), exposure caps in dollars (§8), a cross-sport candidate record and shadow schema that extend the NHL NO Over 9.5 record (§9), promotion and kill rules with pass probabilities (§10), a prototype (§11), notes for the BP-88 builder (§12) and follow-up jobs (§13).

---

## 1. Scope and standing rules

- Sports: NFL, NCAAF and MLB only (three of the six core sports). No soccer, tennis, UFC or any other sport appears in this engine.
- Kalshi: every parlay keeps Protected Picks on. `*PROT` stays mandatory on every YES player prop. This engine emits game-level legs only (totals, spreads, win margins), for which no `*PROT` series exists; they ride inside a protected ticket and never replace a `*PROT` prop.
- Dabble: a slip is always exactly 16 legs. A booster used there replaces a weaker leg; it never becomes a 17th.
- Capped rung: when a game's booster is at its exposure cap, not listed, or priced outside its ask band, the engine moves to a **different game**. It never drops to a tighter rung on the same game. (For player-prop ceilings the same rule reads "switch to a different player".)
- Ranking puts true hit probability and calibration ahead of quote EV.
- Stakes and caps are in dollars.
- Research only. No bet, RFQ, database, daemon, commit or push.

Kalshi series in scope [R: `research/discovery/all_sport_booster_universe.md`]: `KXNFLTOTAL`, `KXNFLSPREAD`, `KXNFLWINMARGIN`, `KXNFLTEAMTOTAL`, `KXNCAAFTOTAL`, `KXNCAAFSPREAD`. Spread and win-margin series are NO-side boosters; totals allow both sides. No MLB game series is listed in the off-season; the MLB series names for 2027 are unknown [U] and the class tables are keyed by family, not ticker.

---

## 2. Data, leak control and method

### 2.1 Sources [M]

| Sport | File | Coverage | Used for |
|---|---|---|---|
| NFL | `data/raw/nfl_games.csv` (nflverse) | 7,504 games with a closing spread and total, 1999 to Dec 25 2026; roof, game-time temperature and wind, rest days, starting-QB ids | Rungs, weather, QB, rest |
| NFL | `CLA-066_scripts/pg.jsonl` | Player-game volume 2020–2026, aggregated here to 3,842 team-games of plays (pass attempts + sacks + rushes) | Play-volume feature |
| NCAAF | `CLA-062_scripts/gx.jsonl`, `pp.jsonl` | 311 completed 2026 games (Oct 27–Dec 26) with an ESPN/DraftKings close; 622 team-game play counts | Rungs, play volume |
| MLB | `CLA-046_scripts/sbr_clean.jsonl` | 10,453 games, 2021 to Aug 16 2025, retail-consensus close, in-game "closes" already removed | Rungs, bands, run lines |
| MLB | `CLA-032_scripts/games_wx.jsonl`, `bpen_proxy.jsonl`; `CLA-063_scripts/games_pp.jsonl`, `starts_2024_2025.json` | 2023–Aug 2025: weather string, venue, innings, probable pitchers, starter history, team innings over the prior three days. 6,352 games survive the join to the clean closes | Park, wind, temperature, bullpen proxy, starter experience |

### 2.2 Leak control

- Every rung is defined against the **closing** main line. The live engine will read a line at T−90 or later, so the anchor in the backtest is at least as informed as the one used live; a late line move after the read is the freshness gate's job (§7.2).
- Team features use strictly earlier games of the same season: scoring form and play volume need 3 prior games per team (2 in NCAAF); the quarterback flag compares the listed starter with the team's most frequent starter in its earlier games.
- Probability tables in the walk-forward use earlier seasons only (NFL, MLB) or earlier dates only (NCAAF, after the first 100 games).
- **Weather is observed, not forecast**, in both the NFL and MLB files. Weather results are therefore upper bounds on what a forecast-based rule can deliver. CLA-026 found that a forecast of 15+ mph fires on about 4% of outdoor NFL games against about 11% for observed wind [R].
- MLB starter fields are the schedule's probable pitchers. Whether each probable actually started was not checked.

### 2.3 Data defects found [M]

- **nflverse wind and temperature are missing for most recent outdoor games:** 91 of 198 in 2022, 41 of 199 in 2023 and 117 of 161 in 2026. A live rule cannot read weather from this file; it needs the forecast feed. In the tables below such games sit in the "under 10 mph or missing" bucket.
- MLB lines end Aug 16 2025; September is absent from the 2025 sample.
- NCAAF weather is present for 20 of 336 games, so no college weather test was possible.
- ESPN's bowl "close" for JMU–Pitt (Dec 26) reads Pitt +11.5 against an open of +2.5. That may be the in-game contamination CLA-062 reported for other bowls; it was not checked against a second book. Bowl rows keep the ESPN value here; the college tables are dominated by the 278 regular-season games.

### 2.4 Rung and class definitions

For a Kalshi-style half-point rung `R` and anchor total `T`, favourite spread `S` (positive number):

| Family | Leg | Hits when | Offset `k` |
|---|---|---|---|
| `TC` total ceiling | NO Over `R` | final total ≤ floor(R) | floor(R) − T |
| `TF` total floor | YES Over `R` | final total ≥ floor(R) + 1 | T − floor(R) |
| `SF` favourite ceiling | NO favourite wins by `M.5`+ | favourite margin ≤ M | M − S |
| `SD` underdog ceiling | NO underdog wins by `M.5`+ | underdog margin ≤ M | absolute M, tabled by spread band |

A candidate's class is the largest tabled offset not above its own `k` (for example `k` = 21.5 maps to class 21). MLB classes are tabled by closing-total band (totals) or by the favourite's no-vig moneyline band (run lines).

Statistics: hit rate; Wilson 95% lower bound; Brier score; calibration as predicted minus realized with game-clustered errors, because rungs of one game are nested.

---

## 3. NFL [M]

### 3.1 The named rungs by closing line (first figure 1999–2019, second 2020–2026)

| Closing total | Games | NO Over 60.5 | NO Over 64.5 | NO Over 70.5 |
|---|---|---|---|---|
| under 38 | 894 / 102 | 94.7 / 95.1 | 96.4 / 95.1 | 98.1 / 99.0 |
| 38–41.5 | 1,359 / 354 | 92.1 / 92.1 | 95.1 / 94.9 | 97.8 / 97.7 |
| 42–44.5 | 1,336 / 493 | 87.8 / 89.5 | 92.1 / 92.7 | 96.4 / 97.4 |
| 45–47.5 | 1,098 / 444 | 85.4 / 83.8 | 90.6 / 90.3 | 96.0 / 93.2 |
| 48–50.5 | 545 / 299 | 78.2 / 81.3 | 84.6 / 89.6 | 92.5 / 95.0 |
| 51–53.5 | 223 / 156 | 70.0 / 72.4 | 80.7 / 78.9 | 90.1 / 90.4 |
| 54 and up | 128 / 73 | 60.9 / 56.2 | 68.8 / 65.8 | 85.2 / 74.0 |

| Favourite's spread | Games | NO favourite by 24.5+ | by 31.5+ | by 35.5+ | NO underdog by 14.5+ | NO underdog by 24.5+ |
|---|---|---|---|---|---|---|
| 0–3 | 1,993 / 725 | 94.7 / 95.6 | 98.4 / 98.8 | 99.2 / 99.2 | 89.7 / 88.4 | 96.9 / 97.2 |
| 3.5–7 | 2,277 / 754 | 91.2 / 93.5 | 96.9 / 97.9 | 98.5 / 99.2 | 94.2 / 95.1 | 98.9 / 98.8 |
| 7.5–10 | 793 / 256 | 86.8 / 89.5 | 94.3 / 97.3 | 97.6 / 99.2 | 95.8 / 97.3 | 99.0 / 99.2 |
| 10.5–14 | 428 / 149 | 81.8 / 77.2 | 92.8 / 91.3 | 96.5 / 96.6 | 97.7 / 98.0 | 99.5 / 100 |
| 14.5 and up | 92 / 37 | 71.7 / 73.0 | 83.7 / 89.2 | 91.3 / 91.9 | 98.9 / 100 | 100 / 100 |

"NO either team wins by 24.5+" hit 89.1% / 90.5% overall; it is the favourite leg and the underdog leg combined, and the favourite side carries nearly all of the risk.

### 3.2 Line-relative ladder (all 7,504 games) with Wilson lower bounds

| Class | Leg | Hit % | Lower bound | Class | Leg | Hit % | Lower bound |
|---|---|---|---|---|---|---|---|
| TC21 | NO Over total+21 | 92.91 | 92.31 | SF21 | NO favourite by more than spread+21 | 94.19 | 93.64 |
| TC24 | NO Over total+24 | 95.03 | 94.51 | SF24 | spread+24 | 96.23 | 95.77 |
| TC28 | NO Over total+28 | 97.17 | 96.78 | SF28 | spread+28 | 98.16 | 97.83 |
| TC31 | NO Over total+31 | 98.11 | 97.77 | SF31 | spread+31 | 98.77 | 98.50 |
| TF17 | YES Over total−17 | 91.56 | 90.91 | SD14, spread 3.5–7 | NO underdog by 14.5+ | 94.39 | 93.51 |
| TF21 | YES Over total−21 | 95.75 | 95.27 | SD17, spread 3.5–7 | by 17.5+ | 96.54 | 95.82 |
| TF24 | YES Over total−24 | 97.68 | 97.32 | SD21, spread 3.5–7 | by 21.5+ | 98.25 | 97.72 |
| SD21, spread 0–3 | NO underdog by 21.5+ | 95.25 | 94.39 | SD10, spread 7.5+ | by 10.5+ | 95.16 | 94.05 |
| SD24, spread 0–3 | by 24.5+ | 97.02 | 96.31 | SD14, spread 7.5+ | by 14.5+ | 96.92 | 96.01 |
| | | | | SD17, spread 7.5+ | by 17.5+ | 98.01 | 97.24 |

Floors are safer than ceilings at the same distance (total−21: 95.8%; total+21: 92.9%). Team-total rungs were not re-measured; CLA-073 §4.1 holds those tables.

### 3.3 Filter buckets

**Wind and roof** (first figure 1999–2019, second 2020–2026). `res` = mean of final total minus closing total.

| Bucket | Games | res | NO Over +21 | NO Over +24 | YES Over −14 | YES Over −21 |
|---|---|---|---|---|---|---|
| Indoor (dome or closed) | 1,277 / 605 | +0.96 / +1.95 | 92.6 / 90.9 | 95.1 / 93.1 | 86.8 / 89.1 | 96.1 / 97.4 |
| Outdoor, wind 0–9 | 2,657 / 684 | +1.17 / +0.91 | 92.4 / 93.4 | 94.6 / 95.8 | 87.0 / 88.3 | 95.7 / 96.5 |
| Outdoor, wind 10–14 | 982 / 242 | +0.36 / −0.85 | 93.6 / 95.9 | 95.0 / 97.5 | 85.3 / 88.8 | 94.8 / 95.9 |
| Outdoor, wind 15–19 | 405 / 92 | −1.49 / −2.01 | 93.3 / 97.8 | 96.8 / 97.8 | 81.0 / 83.7 | 93.6 / 93.5 |
| Outdoor, wind 20+ | 158 / 29 | −1.22 / −0.28 | 95.6 / 93.1 | 96.8 / 93.1 | 82.3 / 82.8 | 94.9 / 93.1 |
| Outdoor, wind missing | 104 / 269 | +1.13 / −0.11 | 94.2 / 92.9 | 95.2 / 95.2 | 88.5 / 86.6 | 98.1 / 96.3 |

All seasons, wind 15+ (n = 684): NO Over +24 96.78% (lower bound 95.18%); YES Over −21 93.86% (lower bound 91.80%) against 95.94% in all other games. NO Over 60.5 itself, total 42–47.5: 92.9% with wind 15+ vs 85.0% with wind under 10 or missing in 1999–2019, but 83.3% (n = 60) vs 87.5% in 2020–2026, so the absolute rung gains nothing reliable from wind.

**Temperature (outdoor).** 25–39°F: res +1.49 / +1.40; NO Over +21 90.9% / 91.5% and +24 94.1% / 93.2%, against 93.0–93.4% / 93.9–94.7% and 95.1–95.3% / 96.1–97.2% at 40–79°F. Pooled gap at +21: 2.5 points, z ≈ 2.1. Under 25°F: 111 / 29 games, no consistent sign.

**Quarterback.** Flag = the listed starter is not the team's most frequent starter in its earlier games this season (teams with 3+ games; 2,086 flagged games).

| Cell | Games | Total res | Margin res | NO Over +21 | NO Over +24 | NO fav +21 | NO fav +24 | NO fav by 24.5+ (absolute) |
|---|---|---|---|---|---|---|---|---|
| Both primary | 3,053 / 1,007 | +1.11 / +0.85 | +0.26 / +0.17 | 92.4 / 93.3 | 94.7 / 95.1 | 93.6 / 94.1 | 95.6 / 96.7 | 90.8 / 91.6 |
| Favourite's QB non-primary | 360 / 111 | −0.01 / +0.09 | −2.04 / −1.13 | 95.8 / 91.9 | 98.1 / 94.6 | 96.7 / 94.6 | 97.5 / 97.3 | 95.6 / 93.7 |
| Underdog's QB non-primary | 997 / 394 | +0.48 / +1.01 | +1.20 / +0.24 | 93.0 / 91.9 | 94.6 / 94.4 | 93.1 / 96.2 | 95.4 / 98.2 | 87.9 / 90.9 |
| Both non-primary | 151 / 73 | +0.27 / +0.97 | −0.87 / −1.69 | 95.4 / 91.8 | 96.7 / 93.2 | 94.7 / 100 | 98.0 / 100 | 94.0 / 93.2 |

- On line-relative rungs no cell keeps its sign across both periods. The close has already moved for the quarterback.
- The absolute rung does move: with the underdog on a backup, NO favourite by 24.5+ falls to 87.9% / 90.9% because the spread is bigger. That is the line-relative rule doing its job.
- So "backup QB uncertainty cuts both ways" is true in the data, and the right control is anchor freshness plus a confirmed starter, not a directional veto (§7.2, gate H3).

**Play volume (2020–2026).** Feature: both teams' as-of plays per game, summed, minus the prior season's league mean of the same quantity.

| Band (plays vs prior-season mean) | 2021–23 games | busts at +21 | 2024–26 games | busts at +21 |
|---|---|---|---|---|
| below −3 | 238 | 19 (8.0%) | 232 | 16 (6.9%) |
| −3 to +3 | 305 | 15 (4.9%) | 294 | 21 (7.1%) |
| +3 to +6 | 89 | 10 (11.2%) | 73 | 6 (8.2%) |
| +6 and up | 78 | 9 (11.5%) | 55 | 4 (7.3%) |

Fast pairs (+3 or more): 11.4% vs 6.3% busts in 2021–23, 7.8% vs 7.0% in 2024–26; pooled z ≈ 1.7. The finer bands show no clean step at +3 in the later half. Shadow only.

**Not supported in either period:** short week (NO Over +21 94.8% / 93.1%), bye, division game (93.6% / 93.2% vs 92.4% / 93.0%), and scoring form relative to the line (terciles 93.5 / 92.0 / 93.2% and 92.8 / 92.6 / 92.8%). Playoff rounds have 27 to 120 games each across both periods and no stable pattern.

### 3.4 Walk-forward calibration and Brier (expanding by season, test 2010–2026, 4,591 games per class)

| Class | As-of prediction | Realized | Brier | Class | As-of prediction | Realized | Brier |
|---|---|---|---|---|---|---|---|
| TC21 | 92.68 | 93.33 | 0.06227 | SF21 | 93.82 | 94.49 | 0.05211 |
| TC24 | 94.86 | 95.38 | 0.04409 | SF24 | 95.92 | 96.38 | 0.03487 |
| TC28 | 97.10 | 97.36 | 0.02567 | SF28 | 98.03 | 98.21 | 0.01755 |
| TF17 | 91.33 | 91.70 | 0.07612 | SD14 (banded) | 92.93 | 93.27 | 0.06178 |
| TF21 | 95.67 | 95.82 | 0.04009 | SD17 (banded) | 95.28 | 95.34 | 0.04382 |
| | | | | SD21 (banded) | 97.44 | 97.15 | 0.02743 |

- Bins and errors are in §0 item 2. By era: 2010–17 the 95–98% bin went 96.48 → 96.44; 2018–26 it went 96.45 → 96.87.
- A second table keyed by wind bucket (indoor, under 10, 10–14, 15+), shrunk toward the pooled table with a weight of 200 games, did **not** improve the Brier score: 0.05364 against 0.05362. Inside the wind 15+ subset it helped ceilings (TC24 0.02516 → 0.02471) and hurt floors slightly (TF21 0.04763 → 0.04776). The wind signal is real in sign but too small to earn its own probability table. It is used as an eligibility rule.

---

## 4. NCAAF [M] (one season, 311 games)

### 4.1 Named rungs by closing line

| Closing total | Games | NO Over 60.5 | NO Over 65.5 | NO Over 70.5 | NO Over 75.5 |
|---|---|---|---|---|---|
| under 45 | 57 | 87.7 | 96.5 | 100 | 100 |
| 45–51.5 | 121 | 79.3 | 90.1 | 93.4 | 97.5 |
| 52–57.5 | 90 | 64.4 | 77.8 | 82.2 | 85.6 |
| 58 and up | 43 | 34.9 | 41.9 | 51.2 | 60.5 |

| Favourite's spread | Games | NO favourite by 24.5+ | by 31.5+ | by 38.5+ | NO underdog by 14.5+ | by 24.5+ |
|---|---|---|---|---|---|---|
| 0–3 | 75 | 89.3 | 94.7 | 98.7 | 82.7 | 93.3 |
| 3.5–7 | 94 | 90.4 | 92.6 | 100 | 89.4 | 96.8 |
| 7.5–14 | 78 | 88.5 | 94.9 | 97.4 | 96.2 | 100 |
| 14.5–21 | 44 | 61.4 | 81.8 | 90.9 | 97.7 | 100 |
| 21.5 and up | 20 | 45.0 | 55.0 | 70.0 | 100 | 100 |

### 4.2 Line-relative ladder

| Class | Hit % (hits / 311) | Lower bound | Class | Hit % | Lower bound |
|---|---|---|---|---|---|
| TC24 | 94.86 (295) | 91.81 | SF24 | 92.60 (288) | 89.15 |
| TC28 | 96.46 (300) | 93.78 | SF28 | 94.53 (294) | 91.42 |
| TC31 | 98.07 (305) | 95.86 | SF31 | 97.43 (303) | 95.01 |
| TC35 | 99.04 (308) | 97.20 | SF35 | 98.71 (307) | 96.74 |
| TF21 | 93.89 (292) | 90.66 | SD14, spread over 7 | 97.18 (138 / 142) | 92.98 |
| TF24 | 96.14 (299) | 93.38 | SD24, spread 0–7 | 95.27 (161 / 169) | 90.94 |
| TF28 | 99.04 (308) | 97.20 | SD21, spread 0–7 | 93.49 (158 / 169) | 88.72 |

- Bowls and conference title games (33): NO Over +24 hit 33 of 33; NO favourite +24 hit 30 of 33. Too few to table separately.
- Overtime: 15 of 311 games (4.8%).

### 4.3 Play volume and form

158 games had two or more earlier games for both teams. Terciles of combined as-of plays (cuts 128.3 and 135.4): NO Over +21 hit 90.4 / 90.6 / 92.5% from slow to fast, and +24 hit 94.2 / 94.3 / 98.1%. No ceiling penalty for fast pairs; the sign is the opposite of the NFL lead. Play volume does move the **absolute** rung (NO Over 60.5: 80.8 / 69.8 / 66.0%), which the total already prices. Scoring form relative to the line: no pattern (NO Over +24 97.4 / 96.5 / 93.7% on 38 / 57 / 63 games).

### 4.4 Walk-forward (expanding by date after the first 100 games; 173 test games, Nov 15–Dec 26)

| Class | Own as-of table | NFL table | Realized | Class | Own table | NFL table | Realized |
|---|---|---|---|---|---|---|---|
| TC21 | 89.1 | 92.9 | 91.3 | SF21 | 91.1 | 94.2 | 90.8 |
| TC24 | 94.1 | 95.0 | 96.0 | SF24 | 92.2 | 96.3 | 93.1 |
| TC28 | 95.8 | 97.2 | 97.1 | SF28 | 94.1 | 98.0 | 95.4 |
| TF17 | 86.1 | 91.6 | 90.2 | SD14 | 89.7 | 93.2 | 93.6 |
| TF21 | 92.2 | 95.7 | 94.8 | SD17 | 92.1 | 95.4 | 95.4 |
| | | | | SD21 | 95.2 | 97.4 | 97.1 |

- College **totals** tracked the NFL table within about 1.5 points. College **favourite-margin** ceilings ran 2.6–3.4 points below the NFL table: blowouts are fatter-tailed. On the full 311 games, roughly five more points of offset buy the same probability (college spread+28 hit 94.5%, about the NFL's spread+21 at 94.2%).
- The own-season table was too cautious late in the season (+2.1 ± 0.8 points), as early-season variance was higher. CLA-073 saw the same.

---

## 5. MLB [M] (for 2027)

### 5.1 Totals by closing-total band (2021–Aug 2025, 10,453 games; hit % with lower bound in brackets)

| Closing total | Games | NO Over +7 | +8 | +9 | +10 | +11 | YES Over −6 |
|---|---|---|---|---|---|---|---|
| 7 or less | 818 | 93.40 (91.49) | 95.72 (94.11) | 96.58 (95.10) | 97.92 (96.70) | 98.53 (97.45) | 97.43 (96.11) |
| 7.5–8 | 3,519 | 93.12 (92.24) | 95.14 (94.38) | 96.62 (95.97) | 97.58 (97.02) | 98.18 (97.68) | 96.65 (96.00) |
| 8.5–9 | 4,363 | 92.85 (92.05) | 94.93 (94.24) | 96.33 (95.73) | 97.39 (96.87) | 98.10 (97.65) | 94.11 (93.37) |
| 9.5–10 | 1,232 | 91.07 (89.35) | 93.34 (91.81) | 95.05 (93.69) | 96.59 (95.42) | 97.65 (96.64) | 94.24 (92.79) |
| 10.5 and up | 521 | 89.06 (86.09) | 91.17 (88.42) | 93.67 (91.24) | 95.20 (93.01) | 96.74 (94.84) | 90.02 (87.15) |

Absolute rungs, same bands from 7-or-less to 10.5-and-up:

| Leg | 7 or less | 7.5–8 | 8.5–9 | 9.5–10 | 10.5+ |
|---|---|---|---|---|---|
| NO Over 13.5 | 92.18 | 88.97 | 84.99 | 79.79 | 69.29 |
| NO Over 15.5 | 95.97 | 94.29 | 91.89 | 87.34 | 79.85 |
| NO Over 17.5 | 98.17 | 97.33 | 95.92 | 92.86 | 88.10 |
| NO Over 19.5 | 99.39 | 98.44 | 97.87 | 96.19 | 92.13 |

By period the absolute NO Over 13.5 was 85.1% (2021–23) and 86.2% (2024–25); by band the two periods agree within about 1 point except the thin 10.5+ band (70.6% vs 66.0%).

### 5.2 Extreme run lines by the favourite's no-vig moneyline (hit % with lower bound)

| Favourite | Games | NO fav by 6.5+ | 7.5+ | 8.5+ | 9.5+ | 10.5+ | NO dog by 5.5+ | 6.5+ | 7.5+ |
|---|---|---|---|---|---|---|---|---|---|
| 50–55% | 3,530 | 93.37 (92.50) | 95.86 (95.16) | 96.97 (96.35) | 97.99 (97.47) | 99.01 (98.62) | 90.88 (89.88) | 93.51 (92.65) | 95.75 (95.03) |
| 55–60% | 3,324 | 92.00 (91.03) | 94.68 (93.86) | 96.42 (95.73) | 97.71 (97.15) | 98.47 (97.99) | 93.38 (92.49) | 95.40 (94.63) | 97.05 (96.42) |
| 60–65% | 2,119 | 90.00 (88.64) | 92.78 (91.60) | 95.23 (94.24) | 96.60 (95.74) | 98.07 (97.39) | 94.43 (93.37) | 96.60 (95.74) | 97.78 (97.06) |
| 65% and up | 1,480 | 86.96 (85.15) | 90.74 (89.16) | 93.58 (92.22) | 95.41 (94.22) | 96.82 (95.80) | 95.68 (94.52) | 97.43 (96.50) | 98.24 (97.44) |

"NO either team wins by 7.5+" hit 91.06% overall. The periods agree: NO favourite by 7.5+ was 93.65% (2021–23) and 94.93% (2024–25).

### 5.3 Park, weather, bullpen and starter buckets (2023–Aug 2025, 6,352 games with weather and a clean close)

Figures are 2023–24 / 2025 / pooled. `+7`, `+8` = NO Over total+7, +8. `−6` = YES Over total−6.

| Bucket | Games | +7 | +8 | −6 | NO Over 13.5 (absolute, pooled) |
|---|---|---|---|---|---|
| Coors Field | 197 | 90.0 / 89.4 / 89.9 | 93.3 / 89.4 / 92.4 | 85.3 / 87.2 / 85.8 | 65.5 |
| All other parks | 6,155 | 92.5 / 92.7 / 92.6 | 94.7 / 94.6 / 94.7 | 95.2 / 94.4 / 95.0 | 85.8 |
| Wind out, 10+ mph | 683 | 90.9 / 91.0 / 90.9 | 94.6 / 92.0 / 93.9 | 96.4 / 94.7 / 95.9 | 85.4 |
| Wind out, 0–9 | 1,356 | 92.6 / 92.1 / 92.5 | 94.6 / 94.7 / 94.6 | 94.7 / 95.9 / 95.0 | 83.6 |
| Wind in, 10+ mph | 289 | 93.7 / 92.7 / 93.4 | 96.6 / 93.9 / 95.9 | 94.7 / 89.0 / 93.1 | 83.7 |
| Wind in, 0–9 | 888 | 93.8 / 92.0 / 93.2 | 95.4 / 94.2 / 95.1 | 94.3 / 93.5 / 94.0 | 85.6 |
| Cross wind | 1,688 | 93.6 / 93.3 / 93.5 | 95.0 / 95.1 / 95.0 | 95.0 / 93.5 / 94.6 | 86.3 |
| Roof closed or dome | 1,154 | 90.0 / 94.7 / 91.1 | 93.3 / 96.2 / 93.9 | 94.8 / 95.0 / 94.9 | 85.6 |
| 85°F and up | 761 | 92.4 / 90.6 / 91.9 | 94.4 / 92.7 / 93.8 | 92.6 / 93.1 / 92.8 | 81.6 |
| 55–64°F | 808 | 93.7 / 94.6 / 93.9 | 96.3 / 96.7 / 96.4 | 94.2 / 95.0 / 94.4 | 88.4 |
| Extra innings yesterday (either team) | 583 | 91.2 / 92.1 / 91.4 | 93.5 / 94.7 / 93.8 | 96.5 / 97.4 / 96.7 | 85.9 |
| Normal three-day load | 2,959 | 92.3 / 93.4 / 92.6 | 94.5 / 95.5 / 94.7 | 94.8 / 93.7 / 94.5 | 84.8 |
| Thin starter on either side (2024 / 2025) | 1,090 | 92.9 / 92.1 / 92.6 | 95.3 / 94.1 / 94.8 | 95.6 / 93.4 / 94.7 | 85.8 |
| Both starters established (2024 / 2025) | 2,899 | 92.2 / 92.9 / 92.5 | 94.7 / 94.7 / 94.7 | 96.2 / 94.6 / 95.5 | 86.3 |
| Day / night (pooled) | 2,462 / 3,890 | 92.0 / 92.8 | 94.3 / 94.8 | 94.3 / 94.9 | 85.0 / 85.3 |

Definitions: "thin starter" = fewer than 10 starts last season and fewer than 5 so far this season. "Extra innings yesterday" and "three-day load" come from team innings played, not from reliever pitch counts.

Reading:

- **Park.** Coors breaks floors (85.8% vs 95.0% at total−6) and absolute rungs (65.5% vs 85.8% at 13.5). Line-relative ceilings lose about 2.3 points at +8 on 197 games. This matches CLA-073 on the wider 2021–2025 sample.
- **Wind out 10+ mph.** The +7 ceiling is 2.2 points lower than in other outdoor games (2.4 in 2023–24, 1.4 in 2025; pooled z ≈ 1.9); at +8 the gap is 1.1 points and not significant. CLA-032 found the close prices most of the wind level; what is left sits in the upper tail. Oracle Park supplies about a fifth of strong-out-wind games [R], so park and wind are confounded.
- **Roof.** Sign flips between splits (93.3% then 96.2% at +8). Not supported.
- **Heat.** 85°F and up is 0.9 point lower at +8, with the same sign in both splits but small. The absolute rung drops 6.8 points from the 55–64°F bucket to 85°F and up, which the total band already captures.
- **Bullpen proxy.** After extra innings the day before, ceilings are 0.9 point lower (not significant) and floors 2.2 points higher (z ≈ 2.6, both splits). Mean residual is unchanged (+0.41 in both), so this is a tail-shape lead, not a level shift. CLA-032 found no signal in the mean either.
- **Starter experience.** No effect on ceilings (94.8% vs 94.7%). Starter quality could not be measured: no pitcher lines are on disk.
- **Extra innings.** 8.8% of games; they are 12.0% of total+8 busts (41 of 341) and 6.2% of total−6 busts (21 of 337).

### 5.4 Walk-forward calibration and Brier (expanding by season, test 2022–Aug 2025, 8,665 games)

| Family | Legs | Realized | Pooled table: prediction, Brier | Banded table: prediction, Brier |
|---|---|---|---|---|
| Absolute NO Over 12.5–16.5 | 43,325 | 88.20 | 87.87, 0.10193 | 88.21, 0.10026 |
| Line-relative NO Over +5 to +9 | 43,325 | 91.99 | 91.86, 0.07244 | 91.90, 0.07243 |
| NO favourite by 4.5–7.5+ | 34,660 | 89.07 | 88.45, 0.09551 | 88.71, 0.09499 |
| NO underdog by 3.5–6.5+ | 34,660 | 90.70 | 91.10, 0.08281 | 90.91, 0.08245 |
| All | 155,970 | 90.00 | 89.83, 0.08806 | 89.94, 0.08740 |

- Banded table bins: under 90%: 85.35 → 85.36 (± 0.25); 90–95%: 92.61 → 92.73 (± 0.18); 95–98%: 95.90 → 95.95 (± 0.17).
- NO Over 13.5 shows why the band matters. A pooled table says 85% for every game; realized was 92.6% at a total of 7 or less (n = 689) and 67.0% at 10.5 and up (n = 391). The banded table with a 200-game shrink weight still said 78.1% in the top band, so the live table uses the unshrunk band rate for bands with 500 or more games.
- For line-relative rungs the band changes the Brier score by nothing measurable (0.07244 vs 0.07243); its value is calibration in the two outer bands (§5.1).

---

## 6. Independence [M]

### 6.1 Across games

| Sport | Bust event | Slates | Dispersion (1.0 = independent) | Source |
|---|---|---|---|---|
| NFL (week) | NO Over +21; YES Over −21; NO favourite +21; NO underdog by 14.5+ | 588 | 0.91; 0.94; 1.00; 1.01 | CLA-073 §6 [R] |
| MLB (date) | NO Over total+8 | 506 | 1.10 | this run |
| MLB (date) | NO Over +8; YES Over −6 (2021–2025) | 834 | 1.10; 1.08 | CLA-073 §6 [R] |
| NCAAF | not measured (about 9 slates) | | | |

- NFL boosters from different games multiply. MLB shows 8–10% extra same-date variance.
- **Weather clusters in the NFL.** The 684 games with wind 15+ fall in 333 weeks; 95 of those weeks had three or more, and the largest had seven. Wind-preferred ceilings on one slate share a cause.

### 6.2 Inside one game

| Pair of busts in the same game | Observed joint | Expected if independent | Ratio |
|---|---|---|---|
| NFL total ceiling +21 and favourite ceiling +21 | 42 | 30.9 | 1.36 |
| NFL total ceiling +24 and favourite ceiling +24 | 17 | 14.1 | 1.21 |
| NFL total floor −21 and favourite ceiling +21 | 3 | 18.5 | 0.16 |
| NFL total ceiling +21 and underdog wins by 18+ | 21 | 24.6 | 0.85 |
| MLB total ceiling +8 and favourite wins by 7+ | 82 | 28.2 | 2.91 |
| MLB total ceiling +8 and underdog wins by 6+ | 64 | 24.9 | 2.57 |

- In MLB a run-line ceiling and a total ceiling are close to the same bet: 146 of 341 total+8 busts (42.8%) were also a 7+/6+ blowout.
- A tail leg also correlates with every player prop in its game (a 70-point NFL game busts receiver NO ceilings with it). GB-145 measured same-game additions at 92–96% of face value, and twice the quote went down [R].
- NFL overtime: 6.1% of games and 13.0% of total+21 busts (69 of 532). It is already inside the tables.

### 6.3 Rules

1. One booster per game. Never two rungs or two families of the same game.
2. The booster's game carries no other leg on the ticket: no player prop, moneyline, spread, team total or period market from either team.
3. No two boosters on one ticket share a team (matters for multi-day tickets and MLB series).
4. MLB: at most 2 boosters from one date on a ticket.
5. NFL: at most 2 wind-preferred ceilings on a ticket.
6. Across sports each booster still needs its own game. The cross-sport count is the integration brief's (CLA-078).

---

## 7. Filter specification v1

### 7.1 Feature definitions

| Field | Definition | Source | Known by |
|---|---|---|---|
| `anchor_total`, `anchor_spread`, `fav` | Sharp-book main total and spread (Pinnacle first, else the median of available books), plus capture time | Odds feed (`sharp_lookup`) | T−90 onward |
| `offset_k`, `class_id` | §2.4. `class_id` = sport, family, tabled offset and band, for example `NFL-TC28`, `MLB-TC9-b8.5-9` | Computed | With the anchor |
| `total_band` (MLB) | 7 or less; 7.5–8; 8.5–9; 9.5–10; 10.5+ | Anchor | With the anchor |
| `fav_band` (MLB) | Favourite's no-vig moneyline: 50–55, 55–60, 60–65, 65%+ | Anchor | With the anchor |
| `spread_band` (NFL underdog ceiling) | 0–3; 3.5–7; 7.5+ | Anchor | With the anchor |
| `roof_state` | outdoor, open, closed, dome. Blank is UNKNOWN, never "outdoor" | Venue table plus the day's roof report | T−90 |
| `wind_fc_mph`, `temp_fc_f` | Forecast sustained wind and temperature for the kickoff or first-pitch hour at the **stadium** coordinates, from the latest run at least 3 hours old at decision time; indoor games get null | Forecast feed (CLA-026 ticket T0) | T−3h |
| `W_HI` | `roof_state` in (outdoor, open) and `wind_fc_mph` ≥ 15. `W_MID`: 10–14.9 | Computed | T−3h |
| `COLD_BAND` | Outdoor or open and 25 ≤ `temp_fc_f` < 40 | Computed | T−3h |
| `qb_status_home`, `qb_status_away` | CONFIRMED, EXPECTED, UNCERTAIN (questionable, game-time decision or no announcement), from the inactives list and beat reports | Injury feed | T−90 (NFL inactives) |
| `qb_nonprimary_fav`, `qb_nonprimary_dog` | Confirmed starter is not the team's most frequent starter in its earlier games this season (3+ games) | nflverse game file | With the confirmation |
| `pace_rel` | Sum of both teams' as-of plays per game (pass attempts + sacks + rushes; 3+ earlier games each) minus the prior season's league mean of that sum | Weekly player file | Morning |
| `form_gap` | Mean of both teams' as-of average game total minus `anchor_total` | Scores | Morning; logged only |
| `park_id`, `COORS` | MLB venue id (not the home team: two clubs played in temporary parks in 2025) | Schedule | Morning |
| `wind_out_fc_mph` | Forecast wind speed if the direction is out to any field, else 0 | Forecast feed plus stadium bearing (CLA-032 §5.2) | T−3h |
| `sp_status_home`, `sp_status_away`, `sp_thin` | CONFIRMED once the lineup card lists the starter; `sp_thin` as in §5.3 | Lineup feed, schedule | Lineup lock |
| `bp_prev_extras`, `bp_inn3` | Either team played extra innings yesterday; both teams' innings over the prior three days | Schedule | Morning |
| `optout_known` (NCAAF bowls) | Opt-out and portal list reviewed for both teams (CLA-062) | Bowl tracker | Morning |

### 7.2 Hard gates (any failure = not emitted)

| Code | Gate | Basis |
|---|---|---|
| H1 | Series and family in scope, and `offset_k` at or above the family's minimum tabled offset: NFL 21 (ceilings and floors); NCAAF 28 (total ceiling), 24 (floor), 31 (favourite ceiling); MLB by band per §7.4. Absolute tables are never used | §3–§5 |
| H2 | Pre-game: decision at least 10 minutes before the start. Live markets belong to CLA-075 | CLA-073 §7.2 |
| H3 | Confirmations. NFL: decision not before T−90, inactives posted, both QBs CONFIRMED. NCAAF: both QBs CONFIRMED or EXPECTED with no UNCERTAIN flag; bowls also need `optout_known`. MLB: both starters CONFIRMED on the lineup card | §3.3, CLA-062 |
| H4 | Independence (§6.3) | §6 |
| H5 | Ask at or below the class ceiling `floor(100 × p_cal)` cents and never above 98¢; side spread at most 4¢; displayed size at least 5 | CLA-084 H5, BP-88 |
| H6 | Ask not below the class floor (ceiling minus 5¢). A cheaper pre-game ask means the market sees something this table does not | CLA-084 H6 [H] |
| H7 | Class lower bound at least 92% after demotions | §7.4 |
| H8 | Freshness: anchor captured within 30 minutes; anchor unchanged since capture by less than 1 point (football total or spread) or 0.5 run; forecast run no older than 6 hours for outdoor games; team features through each team's previous game | [H] |

**Quarterback uncertainty.** While either quarterback is UNCERTAIN the game's rows are written with status `PENDING_QB` and nothing is emitted. The line will move when the news lands, in a direction that helps one family and hurts another: a downgraded favourite QB lowers the total (ceiling `k` grows, floor `k` shrinks) and shrinks the spread (favourite ceiling `k` grows, underdog ceiling band changes). After confirmation and a fresh anchor, no residual effect was measurable (§3.3), so no further veto applies.

### 7.3 Flags

| Flag | Condition | Action |
|---|---|---|
| R1 `W_HI` | §7.1 | **Block floors** (`TF`) on that game. Ceilings: mark PREFER, probability unchanged |
| R2 `COLD_BAND` | §7.1 | Shadow-demote NFL ceilings one class (TC24 is treated as TC21) |
| R3 `INDOOR` | Roof closed or dome | Shadow: logged; ceilings keep their class |
| R4 `FAST` | `pace_rel` ≥ +3 (NFL) | Shadow: logged |
| R5 `COORS` | MLB venue is Coors Field | **Block floors**; ceilings demoted one offset (class +9 is treated as +8) |
| R6 `WIND_OUT` | `wind_out_fc_mph` ≥ 10, outdoor | Shadow-demote MLB ceilings one offset |
| R7 `BP_EXTRAS` | `bp_prev_extras` | Shadow: logged; floors marked PREFER |
| R8 `HEAT` | First-pitch forecast 85°F or more, outdoor | Shadow: logged |
| R9 `POSTSEASON` | NFL playoffs, NCAAF bowls and playoff, MLB postseason | Tier capped at B [H]; MLB postseason has no table and is not emitted |
| R10 `UNKNOWN_ROOF` | `roof_state` UNKNOWN | Floors blocked; ceilings treated as indoor |

"Shadow-demote" means the demoted class is what the candidate file shows, while the shadow log keeps both the original and the demoted class so the rule can be graded (§10).

### 7.4 Probability table (the engine never reports a number above these; hard cap 98.0%)

`p_cal` = pooled table rate. `p_lb` = Wilson 95% lower bound. Tier A: `p_lb` ≥ 95.0. Tier B: 92.0 ≤ `p_lb` < 95.0. Anything lower is not emitted.

**NFL** (7,504 games, 1999–2026)

| Class | Offset range | `p_cal` | `p_lb` | Tier | Ask band |
|---|---|---|---|---|---|
| NFL-TC21 | 21 ≤ k < 24 | 92.9 | 92.3 | B | 87–92¢ |
| NFL-TC24 | 24 ≤ k < 28 | 95.0 | 94.5 | B | 90–95¢ |
| NFL-TC28 | 28 ≤ k < 31 | 97.2 | 96.8 | A | 92–97¢ |
| NFL-TC31 | k ≥ 31 | 98.0 (cap) | 97.8 | A | 93–98¢ |
| NFL-TF21 | 21 ≤ k < 24, not `W_HI` | 95.8 | 95.3 | A | 90–95¢ |
| NFL-TF24 | k ≥ 24, not `W_HI` | 97.7 | 97.3 | A | 92–97¢ |
| NFL-SF21 | 21 ≤ k < 24 | 94.2 | 93.6 | B | 89–94¢ |
| NFL-SF24 | 24 ≤ k < 28 | 96.2 | 95.8 | A | 91–96¢ |
| NFL-SF28 | k ≥ 28 | 98.0 (cap) | 97.8 | A | 93–98¢ |
| NFL-SD21-s0-3 / SD24-s0-3 | underdog by 21.5+ / 24.5+, spread 0–3 | 95.3 / 97.0 | 94.4 / 96.3 | B / A | 90–95¢ / 92–97¢ |
| NFL-SD14-s3.5-7 / SD17 / SD21 | spread 3.5–7 | 94.4 / 96.5 / 98.0 | 93.5 / 95.8 / 97.7 | B / A / A | 89–94¢ / 91–96¢ / 93–98¢ |
| NFL-SD10-s7.5 / SD14 / SD17 | spread 7.5+ | 95.2 / 96.9 / 98.0 | 94.1 / 96.0 / 97.2 | B / A / A | 90–95¢ / 91–96¢ / 93–98¢ |

**NCAAF** (311 games, one season; bounds are wide)

| Class | `p_cal` | `p_lb` | Tier |
|---|---|---|---|
| NCAAF-TC28 (28 ≤ k < 31) | 96.5 | 93.8 | B |
| NCAAF-TC31 (31 ≤ k < 35) | 98.0 (cap) | 95.9 | A |
| NCAAF-TC35 (k ≥ 35) | 98.0 (cap) | 97.2 | A |
| NCAAF-TF24 (24 ≤ k < 28) | 96.1 | 93.4 | B |
| NCAAF-TF28 (k ≥ 28) | 98.0 (cap) | 97.2 | A |
| NCAAF-SF31 (31 ≤ k < 35) | 97.4 | 95.0 | A |
| NCAAF-SF35 (k ≥ 35) | 98.0 (cap) | 96.7 | A |
| NCAAF-SD14-s7.5 (underdog by 14.5+, spread over 7) | 97.2 | 93.0 | B |

Not emitted in college: TC24 (lower bound 91.8), SF24 and SF28 (89.2, 91.4), every underdog ceiling at a spread of 7 or less (lower bounds under 91).

**MLB** (10,453 games; minimum offset for each tier by band)

| Closing total | NO Over, Tier B from | Tier A from | YES Over total−6 |
|---|---|---|---|
| 7 or less | +8 (95.7 / 94.1) | +9 (96.6 / 95.1) | A (97.4 / 96.1) |
| 7.5–8 | +7 (93.1 / 92.2) | +9 (96.6 / 96.0) | A (96.7 / 96.0) |
| 8.5–9 | +7 (92.9 / 92.1) | +9 (96.3 / 95.7) | B (94.1 / 93.4) |
| 9.5–10 | +9 (95.1 / 93.7) | +10 (96.6 / 95.4) | B (94.2 / 92.8) |
| 10.5 and up | +10 (95.2 / 93.0) | none through +11 (96.7 / 94.8) | not emitted |

| Favourite band | NO favourite, Tier B from | Tier A from | NO underdog, Tier B from | Tier A from |
|---|---|---|---|---|
| 50–55% | 6.5+ (93.4 / 92.5) | 7.5+ (95.9 / 95.2) | 6.5+ (93.5 / 92.7) | 7.5+ (95.8 / 95.0) |
| 55–60% | 7.5+ (94.7 / 93.9) | 8.5+ (96.4 / 95.7) | 5.5+ (93.4 / 92.5) | 7.5+ (97.1 / 96.4) |
| 60–65% | 8.5+ (95.2 / 94.2) | 9.5+ (96.6 / 95.7) | 5.5+ (94.4 / 93.4) | 6.5+ (96.6 / 95.7) |
| 65% and up | 8.5+ (93.6 / 92.2) | 10.5+ (96.8 / 95.8) | 5.5+ (95.7 / 94.5) | 6.5+ (97.4 / 96.5) |

Figures in brackets are `p_cal` / `p_lb`. The named MLB rung NO Over 13.5 qualifies in no band: its best cell (total 7 or less) has a lower bound of 90.1%.

### 7.5 Veto register

| Veto | Status |
|---|---|
| Any absolute rung priced from an absolute table (NO Over 60.5, NO favourite by 24.5+, NO Over 13.5 as such) | ENFORCE: restate as `offset_k` or refuse |
| In-play market | ENFORCE |
| NFL quarterback UNCERTAIN on either side; inactives not posted; before T−90 | ENFORCE (PENDING, not emitted) |
| MLB starter not CONFIRMED; bowl opt-out list not reviewed | ENFORCE |
| Stale anchor, anchor moved since capture, stale forecast, unknown roof for a floor | ENFORCE |
| Another leg from the same game on the ticket; two boosters from one game | ENFORCE |
| Floor (`TF`) with forecast wind 15+ mph outdoors (NFL) | ENFORCE |
| Floor at Coors Field; MLB ceiling at Coors without the one-offset demotion | ENFORCE |
| MLB favourite-side run-line NO below the band minimum (for example by 4.5+ or 5.5+ at any price) | ENFORCE |
| NCAAF favourite ceiling under spread+31; NCAAF total ceiling under total+28 | ENFORCE |
| Ask above the class ceiling, below the class floor, or 99–100¢ | ENFORCE |
| NFL 25–39°F ceilings; MLB wind out 10+ mph ceilings | SHADOW-DEMOTE (one class) |
| NFL indoor ceilings; NFL fast pace; MLB heat; MLB bullpen after extras; college play volume | SHADOW (logged) |
| NFL backup quarterback once confirmed; short week, bye, division game, scoring form; MLB thin starter, roof, day or night | NOT SUPPORTED: log only, no action |

---

## 8. Exposure caps (dollars, per slate)

One game's booster on five tickets is one bet: it kills all five together 3–7% of the time. The values match the NHL booster's caps so one ledger serves every sport.

| Cap | Value | Reason |
|---|---|---|
| Per game, all rungs and families together | Combined stake of tickets carrying that game's booster at most **$15**, on at most **2 tickets** | One bust must not take out the day's ladder |
| Ladder tickets (100x / 250x / 500x / 1000x) | Each takes a different first-choice booster game while inventory allows; no game on more than 2 of the 4 | Same |
| Per ticket | At most 4 boosters from this engine per sport; product of `p_lb` over all boosters on the ticket at least 0.85; a ticket staked above $10 takes at most 2 | Four Tier A legs at 0.96 leave 0.85 |
| Per slate, per sport | At most 4 distinct booster games in use (NFL: per week; MLB: per date) | With four 96% games, at least one busts on 15% of slates |
| MLB same date | At most 2 boosters from one date on a ticket; combined stake across tickets that depend on one date's boosters at most $30 | Dispersion 1.10 |
| NFL wind cluster | At most 2 `W_HI` PREFER ceilings on a ticket and 3 per week across tickets | 95 weeks had 3+ windy games |
| NCAAF | Per-game cap **$10** and 1 ticket until the class has 150 graded shadow rows | One season of data |
| Capped rung | When a game is at its cap, take the next-ranked **different game**. Never an inner rung of the capped game. An outer rung of the same game adds no room because the cap is per game | Standing rule |

Dollar example [H]: a $10 protected ticket quoted 1.31× returns $13.10. Adding one NFL-TC28 leg at 97¢ with full credit lifts the quote to about 1.35× ($13.51, +$0.41) and multiplies the ticket's win probability by about 0.97. Three such legs add about $1.25 and multiply it by about 0.91. If each ask sits 1.5¢ above the true rate, the three legs cost about 4.6% of expected return ($0.46 per $10).

---

## 9. Cross-sport booster candidate schema

### 9.1 Design

The record keeps every top-level key of the NHL NO Over 9.5 record (`nhl_total_booster/1`, CLA-084 §9.4): `slate_date`, `generated_pt`, `game_id`, `away`, `home`, `start_utc`, `minutes_to_start`, `ticker`, `side`, `rung`, `quote`, `features`, `flags`, `tier`, `p_cal`, `p_lb`, `p_base`, `hit_minus_ask`, `lambda`, `payout_lift`, `gates` (H1–H8 with the same meanings), `status`, `veto_reasons`, `exposure`, `spec_version`. It adds five keys so one reader handles all sports:

| Added key | Content |
|---|---|
| `sport`, `series`, `family` | `NFL` / `NCAAF` / `MLB` / `NHL`; Kalshi series; `total_ceiling`, `total_floor`, `fav_ceiling`, `dog_ceiling` |
| `anchor` | Main total, favourite, spread or moneyline, source, capture time, age, move since capture |
| `offset_k`, `class_id` | §2.4. NHL rows carry `offset_k` null and `class_id` `NHL-TC9.5` etc. |
| `confirmations` | Replaces the NHL-only `goalies` block: a list of `{role, team, name, id, status, status_ts}` with role `goalie`, `qb` or `sp`. The NHL writer may keep `goalies` as an alias |
| `rules` | The standing-rule switches every consumer must honour |

`lambda` = (1 − `p_cal`) ÷ ln(1 / ask); a fairly priced leg is near 1. `H4` is null in the file and set by the ticket builder.

### 9.2 Candidate record

```json
{"schema":"tail_booster/2","spec_version":"cla086-v1",
 "slate_date":"2026-12-27","generated_pt":"2026-12-27T08:35:00-08:00",
 "sport":"NFL","series":"KXNFLTOTAL","family":"total_ceiling",
 "game_id":"2026_16_CAR_PIT","away":"CAR","home":"PIT",
 "start_utc":"2026-12-27T18:00:00Z","minutes_to_start":85,
 "ticker":"KXNFLTOTAL-26DEC27CARPIT-68","side":"no","rung":67.5,
 "anchor":{"total":39.5,"fav":"PIT","fav_spread":3.0,"fav_ml_novig":null,"source":"pinnacle",
           "captured_utc":"2026-12-27T16:20:00Z","age_min":15,"move_since_capture":0.0},
 "offset_k":27.5,"class_id":"NFL-TC24","class_before_demotion":"NFL-TC24",
 "quote":{"ask":0.95,"bid":0.92,"spread":0.03,"size":40,"quote_ts":"2026-12-27T08:34:40-08:00"},
 "confirmations":[{"role":"qb","team":"CAR","name":"...","id":"00-00...","status":"CONFIRMED","status_ts":"..."},
                  {"role":"qb","team":"PIT","name":"...","id":"00-00...","status":"CONFIRMED","status_ts":"..."}],
 "features":{"roof_state":"outdoor","wind_fc_mph":4.8,"gust_fc_mph":13.6,"temp_fc_f":46.0,
             "forecast_run_utc":"2026-12-27T12:00:00Z",
             "qb_nonprimary_fav":false,"qb_nonprimary_dog":false,
             "pace_rel":-1.4,"form_gap":0.6,"rest_fav":7,"rest_dog":7,"div_game":false,
             "park_id":null,"wind_out_fc_mph":null,"sp_thin":null,"bp_prev_extras":null,"bp_inn3":null,
             "total_band":null,"fav_band":null,"spread_band":"0-3","features_asof":"2026-12-26"},
 "flags":{"R1_W_HI":false,"R2_COLD_BAND":false,"R3_INDOOR":false,"R4_FAST":false,"R5_COORS":null,
          "R6_WIND_OUT":null,"R7_BP_EXTRAS":null,"R8_HEAT":null,"R9_POSTSEASON":false,
          "R10_UNKNOWN_ROOF":false,"prefer":false,"n_demote":0},
 "tier":"B","p_cal":0.950,"p_lb":0.945,"p_base":0.9503,
 "hit_minus_ask":0.000,"lambda":0.97,"payout_lift":1.053,
 "gates":{"H1":true,"H2":true,"H3":true,"H4":null,"H5":true,"H6":true,"H7":true,"H8":true},
 "status":"READY","veto_reasons":[],
 "exposure":{"game_stake_used_usd":0.00,"game_stake_cap_usd":15.00,"tickets_used":0,"tickets_cap":2,
             "slate_games_used":0,"slate_games_cap":4},
 "rules":{"protected_picks_ticket_required":true,"yes_player_prop":false,"prot_series_required":false,
          "core_six_sports_only":true,"dabble_slip_legs":16,"capped_rung_action":"switch_game"},
 "notes":"Display and grading only. This record creates no order, RFQ or stake."}
```

The example is illustrative: the weather values are the Dec 26 forecast for CAR@PIT from the Week 16 pre-game audit [R]; the anchor, rung and quote are placeholders, not observed prices.

`status` values: `PENDING_QB`, `PENDING_SP`, `PENDING_ANCHOR`, `READY`, `BLOCKED`, `DEMOTED_OUT` (demotion took the class below the minimum), `CAPPED`.

### 9.3 Files, timing and ranking

- Path [H]: `research/live_snipe/boosters/tail_booster_candidates_<YYYY-MM-DD>.jsonl`, plus a markdown view with the columns Rank, Sport, Game (PT start), Leg, Rung, `k`, Class, Ask, `p_cal` (LB), Tier, Flags, Confirmations, Status, Cap room.
- NFL: morning pass with provisional classes and status `PENDING_QB`; refresh every 15 minutes from T−120; `READY` only inside T−90. MLB: `READY` after the lineup cards. NCAAF: `READY` from T−90.
- Ranking: (1) drop anything not `READY`; (2) Tier A before B; (3) `p_lb` descending; (4) rows marked PREFER ahead of equal `p_lb`; (5) `lambda` ascending, then spread, then size; (6) one row per game, skipping games already on the ticket or at their cap; (7) stop when the product of `p_lb` would fall below 0.85.

### 9.4 Shadow output

One row per game, family and refresh, appended to `research/live_snipe/boosters/shadow/tail_booster_shadow_<sport>.jsonl`. **Every game on the slate is logged**, including blocked, pending and demoted games and the best non-emitted class, so the vetoes themselves can be graded.

| Field | Type | Note |
|---|---|---|
| `slate_date`, `sport`, `series`, `family`, `game_id`, `away`, `home`, `start_utc` | string | |
| `obs_ts`, `minutes_to_start` | string, number | The grader uses the first READY row and the last row before T−10 |
| `rung`, `offset_k`, `class_id`, `class_before_demotion` | number, string | Both classes are kept |
| `anchor_total`, `anchor_spread`, `anchor_fav_ml_novig`, `anchor_source`, `anchor_age_min` | number, string | |
| `ask`, `bid`, `spread`, `size` | number or null | |
| `alt_novig_p`, `alt_book` | number, string | De-vigged sportsbook alt price at the rung when available; shadow comparator |
| `roof_state`, `wind_fc_mph`, `gust_fc_mph`, `temp_fc_f`, `forecast_run_utc` | string, number | Forecast, never the observed value |
| `qb_status_home`, `qb_status_away`, `qb_nonprimary_fav`, `qb_nonprimary_dog` | string, bool | |
| `pace_rel`, `form_gap`, `rest_fav`, `rest_dog`, `div_game` | number, bool | |
| `park_id`, `wind_out_fc_mph`, `sp_status_home`, `sp_status_away`, `sp_thin`, `bp_prev_extras`, `bp_inn3` | mixed | MLB |
| `R1`..`R10`, `prefer`, `n_demote`, `tier` | bool, int, string | |
| `p_cal`, `p_lb`, `p_base` | number | |
| `gates`, `status`, `veto_reasons`, `selected_for_ticket`, `spec_version` | object, string, list, bool, string | |
| Graded later: `final_total`, `fav_margin`, `overtime_or_extras`, `hit` | number, bool | |
| Graded later: `close_total`, `close_spread`, `offset_k_at_close` | number | Measures how far the anchor drifted after the decision |
| Graded later: `wind_obs_mph`, `temp_obs_f`, `starter_actual_home`, `starter_actual_away` | number, string | Checks forecasts and confirmations |

Nightly grader output: hit rate by sport, class and tier; Brier score and log loss of `p_cal`, of the ask and of `alt_novig_p` on the same rows; calibration by tier with game-clustered errors; flagged-vs-unflagged hit rate for every shadow flag; forecast-vs-observed wind error.

### 9.5 Worked mapping of the Dec 26 examples

| Leg in the universe file | Anchor [R] | `k`, class | Verdict under this spec |
|---|---|---|---|
| NFL WSH@MIN NO Over 64.5 at 96¢ | Total 42.5 | k = 21.5, NFL-TC21 (`p_cal` 92.9, band 87–92¢) | BLOCKED by H5: ask 4¢ above the ceiling |
| NFL NO WSH (underdog, +7) wins by 14.5+ at 97¢ | Spread 7 | NFL-SD14-s3.5-7 (`p_cal` 94.4, band 89–94¢) | BLOCKED by H5 |
| NFL NO MIN (favourite, −7) wins by 23.5+ at 90¢ | Spread 7 | k = 16 | BLOCKED by H1: below the minimum offset of 21 |
| NCAAF NO Over 63.5, Minnesota–UCF, at 97¢ | Total not on disk; kickoff 4:30 PM PT | — | In play at the 5:00 PM snapshot: H2 |
| NCAAF NO Marshall (−4.5) wins by 20.5+ at 98¢ | Spread 4.5; kickoff 2:30 PM PT | k = 15.5 | In play (H2); pre-game it also fails H1 (college minimum 31) |
| NCAAF NO Minnesota (underdog, +3.5) wins by 17.5+ at 94¢ | Spread 3.5 | Underdog ceiling at a spread of 7 or less | Not a class: college lower bounds are under 91% there |

None of the six examples would have been emitted. That is the expected result for a spec that ranks hit probability first: Tier A supply on a single game is thin, and the engine is built to pass.

---

## 10. Promotion criteria

Unit: one game-family (the first READY row of its best class). Pass probabilities are exact binomial values [M].

**Certify a Tier A class group as "95% or better":** 300 graded rows with at least 285 hits. For MLB, where volume allows, 400 rows with at least 380 hits.

| True hit rate | 92% | 93% | 94% | 95% | 96% | 97% |
|---|---|---|---|---|---|---|
| Passes 300 / 285+ | 3% | 10% | 28% | 57% | 85% | 98% |
| Passes 400 / 380+ | 1% | 7% | 24% | 56% | 87% | 99% |
| Passes 250 / 238+ | 3% | 10% | 26% | 52% | 80% | 96% |

**Certify a Tier B class group as "93% or better":** 300 graded rows with at least 279 hits (passes 5% of the time at a true 90%, 31% at 92%, 56% at 93%, 81% at 94%, 95% at 95%).

**Calibration condition (all groups):** realized hit rate within 2.0 points of mean `p_cal`; Brier score of `p_cal` no worse than the Brier score of the ask on the same rows; and, where logged, no worse than `alt_novig_p` by more than 0.002.

**Kill switch:** suspend a class group if the first 150 rows have 137 or fewer hits, or the first 100 have 90 or fewer.

| True hit rate | 90% | 92% | 93% | 94% | 95% | 96% |
|---|---|---|---|---|---|---|
| 150-row kill fires | 75% | 42% | 25% | 12% | 4% | 1% |
| 100-row kill fires | 55% | 28% | 16% | 8% | 3% | 1% |

**Time to a verdict.** NFL: about 16 games a week and 285 a season, so one family needs a full season; pooling the three ceiling families gives about 850 rows a season, with game-clustered errors because rows of one game are correlated. MLB 2027: about 15 games a day, so 400 rows per family in roughly four weeks. NCAAF: about 50 lined FBS games a week, 300 rows in about six weeks from late August 2027.

**Promote a SHADOW flag to ENFORCE, or confirm a SHADOW-DEMOTE** (indoor, fast pace, heat, bullpen; cold band and wind out, which already demote one class and are dropped if they fail this test): at least 150 flagged and 300 unflagged graded rows; flagged hit rate at least 2 points lower (or higher, for a PREFER); the same sign in each half of the sample; and, once alt prices are logged, the same sign conditional on `alt_novig_p`.

**Retire an ENFORCE block** (wind floors, Coors floors) if after 150 flagged shadow rows the flagged floor hit rate is not below the unflagged one.

**Promote to live tickets** (owner decision): the class group is certified, the calibration condition holds, and the forecast feed has passed its own check (mean absolute wind error at kickoff no more than 4 mph over 100 outdoor games).

**Refit** tables each off-season from completed seasons only (NFL and NCAAF in March, MLB in November); never mid-season. NCAAF moves from the one-season table to a multi-season table as soon as the Odds API college closes are readable (§13, J2).

---

## 11. Prototype (Python; **not executed** in this runner)

Saved as `CLA-086_scripts/cla086_tail_boosters_proto.py`. Pure functions, no network, no database, no order code. Because Python was refused here the file is unrun and untested; treat it as a precise statement of the rules. Core logic:

```python
import math
P_CAP = 0.98
NFL = {  # class -> (k_min, p_cal, p_lb)
 "TC": [(31, .9811, .9777), (28, .9717, .9678), (24, .9503, .9451), (21, .9291, .9231)],
 "TF": [(24, .9768, .9732), (21, .9575, .9527)],
 "SF": [(28, .9816, .9783), (24, .9623, .9577), (21, .9419, .9364)],
}
NFL_SD = {"0-3": [(24, .9702, .9631), (21, .9525, .9439)],
          "3.5-7": [(21, .9825, .9772), (17, .9654, .9582), (14, .9439, .9351)],
          "7.5+": [(17, .9801, .9724), (14, .9692, .9601), (10, .9516, .9405)]}
NCAAF = {"TC": [(35, .9904, .9720), (31, .9807, .9586), (28, .9646, .9378)],
         "TF": [(28, .9904, .9720), (24, .9614, .9338)],
         "SF": [(35, .9871, .9674), (31, .9743, .9501)]}
MLB_TC = {"le7": [(11, .9853, .9745), (10, .9792, .9670), (9, .9658, .9510), (8, .9572, .9411)],
          "7.5-8": [(11, .9818, .9768), (10, .9758, .9702), (9, .9662, .9597), (8, .9514, .9438), (7, .9312, .9224)],
          "8.5-9": [(11, .9810, .9765), (10, .9739, .9687), (9, .9633, .9573), (8, .9493, .9424), (7, .9285, .9205)],
          "9.5-10": [(11, .9765, .9664), (10, .9659, .9542), (9, .9505, .9369)],
          "10.5+": [(11, .9674, .9484), (10, .9520, .9301)]}

def offset_k(family, rung, total=None, fav_spread=None):
    f = math.floor(rung)
    if family == "TC": return f - total
    if family == "TF": return total - f
    if family == "SF": return f - fav_spread
    return f  # SD: absolute margin

def lookup(table, k, demote=0):
    rows = [r for r in table if k >= r[0]]          # tables are sorted by k descending
    if len(rows) <= demote: return None
    kmin, p, lb = rows[demote]                      # demote=1 -> next class in
    return kmin, min(p, P_CAP), min(lb, P_CAP)

def nfl_candidate(family, rung, anchor, wx, qb, quote, minutes_to_start, postseason=False):
    reasons = []
    if minutes_to_start < 10: reasons.append("H2_in_play_or_too_late")
    if minutes_to_start > 90 or "UNCERTAIN" in qb.values() or not qb.get("inactives_posted"):
        return {"status": "PENDING_QB", "veto_reasons": ["H3"]}
    if anchor["age_min"] > 30 or abs(anchor["move_since_capture"]) >= 1.0:
        return {"status": "PENDING_ANCHOR", "veto_reasons": ["H8"]}
    outdoor = wx["roof_state"] in ("outdoor", "open")
    w_hi = outdoor and (wx["wind_fc_mph"] or 0) >= 15
    cold = outdoor and wx["temp_fc_f"] is not None and 25 <= wx["temp_fc_f"] < 40
    if family == "TF" and (w_hi or wx["roof_state"] == "UNKNOWN"):
        reasons.append("R1_floor_blocked_wind_or_unknown_roof")
    k = offset_k(family, rung, anchor["total"], anchor["fav_spread"])
    if family == "SD":
        s = anchor["fav_spread"]
        table = NFL_SD["0-3" if s <= 3 else "3.5-7" if s <= 7 else "7.5+"]
    else:
        table = NFL[family]
    demote = 1 if (family == "TC" and cold) else 0
    hit = lookup(table, k, demote)
    if hit is None:
        reasons.append("H1_offset_below_minimum")
        return {"status": "BLOCKED", "veto_reasons": reasons, "offset_k": k}
    kmin, p_cal, p_lb = hit
    tier = "A" if p_lb >= 0.95 else "B" if p_lb >= 0.92 else None
    if postseason and tier == "A": tier = "B"
    if tier is None: reasons.append("H7_lower_bound")
    ceil_c = min(math.floor(p_cal * 100), 98); floor_c = ceil_c - 5
    ask_c = round(quote["ask"] * 100)
    if ask_c > ceil_c: reasons.append("H5_ask_above_ceiling")
    if ask_c < floor_c: reasons.append("H6_ask_below_floor")
    if quote["spread"] > 0.04 or quote["size"] < 5: reasons.append("H5_spread_or_size")
    return {"status": "READY" if not reasons else "BLOCKED", "veto_reasons": reasons,
            "offset_k": k, "class_id": f"NFL-{family}{kmin}", "tier": tier,
            "p_cal": p_cal, "p_lb": p_lb, "prefer": bool(family == "TC" and w_hi),
            "hit_minus_ask": round(p_cal - quote["ask"], 4),
            "lambda": round((1 - p_cal) / math.log(1 / quote["ask"]), 2),
            "payout_lift": round(1 / quote["ask"], 3)}

def rank(cands, on_ticket_games=(), min_block=0.85):
    ok = [c for c in cands if c["status"] == "READY" and c["game_id"] not in on_ticket_games]
    ok.sort(key=lambda c: (c["tier"], -c["p_lb"], not c.get("prefer", False), c["lambda"]))
    out, seen, block = [], set(), 1.0
    for c in ok:
        if c["game_id"] in seen or block * c["p_lb"] < min_block: continue
        out.append(c); seen.add(c["game_id"]); block *= c["p_lb"]
    return out
```

The excerpt above is the NFL path. In the saved file the same logic is `football_candidate(sport, ...)`, which also serves NCAAF (its own tables, the bowl opt-out check). The file also holds the MLB run-line and floor tables, `mlb_candidate` (Coors, wind-out and starter-confirmation rules) and the exposure-cap check inside `rank`.

---

## 12. What this means for the existing BP-88 builder [M against R]

`research/live_snipe/tail_total_boosters.py` was read only (1,281 lines at 7:40 PM PT; `preplacement_gate.py` 4,060 lines). It covers `KXNHLTOTAL`, `KXNBATOTAL` and `KXNFLTOTAL` NO-Over legs.

| BP-88 rule (line) | Measured here | Suggested change (owner decision) |
|---|---|---|
| NFL line ≥ 58.5 and line − consensus ≥ 12 (54–55) | Offset 12 is far inside the tables: CLA-073 measured 81–86% for the worst admitted leg. Here 92.9% needs +21, 95.0% needs +24, 97.2% needs +28 | Margin floor 24 for a 95% claim, 21 as the absolute minimum. With a margin floor of 21 the absolute 58.5 floor binds only at totals under 37.5 and can go |
| NFL side ask ≥ 0.90 (56) | Class ask bands in §7.4 | Add a ceiling per class, not only a floor |
| No NFL weather input | Wind helps ceilings, hurts floors; BP-88 emits ceilings only, so no block is needed | Log `wind_fc_mph`; no veto |
| No `KXNFLSPREAD`, `KXNFLWINMARGIN`, `KXNCAAF*` or MLB handling | §7.4 tables | New families belong in a shadow writer first (§9.4) |

No production file was changed by this brief.

---

## 13. Follow-up jobs

| Job | Objective | Data | Pass gate |
|---|---|---|---|
| J1 | Price test: alt-line no-vig probability vs the class table for every class in §7.4; does the sportsbook alt already embed wind, cold, Coors, wind-out? | Odds API NFL closes and alts (CLA-042), MLB when landed | Report hit − alt price by class with game-clustered errors; a flag survives only if it holds conditional on the alt price |
| J2 | NCAAF multi-season tables by spread band, FBS/FCS, bowls | Odds API college closes (CLA-045), scores 2021–2026 | 3,000+ games; replaces §4 |
| J3 | Forecast-based weather: rebuild §3.3 with T−3h forecasts at stadium coordinates; fix the missing 2022, 2023 and 2026 weather | Forecast archive, CLA-026 ticket T0 | Floor gap at total−14 of 3+ points with forecast wind 15+ |
| J4 | MLB reliever-level bullpen availability and starter quality vs the tail | Statcast pitch logs (CLA-031, CLA-070 method) | Replaces the team-innings proxy; same promotion rule as §10 |
| J5 | Kalshi quote calibration for `KXNFL*` and `KXNCAAF*` tail series by ask band | Quote-time log parquet plus settled results (CLA-073 TT-01) | Cells of 300+ events |
| J6 | NFL first-half and first-quarter tails, team totals by class | Play-by-play quarter scores | Tables with lower bounds |
| J7 | Settlement-scope audit (overtime, extra innings, suspended MLB games, shortened games) | Saved market rule text | One line per series |
| J8 | Run this brief's prototype and the jq programs side by side on the same extracts | `CLA-086_scripts/` | Tables match to 0.1 point |

---

## 14. Caveats

- **No price data.** Hit rates are outcome frequencies against the main closing line. No class here is shown to beat its Kalshi ask or a sportsbook alt price.
- **Weather is observed, not forecast,** and is missing for many 2022, 2023 and 2026 NFL games. The wind and cold results are upper bounds, and the weather buckets after 2021 are incomplete.
- **Multiple comparisons.** About 40 cuts were examined across the three sports and none was corrected. Rules marked ENFORCE held in both chronological periods or are structural; the rest stay in shadow.
- **NCAAF is one partial season** (311 games from Oct 27) with an ESPN/DraftKings close of uncertified capture time and at least one contaminated bowl close. Lower bounds are wide, and the season's remaining games are bowls and the playoff.
- **MLB bullpen and starter features are proxies** (team innings; start counts). Starter quality, openers and bulk pitchers were not identified. Probables were not checked against actual starters. Lines stop in mid-August 2025.
- **The Coors ceiling demotion rests on 197 games**; the floor block is the robust part.
- **The NFL quarterback flag uses the listed starter**, which is known only once inactives post; a starter who leaves the game early is not captured.
- **Class tables pool 1999–2026.** The walk-forward shows the pooled NFL table was slightly conservative in 2010–2026 except above 98%, where the cap applies.
- **Team totals, first-half and first-quarter legs** were not re-measured here.
- **The prototype has not been run.** Tables in it were typed from the measured output.
- **Kalshi settlement scope** for overtime, extra innings and shortened games was assumed to follow the final score.

---

## Appendix A — Files in `research/claude_architect/reports/CLA-086_scripts/`

| File | Rows | Content |
|---|---|---|
| `nfl_raw.jsonl` | 7,504 | nflverse games with a line: scores, spread (positive = home favoured), total, roof, surface, temperature, wind, rest days, starting-QB ids |
| `nfl_team_plays.jsonl` | 3,842 | Team-game plays (pass attempts + sacks + rushes), 2020–2026 |
| `nfl_feat.jsonl` | 7,504 | `nfl_raw` plus strictly as-of features: `form`, `pace`, QB-change flags (`hqc`, `aqc`) and non-primary-starter flags (`hqb`, `aqb`) |
| `nfl_wf_legs.jsonl` | 68,865 | Walk-forward legs 2010–2026: class, outcome, pooled-table prediction `p0`, wind-bucket prediction `p1` |
| `cfb_team_plays.jsonl` | 622 | NCAAF team-game pass attempts and carries |
| `mlb_wx_clean.jsonl` | 6,352 | 2023–Aug 2025 games with weather joined to the clean closing total, moneyline, run line and probable pitchers |
| `mlb_feat.jsonl` | 6,352 | The above plus the three-day innings proxy and starter history |
| `mlb_wf_legs.jsonl` | 155,970 | Walk-forward legs 2022–2025: pooled `p0` and banded `p1` |
| `cla086_tail_boosters_proto.py` | — | Prototype (not executed) |
| `README.md` | — | Field notes and the jq programs |

Reused: `CLA-046_scripts/sbr_clean.jsonl`, `CLA-032_scripts/games_wx.jsonl` and `bpen_proxy.jsonl`, `CLA-063_scripts/games_pp.jsonl` and `starts_2024_2025.json`, `CLA-062_scripts/gx.jsonl` and `pp.jsonl`, `CLA-066_scripts/pg.jsonl`.

## Appendix B — Rules compliance

No SQLite database, `-wal`/`-shm` file, port or live model was opened. No production file was edited. No bet, RFQ, daemon restart, commit or push was made. Files were written only under `research/claude_architect/reports/`. No secret or environment variable was read or printed. Only NFL, NCAAF and MLB were analysed.
