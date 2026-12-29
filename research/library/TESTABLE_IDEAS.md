# Testable ideas: ranked, pre-registrable, not yet tested

Compiled Oct 21, 2026 (PT) from the research library (`STRATEGY_AND_MATH.md`, `PARLAY_MATH_DEEP.md`, `FACTORS_*.md`, `FACTORS_*_EFFECTS.md`). The local data inventory was checked the same day.

**Exclusion check.** Every idea below was checked against these sources and is not a rerun of anything in them:
- `research/NEGATIVE_RESULTS.md`: 538 Edge Lab tests, 158 R2 tests, 173 game-line tests, pseudo-line factor tests, v1/v2 model tests.
- `research/edge_lab/HYPOTHESES.md`, `HYPOTHESES_R2.md`, `HYPOTHESES_GAMES.md`.
- `research/edge_lab/PREREG_LEADS.md` and `PREREG_NEWS_LAG.md`.
- `research/projection/PREREG*.md`.

Several factors in this list were tested earlier only on **pseudo-lines**, or were marked "untestable" because the input was missing. Examples: referee_crews, starting_goalie_quality, weather_wind, primetime. The input now exists, so the test against **real closing lines** is new. Each such case is flagged.

**Work already in progress elsewhere (not repeated here):**
- Parlay calibration in the 70–95% range, linked legs, and ticket rules.
- Kalshi/Polymarket vs Pinnacle, including Kalshi alt-line ladders and combos.
- The NHL R2 shift/strength-state SOG model.
- News-lag measurement.
- The paper leads `nhl_sog_early`, `nfl_resid` and `nhl_sog_b2b_under`.

## Common protocol (apply to every idea unless overridden)

Reuse the frozen Edge Lab R2 protocol, `research/edge_lab/HYPOTHESES_R2.md` §1.

**Population and pricing**
- Population: matched, played, latest safe pregame quote at the modal strike.
- Price: median book at the identical strike. Best-book results are disclosed, never decisive.
- Settlement: pushes refund.

**Features and fitting**
- Features must be strictly as-of. Anything announced on game day, such as referees or goalies, gets the *announcement time*. If that time is not provable, the result is labeled "close-time-known", meaning plausibly known before the close but not before an early entry.
- Fits use earlier seasons only.

**Metrics**
- Primary: median-price ROI with a game-cluster bootstrap CI.
- Also reported: log-loss lift over the closing no-vig probability at the same strike, and hit rate minus no-vig probability.
- Forward: CLV.

**Survivor gate**
- One BH pass at q ≤ .10 across *all ideas registered in the same batch*.
- N ≥ 300 settled bets and ≥ 30 games.
- 2025+ ROI > 0.

**Before running anything:** freeze thresholds by committing a batch prereg (`research/edge_lab/HYPOTHESES_R3.md`). Every failure goes to `NEGATIVE_RESULTS.md`.

**Data keys used below**
- **OH**: `data/odds_hist.db` `prop_lines`. 689,912 rows. NBA PTS/REB/AST/3PM 2023-10→2026-04, about 19.5–21.3k player-games per market. NHL PTS/SOG 2023-10→2026-10, about 6–7k player-games. NFL REC/REC-YDS/RUSH-YDS 2023-09→2026-01, 561 games. Close-only and single-strike, so there are **no historical alt ladders**.
- **NBAS**: `data/raw/nba_v2/summary` ESPN summaries, 2,467 games, 2023–2025. `gameInfo.officials` is present on ~100% of a 1-in-10 sample. `pickcenter` is empty, so **there are no NBA historical spreads/totals**.
- **NBAB**: `data/raw/nba_box`, ESPN box scores with MIN/PTS/FG/3PT/FT/REB/AST/TO/STL/BLK/**OREB/DREB**/PF/+/-.
- **NFLG**: `data/raw/nfl_games.csv` (nflverse schedules) with `spread_line, total_line, temp, wind, roof, surface, away/home_rest, div_game, away/home_qb_id`. 2023–25 regular season: 816 games. Wind ≥15 mph: 46. Wind ≥10: 156. Temp ≤32°F: 32. |spread| ≥7: 209. Team-games where the starting QB differs from the team's previous start: 168. Thursday games: 59. Note that `wind`/`temp` are **realized** game-day values from PFR, not the forecast bettors saw.
- **NHLB/NHLP**: `data/raw/nhl_box` (2,772 games), `data/raw/nhl_pbp` (3,413), `data/raw/nhl_shifts`.
- **SNAP**: `data/snapshots.db`, forward recorder since Oct 2026. Includes `line_snapshot`, `lineup_snapshot`, `goalie_snapshot`, `news_event`, `kalshi_ladder_snapshot`.

