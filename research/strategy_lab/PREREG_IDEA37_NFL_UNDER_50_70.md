# PREREG: IDEA-37, NFL under-side favourites at de-vig .50–.70, forward slates (PAPER ONLY)
Frozen by Strategy Lab at **2026-11-29 06:26:30 PST** (America/Los_Angeles). This is before the first slate (TNF Thursday 2026-12-03).
- **Primary unchanged; secondary amendment dated 2026-11-29 08:30:51 PST** (see "SECONDARY AMENDMENT (IDEA-41)" at the end). The primary freeze time stays 2026-11-29 06:26:30 PST.
- **The commit that adds this file is the proof the rule was frozen first.**
- This freezes a RULE, not a leg list. No legs are selected today.
- Nothing here changes the builder, the engine, picks, Bet Placer, or the Nov 29 tickets T1–T4.

## Slates
- **First slate: TNF Thursday 2026-12-03.** Then the 2026-12-05 / 2026-12-06 weekend, then later NFL slates in date order.
- **Excluded:**
  - Nov 29 NFL (that is IDEA-28)
  - any leg on the Nov 29 tickets T1–T4
  - Dec 4 as a first slate
  - every date before Dec 3

## Universe (same construction as Exp 11)
- Source: paper-trial leg_grades (data/paper_trial_2026-11-06_to_2026-12-05/days/YYYY-MM-DD/leg_grades*.json.gz), loaded with research/strategy_lab/exp11_idea32_under.py `load()`.
- Prices are the asks from the ~11 AM PT build snapshot (candidates.json.gz `frozen_at_pt`).
- Filters:
  - market starts with 'PROP' (two-sided NFL player-prop ladders)
  - league nfl
  - both sides quoted
  - YES graded win/loss
- As in the paper trial, this covers only games that kick off after the snapshot. Sunday 10:00 AM PT games are not in it.
- De-vig: p_yes = yes_ask/(yes_ask + no_ask).
- Direction mapping from Exp 11 (0 mismatches): YES + 'More' = over; **NO + 'Less' = under**.
- **Selected leg:** the under side (NO on "X+") is the de-vig favourite, i.e. p_under = no_ask/(yes_ask+no_ask), with **0.50 ≤ p_under < 0.70**.
- Every such leg is included. **No model selection, no category filter, no line filter.**
- Unique by date + ticker + side.
- Voids, cancellations and scalar settlements are dropped and **counted**. No other exclusions.

## Metric
- Per leg: hit − raw NO ask, where hit = 1 if the under/NO side wins. Reported in pts.
- Pooled mean with a **game-clustered** bootstrap 95% CI (2,000 draws; cluster = date + ticker event segment).
- A night- (slate-) clustered CI is also reported.
- Breakdowns (descriptive, not decisive): by slate, by series, and by ask band within .50–.70.

## Decision rule (fixed now)
| outcome | condition |
|---|---|
| **Pass** | over **≥ 3 slates and ≥ 25 games**, pooled hit − raw ask **≥ +3 pts** with game-clustered CI > 0 |
| **Kill** | pooled forward mean **≤ +1 pt after ≥ 25 games** |
| **Undetermined** | anything else; keep collecting |

- One slate promotes nothing.
- **Even a pass does not put these legs into 1000x combos.** They sit below the 75% combo leg floor, and only Blaine can change that rule. A pass would be reported as a candidate for singles or short combos, for Blaine to decide.

## Base case and known limits
- **Base case: regression to 0.** This cell is the best of many sport × band × side cells in Exp 11.
  - Late de-vig-band +8.97 pts [+2.60, +15.22], n=287, 9 games, the same data as Exp 8.
  - Ask-band +8.23 pts, n=268.
  - Early de-vig-band n=181 (game CI crosses 0; night CI does not); early ask-band n=167.
- The paper trial ends 2026-12-05. **The Dec 6 Sunday slate may have no paper-trial snapshot.**
  - Fallback, if and only if the same builder produces an equivalent ~11 AM PT snapshot plus grades: use it unchanged.
  - Otherwise the slate is recorded as **missing**, not substituted with a different price source.
- Only games kicking off after the ~11 AM PT build count, so the number of NFL games per weekend is limited (about 4–5). Reaching 25 games will likely take 5 or more slates.

---

## SECONDARY AMENDMENT (IDEA-41): weather split. Descriptive, NON-PROMOTING.
Added by Strategy Lab at **2026-11-29 08:30:51 PST** (America/Los_Angeles). This is before any Dec 3 kickoff or outcome, and before any forward game's weather was looked at; no forward IDEA-37 legs exist yet. The commit that adds this section is the proof of order.

**The primary universe, metric, pass rule and kill rule above are unchanged.** This section cannot:
- promote IDEA-37;
- change the primary pass or kill;
- put any leg into 1000x combos;
- change the Nov 29 tickets T1–T4.