## Ranked list

Score = prior plausibility × data readiness × power ÷ overlap with what the market obviously prices. Confidence is the chance the idea passes the survivor gate, not the chance it is directionally true.

| Rank | ID | One-line hypothesis | Data | Ready? | Est. N (player-games) | Prior chance of surviving |
|---|---|---|---|---|---|---|
| 1 | NBA-AST-SCORER | Arena scorekeeper assist generosity is not fully priced in assist props | OH+NBAB | **Yes, $0** | ~19.5k assists | Low–Medium (12%) |
| 2 | NBA-REF-CREW | Named-referee crew foul/FTA tendencies move points/FTA-heavy players' outcomes beyond the close | OH+NBAS+NBAB | **Yes, $0** | ~21k points | Low (8%) |
| 3 | PICKEM-VS-SHARP | Pick'em boards (Dabble/Underdog) lag sharp fair lines; legs where Pinnacle no-vig ≥ pick'em break-even hit at that rate | SNAP (Dabble 2,010 / Underdog 1,722 / Pinnacle 611 prop rows on day one) | Forward only, $0 | ~50–150 legs/day | Medium (25%) |
| 4 | NHL-OPP-GOALIE | Skater points props underreact to opposing starter quality, especially backups | OH+NHLB | **Yes, $0** (close-time-known) | ~7.2k | Low–Medium (10%) |
| 5 | NFL-QB-CHANGE | Receiver props anchor on prior-QB production when the starting QB changes | OH+NFLG | **Yes, $0** | ~1.2k contracts, ~110 team-games | Low (8%), underpowered |
| 6 | NBA-REB-CHANNEL | An OREB/DREB channel model (opponent misses × DREB%, own misses × OREB%) beats the close on rebound props | OH+NBAB | **Yes, $0** | ~21k | Low (7%) |
| 7 | NHL-SCORE-EFFECT-SOG | Score effects: trailing teams' skaters (underdogs) out-shoot their averages, favorites' skaters under-shoot | OH+NHLB (strength proxy) | **Yes, $0** (proxy); exact needs moneylines | ~6.2k | Low (7%) |
| 8 | NFL-SCRIPT-SPREAD | Prop lines underweight game script by closing spread bucket (RB rush yards for big favorites, WR receptions for big dogs) | OH+NFLG | **Yes, $0** | ~2.5k in |spread| ≥7 | Low (6%) |
| 9 | NHL-PP1-PROMO | A same-day move onto PP1 (DailyFaceoff/RotoWire) is under-priced in SOG/points | SNAP lineup + lines | Forward only, $0 | ~5–20 events/week | Low–Medium (12%), slow |
| 10 | NBA-BLOWOUT-BENCH | In expected blowouts, low-minute bench players' points/rebounds overs are under-priced (complement of rejected C1 star-under) | OH+NBAB | **Yes, $0** (proxy spread) | ~2–4k | Low (6%) |
| 11 | NFL-WIND-PROPS | Wind ≥15 mph lowers receiving yards beyond the close; rushing yards over | OH+NFLG | Yes (realized-wind proxy) | ~300 contracts / ~30 games | Low (5%), **underpowered** |
| 12 | LOW-ATTN-CALIB | Closing prices are worse calibrated in low-attention prop markets (STL, BLK, TO, hits, blocked shots, saves) than in main markets | SNAP | Forward; check capture coverage | Accrues | Medium as *calibration* finding (30%); Low as profit (8%) |
| 13 | NBA-HOME-DISADV | Ashman–Bowman–Lambrinos "home disadvantage": home team on a B2B after a road game vs a rested visitor → home starters' unders | OH+NBAB+schedule | **Yes, $0** | ~1–2k | Low (5%) |
| 14 | NFL-SHORT-REST | Thursday short-week offenses underperform their props (rest differential, Lopez & Bliss 2024) | OH+NFLG | **Yes, $0** | ~600 | Low (4%) |
| 15 | NFL-DOME-COLD | Dome/warm-climate offenses outdoors at ≤32°F → receiving under | OH+NFLG | Yes | ~150 | Very low (3%), underpowered |
| 16 | NHL-REF-PP | Referee crews with high prior penalty rates → PP1 skaters' points over | OH + NHL officials fetch | Partial: officials need fetching from NHL gamecenter (free) | ~7k | Low (5%) |
| 17 | TEAM-SUM-CONSISTENCY | Sum of player points/SOG medians vs book team total/game total: large gaps predict which side is mispriced | SNAP game + prop lines | Forward only | Accrues | Low–Medium (10%) |
| 18 | MLB-UMP-K | Plate umpire's prior called-zone size → pitcher K and batter K props (umpire underreaction lead) | Savant + Umpire Scorecards + MLB K lines | **Need 2027 lines**; historical MLB prop lines cost Odds API credits | Season | Medium (15%) |
| 19 | MLB-PARK-HAND-EVENT | Park × batter-hand × event indices (e.g., Fenway LHB 2B vs HR) vs total-bases/HR props | Savant park factors + lines | Need lines | Season | Low (8%) |
| 20 | MLB-LINEUP-SLOT-PA | Confirmed lineup-slot changes (4.65→3.77 PA/game spread across slots) under-priced in hits/TB props when posted late | Lineups + lines + timestamps | Forward, 2027 | Season | Low–Medium (10%) |
| 21 | MLB-TEMP-HR | Game-time temperature (day/night) × airborne contact → HR/TB props | Savant + weather forecast archive | Need lines | Season | Low (6%) |

Prior percentages are subjective. They reflect the repo's base rate of 0 survivors out of roughly 870 real-line tests so far.

**Confidence that the ranking is sensible: Medium.** The ordering is driven mostly by "data in hand, mechanism documented, never tested on real lines." It does not rest on strong priors of profit.

---

## Detailed pre-registration drafts (top 10)

### 1. NBA-AST-SCORER: arena assist-recording generosity
- **Mechanism / evidence:** van Bommel & Bornn (2017, *Data Mining and Knowledge Discovery*) model scorekeeper bias in NBA assists and blocks. Whether an assist is recorded depends on the scorer, passer role and dribbles; for example, PG passer +3.76 pp recording probability (Table 3). `FACTORS_NBA_EFFECTS.md` E05. NBA arenas use home scorekeepers, so the bias applies to **both teams' players** in that arena. NHL has an analog (rink SOG bias, Schuckers & Macdonald 2014), tested here as R-RINK. **The NBA assist analog has never been tested.**
- **Feature:** arena assist-generosity index from prior seasons only. For each arena: (team assists / team made FG) for *both* teams in games at that arena, minus the same two teams' ratio in their other games. Shrink with 41 games of league prior. Requires ≥30 prior arena games. Relocations and new arenas abstain.
- **Rules (frozen):**
  - (a) Over on all assist props in arenas with index ≥ +1 prior-season SD; under where index ≤ −1 SD. Over and under are tested separately.
  - (b) Market-anchored offset logistic: logit(close no-vig) + β·index.
- **Data:** OH assists (~19.5k player-games), NBAB (AST, FG) and venue from NBAS. All in hand. $0.
- **Kill criteria:** Index split-half reliability across seasons < .3 → abandon before any outcome test.
- **Prior:** Low–Medium. The recording effect is real. Books may price it per arena, but nothing published shows that.