The exclusions also stay as they are: no Nov 29 legs, no T1–T4 legs, and Dec 4 cannot be the first slate.

### Why this cut cannot promote anything
- Weather here is **measured at and after kickoff**. That is hindsight relative to a bet decided at the ~11 AM PT snapshot.
- A **tradeable** rule would need archived **forecast** precipitation probability (and forecast wind) captured at about T-3h and at the close, not measured rain.
- At best this cut can motivate a separate future prereg built on archived forecasts. It is kept distinct from W1 (forecast wind only, research/offfeed_edges/PREREG.md) and from NFL09.
- It does **not** use Scout #27's third-party 60%/68%/75% under rates as an expected effect. Those figures are third-party and based on measured, not forecast, weather.

### Venue exposure (the same source W1 uses, so there is no conflicting rule)
- The game's ESPN venue record is taken from `games.indoor` / `games.venue` in research/offfeed_edges/data/offfeed.db, populated by research/offfeed_edges (ESPN scoreboard / `venue.indoor`).
- Overrides come from research/offfeed_edges/data/roof_overrides.json `exclude_venue_names`. That list covers covered/translucent roofs and all retractables (SoFi, Allegiant, U.S. Bank, Ford Field, Superdome, AT&T, Lucas Oil, Mercedes-Benz, NRG, State Farm, …).
- Each game falls into one of three classes:
  - **OUTDOOR**: ESPN indoor = 0 and the venue is not in the override list. The new Highmark Stadium counts as OUTDOOR, as in W1a; no wind attenuation is applied here.
  - **INDOOR**: ESPN indoor = 1.
  - **ROOF-UNKNOWN**: ESPN indoor = 0 but the venue is in the override list (roof state unknown pregame).
- If a venue is missing from offfeed.db, ESPN's public event summary `gameInfo.venue.indoor` for that game is used, with the same override list.
- Neutral or international sites follow the same rules (Wembley and Tottenham are in the override list → ROOF-UNKNOWN).

### Measured weather (fixed now)
- **Source:** NOAA ASOS hourly METAR observations via the Iowa Environmental Mesonet ASOS archive (public, mesonet.agron.iastate.edu). Fallback: NOAA GHCNh for the same station.
- **Station:** the ASOS station nearest to the venue coordinates in research/offfeed_edges/data/venue_coords.json (city-geocode coordinates), by great-circle distance.
  - If that station has no observation in the window, use the next nearest station within 30 km.
  - Otherwise the game is **WEATHER-UNKNOWN**: excluded from the weather cells and counted.
  - The station ID and distance are recorded per game.
- **Window:** observations with valid time in [kickoff, kickoff + 3 h] UTC, where kickoff is the scheduled kickoff from the /milestones start_date. This is the same window W1 uses.
- **WET:** summed hourly liquid-equivalent precipitation (METAR p01i) over the window ≥ 0.01 in. Trace ("T") counts as 0. Snow and sleet count through their liquid equivalent. If p01i is missing for every observation in the window → WEATHER-UNKNOWN. Otherwise **DRY**.
- **WINDY:** mean sustained wind over the window's observations (sknt × 1.15078 mph) ≥ 15 mph. Gusts are ignored.
- INDOOR and ROOF-UNKNOWN games are not assigned weather.

### Cells (all use the primary legs exactly as selected by the primary rule)
- **(a)** OUTDOOR vs INDOOR vs ROOF-UNKNOWN.
- **(b)** OUTDOOR-WET vs OUTDOOR-DRY (precipitation only, kept separate from wind).
- **(c)** OUTDOOR 2×2: WET×WINDY, WET×CALM, DRY×WINDY, DRY×CALM (descriptive).
- **Headline contrast:** "WET/WINDY" = OUTDOOR and (WET or WINDY), versus "DRY/INDOOR" = INDOOR, plus OUTDOOR that is DRY and not WINDY. ROOF-UNKNOWN and WEATHER-UNKNOWN games are reported but kept out of the contrast.

### Metric
- Same as the primary: per leg, hit − raw NO ask, in pts.
- Per cell: n legs, n games, mean, and a game-clustered bootstrap 95% CI (2,000 draws).
- Contrast: C = mean(WET/WINDY) − mean(DRY/INDOOR), with a game-clustered bootstrap that resamples games within each group.
- **This cut can only motivate a separate future prereg (on archived forecasts) if C ≥ +5 pts with the CI excluding 0.** Otherwise it is noted and dropped.
- It is reported at the same time as the primary results.

### Expected sample (honest)
- December slates have few outdoor rain games.
- Only games kicking off after the ~11 AM PT build are in the universe, so there are about 4–5 games per weekend.
- The WET cell will probably hold a handful of games, and the CI will almost certainly include 0.