### 2. NBA-REF-CREW: named crew foul/FTA tendency
- **Mechanism / evidence:** Price, Remer & Stone (2012) document discretionary referee biases, about 5–10% in their studied categories (E18). Deutscher (2015) finds little bias using league assessment data (E19). Covers publishes crew O/U records, with no controlled market test (D09). Assignments post at 9 AM ET on game day (official.nba.com, D08).
- **Gap:** referee_crews was "untestable" in the pseudo-line harness (no input). The NBA game-line referee tests were untestable or underpowered for lack of NBA totals. **Player props with real lines never tested it.**
- **Feature:** crew foul index = mean over the three officials of each one's prior-season (personal fouls + FTA)/100 possessions, minus league average. Fit on earlier seasons only and shrink each official by 30 games.
- **Rules:**
  - (a) Points over for players whose prior-season FT points share is ≥ 25% when crew index ≥ +1 SD; under when ≤ −1 SD.
  - (b) Offset model on all points props.
  - (c) Descriptive only: minutes of players averaging ≥4 fouls/36 under high-foul crews.
- **Data:** NBAS officials (all three per game), NBAB FTA/PF, OH points. $0. Label "close-time-known": assignments are public about 9–10 h before tip, and our closes are later.
- **Prior:** Low. Crew effects are small and noisy, and sharp books likely ingest assignments.

### 3. PICKEM-VS-SHARP: fixed-payout boards lag sharp fair lines (forward)
- **Mechanism / evidence:** Pick'em boards (Dabble, Underdog, PrizePicks) pay fixed multipliers. The live break-evens are in `STRATEGY_AND_MATH.md`: Dabble All-In 2-leg 57.74%, 3-leg 55.03%, 6-leg 54.07%; 16-pick Hedge ~52.9% before any cap. When their line differs from the sharp market, Pinnacle's no-vig probability on one side can exceed that break-even. This is the most widely used retail pick'em strategy; it is practitioner-documented, and **no peer-reviewed ROI was found**.
- **Note on Blaine's direction:** he said "Dabble doesn't matter, similar lines to DraftKings." This test measures exactly *how often and by how much* the lines differ, and whether those legs win. That is an edge on the bet, not on the book's odds.
- **Rule:** at each recorder slot, for each Dabble leg, compute Pinnacle power-devig probability at the identical strike, using only same-snapshot quotes. Select legs with p ≥ 0.58 (fixed). Grade hit rate vs 57.74%/55.03%, and vs p itself (calibration).
- **Data:** SNAP has Dabble + Pinnacle live. Forward only; ~N/day unknown until measured, so the first task is a coverage count. $0.
- **Prior:** Medium. The mechanism is strong, but the realized frequency of ≥58% legs may be tiny, and Dabble may shade or limit.

### 4. NHL-OPP-GOALIE: skater points vs opposing starter quality
- **Evidence:**
  - Goalie quality and shot-type conversion (Macdonald et al. 2012, E3).
  - GSAx stability is modest (Evolving-Hockey, MoneyPuck).
  - Backup starts on B2Bs: Hockey-Graphs paired table, save% 0.905→0.897 on 0 days off (E4, descriptive).
- **Gap:** backup-goalie game-total tests (G028–G033) were run on game lines. starting_goalie_quality for props was "untestable" (no input). **The skater-points prop test against real closes is new.**
- **Feature:** opposing starter's prior-season-and-to-date shrunk save% over expected (or plain sv% shrunk 1,500 shots to league), from NHLB/NHLP. Backup flag = starter had <25% of the team's starts to date.
- **Rules:**
  - (a) Points over vs backup or bottom-tercile starters; under vs top tercile.
  - (b) Offset model.
  - (c) Descriptive control on SOG, expected to show no effect.
- **Timing:** starters are confirmed ~T-90m to T-30m (DailyFaceoff, D3), so this is "close-time-known". Forward capture uses `goalie_snapshot`.
- **Prior:** Low–Medium. Books price goalies in totals; how far that flows into skater points props is unknown.

### 5. NFL-QB-CHANGE: receivers after a starting-QB change
- **Evidence:** backup-QB spread impact is large in Elo-style QB adjustments (`FACTORS_NFL_EFFECTS.md`, 538 QB Elo). Prop lines for pass-catchers may anchor on season-to-date production with the old QB.
- **Feature:** team-game where `qb_id` ≠ the team's previous-game starter (NFLG). Over 2023–25 there are 168 such team-games, of which ~110 likely have props.
- **Rules:** (a) receptions and receiving yards **under** for WR/TE with ≥15% target share; (b) RB receptions **over**, checkdown hypothesis. Each side is tested separately.
- **Timing:** QB starts are usually announced Wed–Fri, which is "known-at-entry". Mid-game injuries are excluded because the change is defined by the starter of record.
- **Data:** in hand. $0.
- **Power warning:** ~110 games is a ~1,000–1,500-contract sample with heavy game clustering. Pre-declared as **underpowered**: report it, but no survivor status unless N ≥ 300 bets and ≥ 30 games.

### 6. NBA-REB-CHANNEL: separate OREB and DREB opportunity
- **Evidence:** rebounding is position × chance × conversion (E05/S05 in the NBA files). No portable coefficient exists. The total-rebound models in the repo (R-NBA, v1/v2) never split the channels.
- **Model:**
  - DREB_hat = minutes share × projected opponent missed FGA (opp FGA_hat × (1 − opp FG%_hat)) × player DREB% (shrunk).
  - OREB_hat = minutes share × projected own-team misses × player OREB% (shrunk).
  - Sum with NB dispersion per player. Use the market-anchored offset form so the close stays the prior.
- **Rule:** e03/e05 edge thresholds, the same as R2 for comparability.
- **Data:** NBAB OREB/DREB/FGA/FG. $0.
- **Prior:** Low. Opponent miss volume is mostly pace × defense, which the market sees.

### 7. NHL-SCORE-EFFECT-SOG: trailing teams shoot more
- **Evidence:** score effects are large and well established (Tulsky; McCurdy score-and-venue adjustment, E2/E11). Teams that trail out-attempt their baseline, and leaders sit back.
- **Implication:** expected game state shifts SOG distributions. Underdog skaters should have higher SOG than their unconditional average; favorite skaters lower.
- **Feature:** pregame win-probability proxy from the difference in prior-game expanding goal differential, as in the C1 proxy, because NHL moneylines are not in hand. Optional cost upgrade: Odds API historical h2h for the 389 OH events at about 10 credits per snapshot call. That is affordable only if batched under the 10k floor; check first.
- **Rules:** SOG over on underdog-proxy-tercile skaters (D-men separately), under on favorite tercile. Offset model.
- **Prior:** Low. Sharp SOG pricing likely already includes team shot rates conditional on opponent.

### 8. NFL-SCRIPT-SPREAD: game script by closing spread bucket
- **Evidence:** the PFF 2022 prop review charts outcomes by pregame spread (P06, `FACTORS_NFL_EFFECTS.md`). Game script and PROE also appear in the NFL files.
- **Rules:**
  - Buckets |spread| <3, 3–6.5, 7–9.5, ≥10.
  - Favorites ≥7: RB1 rush yards over, WR receptions under.
  - Dogs ≥7: WR receptions over, RB rush yards under.
  - Every cell tested both ways, with no ex-post side choice.
- **Data:** NFLG `spread_line` (close, known at entry) + OH. $0.
- **Prior:** Low. Books certainly use spreads, but cheap to test and it fills a hole: C1 was NBA-only.

### 9. NHL-PP1-PROMO: same-day power-play promotion (forward)
- **Evidence:** PP TOI is the largest driver of NHL points opportunity (`FACTORS_NHL.md`, opportunity/strength tables). Unit changes surface at morning skate (DailyFaceoff, D4). NHL R2 models PP share from history, not same-day promotions.
- **Rule:** when a skater is newly on PP1 in today's DFO/RotoWire capture (not on PP1 in his last 3 games), measure his points/SOG line at T-6h vs the close, and outcome vs close no-vig. Bet the over at the earliest slot after the capture.
- **Data:** SNAP `lineup_snapshot` (capture started this week) + line snapshots. Forward only. $0.
- **Prior:** Low–Medium. It may be a CLV-type edge more than a close-beating edge. **Slow:** maybe 5–20 qualifying events a week.

### 10. NBA-BLOWOUT-BENCH: garbage-time minutes go to the bench
- **Evidence:** C1 (stars under in expected blowouts) was rejected. The mirror image was never tested: bench players get the garbage minutes. Beuoy's clutch vs garbage-time splits and the Cleaning the Glass garbage-time definitions are in the NBA files.
- **Rule:** proxy |expected margin| ≥ 10, same as the C1 proxy. Players with prior-10 mean minutes 10–22 and ≥ 10 prior games. Points and rebounds **over**.
- **Data:** in hand (proxy). True NBA spreads are not in hand: pickcenter is empty, and historical featured markets would cost Odds API credits above the floor.
- **Prior:** Low. Lines for low-minute players are small and possibly set loosely, but the blowout proxy is weak.

---

## Ideas 11–21: short form

- **11 NFL-WIND-PROPS.**
  - Evidence: Borghesi (2008) totals by weather quartile. The windiest quartile went under 53.3% in 1984–2004, with no compelling after-vig continuous-model result. OverUnderWeather's 2026 QB wind study reports −6.4 yd at 10–15 mph and −6.3 at 15–20; flagged Low because of internal count inconsistencies.
  - Data: realized wind is in NFLG. Forecast archive would come from Open-Meteo or NWS.
  - Underpowered (~30 games ≥15 mph with props). Register now, accumulate forward with *forecast* wind.
- **12 LOW-ATTN-CALIB.** Checked Oct 21: the recorder already captures `PROP:player_steals` (286 rows on day one), `player_blocks` (62), `player_saves` (28) and `player_goals` (424). Hits and blocked shots are not captured. The test compares the reliability of close no-vig probabilities across markets. Profit is secondary.
- **13 NBA-HOME-DISADV.** Ashman, Bowman & Lambrinos (2010, *J. Sports Economics*) found a historical spread anomaly. The props translation is new; schedule variants D1 were generic.
- **14 NFL-SHORT-REST.** Lopez & Bliss (2024): the post-change bye benefit is +0.31 pts vs +2.21 historically, and the market gives about +0.97. The props translation is new.
- **15 NFL-DOME-COLD.** Very small N. Register only.
- **16 NHL-REF-PP.** Beaudoin, Schulte & Swartz (2016) and Abrevaya & McCulloch (2014) show penalty "evening up". This is a crew-level pregame test; officials must be fetched from NHL gamecenter (free).
- **17 TEAM-SUM-CONSISTENCY.** Forward. Checked Oct 21: the recorder stores `SPREAD`/`TOTAL`/`ML` (Bovada, Pinnacle, FanDuel, ESPN) next to props in `line_snapshot`, so game totals are available. Team totals were not seen.
- **18–21 MLB (2027).** Register before Opening Day.
  - Umpire: the MLB effects register calls historical umpire underreaction "the clearest mechanism-level pricing lead" (E19). An ABS challenge-system regime change means refitting.
  - Park × hand × event indices (E04), lineup-slot PA (E05), temperature (E01–E02).
  - Pooled wind/roof close-residual tests were null (E24/E26), so no blanket wind rule.

## What would change the ranking
- A coverage count for idea 3 (Dabble legs with Pinnacle at the same strike) could move it to #1, or kill it, within a day of recorder data.
- If the Odds API budget is raised above the 10k floor, NBA/NHL historical spreads/moneylines would upgrade ideas 7 and 10 from proxy to exact. Featured-market historical calls cost 10 credits per market per region per snapshot.
