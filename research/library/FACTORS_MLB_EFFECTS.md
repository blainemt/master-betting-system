# MLB effect-size register — deepening pass

Research date: October 21, 2026. Companion to `research/library/FACTORS_MLB.md`; that file is unchanged. This register separates measured outcomes, physical simulations, reliability heuristics, descriptive park indices, and betting returns. They are not interchangeable.

**High confidence:** the strongest additions are actual handedness-by-event park indices, lineup-slot exposure, day/night temperature estimates, pitch-model role differences, and framing-to-K/BB coefficients. **High confidence:** none establishes an executable current MLB prop edge. **Medium confidence:** historical umpire underreaction warrants a fresh test; it does not justify importing a human-only coefficient into the ABS regime [E19,E27,E32].

## Scope, verification, and local audit

Read the first-pass file, relevant MLB portions of `research/PAPERS_REVIEW.md` and `research/STRATEGY_CONCLUSIONS.md`; searched `research/NEGATIVE_RESULTS.md`, `research/edge_lab/HYPOTHESES*.md`, `research/edge_lab/RESULTS*.md`, and `research/projection/RESULTS.md`. The MLB transfer hypotheses in `research/edge_lab/HYPOTHESES_R2.md` were unavailable for price qualification, not demonstrated failures. The local April-under discussion in `research/STRATEGY_CONCLUSIONS.md` is not independent replication and is not promoted to external evidence here. **Confidence: High.**

Code search: `rg -n -i 'mlb|baseball|statcast|platoon|humidor|csw|umpire|batting.order|bullpen' models feeds recorder edge_lab picks.py -g '*.py'` found no MLB implementation. Searches included the requested `models/projection_v4`, `models/nhl_r2`, and `models/v2` descendants. **Every “No” in the tables means no implementation found in this scope.** Generic other-sport projection or quote code is not evidence of using an MLB factor. No function path is supplied when no matching implementation exists. **Confidence: High.**

All bibliography URLs were fetched/opened during this run. Successful resolution does not imply full-text access; abstract-only entries are identified. Firecrawl was rate-limited and subsequently exhausted its credits; live web search and direct HTTP reads supplied the remaining evidence. No inaccessible table is reconstructed from memory. Source IDs below resolve to full author, year, title, venue, URL, and access notes in Sources.

Table conventions:

- **Unknown** pricing means no verified factor-specific comparison with actual betting prices; it never means unpriced. **Partly** means historical evidence of incomplete adjustment. **Yes (sample)** means a study found no detectable residual for its tested rule, not proof of universal efficiency.
- **High** confidence concerns a documented number/definition; **Medium** concerns observational transport or a historical heuristic; **Low** concerns selected vendor splits or missing estimates. Confidence does not certify profit.
- ± denotes the source's stated uncertainty type, specified locally. “Points” of wOBA use the source's scaled presentation; do not read them as strikeout percentage points.
- Costs refer to observed public access. “Free public” does not promise an API service-level agreement, export entitlement, or commercial redistribution rights. Unverified commercial subscriptions are **price not verified**, not invented dollar amounts.
- “No quantified evidence found” means not found in the inspected evidence; it is not an estimate of no effect. Missing sample size/year is disclosed rather than inferred.

## Data keys used in each register row

Each key below expands to an exact endpoint and cost. Row references are part of the data-source cell, not generic recommendations.

| Key | Exact endpoint / fields | Cost and verification |
|---|---|---|
| SC | `https://baseballsavant.mlb.com/statcast_search/csv`; schema `https://baseballsavant.mlb.com/csv-docs`; `pitcher`, `batter`, `stand`, `p_throws`, `events`, `description`, `pitch_type`, velocity/movement/release/contact fields | Free public; schema opened [E28]. Request terminal PA events for K/BB rates; pitch rows are not BF. |
| API | `https://statsapi.mlb.com/api/v1/schedule?sportId=1&date=2025-07-01`; `https://statsapi.mlb.com/api/v1.1/game/777283/feed/live`; reusable path `/api/v1.1/game/{gamePk}/feed/live`, `gameData.weather`, `liveData.boxscore`, `liveData.plays` | Free public; both examples HTTP 200 [E29]. Includes weather, participants, batting-order IDs, pitch counts, substitutions, scoring, officials. Archive pregame snapshots. |
| PF-L / PF-R | `https://baseballsavant.mlb.com/leaderboard/statcast-park-factors?year=2025&batSide=L` and the same with `batSide=R`; parse embedded `var data` | Free public; both HTTP 200; actual `year_range`, side, sample and indices extracted [E04]. These queries returned rolling windows, not single-season values. |
| FR | `https://baseballsavant.mlb.com/leaderboard/catcher-framing` | Free public; HTTP 200 [E30]. Historical Cross coefficients use a different model [E12]; do not substitute metrics blindly. |
| OAA | `https://baseballsavant.mlb.com/leaderboard/outs_above_average` | Free public; HTTP 200 [E31]. Reconstruct expected fielding lineup before using season totals. |
| ABS | `https://baseballsavant.mlb.com/abs` | Free public; HTTP 200 [E32]. ABS challenge events and regime-aware metrics; historical Triple-A comparison in [E27]. |
| WX | `https://www.weather.gov/documentation/services-web-api`; endpoint family `https://api.weather.gov/points/{lat},{lon}`, then returned `forecastHourly` | Free NWS service [E33]. Documentation opened. This run verified the documentation, not every stadium coordinate or historical forecast vintage. |
| FG+ | FanGraphs public pitching leaderboards, linked from `https://library.fangraphs.com/pitching/stuff-location-and-pitching-primer/`; SC fields for raw inputs | Public primer free; exact bulk-export/API entitlement and paid membership price not verified [E10]. Raw Statcast does not reproduce proprietary fitted grades by itself. |
| ODDS | Research-study lines: ESPN last consensus total for vendor studies; historical sources specified separately in the market table | Public study tables free [E24–E26]; no current historical-odds API contract or bulk price verified. App must obtain actual timestamped offers and prices. |

## Temperature, air density, and storage physics

**High confidence:** Nathan's verified carry estimate is **0.33 ft/°F**, not the remembered larger value, for his specified long-fly trajectory [E01]. Weather changes airborne carry; storage changes the ball's collision properties. Do not add every published adjustment to a park factor that already contains its average environment. **Confidence: High** on avoiding double counting; **Medium** on transporting a physical estimate to a future ball specification.

| Factor | Exact granularity bucket | Quantified effect, units, sample / years | Source | Priced? | Endpoint + cost | Code | Confidence |
|---|---|---|---|---|---|---|---|
| Air temperature → carry | Long fly, exit velocity 104 mph, launch angle 28°, approximately 400-ft flight | +0.33 ft per +1°F; trajectory-calculator result, not a regression across all batted balls | E01 | Unknown for HR props; totals test E18 is a different estimand | SC + WX; free public | No | High for stated simulation |
| Air temperature → HR | Open-air contact; launch parameters held fixed | About +1% relative HR per +1°F; pooled GAM over 2017–2022 | E01 | Unknown for props; historical totals underadjustment E18 | SC + WX; free public | No | Medium for transport |
| Temperature → game HR | Non-domed parks, daily maximum temperature | +1.96% HR/°C; 95% CI 1.5–2.4%; more than 100,000 games, 1962–2019 | E02 | Partly historically for air density, E18; not this coefficient | API weather + WX; free public | No | High for report; Medium causal transport |
| Temperature → game HR | Day games, non-domed parks | +2.4% HR/°C; same game-level study; subgroup count not stated in inspected text | E02 | Unknown for day-specific residuals | API + WX; free public | No | Medium |
| Temperature → game HR | Night games, non-domed parks | +1.7% HR/°C; same study; subgroup count not stated | E02 | Unknown for night-specific residuals | API + WX; free public | No | Medium |
| Temperature → airborne HR probability | Launch-speed/angle-controlled line drives and fly balls | +0.16 percentage point/°C, CI 0.14–0.19; more than 240,000 BBE, 2015–2019 | E02 | Unknown; conditional BBE probability is not pregame HR probability | SC contact + WX; free public | No | Medium |
| Temperature → HR count | Game model, 2015–2019 only | +0.044 HR/game/°C, CI 0.031–0.056 | E02 | Unknown for this coefficient | SC + WX; free public | No | Medium |
| Temperature → HR count | BBE model, 2015–2019 only | +0.041 HR/game/°C, CI 0.034–0.048 | E02 | Unknown; alternative estimate, not additive to previous row | SC + WX; free public | No | Medium |
| Humidor → coefficient of restitution | Storage RH increases 30%→50% | COR −0.024, approximately −4.5%; official MLB-ball laboratory experiment; groups of six balls | E03 | Unknown; storage physics is not a betting test | API venue for regime tagging; storage settings require separately sourced records; public game feed free | No | High lab / Medium game transport |
| Humidor → exit speed | Same storage change; assumed comparable COR response at ball-bat collision speed | Approximately −2.5 mph predicted batted-ball speed | E03 | Unknown | SC exit velocity; free public; storage provenance unavailable from SC | No | Medium |
| Humidor → carry | Same change; typical long fly | Approximately −14 ft; model calculation | E03 | Unknown | SC distance/contact + venue regime; free public | No | Medium |
| Humidor → HR | Same change; illustrative typical HR distance 380 ft | Approximately −25% HR probability; physics-based calculation, not an isolated before/after causal estimate | E03 | Unknown | SC HR + venue/storage regime; free public | No | Medium |
| Stored-ball temperature → COR | Ball storage 70°F→35°F | COR lower by 0.018, or 3.3%; laboratory setting | E03 | Unknown | No public per-game storage-temperature endpoint verified; API venue tagging free | No | High lab / Low operational |
| Storage RH → mass | RH 33%→75% | Ball weight +3.8%; laboratory conditioning | E03 | Unknown | No operational ball-moisture endpoint verified; venue tagging API free | No | High lab / Low operational |

Nathan's seasonal sensitivity table below is a **counterfactual applied to observed contact**, not raw hot-versus-cold scoring [E01]. All rows use SC + WX (free public), have no code implementation, and **Unknown** factor-specific prop pricing.

| Factor | Bucket | Actual HR | Predicted at observed T | Predicted T +5°F | Predicted T −5°F | % HR change / °F | Source | Priced? | Endpoint + cost | Code | Confidence |
|---|---|---:|---:|---:|---:|---:|---|---|---|---|---|
| Temperature–HR sensitivity | Open-air 2017 | 5,224 | 5,226 | 5,476 | 4,981 | 0.95 | E01 | Unknown | SC + WX; free | No | Medium |
| Temperature–HR sensitivity | Open-air 2018 | 4,742 | 4,742 | 4,986 | 4,509 | 1.01 | E01 | Unknown | SC + WX; free | No | Medium |
| Temperature–HR sensitivity | Open-air 2019 | 5,550 | 5,552 | 5,810 | 5,297 | 0.92 | E01 | Unknown | SC + WX; free | No | Medium |
| Temperature–HR sensitivity | Open-air 2020 | 1,913 | 1,913 | 2,005 | 1,823 | 0.95 | E01 | Unknown | SC + WX; free | No | Medium |
| Temperature–HR sensitivity | Open-air 2021 | 4,970 | 4,971 | 5,201 | 4,742 | 0.92 | E01 | Unknown | SC + WX; free | No | Medium |
| Temperature–HR sensitivity | Open-air 2022 | 3,538 | 3,538 | 3,725 | 3,359 | 1.04 | E01 | Unknown | SC + WX; free | No | Medium |

## Handedness × park × event: actual Savant estimates

These are **descriptive adjusted event-frequency indices**, not independent causal effects or gambling returns. Savant compares the same batters/pitchers in the selected venue with their results elsewhere, controlling handedness [E04]. Index normalization and interpretation come from [E04]. The endpoint's actual data window is printed in each row; a requested `year` alone does not mean a single-season estimate. `n_pa` is the leaderboard's displayed exposure field, **not event count, independent sample size, or effective sample size**. No standard errors were supplied.

The following tables preserve all returned venue/hand rows and the distinct event types. **Confidence: High** for extracted values and interpretation; **Medium/Low** for future portability, especially renovations and temporary homes. The source response omitted venues not returned under these filters; missing venues are not neutral parks. Historical park names are retained from the live source. **Unknown** pricing for every row: no verified handedness-by-park prop-price residual study was located. Park-wide weather studies below do not establish whether these hand/event indices are priced.

### L-hand batting: event-specific park indices [E04]

| Factor | Exact bucket / window | Quantified effect: index; relative frequency vs normalization | Displayed n_pa | Source | Priced? | Endpoint + cost | Code | Confidence |
|---|---|---|---:|---|---|---|---|---|
| Park → Runs | American Family Field; L batting; 2023-2025; all conditions | 92; -8% (index conversion, not causal uplift) | 24,214 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Hits | American Family Field; L batting; 2023-2025; all conditions | 93; -7% (index conversion, not causal uplift) | 24,214 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Singles | American Family Field; L batting; 2023-2025; all conditions | 96; -4% (index conversion, not causal uplift) | 24,214 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Doubles | American Family Field; L batting; 2023-2025; all conditions | 78; -22% (index conversion, not causal uplift) | 24,214 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Triples | American Family Field; L batting; 2023-2025; all conditions | 105; +5% (index conversion, not causal uplift) | 24,214 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → HR | American Family Field; L batting; 2023-2025; all conditions | 100; +0% (index conversion, not causal uplift) | 24,214 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → BB | American Family Field; L batting; 2023-2025; all conditions | 108; +8% (index conversion, not causal uplift) | 24,214 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Strikeouts | American Family Field; L batting; 2023-2025; all conditions | 112; +12% (index conversion, not causal uplift) | 24,214 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Runs | Angel Stadium; L batting; 2023-2025; all conditions | 96; -4% (index conversion, not causal uplift) | 20,395 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Hits | Angel Stadium; L batting; 2023-2025; all conditions | 95; -5% (index conversion, not causal uplift) | 20,395 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Singles | Angel Stadium; L batting; 2023-2025; all conditions | 95; -5% (index conversion, not causal uplift) | 20,395 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Doubles | Angel Stadium; L batting; 2023-2025; all conditions | 86; -14% (index conversion, not causal uplift) | 20,395 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Triples | Angel Stadium; L batting; 2023-2025; all conditions | 100; +0% (index conversion, not causal uplift) | 20,395 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → HR | Angel Stadium; L batting; 2023-2025; all conditions | 109; +9% (index conversion, not causal uplift) | 20,395 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → BB | Angel Stadium; L batting; 2023-2025; all conditions | 103; +3% (index conversion, not causal uplift) | 20,395 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Strikeouts | Angel Stadium; L batting; 2023-2025; all conditions | 103; +3% (index conversion, not causal uplift) | 20,395 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Runs | Busch Stadium; L batting; 2023-2025; all conditions | 98; -2% (index conversion, not causal uplift) | 22,747 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Hits | Busch Stadium; L batting; 2023-2025; all conditions | 103; +3% (index conversion, not causal uplift) | 22,747 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Singles | Busch Stadium; L batting; 2023-2025; all conditions | 107; +7% (index conversion, not causal uplift) | 22,747 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Doubles | Busch Stadium; L batting; 2023-2025; all conditions | 100; +0% (index conversion, not causal uplift) | 22,747 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Triples | Busch Stadium; L batting; 2023-2025; all conditions | 78; -22% (index conversion, not causal uplift) | 22,747 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → HR | Busch Stadium; L batting; 2023-2025; all conditions | 89; -11% (index conversion, not causal uplift) | 22,747 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → BB | Busch Stadium; L batting; 2023-2025; all conditions | 95; -5% (index conversion, not causal uplift) | 22,747 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Strikeouts | Busch Stadium; L batting; 2023-2025; all conditions | 91; -9% (index conversion, not causal uplift) | 22,747 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Runs | Chase Field; L batting; 2023-2025; all conditions | 102; +2% (index conversion, not causal uplift) | 26,491 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Hits | Chase Field; L batting; 2023-2025; all conditions | 103; +3% (index conversion, not causal uplift) | 26,491 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Singles | Chase Field; L batting; 2023-2025; all conditions | 103; +3% (index conversion, not causal uplift) | 26,491 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Doubles | Chase Field; L batting; 2023-2025; all conditions | 110; +10% (index conversion, not causal uplift) | 26,491 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Triples | Chase Field; L batting; 2023-2025; all conditions | 222; +122% (index conversion, not causal uplift) | 26,491 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → HR | Chase Field; L batting; 2023-2025; all conditions | 77; -23% (index conversion, not causal uplift) | 26,491 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → BB | Chase Field; L batting; 2023-2025; all conditions | 98; -2% (index conversion, not causal uplift) | 26,491 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Strikeouts | Chase Field; L batting; 2023-2025; all conditions | 95; -5% (index conversion, not causal uplift) | 26,491 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Runs | Citi Field; L batting; 2023-2025; all conditions | 96; -4% (index conversion, not causal uplift) | 25,238 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Hits | Citi Field; L batting; 2023-2025; all conditions | 93; -7% (index conversion, not causal uplift) | 25,238 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Singles | Citi Field; L batting; 2023-2025; all conditions | 93; -7% (index conversion, not causal uplift) | 25,238 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Doubles | Citi Field; L batting; 2023-2025; all conditions | 93; -7% (index conversion, not causal uplift) | 25,238 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Triples | Citi Field; L batting; 2023-2025; all conditions | 64; -36% (index conversion, not causal uplift) | 25,238 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → HR | Citi Field; L batting; 2023-2025; all conditions | 98; -2% (index conversion, not causal uplift) | 25,238 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → BB | Citi Field; L batting; 2023-2025; all conditions | 110; +10% (index conversion, not causal uplift) | 25,238 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Strikeouts | Citi Field; L batting; 2023-2025; all conditions | 103; +3% (index conversion, not causal uplift) | 25,238 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Runs | Citizens Bank Park; L batting; 2023-2025; all conditions | 106; +6% (index conversion, not causal uplift) | 24,108 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Hits | Citizens Bank Park; L batting; 2023-2025; all conditions | 101; +1% (index conversion, not causal uplift) | 24,108 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Singles | Citizens Bank Park; L batting; 2023-2025; all conditions | 97; -3% (index conversion, not causal uplift) | 24,108 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Doubles | Citizens Bank Park; L batting; 2023-2025; all conditions | 92; -8% (index conversion, not causal uplift) | 24,108 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Triples | Citizens Bank Park; L batting; 2023-2025; all conditions | 103; +3% (index conversion, not causal uplift) | 24,108 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → HR | Citizens Bank Park; L batting; 2023-2025; all conditions | 128; +28% (index conversion, not causal uplift) | 24,108 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → BB | Citizens Bank Park; L batting; 2023-2025; all conditions | 104; +4% (index conversion, not causal uplift) | 24,108 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Strikeouts | Citizens Bank Park; L batting; 2023-2025; all conditions | 104; +4% (index conversion, not causal uplift) | 24,108 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Runs | Comerica Park; L batting; 2023-2025; all conditions | 100; +0% (index conversion, not causal uplift) | 23,488 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Hits | Comerica Park; L batting; 2023-2025; all conditions | 101; +1% (index conversion, not causal uplift) | 23,488 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Singles | Comerica Park; L batting; 2023-2025; all conditions | 102; +2% (index conversion, not causal uplift) | 23,488 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Doubles | Comerica Park; L batting; 2023-2025; all conditions | 91; -9% (index conversion, not causal uplift) | 23,488 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Triples | Comerica Park; L batting; 2023-2025; all conditions | 200; +100% (index conversion, not causal uplift) | 23,488 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → HR | Comerica Park; L batting; 2023-2025; all conditions | 99; -1% (index conversion, not causal uplift) | 23,488 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → BB | Comerica Park; L batting; 2023-2025; all conditions | 94; -6% (index conversion, not causal uplift) | 23,488 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Strikeouts | Comerica Park; L batting; 2023-2025; all conditions | 101; +1% (index conversion, not causal uplift) | 23,488 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Runs | Coors Field; L batting; 2023-2025; all conditions | 125; +25% (index conversion, not causal uplift) | 21,670 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Hits | Coors Field; L batting; 2023-2025; all conditions | 115; +15% (index conversion, not causal uplift) | 21,670 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Singles | Coors Field; L batting; 2023-2025; all conditions | 115; +15% (index conversion, not causal uplift) | 21,670 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Doubles | Coors Field; L batting; 2023-2025; all conditions | 117; +17% (index conversion, not causal uplift) | 21,670 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Triples | Coors Field; L batting; 2023-2025; all conditions | 171; +71% (index conversion, not causal uplift) | 21,670 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → HR | Coors Field; L batting; 2023-2025; all conditions | 105; +5% (index conversion, not causal uplift) | 21,670 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → BB | Coors Field; L batting; 2023-2025; all conditions | 110; +10% (index conversion, not causal uplift) | 21,670 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Strikeouts | Coors Field; L batting; 2023-2025; all conditions | 91; -9% (index conversion, not causal uplift) | 21,670 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Runs | Daikin Park; L batting; 2023-2025; all conditions | 104; +4% (index conversion, not causal uplift) | 19,019 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Hits | Daikin Park; L batting; 2023-2025; all conditions | 100; +0% (index conversion, not causal uplift) | 19,019 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Singles | Daikin Park; L batting; 2023-2025; all conditions | 98; -2% (index conversion, not causal uplift) | 19,019 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Doubles | Daikin Park; L batting; 2023-2025; all conditions | 96; -4% (index conversion, not causal uplift) | 19,019 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Triples | Daikin Park; L batting; 2023-2025; all conditions | 107; +7% (index conversion, not causal uplift) | 19,019 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → HR | Daikin Park; L batting; 2023-2025; all conditions | 110; +10% (index conversion, not causal uplift) | 19,019 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → BB | Daikin Park; L batting; 2023-2025; all conditions | 106; +6% (index conversion, not causal uplift) | 19,019 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Strikeouts | Daikin Park; L batting; 2023-2025; all conditions | 105; +5% (index conversion, not causal uplift) | 19,019 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Runs | Fenway Park; L batting; 2023-2025; all conditions | 117; +17% (index conversion, not causal uplift) | 26,726 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Hits | Fenway Park; L batting; 2023-2025; all conditions | 110; +10% (index conversion, not causal uplift) | 26,726 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Singles | Fenway Park; L batting; 2023-2025; all conditions | 106; +6% (index conversion, not causal uplift) | 26,726 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Doubles | Fenway Park; L batting; 2023-2025; all conditions | 145; +45% (index conversion, not causal uplift) | 26,726 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Triples | Fenway Park; L batting; 2023-2025; all conditions | 92; -8% (index conversion, not causal uplift) | 26,726 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → HR | Fenway Park; L batting; 2023-2025; all conditions | 88; -12% (index conversion, not causal uplift) | 26,726 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → BB | Fenway Park; L batting; 2023-2025; all conditions | 98; -2% (index conversion, not causal uplift) | 26,726 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Strikeouts | Fenway Park; L batting; 2023-2025; all conditions | 88; -12% (index conversion, not causal uplift) | 26,726 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Runs | Globe Life Field; L batting; 2023-2025; all conditions | 94; -6% (index conversion, not causal uplift) | 24,271 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Hits | Globe Life Field; L batting; 2023-2025; all conditions | 98; -2% (index conversion, not causal uplift) | 24,271 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Singles | Globe Life Field; L batting; 2023-2025; all conditions | 98; -2% (index conversion, not causal uplift) | 24,271 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Doubles | Globe Life Field; L batting; 2023-2025; all conditions | 99; -1% (index conversion, not causal uplift) | 24,271 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Triples | Globe Life Field; L batting; 2023-2025; all conditions | 65; -35% (index conversion, not causal uplift) | 24,271 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → HR | Globe Life Field; L batting; 2023-2025; all conditions | 102; +2% (index conversion, not causal uplift) | 24,271 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → BB | Globe Life Field; L batting; 2023-2025; all conditions | 100; +0% (index conversion, not causal uplift) | 24,271 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Strikeouts | Globe Life Field; L batting; 2023-2025; all conditions | 99; -1% (index conversion, not causal uplift) | 24,271 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Runs | Great American Ball Park; L batting; 2023-2025; all conditions | 106; +6% (index conversion, not causal uplift) | 21,450 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Hits | Great American Ball Park; L batting; 2023-2025; all conditions | 100; +0% (index conversion, not causal uplift) | 21,450 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Singles | Great American Ball Park; L batting; 2023-2025; all conditions | 95; -5% (index conversion, not causal uplift) | 21,450 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Doubles | Great American Ball Park; L batting; 2023-2025; all conditions | 99; -1% (index conversion, not causal uplift) | 21,450 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Triples | Great American Ball Park; L batting; 2023-2025; all conditions | 93; -7% (index conversion, not causal uplift) | 21,450 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → HR | Great American Ball Park; L batting; 2023-2025; all conditions | 127; +27% (index conversion, not causal uplift) | 21,450 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → BB | Great American Ball Park; L batting; 2023-2025; all conditions | 101; +1% (index conversion, not causal uplift) | 21,450 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Strikeouts | Great American Ball Park; L batting; 2023-2025; all conditions | 106; +6% (index conversion, not causal uplift) | 21,450 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Runs | Kauffman Stadium; L batting; 2023-2025; all conditions | 100; +0% (index conversion, not causal uplift) | 23,599 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Hits | Kauffman Stadium; L batting; 2023-2025; all conditions | 102; +2% (index conversion, not causal uplift) | 23,599 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Singles | Kauffman Stadium; L batting; 2023-2025; all conditions | 102; +2% (index conversion, not causal uplift) | 23,599 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Doubles | Kauffman Stadium; L batting; 2023-2025; all conditions | 114; +14% (index conversion, not causal uplift) | 23,599 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Triples | Kauffman Stadium; L batting; 2023-2025; all conditions | 180; +80% (index conversion, not causal uplift) | 23,599 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → HR | Kauffman Stadium; L batting; 2023-2025; all conditions | 74; -26% (index conversion, not causal uplift) | 23,599 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → BB | Kauffman Stadium; L batting; 2023-2025; all conditions | 104; +4% (index conversion, not causal uplift) | 23,599 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Strikeouts | Kauffman Stadium; L batting; 2023-2025; all conditions | 87; -13% (index conversion, not causal uplift) | 23,599 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Runs | Nationals Park; L batting; 2023-2025; all conditions | 104; +4% (index conversion, not causal uplift) | 25,747 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Hits | Nationals Park; L batting; 2023-2025; all conditions | 106; +6% (index conversion, not causal uplift) | 25,747 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Singles | Nationals Park; L batting; 2023-2025; all conditions | 111; +11% (index conversion, not causal uplift) | 25,747 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Doubles | Nationals Park; L batting; 2023-2025; all conditions | 100; +0% (index conversion, not causal uplift) | 25,747 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Triples | Nationals Park; L batting; 2023-2025; all conditions | 89; -11% (index conversion, not causal uplift) | 25,747 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → HR | Nationals Park; L batting; 2023-2025; all conditions | 97; -3% (index conversion, not causal uplift) | 25,747 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → BB | Nationals Park; L batting; 2023-2025; all conditions | 91; -9% (index conversion, not causal uplift) | 25,747 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Strikeouts | Nationals Park; L batting; 2023-2025; all conditions | 86; -14% (index conversion, not causal uplift) | 25,747 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Runs | Oracle Park; L batting; 2023-2025; all conditions | 92; -8% (index conversion, not causal uplift) | 23,449 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Hits | Oracle Park; L batting; 2023-2025; all conditions | 100; +0% (index conversion, not causal uplift) | 23,449 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Singles | Oracle Park; L batting; 2023-2025; all conditions | 104; +4% (index conversion, not causal uplift) | 23,449 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Doubles | Oracle Park; L batting; 2023-2025; all conditions | 102; +2% (index conversion, not causal uplift) | 23,449 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Triples | Oracle Park; L batting; 2023-2025; all conditions | 121; +21% (index conversion, not causal uplift) | 23,449 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → HR | Oracle Park; L batting; 2023-2025; all conditions | 78; -22% (index conversion, not causal uplift) | 23,449 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → BB | Oracle Park; L batting; 2023-2025; all conditions | 93; -7% (index conversion, not causal uplift) | 23,449 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Strikeouts | Oracle Park; L batting; 2023-2025; all conditions | 99; -1% (index conversion, not causal uplift) | 23,449 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Runs | Oriole Park at Camden Yards; L batting; 2023-2025; all conditions | 106; +6% (index conversion, not causal uplift) | 27,003 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Hits | Oriole Park at Camden Yards; L batting; 2023-2025; all conditions | 104; +4% (index conversion, not causal uplift) | 27,003 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Singles | Oriole Park at Camden Yards; L batting; 2023-2025; all conditions | 103; +3% (index conversion, not causal uplift) | 27,003 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Doubles | Oriole Park at Camden Yards; L batting; 2023-2025; all conditions | 92; -8% (index conversion, not causal uplift) | 27,003 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Triples | Oriole Park at Camden Yards; L batting; 2023-2025; all conditions | 93; -7% (index conversion, not causal uplift) | 27,003 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → HR | Oriole Park at Camden Yards; L batting; 2023-2025; all conditions | 126; +26% (index conversion, not causal uplift) | 27,003 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → BB | Oriole Park at Camden Yards; L batting; 2023-2025; all conditions | 93; -7% (index conversion, not causal uplift) | 27,003 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Strikeouts | Oriole Park at Camden Yards; L batting; 2023-2025; all conditions | 96; -4% (index conversion, not causal uplift) | 27,003 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Runs | PNC Park; L batting; 2023-2025; all conditions | 100; +0% (index conversion, not causal uplift) | 22,460 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Hits | PNC Park; L batting; 2023-2025; all conditions | 101; +1% (index conversion, not causal uplift) | 22,460 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Singles | PNC Park; L batting; 2023-2025; all conditions | 99; -1% (index conversion, not causal uplift) | 22,460 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Doubles | PNC Park; L batting; 2023-2025; all conditions | 122; +22% (index conversion, not causal uplift) | 22,460 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Triples | PNC Park; L batting; 2023-2025; all conditions | 78; -22% (index conversion, not causal uplift) | 22,460 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → HR | PNC Park; L batting; 2023-2025; all conditions | 87; -13% (index conversion, not causal uplift) | 22,460 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → BB | PNC Park; L batting; 2023-2025; all conditions | 100; +0% (index conversion, not causal uplift) | 22,460 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Strikeouts | PNC Park; L batting; 2023-2025; all conditions | 96; -4% (index conversion, not causal uplift) | 22,460 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Runs | Petco Park; L batting; 2023-2025; all conditions | 92; -8% (index conversion, not causal uplift) | 24,997 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Hits | Petco Park; L batting; 2023-2025; all conditions | 95; -5% (index conversion, not causal uplift) | 24,997 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Singles | Petco Park; L batting; 2023-2025; all conditions | 97; -3% (index conversion, not causal uplift) | 24,997 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Doubles | Petco Park; L batting; 2023-2025; all conditions | 98; -2% (index conversion, not causal uplift) | 24,997 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Triples | Petco Park; L batting; 2023-2025; all conditions | 57; -43% (index conversion, not causal uplift) | 24,997 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → HR | Petco Park; L batting; 2023-2025; all conditions | 89; -11% (index conversion, not causal uplift) | 24,997 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → BB | Petco Park; L batting; 2023-2025; all conditions | 104; +4% (index conversion, not causal uplift) | 24,997 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Strikeouts | Petco Park; L batting; 2023-2025; all conditions | 99; -1% (index conversion, not causal uplift) | 24,997 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Runs | Progressive Field; L batting; 2023-2025; all conditions | 92; -8% (index conversion, not causal uplift) | 29,659 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Hits | Progressive Field; L batting; 2023-2025; all conditions | 98; -2% (index conversion, not causal uplift) | 29,659 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Singles | Progressive Field; L batting; 2023-2025; all conditions | 99; -1% (index conversion, not causal uplift) | 29,659 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Doubles | Progressive Field; L batting; 2023-2025; all conditions | 102; +2% (index conversion, not causal uplift) | 29,659 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Triples | Progressive Field; L batting; 2023-2025; all conditions | 50; -50% (index conversion, not causal uplift) | 29,659 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → HR | Progressive Field; L batting; 2023-2025; all conditions | 94; -6% (index conversion, not causal uplift) | 29,659 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → BB | Progressive Field; L batting; 2023-2025; all conditions | 95; -5% (index conversion, not causal uplift) | 29,659 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Strikeouts | Progressive Field; L batting; 2023-2025; all conditions | 97; -3% (index conversion, not causal uplift) | 29,659 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Runs | Rate Field; L batting; 2023-2025; all conditions | 100; +0% (index conversion, not causal uplift) | 23,710 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Hits | Rate Field; L batting; 2023-2025; all conditions | 98; -2% (index conversion, not causal uplift) | 23,710 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Singles | Rate Field; L batting; 2023-2025; all conditions | 102; +2% (index conversion, not causal uplift) | 23,710 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Doubles | Rate Field; L batting; 2023-2025; all conditions | 89; -11% (index conversion, not causal uplift) | 23,710 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Triples | Rate Field; L batting; 2023-2025; all conditions | 78; -22% (index conversion, not causal uplift) | 23,710 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → HR | Rate Field; L batting; 2023-2025; all conditions | 96; -4% (index conversion, not causal uplift) | 23,710 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → BB | Rate Field; L batting; 2023-2025; all conditions | 109; +9% (index conversion, not causal uplift) | 23,710 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Strikeouts | Rate Field; L batting; 2023-2025; all conditions | 98; -2% (index conversion, not causal uplift) | 23,710 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Runs | Rogers Centre; L batting; 2023-2025; all conditions | 96; -4% (index conversion, not causal uplift) | 22,506 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Hits | Rogers Centre; L batting; 2023-2025; all conditions | 96; -4% (index conversion, not causal uplift) | 22,506 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Singles | Rogers Centre; L batting; 2023-2025; all conditions | 91; -9% (index conversion, not causal uplift) | 22,506 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Doubles | Rogers Centre; L batting; 2023-2025; all conditions | 108; +8% (index conversion, not causal uplift) | 22,506 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Triples | Rogers Centre; L batting; 2023-2025; all conditions | 76; -24% (index conversion, not causal uplift) | 22,506 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → HR | Rogers Centre; L batting; 2023-2025; all conditions | 102; +2% (index conversion, not causal uplift) | 22,506 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → BB | Rogers Centre; L batting; 2023-2025; all conditions | 99; -1% (index conversion, not causal uplift) | 22,506 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Strikeouts | Rogers Centre; L batting; 2023-2025; all conditions | 107; +7% (index conversion, not causal uplift) | 22,506 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Runs | T-Mobile Park; L batting; 2023-2025; all conditions | 86; -14% (index conversion, not causal uplift) | 24,825 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Hits | T-Mobile Park; L batting; 2023-2025; all conditions | 93; -7% (index conversion, not causal uplift) | 24,825 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Singles | T-Mobile Park; L batting; 2023-2025; all conditions | 93; -7% (index conversion, not causal uplift) | 24,825 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Doubles | T-Mobile Park; L batting; 2023-2025; all conditions | 94; -6% (index conversion, not causal uplift) | 24,825 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Triples | T-Mobile Park; L batting; 2023-2025; all conditions | 47; -53% (index conversion, not causal uplift) | 24,825 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → HR | T-Mobile Park; L batting; 2023-2025; all conditions | 96; -4% (index conversion, not causal uplift) | 24,825 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → BB | T-Mobile Park; L batting; 2023-2025; all conditions | 93; -7% (index conversion, not causal uplift) | 24,825 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Strikeouts | T-Mobile Park; L batting; 2023-2025; all conditions | 114; +14% (index conversion, not causal uplift) | 24,825 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Runs | Target Field; L batting; 2023-2025; all conditions | 104; +4% (index conversion, not causal uplift) | 25,492 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Hits | Target Field; L batting; 2023-2025; all conditions | 102; +2% (index conversion, not causal uplift) | 25,492 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Singles | Target Field; L batting; 2023-2025; all conditions | 101; +1% (index conversion, not causal uplift) | 25,492 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Doubles | Target Field; L batting; 2023-2025; all conditions | 104; +4% (index conversion, not causal uplift) | 25,492 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Triples | Target Field; L batting; 2023-2025; all conditions | 92; -8% (index conversion, not causal uplift) | 25,492 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → HR | Target Field; L batting; 2023-2025; all conditions | 103; +3% (index conversion, not causal uplift) | 25,492 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → BB | Target Field; L batting; 2023-2025; all conditions | 101; +1% (index conversion, not causal uplift) | 25,492 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Strikeouts | Target Field; L batting; 2023-2025; all conditions | 106; +6% (index conversion, not causal uplift) | 25,492 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Runs | Truist Park; L batting; 2023-2025; all conditions | 100; +0% (index conversion, not causal uplift) | 23,572 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Hits | Truist Park; L batting; 2023-2025; all conditions | 102; +2% (index conversion, not causal uplift) | 23,572 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Singles | Truist Park; L batting; 2023-2025; all conditions | 106; +6% (index conversion, not causal uplift) | 23,572 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Doubles | Truist Park; L batting; 2023-2025; all conditions | 89; -11% (index conversion, not causal uplift) | 23,572 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Triples | Truist Park; L batting; 2023-2025; all conditions | 82; -18% (index conversion, not causal uplift) | 23,572 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → HR | Truist Park; L batting; 2023-2025; all conditions | 110; +10% (index conversion, not causal uplift) | 23,572 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → BB | Truist Park; L batting; 2023-2025; all conditions | 94; -6% (index conversion, not causal uplift) | 23,572 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Strikeouts | Truist Park; L batting; 2023-2025; all conditions | 105; +5% (index conversion, not causal uplift) | 23,572 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Runs | UNIQLO Field at Dodger Stadium; L batting; 2023-2025; all conditions | 96; -4% (index conversion, not causal uplift) | 26,513 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Hits | UNIQLO Field at Dodger Stadium; L batting; 2023-2025; all conditions | 95; -5% (index conversion, not causal uplift) | 26,513 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Singles | UNIQLO Field at Dodger Stadium; L batting; 2023-2025; all conditions | 91; -9% (index conversion, not causal uplift) | 26,513 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Doubles | UNIQLO Field at Dodger Stadium; L batting; 2023-2025; all conditions | 95; -5% (index conversion, not causal uplift) | 26,513 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Triples | UNIQLO Field at Dodger Stadium; L batting; 2023-2025; all conditions | 62; -38% (index conversion, not causal uplift) | 26,513 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → HR | UNIQLO Field at Dodger Stadium; L batting; 2023-2025; all conditions | 119; +19% (index conversion, not causal uplift) | 26,513 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → BB | UNIQLO Field at Dodger Stadium; L batting; 2023-2025; all conditions | 96; -4% (index conversion, not causal uplift) | 26,513 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Strikeouts | UNIQLO Field at Dodger Stadium; L batting; 2023-2025; all conditions | 102; +2% (index conversion, not causal uplift) | 26,513 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Runs | Wrigley Field; L batting; 2023-2025; all conditions | 96; -4% (index conversion, not causal uplift) | 23,433 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Hits | Wrigley Field; L batting; 2023-2025; all conditions | 98; -2% (index conversion, not causal uplift) | 23,433 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Singles | Wrigley Field; L batting; 2023-2025; all conditions | 100; +0% (index conversion, not causal uplift) | 23,433 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Doubles | Wrigley Field; L batting; 2023-2025; all conditions | 91; -9% (index conversion, not causal uplift) | 23,433 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Triples | Wrigley Field; L batting; 2023-2025; all conditions | 137; +37% (index conversion, not causal uplift) | 23,433 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → HR | Wrigley Field; L batting; 2023-2025; all conditions | 95; -5% (index conversion, not causal uplift) | 23,433 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → BB | Wrigley Field; L batting; 2023-2025; all conditions | 100; +0% (index conversion, not causal uplift) | 23,433 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Strikeouts | Wrigley Field; L batting; 2023-2025; all conditions | 106; +6% (index conversion, not causal uplift) | 23,433 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Runs | Yankee Stadium; L batting; 2023-2025; all conditions | 102; +2% (index conversion, not causal uplift) | 26,271 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Hits | Yankee Stadium; L batting; 2023-2025; all conditions | 94; -6% (index conversion, not causal uplift) | 26,271 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Singles | Yankee Stadium; L batting; 2023-2025; all conditions | 91; -9% (index conversion, not causal uplift) | 26,271 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Doubles | Yankee Stadium; L batting; 2023-2025; all conditions | 91; -9% (index conversion, not causal uplift) | 26,271 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Triples | Yankee Stadium; L batting; 2023-2025; all conditions | 57; -43% (index conversion, not causal uplift) | 26,271 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → HR | Yankee Stadium; L batting; 2023-2025; all conditions | 119; +19% (index conversion, not causal uplift) | 26,271 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → BB | Yankee Stadium; L batting; 2023-2025; all conditions | 113; +13% (index conversion, not causal uplift) | 26,271 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Strikeouts | Yankee Stadium; L batting; 2023-2025; all conditions | 98; -2% (index conversion, not causal uplift) | 26,271 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Runs | loanDepot park; L batting; 2023-2025; all conditions | 106; +6% (index conversion, not causal uplift) | 22,676 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Hits | loanDepot park; L batting; 2023-2025; all conditions | 106; +6% (index conversion, not causal uplift) | 22,676 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Singles | loanDepot park; L batting; 2023-2025; all conditions | 108; +8% (index conversion, not causal uplift) | 22,676 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Doubles | loanDepot park; L batting; 2023-2025; all conditions | 104; +4% (index conversion, not causal uplift) | 22,676 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Triples | loanDepot park; L batting; 2023-2025; all conditions | 120; +20% (index conversion, not causal uplift) | 22,676 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → HR | loanDepot park; L batting; 2023-2025; all conditions | 98; -2% (index conversion, not causal uplift) | 22,676 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → BB | loanDepot park; L batting; 2023-2025; all conditions | 96; -4% (index conversion, not causal uplift) | 22,676 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |
| Park → Strikeouts | loanDepot park; L batting; 2023-2025; all conditions | 98; -2% (index conversion, not causal uplift) | 22,676 | E04 | Unknown | PF-L; free public | No | High extraction / Medium transport |

### R-hand batting: event-specific park indices [E04]

| Factor | Exact bucket / window | Quantified effect: index; relative frequency vs normalization | Displayed n_pa | Source | Priced? | Endpoint + cost | Code | Confidence |
|---|---|---|---:|---|---|---|---|---|
| Park → Runs | American Family Field; R batting; 2023-2025; all conditions | 96; -4% (index conversion, not causal uplift) | 33,220 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Hits | American Family Field; R batting; 2023-2025; all conditions | 95; -5% (index conversion, not causal uplift) | 33,220 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Singles | American Family Field; R batting; 2023-2025; all conditions | 93; -7% (index conversion, not causal uplift) | 33,220 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Doubles | American Family Field; R batting; 2023-2025; all conditions | 93; -7% (index conversion, not causal uplift) | 33,220 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Triples | American Family Field; R batting; 2023-2025; all conditions | 70; -30% (index conversion, not causal uplift) | 33,220 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → HR | American Family Field; R batting; 2023-2025; all conditions | 110; +10% (index conversion, not causal uplift) | 33,220 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → BB | American Family Field; R batting; 2023-2025; all conditions | 105; +5% (index conversion, not causal uplift) | 33,220 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Strikeouts | American Family Field; R batting; 2023-2025; all conditions | 107; +7% (index conversion, not causal uplift) | 33,220 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Runs | Angel Stadium; R batting; 2023-2025; all conditions | 106; +6% (index conversion, not causal uplift) | 34,945 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Hits | Angel Stadium; R batting; 2023-2025; all conditions | 100; +0% (index conversion, not causal uplift) | 34,945 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Singles | Angel Stadium; R batting; 2023-2025; all conditions | 99; -1% (index conversion, not causal uplift) | 34,945 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Doubles | Angel Stadium; R batting; 2023-2025; all conditions | 92; -8% (index conversion, not causal uplift) | 34,945 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Triples | Angel Stadium; R batting; 2023-2025; all conditions | 94; -6% (index conversion, not causal uplift) | 34,945 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → HR | Angel Stadium; R batting; 2023-2025; all conditions | 115; +15% (index conversion, not causal uplift) | 34,945 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → BB | Angel Stadium; R batting; 2023-2025; all conditions | 104; +4% (index conversion, not causal uplift) | 34,945 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Strikeouts | Angel Stadium; R batting; 2023-2025; all conditions | 106; +6% (index conversion, not causal uplift) | 34,945 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Runs | Busch Stadium; R batting; 2023-2025; all conditions | 100; +0% (index conversion, not causal uplift) | 32,213 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Hits | Busch Stadium; R batting; 2023-2025; all conditions | 104; +4% (index conversion, not causal uplift) | 32,213 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Singles | Busch Stadium; R batting; 2023-2025; all conditions | 107; +7% (index conversion, not causal uplift) | 32,213 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Doubles | Busch Stadium; R batting; 2023-2025; all conditions | 109; +9% (index conversion, not causal uplift) | 32,213 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Triples | Busch Stadium; R batting; 2023-2025; all conditions | 82; -18% (index conversion, not causal uplift) | 32,213 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → HR | Busch Stadium; R batting; 2023-2025; all conditions | 85; -15% (index conversion, not causal uplift) | 32,213 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → BB | Busch Stadium; R batting; 2023-2025; all conditions | 98; -2% (index conversion, not causal uplift) | 32,213 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Strikeouts | Busch Stadium; R batting; 2023-2025; all conditions | 91; -9% (index conversion, not causal uplift) | 32,213 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Runs | Chase Field; R batting; 2023-2025; all conditions | 110; +10% (index conversion, not causal uplift) | 31,394 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Hits | Chase Field; R batting; 2023-2025; all conditions | 106; +6% (index conversion, not causal uplift) | 31,394 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Singles | Chase Field; R batting; 2023-2025; all conditions | 103; +3% (index conversion, not causal uplift) | 31,394 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Doubles | Chase Field; R batting; 2023-2025; all conditions | 118; +18% (index conversion, not causal uplift) | 31,394 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Triples | Chase Field; R batting; 2023-2025; all conditions | 177; +77% (index conversion, not causal uplift) | 31,394 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → HR | Chase Field; R batting; 2023-2025; all conditions | 97; -3% (index conversion, not causal uplift) | 31,394 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → BB | Chase Field; R batting; 2023-2025; all conditions | 100; +0% (index conversion, not causal uplift) | 31,394 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Strikeouts | Chase Field; R batting; 2023-2025; all conditions | 93; -7% (index conversion, not causal uplift) | 31,394 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Runs | Citi Field; R batting; 2023-2025; all conditions | 98; -2% (index conversion, not causal uplift) | 31,826 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Hits | Citi Field; R batting; 2023-2025; all conditions | 94; -6% (index conversion, not causal uplift) | 31,826 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Singles | Citi Field; R batting; 2023-2025; all conditions | 93; -7% (index conversion, not causal uplift) | 31,826 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Doubles | Citi Field; R batting; 2023-2025; all conditions | 87; -13% (index conversion, not causal uplift) | 31,826 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Triples | Citi Field; R batting; 2023-2025; all conditions | 81; -19% (index conversion, not causal uplift) | 31,826 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → HR | Citi Field; R batting; 2023-2025; all conditions | 109; +9% (index conversion, not causal uplift) | 31,826 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → BB | Citi Field; R batting; 2023-2025; all conditions | 110; +10% (index conversion, not causal uplift) | 31,826 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Strikeouts | Citi Field; R batting; 2023-2025; all conditions | 102; +2% (index conversion, not causal uplift) | 31,826 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Runs | Citizens Bank Park; R batting; 2023-2025; all conditions | 98; -2% (index conversion, not causal uplift) | 32,505 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Hits | Citizens Bank Park; R batting; 2023-2025; all conditions | 100; +0% (index conversion, not causal uplift) | 32,505 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Singles | Citizens Bank Park; R batting; 2023-2025; all conditions | 100; +0% (index conversion, not causal uplift) | 32,505 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Doubles | Citizens Bank Park; R batting; 2023-2025; all conditions | 99; -1% (index conversion, not causal uplift) | 32,505 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Triples | Citizens Bank Park; R batting; 2023-2025; all conditions | 98; -2% (index conversion, not causal uplift) | 32,505 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → HR | Citizens Bank Park; R batting; 2023-2025; all conditions | 103; +3% (index conversion, not causal uplift) | 32,505 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → BB | Citizens Bank Park; R batting; 2023-2025; all conditions | 89; -11% (index conversion, not causal uplift) | 32,505 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Strikeouts | Citizens Bank Park; R batting; 2023-2025; all conditions | 103; +3% (index conversion, not causal uplift) | 32,505 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Runs | Comerica Park; R batting; 2023-2025; all conditions | 102; +2% (index conversion, not causal uplift) | 31,956 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Hits | Comerica Park; R batting; 2023-2025; all conditions | 99; -1% (index conversion, not causal uplift) | 31,956 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Singles | Comerica Park; R batting; 2023-2025; all conditions | 99; -1% (index conversion, not causal uplift) | 31,956 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Doubles | Comerica Park; R batting; 2023-2025; all conditions | 98; -2% (index conversion, not causal uplift) | 31,956 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Triples | Comerica Park; R batting; 2023-2025; all conditions | 81; -19% (index conversion, not causal uplift) | 31,956 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → HR | Comerica Park; R batting; 2023-2025; all conditions | 100; +0% (index conversion, not causal uplift) | 31,956 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → BB | Comerica Park; R batting; 2023-2025; all conditions | 106; +6% (index conversion, not causal uplift) | 31,956 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Strikeouts | Comerica Park; R batting; 2023-2025; all conditions | 96; -4% (index conversion, not causal uplift) | 31,956 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Runs | Coors Field; R batting; 2023-2025; all conditions | 125; +25% (index conversion, not causal uplift) | 34,851 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Hits | Coors Field; R batting; 2023-2025; all conditions | 118; +18% (index conversion, not causal uplift) | 34,851 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Singles | Coors Field; R batting; 2023-2025; all conditions | 117; +17% (index conversion, not causal uplift) | 34,851 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Doubles | Coors Field; R batting; 2023-2025; all conditions | 121; +21% (index conversion, not causal uplift) | 34,851 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Triples | Coors Field; R batting; 2023-2025; all conditions | 232; +132% (index conversion, not causal uplift) | 34,851 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → HR | Coors Field; R batting; 2023-2025; all conditions | 106; +6% (index conversion, not causal uplift) | 34,851 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → BB | Coors Field; R batting; 2023-2025; all conditions | 93; -7% (index conversion, not causal uplift) | 34,851 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Strikeouts | Coors Field; R batting; 2023-2025; all conditions | 89; -11% (index conversion, not causal uplift) | 34,851 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Runs | Daikin Park; R batting; 2023-2025; all conditions | 98; -2% (index conversion, not causal uplift) | 36,908 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Hits | Daikin Park; R batting; 2023-2025; all conditions | 100; +0% (index conversion, not causal uplift) | 36,908 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Singles | Daikin Park; R batting; 2023-2025; all conditions | 101; +1% (index conversion, not causal uplift) | 36,908 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Doubles | Daikin Park; R batting; 2023-2025; all conditions | 97; -3% (index conversion, not causal uplift) | 36,908 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Triples | Daikin Park; R batting; 2023-2025; all conditions | 74; -26% (index conversion, not causal uplift) | 36,908 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → HR | Daikin Park; R batting; 2023-2025; all conditions | 103; +3% (index conversion, not causal uplift) | 36,908 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → BB | Daikin Park; R batting; 2023-2025; all conditions | 96; -4% (index conversion, not causal uplift) | 36,908 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Strikeouts | Daikin Park; R batting; 2023-2025; all conditions | 101; +1% (index conversion, not causal uplift) | 36,908 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Runs | Fenway Park; R batting; 2023-2025; all conditions | 104; +4% (index conversion, not causal uplift) | 30,032 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Hits | Fenway Park; R batting; 2023-2025; all conditions | 104; +4% (index conversion, not causal uplift) | 30,032 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Singles | Fenway Park; R batting; 2023-2025; all conditions | 107; +7% (index conversion, not causal uplift) | 30,032 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Doubles | Fenway Park; R batting; 2023-2025; all conditions | 103; +3% (index conversion, not causal uplift) | 30,032 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Triples | Fenway Park; R batting; 2023-2025; all conditions | 95; -5% (index conversion, not causal uplift) | 30,032 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → HR | Fenway Park; R batting; 2023-2025; all conditions | 90; -10% (index conversion, not causal uplift) | 30,032 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → BB | Fenway Park; R batting; 2023-2025; all conditions | 96; -4% (index conversion, not causal uplift) | 30,032 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Strikeouts | Fenway Park; R batting; 2023-2025; all conditions | 104; +4% (index conversion, not causal uplift) | 30,032 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Runs | Globe Life Field; R batting; 2023-2025; all conditions | 94; -6% (index conversion, not causal uplift) | 32,448 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Hits | Globe Life Field; R batting; 2023-2025; all conditions | 97; -3% (index conversion, not causal uplift) | 32,448 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Singles | Globe Life Field; R batting; 2023-2025; all conditions | 96; -4% (index conversion, not causal uplift) | 32,448 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Doubles | Globe Life Field; R batting; 2023-2025; all conditions | 93; -7% (index conversion, not causal uplift) | 32,448 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Triples | Globe Life Field; R batting; 2023-2025; all conditions | 81; -19% (index conversion, not causal uplift) | 32,448 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → HR | Globe Life Field; R batting; 2023-2025; all conditions | 105; +5% (index conversion, not causal uplift) | 32,448 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → BB | Globe Life Field; R batting; 2023-2025; all conditions | 101; +1% (index conversion, not causal uplift) | 32,448 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Strikeouts | Globe Life Field; R batting; 2023-2025; all conditions | 102; +2% (index conversion, not causal uplift) | 32,448 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Runs | Great American Ball Park; R batting; 2023-2025; all conditions | 104; +4% (index conversion, not causal uplift) | 34,021 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Hits | Great American Ball Park; R batting; 2023-2025; all conditions | 100; +0% (index conversion, not causal uplift) | 34,021 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Singles | Great American Ball Park; R batting; 2023-2025; all conditions | 97; -3% (index conversion, not causal uplift) | 34,021 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Doubles | Great American Ball Park; R batting; 2023-2025; all conditions | 99; -1% (index conversion, not causal uplift) | 34,021 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Triples | Great American Ball Park; R batting; 2023-2025; all conditions | 57; -43% (index conversion, not causal uplift) | 34,021 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → HR | Great American Ball Park; R batting; 2023-2025; all conditions | 121; +21% (index conversion, not causal uplift) | 34,021 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → BB | Great American Ball Park; R batting; 2023-2025; all conditions | 106; +6% (index conversion, not causal uplift) | 34,021 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Strikeouts | Great American Ball Park; R batting; 2023-2025; all conditions | 100; +0% (index conversion, not causal uplift) | 34,021 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Runs | Kauffman Stadium; R batting; 2023-2025; all conditions | 104; +4% (index conversion, not causal uplift) | 32,044 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Hits | Kauffman Stadium; R batting; 2023-2025; all conditions | 105; +5% (index conversion, not causal uplift) | 32,044 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Singles | Kauffman Stadium; R batting; 2023-2025; all conditions | 104; +4% (index conversion, not causal uplift) | 32,044 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Doubles | Kauffman Stadium; R batting; 2023-2025; all conditions | 112; +12% (index conversion, not causal uplift) | 32,044 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Triples | Kauffman Stadium; R batting; 2023-2025; all conditions | 183; +83% (index conversion, not causal uplift) | 32,044 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → HR | Kauffman Stadium; R batting; 2023-2025; all conditions | 93; -7% (index conversion, not causal uplift) | 32,044 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → BB | Kauffman Stadium; R batting; 2023-2025; all conditions | 97; -3% (index conversion, not causal uplift) | 32,044 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Strikeouts | Kauffman Stadium; R batting; 2023-2025; all conditions | 90; -10% (index conversion, not causal uplift) | 32,044 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Runs | Nationals Park; R batting; 2023-2025; all conditions | 100; +0% (index conversion, not causal uplift) | 29,236 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Hits | Nationals Park; R batting; 2023-2025; all conditions | 103; +3% (index conversion, not causal uplift) | 29,236 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Singles | Nationals Park; R batting; 2023-2025; all conditions | 107; +7% (index conversion, not causal uplift) | 29,236 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Doubles | Nationals Park; R batting; 2023-2025; all conditions | 96; -4% (index conversion, not causal uplift) | 29,236 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Triples | Nationals Park; R batting; 2023-2025; all conditions | 114; +14% (index conversion, not causal uplift) | 29,236 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → HR | Nationals Park; R batting; 2023-2025; all conditions | 91; -9% (index conversion, not causal uplift) | 29,236 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → BB | Nationals Park; R batting; 2023-2025; all conditions | 97; -3% (index conversion, not causal uplift) | 29,236 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Strikeouts | Nationals Park; R batting; 2023-2025; all conditions | 93; -7% (index conversion, not causal uplift) | 29,236 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Runs | Oracle Park; R batting; 2023-2025; all conditions | 94; -6% (index conversion, not causal uplift) | 31,737 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Hits | Oracle Park; R batting; 2023-2025; all conditions | 101; +1% (index conversion, not causal uplift) | 31,737 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Singles | Oracle Park; R batting; 2023-2025; all conditions | 104; +4% (index conversion, not causal uplift) | 31,737 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Doubles | Oracle Park; R batting; 2023-2025; all conditions | 103; +3% (index conversion, not causal uplift) | 31,737 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Triples | Oracle Park; R batting; 2023-2025; all conditions | 122; +22% (index conversion, not causal uplift) | 31,737 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → HR | Oracle Park; R batting; 2023-2025; all conditions | 84; -16% (index conversion, not causal uplift) | 31,737 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → BB | Oracle Park; R batting; 2023-2025; all conditions | 87; -13% (index conversion, not causal uplift) | 31,737 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Strikeouts | Oracle Park; R batting; 2023-2025; all conditions | 96; -4% (index conversion, not causal uplift) | 31,737 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Runs | Oriole Park at Camden Yards; R batting; 2023-2025; all conditions | 96; -4% (index conversion, not causal uplift) | 28,785 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Hits | Oriole Park at Camden Yards; R batting; 2023-2025; all conditions | 102; +2% (index conversion, not causal uplift) | 28,785 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Singles | Oriole Park at Camden Yards; R batting; 2023-2025; all conditions | 104; +4% (index conversion, not causal uplift) | 28,785 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Doubles | Oriole Park at Camden Yards; R batting; 2023-2025; all conditions | 103; +3% (index conversion, not causal uplift) | 28,785 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Triples | Oriole Park at Camden Yards; R batting; 2023-2025; all conditions | 159; +59% (index conversion, not causal uplift) | 28,785 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → HR | Oriole Park at Camden Yards; R batting; 2023-2025; all conditions | 88; -12% (index conversion, not causal uplift) | 28,785 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → BB | Oriole Park at Camden Yards; R batting; 2023-2025; all conditions | 89; -11% (index conversion, not causal uplift) | 28,785 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Strikeouts | Oriole Park at Camden Yards; R batting; 2023-2025; all conditions | 101; +1% (index conversion, not causal uplift) | 28,785 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Runs | PNC Park; R batting; 2023-2025; all conditions | 96; -4% (index conversion, not causal uplift) | 33,479 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Hits | PNC Park; R batting; 2023-2025; all conditions | 101; +1% (index conversion, not causal uplift) | 33,479 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Singles | PNC Park; R batting; 2023-2025; all conditions | 105; +5% (index conversion, not causal uplift) | 33,479 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Doubles | PNC Park; R batting; 2023-2025; all conditions | 110; +10% (index conversion, not causal uplift) | 33,479 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Triples | PNC Park; R batting; 2023-2025; all conditions | 89; -11% (index conversion, not causal uplift) | 33,479 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → HR | PNC Park; R batting; 2023-2025; all conditions | 67; -33% (index conversion, not causal uplift) | 33,479 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → BB | PNC Park; R batting; 2023-2025; all conditions | 100; +0% (index conversion, not causal uplift) | 33,479 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Strikeouts | PNC Park; R batting; 2023-2025; all conditions | 96; -4% (index conversion, not causal uplift) | 33,479 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Runs | Petco Park; R batting; 2023-2025; all conditions | 96; -4% (index conversion, not causal uplift) | 32,157 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Hits | Petco Park; R batting; 2023-2025; all conditions | 96; -4% (index conversion, not causal uplift) | 32,157 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Singles | Petco Park; R batting; 2023-2025; all conditions | 96; -4% (index conversion, not causal uplift) | 32,157 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Doubles | Petco Park; R batting; 2023-2025; all conditions | 87; -13% (index conversion, not causal uplift) | 32,157 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Triples | Petco Park; R batting; 2023-2025; all conditions | 72; -28% (index conversion, not causal uplift) | 32,157 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → HR | Petco Park; R batting; 2023-2025; all conditions | 112; +12% (index conversion, not causal uplift) | 32,157 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → BB | Petco Park; R batting; 2023-2025; all conditions | 103; +3% (index conversion, not causal uplift) | 32,157 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Strikeouts | Petco Park; R batting; 2023-2025; all conditions | 104; +4% (index conversion, not causal uplift) | 32,157 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Runs | Progressive Field; R batting; 2023-2025; all conditions | 94; -6% (index conversion, not causal uplift) | 26,248 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Hits | Progressive Field; R batting; 2023-2025; all conditions | 97; -3% (index conversion, not causal uplift) | 26,248 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Singles | Progressive Field; R batting; 2023-2025; all conditions | 97; -3% (index conversion, not causal uplift) | 26,248 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Doubles | Progressive Field; R batting; 2023-2025; all conditions | 111; +11% (index conversion, not causal uplift) | 26,248 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Triples | Progressive Field; R batting; 2023-2025; all conditions | 108; +8% (index conversion, not causal uplift) | 26,248 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → HR | Progressive Field; R batting; 2023-2025; all conditions | 75; -25% (index conversion, not causal uplift) | 26,248 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → BB | Progressive Field; R batting; 2023-2025; all conditions | 106; +6% (index conversion, not causal uplift) | 26,248 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Strikeouts | Progressive Field; R batting; 2023-2025; all conditions | 106; +6% (index conversion, not causal uplift) | 26,248 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Runs | Rate Field; R batting; 2023-2025; all conditions | 96; -4% (index conversion, not causal uplift) | 33,625 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Hits | Rate Field; R batting; 2023-2025; all conditions | 98; -2% (index conversion, not causal uplift) | 33,625 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Singles | Rate Field; R batting; 2023-2025; all conditions | 100; +0% (index conversion, not causal uplift) | 33,625 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Doubles | Rate Field; R batting; 2023-2025; all conditions | 95; -5% (index conversion, not causal uplift) | 33,625 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Triples | Rate Field; R batting; 2023-2025; all conditions | 61; -39% (index conversion, not causal uplift) | 33,625 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → HR | Rate Field; R batting; 2023-2025; all conditions | 95; -5% (index conversion, not causal uplift) | 33,625 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → BB | Rate Field; R batting; 2023-2025; all conditions | 98; -2% (index conversion, not causal uplift) | 33,625 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Strikeouts | Rate Field; R batting; 2023-2025; all conditions | 101; +1% (index conversion, not causal uplift) | 33,625 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Runs | Rogers Centre; R batting; 2023-2025; all conditions | 102; +2% (index conversion, not causal uplift) | 34,786 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Hits | Rogers Centre; R batting; 2023-2025; all conditions | 101; +1% (index conversion, not causal uplift) | 34,786 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Singles | Rogers Centre; R batting; 2023-2025; all conditions | 101; +1% (index conversion, not causal uplift) | 34,786 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Doubles | Rogers Centre; R batting; 2023-2025; all conditions | 103; +3% (index conversion, not causal uplift) | 34,786 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Triples | Rogers Centre; R batting; 2023-2025; all conditions | 61; -39% (index conversion, not causal uplift) | 34,786 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → HR | Rogers Centre; R batting; 2023-2025; all conditions | 104; +4% (index conversion, not causal uplift) | 34,786 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → BB | Rogers Centre; R batting; 2023-2025; all conditions | 101; +1% (index conversion, not causal uplift) | 34,786 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Strikeouts | Rogers Centre; R batting; 2023-2025; all conditions | 91; -9% (index conversion, not causal uplift) | 34,786 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Runs | T-Mobile Park; R batting; 2023-2025; all conditions | 81; -19% (index conversion, not causal uplift) | 30,904 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Hits | T-Mobile Park; R batting; 2023-2025; all conditions | 87; -13% (index conversion, not causal uplift) | 30,904 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Singles | T-Mobile Park; R batting; 2023-2025; all conditions | 87; -13% (index conversion, not causal uplift) | 30,904 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Doubles | T-Mobile Park; R batting; 2023-2025; all conditions | 85; -15% (index conversion, not causal uplift) | 30,904 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Triples | T-Mobile Park; R batting; 2023-2025; all conditions | 57; -43% (index conversion, not causal uplift) | 30,904 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → HR | T-Mobile Park; R batting; 2023-2025; all conditions | 91; -9% (index conversion, not causal uplift) | 30,904 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → BB | T-Mobile Park; R batting; 2023-2025; all conditions | 100; +0% (index conversion, not causal uplift) | 30,904 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Strikeouts | T-Mobile Park; R batting; 2023-2025; all conditions | 118; +18% (index conversion, not causal uplift) | 30,904 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Runs | Target Field; R batting; 2023-2025; all conditions | 106; +6% (index conversion, not causal uplift) | 31,182 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Hits | Target Field; R batting; 2023-2025; all conditions | 103; +3% (index conversion, not causal uplift) | 31,182 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Singles | Target Field; R batting; 2023-2025; all conditions | 99; -1% (index conversion, not causal uplift) | 31,182 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Doubles | Target Field; R batting; 2023-2025; all conditions | 118; +18% (index conversion, not causal uplift) | 31,182 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Triples | Target Field; R batting; 2023-2025; all conditions | 101; +1% (index conversion, not causal uplift) | 31,182 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → HR | Target Field; R batting; 2023-2025; all conditions | 101; +1% (index conversion, not causal uplift) | 31,182 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → BB | Target Field; R batting; 2023-2025; all conditions | 100; +0% (index conversion, not causal uplift) | 31,182 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Strikeouts | Target Field; R batting; 2023-2025; all conditions | 101; +1% (index conversion, not causal uplift) | 31,182 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Runs | Truist Park; R batting; 2023-2025; all conditions | 102; +2% (index conversion, not causal uplift) | 32,736 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Hits | Truist Park; R batting; 2023-2025; all conditions | 101; +1% (index conversion, not causal uplift) | 32,736 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Singles | Truist Park; R batting; 2023-2025; all conditions | 102; +2% (index conversion, not causal uplift) | 32,736 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Doubles | Truist Park; R batting; 2023-2025; all conditions | 99; -1% (index conversion, not causal uplift) | 32,736 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Triples | Truist Park; R batting; 2023-2025; all conditions | 101; +1% (index conversion, not causal uplift) | 32,736 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → HR | Truist Park; R batting; 2023-2025; all conditions | 100; +0% (index conversion, not causal uplift) | 32,736 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → BB | Truist Park; R batting; 2023-2025; all conditions | 104; +4% (index conversion, not causal uplift) | 32,736 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Strikeouts | Truist Park; R batting; 2023-2025; all conditions | 106; +6% (index conversion, not causal uplift) | 32,736 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Runs | UNIQLO Field at Dodger Stadium; R batting; 2023-2025; all conditions | 106; +6% (index conversion, not causal uplift) | 33,815 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Hits | UNIQLO Field at Dodger Stadium; R batting; 2023-2025; all conditions | 99; -1% (index conversion, not causal uplift) | 33,815 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Singles | UNIQLO Field at Dodger Stadium; R batting; 2023-2025; all conditions | 93; -7% (index conversion, not causal uplift) | 33,815 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Doubles | UNIQLO Field at Dodger Stadium; R batting; 2023-2025; all conditions | 97; -3% (index conversion, not causal uplift) | 33,815 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Triples | UNIQLO Field at Dodger Stadium; R batting; 2023-2025; all conditions | 66; -34% (index conversion, not causal uplift) | 33,815 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → HR | UNIQLO Field at Dodger Stadium; R batting; 2023-2025; all conditions | 134; +34% (index conversion, not causal uplift) | 33,815 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → BB | UNIQLO Field at Dodger Stadium; R batting; 2023-2025; all conditions | 106; +6% (index conversion, not causal uplift) | 33,815 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Strikeouts | UNIQLO Field at Dodger Stadium; R batting; 2023-2025; all conditions | 98; -2% (index conversion, not causal uplift) | 33,815 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Runs | Wrigley Field; R batting; 2023-2025; all conditions | 92; -8% (index conversion, not causal uplift) | 32,533 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Hits | Wrigley Field; R batting; 2023-2025; all conditions | 95; -5% (index conversion, not causal uplift) | 32,533 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Singles | Wrigley Field; R batting; 2023-2025; all conditions | 97; -3% (index conversion, not causal uplift) | 32,533 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Doubles | Wrigley Field; R batting; 2023-2025; all conditions | 83; -17% (index conversion, not causal uplift) | 32,533 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Triples | Wrigley Field; R batting; 2023-2025; all conditions | 94; -6% (index conversion, not causal uplift) | 32,533 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → HR | Wrigley Field; R batting; 2023-2025; all conditions | 102; +2% (index conversion, not causal uplift) | 32,533 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → BB | Wrigley Field; R batting; 2023-2025; all conditions | 100; +0% (index conversion, not causal uplift) | 32,533 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Strikeouts | Wrigley Field; R batting; 2023-2025; all conditions | 100; +0% (index conversion, not causal uplift) | 32,533 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Runs | Yankee Stadium; R batting; 2023-2025; all conditions | 98; -2% (index conversion, not causal uplift) | 33,348 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Hits | Yankee Stadium; R batting; 2023-2025; all conditions | 94; -6% (index conversion, not causal uplift) | 33,348 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Singles | Yankee Stadium; R batting; 2023-2025; all conditions | 91; -9% (index conversion, not causal uplift) | 33,348 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Doubles | Yankee Stadium; R batting; 2023-2025; all conditions | 89; -11% (index conversion, not causal uplift) | 33,348 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Triples | Yankee Stadium; R batting; 2023-2025; all conditions | 69; -31% (index conversion, not causal uplift) | 33,348 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → HR | Yankee Stadium; R batting; 2023-2025; all conditions | 119; +19% (index conversion, not causal uplift) | 33,348 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → BB | Yankee Stadium; R batting; 2023-2025; all conditions | 111; +11% (index conversion, not causal uplift) | 33,348 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Strikeouts | Yankee Stadium; R batting; 2023-2025; all conditions | 104; +4% (index conversion, not causal uplift) | 33,348 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Runs | loanDepot park; R batting; 2023-2025; all conditions | 100; +0% (index conversion, not causal uplift) | 33,916 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Hits | loanDepot park; R batting; 2023-2025; all conditions | 101; +1% (index conversion, not causal uplift) | 33,916 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Singles | loanDepot park; R batting; 2023-2025; all conditions | 102; +2% (index conversion, not causal uplift) | 33,916 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Doubles | loanDepot park; R batting; 2023-2025; all conditions | 109; +9% (index conversion, not causal uplift) | 33,916 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Triples | loanDepot park; R batting; 2023-2025; all conditions | 115; +15% (index conversion, not causal uplift) | 33,916 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → HR | loanDepot park; R batting; 2023-2025; all conditions | 84; -16% (index conversion, not causal uplift) | 33,916 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → BB | loanDepot park; R batting; 2023-2025; all conditions | 98; -2% (index conversion, not causal uplift) | 33,916 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |
| Park → Strikeouts | loanDepot park; R batting; 2023-2025; all conditions | 97; -3% (index conversion, not causal uplift) | 33,916 | E04 | Unknown | PF-R; free public | No | High extraction / Medium transport |

## Lineup opportunity and RBI context

**High confidence:** a slot's aggregate PA/game is not the same denominator as an individual appearing in that slot, and neither is a causal batting-skill boost. Douglas's second table includes substitutes in its games denominator; its apparent substitution “penalty” cannot be applied to a confirmed starter [E05]. These historical exposures must be refit to the current rules and team run environment. **Confidence: High** for denominator warning; **Medium** for historical exposure transport.

| Factor | Exact granularity bucket | Quantified effect / sample / years | Source | Priced? | Endpoint + cost | Code | Confidence |
|---|---|---|---|---|---|---|---|
| PA opportunity | Starting slot 1 | 4.65 PA/team-game; 22,598 PA / 4,856 starts, 2016 | E05 | Unknown: no confirmed-lineup quote test | API batting order + plays; free | No | Medium |
| PA opportunity | Starting slot 2 | 4.55; 22,077 / 4,856, 2016 | E05 | Unknown | API; free | No | Medium |
| PA opportunity | Starting slot 3 | 4.43; 21,530 / 4,856, 2016 | E05 | Unknown | API; free | No | Medium |
| PA opportunity | Starting slot 4 | 4.33; 21,039 / 4,856, 2016 | E05 | Unknown | API; free | No | Medium |
| PA opportunity | Starting slot 5 | 4.24; 20,569 / 4,856, 2016 | E05 | Unknown | API; free | No | Medium |
| PA opportunity | Starting slot 6 | 4.13; 20,054 / 4,856, 2016 | E05 | Unknown | API; free | No | Medium |
| PA opportunity | Starting slot 7 | 4.01; 19,485 / 4,856, 2016 | E05 | Unknown | API; free | No | Medium |
| PA opportunity | Starting slot 8 | 3.90; 18,923 / 4,856, 2016 | E05 | Unknown | API; free | No | Medium |
| PA opportunity | Starting slot 9 | 3.77; 18,305 / 4,856, 2016 | E05 | Unknown | API; free | No | Medium |
| RBI opportunity | Slot 1; men on base | 33%; 36,977 / 113,119 PA, 2015–2019 | E06 | Unknown; opportunity, not RBI conversion | SC runners / terminal PA; free | No | Medium |
| RBI opportunity | Slot 2; men on base | 41%; 45,550 / 110,540 PA | E06 | Unknown | SC; free | No | Medium |
| RBI opportunity | Slot 3; men on base | 46%; 49,375 / 107,970 PA | E06 | Unknown | SC; free | No | Medium |
| RBI opportunity | Slot 4; men on base | 48%; 51,150 / 105,538 PA | E06 | Unknown | SC; free | No | Medium |
| RBI opportunity | Slot 5; men on base | 44%; 45,710 / 103,098 PA | E06 | Unknown | SC; free | No | Medium |
| RBI opportunity | Slot 6; men on base | 43%; 43,532 / 100,491 PA | E06 | Unknown | SC; free | No | Medium |
| RBI opportunity | Slot 7; men on base | 44%; 43,284 / 97,711 PA | E06 | Unknown | SC; free | No | Medium |
| RBI opportunity | Slot 8; men on base | 44%; 41,805 / 94,797 PA | E06 | Unknown | SC; free | No | Medium |
| RBI opportunity | Slot 9; men on base | 44%; 40,548 / 91,810 PA | E06 | Unknown | SC; free | No | Medium |

All RBI rows share the source window in the first row [E06]. Rounded percentages are the source's, not newly fitted rates. Occupancy depends on preceding hitters: do not attribute the entire slot split to the batter.

## TTOP, platoon, home advantage, and player quality

Brill et al.'s primary fit uses **108,519 PA in 2017**, excludes switch hitters, and checks persistence across **2012–2019** [E07]. Its “expected wOBA” is a modeled PA-outcome expectation, not Statcast contact-quality xwOBA. ± below is **twice posterior SD**. Quality cells are standardized scenarios, not raw subgroup averages [E07]. **Confidence: High** for this distinction.

| Factor | Exact granularity bucket | Quantified effect / sample | Source | Priced? | Endpoint + cost | Code | Confidence |
|---|---|---|---|---|---|---|---|
| Within-start decline | First→second pass | +13.4 wOBA points; 95% credible interval 7.78–19.0 | E07 | Unknown for F5/outs prices | SC + API PA sequence; free | No | Medium transport |
| Within-start decline | Second→third pass | +12.5 points; interval 5.98–18.7 | E07 | Unknown | SC + API; free | No | Medium transport |
| Platoon × venue | Away; opposite hands | Expected wOBA 316 ±7.8 points | E07 | Unknown | SC hands + API; free | No | Medium |
| Platoon × venue | Home; opposite hands | 328 ±7.8 | E07 | Unknown | SC + API; free | No | Medium |
| Platoon × venue | Away; same hands | 298 ±6.9 | E07 | Unknown | SC + API; free | No | Medium |
| Platoon × venue | Home; same hands | 310 ±7.2 | E07 | Unknown | SC + API; free | No | Medium |
| Player quality | Batter-quality quantile 25%; pitcher-quality quantiles 25/50/75% | 270 ±6.7 / 291 ±6.9 / 313 ±7.5 expected-wOBA points | E07 | Unknown | SC + API; free | No | Medium |
| Player quality | Batter-quality quantile 50%; pitcher-quality quantiles 25/50/75% | 288 ±7.0 / 310 ±7.1 / 333 ±7.7 | E07 | Unknown | SC + API; free | No | Medium |
| Player quality | Batter-quality quantile 75%; pitcher-quality quantiles 25/50/75% | 306 ±7.7 / 329 ±7.8 / 354 ±8.5 | E07 | Unknown | SC + API; free | No | Medium |
| Historical TTOP | Book estimates, as reported by Brill et al. | +9 then +8 wOBA points; original-book sample not reverified here | E07 | Unknown | SC + API; free | No | Medium, secondary report |
| Platoon regression | LHB split | Stronger regression toward population split than own split until roughly 1,000 PA | E09 | Unknown | SC hands/outcomes; free | No | Medium heuristic |
| Platoon regression | RHB split | Corresponding threshold roughly 2,200 PA | E09 | Unknown | SC; free | No | Medium heuristic |
| Home hitting context | Nonpitchers; qualifying home/away exposure | Weighted home advantage +14 wOBA points; 714 hitters, prior five years through article date | E09 | Unknown; not a moneyline test | SC + API; free | No | Medium descriptive |

**High confidence:** do not turn the TTOP averages into a discontinuous hook penalty. The same study supports gradual deterioration and finds little evidence of a special boundary [E07]. In its quality table, a larger pitcher-quality covariate means more wOBA allowed; the percentile labels are not “best pitcher” rankings. **Confidence: High.**

## Reliability, CSW, pitch quality, and within-game fatigue

Reliability values are historical update-speed heuristics, **not outcome effect sizes**. They belong in a separate part of the register so a sample threshold is never misread as a projection multiplier. The underlying study eras/counts are not fully specified in the inspected summary [E08]. **Confidence: High** for this limitation; **Medium** for reusing historical thresholds.

| Factor | Exact granularity bucket | Quantified reliability sample (not uplift) | Source | Priced? | Endpoint + cost | Code | Confidence |
|---|---|---|---|---|---|---|---|
| Reliability | Batter, K% | 60 PA; source cut point | E08 | Unknown | SC events/contact; free | No | Medium |
| Reliability | Batter, BB% | 120 PA; source cut point | E08 | Unknown | SC events/contact; free | No | Medium |
| Reliability | Batter, HBP% | 240 PA; source cut point | E08 | Unknown | SC events/contact; free | No | Medium |
| Reliability | Batter, Singles rate | 290 PA; source cut point | E08 | Unknown | SC events/contact; free | No | Medium |
| Reliability | Batter, XBH rate | 1,610 PA; source cut point | E08 | Unknown | SC events/contact; free | No | Medium |
| Reliability | Batter, HR rate | 170 PA; source cut point | E08 | Unknown | SC events/contact; free | No | Medium |
| Reliability | Batter, AVG | 910 AB; source cut point | E08 | Unknown | SC events/contact; free | No | Medium |
| Reliability | Batter, OBP | 460 PA; source cut point | E08 | Unknown | SC events/contact; free | No | Medium |
| Reliability | Batter, SLG | 320 AB; source cut point | E08 | Unknown | SC events/contact; free | No | Medium |
| Reliability | Batter, ISO | 160 AB; source cut point | E08 | Unknown | SC events/contact; free | No | Medium |
| Reliability | Batter, GB% | 80 BIP; source cut point | E08 | Unknown | SC events/contact; free | No | Medium |
| Reliability | Batter, FB% | 80 BIP; source cut point | E08 | Unknown | SC events/contact; free | No | Medium |
| Reliability | Batter, LD% | 600 BIP; source cut point | E08 | Unknown | SC events/contact; free | No | Medium |
| Reliability | Batter, HR/FB | 50 FB; source cut point | E08 | Unknown | SC events/contact; free | No | Medium |
| Reliability | Batter, BABIP | 820 BIP; source cut point | E08 | Unknown | SC events/contact; free | No | Medium |
| Reliability | Pitcher, K% | 70 BF; source cut point | E08 | Unknown | SC events/contact; free | No | Medium |
| Reliability | Pitcher, BB% | 170 BF; source cut point | E08 | Unknown | SC events/contact; free | No | Medium |
| Reliability | Pitcher, HBP% | 640 BF; source cut point | E08 | Unknown | SC events/contact; free | No | Medium |
| Reliability | Pitcher, Singles rate | 670 BF; source cut point | E08 | Unknown | SC events/contact; free | No | Medium |
| Reliability | Pitcher, XBH rate | 1,450 BF; source cut point | E08 | Unknown | SC events/contact; free | No | Medium |
| Reliability | Pitcher, HR rate | 1,320 BF; source cut point | E08 | Unknown | SC events/contact; free | No | Medium |
| Reliability | Pitcher, AVG allowed | 630 BF; source cut point | E08 | Unknown | SC events/contact; free | No | Medium |
| Reliability | Pitcher, OBP allowed | 540 BF; source cut point | E08 | Unknown | SC events/contact; free | No | Medium |
| Reliability | Pitcher, SLG allowed | 550 AB; source cut point | E08 | Unknown | SC events/contact; free | No | Medium |
| Reliability | Pitcher, ISO allowed | 630 AB; source cut point | E08 | Unknown | SC events/contact; free | No | Medium |
| Reliability | Pitcher, GB% | 70 BIP; source cut point | E08 | Unknown | SC events/contact; free | No | Medium |
| Reliability | Pitcher, FB% | 70 BIP; source cut point | E08 | Unknown | SC events/contact; free | No | Medium |
| Reliability | Pitcher, LD% | 650 BIP; source cut point | E08 | Unknown | SC events/contact; free | No | Medium |
| Reliability | Pitcher, HR/FB | 400 FB; source cut point | E08 | Unknown | SC events/contact; free | No | Medium |
| Reliability | Pitcher, BABIP | 2,000 BIP; source cut point | E08 | Unknown | SC events/contact; free | No | Medium |

| Factor | Exact granularity bucket | Quantified effect / sample / era | Source | Priced? | Endpoint + cost | Code | Confidence |
|---|---|---|---|---|---|---|---|
| CSW → K association | Pitchers, minimum 250 pitches, 2019 | K%–CSW R² 0.67; contemporaneous association, not future-prop lift | E11 | Unknown | SC pitch descriptions + terminal events; free | No | Medium |
| CSW scaling heterogeneity | K%-to-CSW ratio: high / middle / low K tiers | Often above 100% / around 80% / around 50%; descriptive tiers, no exact cutoffs reported | E11 | Unknown | SC; free | No | Medium descriptive |
| Stuff+ reliability | Season-to-date pitch shape | Approximately 80 pitches; model-authors' primer; sample era not stated in inspected text | E10 | Unknown | FG+ public primer; export price unverified; SC raw free | No | Medium |
| Location+ reliability | Season-to-date locations | Approximately 400 pitches; Cronbach alpha around 0.9 | E10 | Unknown | FG+; price unverified; SC raw free | No | Medium |
| Pitching+ vs preseason ERA forecast | Relievers | In-season crossover around 250 pitches; exact RMSE gain not tabulated in inspected text | E10 | Unknown; forecasting benchmark, not odds | FG+; price unverified | No | Medium |
| Pitching+ vs preseason ERA forecast | Starters | Crossover around 400 pitches; exact RMSE gain not tabulated | E10 | Unknown | FG+; price unverified | No | Medium |
| Role switch | Reliever→starter | About −5.5 Stuff+ points; not −5.5 strikeout percentage points | E10 | Unknown | FG+ + API role; public reads free, exports unverified | No | Medium |
| Grade dispersion | Stuff+, SP / RP | SD 12.16 / 17.02 grade points | E10 | Unknown | FG+; price unverified | No | High definition / Medium transport |
| Grade dispersion | Location+, SP / RP | SD 3.34 / 5.87 | E10 | Unknown | FG+; price unverified | No | High definition / Medium transport |
| Grade dispersion | Pitching+, SP / RP | SD 4.94 / 6.61 | E10 | Unknown | FG+; price unverified | No | High definition / Medium transport |
| Arsenal-shape predictive model | Annual pitcher K%; 402 pitchers, 2012–2017 | More than 2.5 million pitches; test median absolute error 2.47 percentage points; not a next-start or betting validation | E34 | Unknown | SC velocity/movement + API BF; free | No | Medium |
| Arsenal-shape benchmark gain | Random forest; train 2012–2016, test 2017; 170 test pitchers | MAE 2.94 vs control 3.31 percentage points: improvement 0.37 points; full-season contemporaneous inputs | E34 | Unknown; no sportsbook comparison | SC + API; free | No | Medium |
| Arsenal-shape error distribution | Same test; minimum 1,000 pitches and average 10 BF/appearance | 147/170 predictions (86.5%) within five percentage points; short relievers excluded | E34 | Unknown | SC + API; free | No | Medium |
| Within-start velocity | Fastballs, first inning→minimum of fifth/sixth | 91.19±2.91→90.61±3.01 mph; d=0.20; 2015 starters, minimum 100 IP, pitch/inning cell minimum 20; pitcher count not stated | E17 | Unknown | SC speed/inning/pitch type; free | No | Medium descriptive |
| Within-start release height | Same sample | 5.90±0.35→5.84±0.36 ft; d=0.17 | E17 | Unknown | SC release fields; free; historical tracking differs | No | Medium |
| Within-start resultant release distance | Same sample | 6.15±0.35→6.09±0.35 ft; d=0.18 | E17 | Unknown | SC release fields; free | No | Medium |
| Within-start release angle | Same sample | 74.9±6.17→75.1±6.31°; d=−0.04 | E17 | Unknown | SC release fields; free | No | Medium |
| Fatigue heterogeneity | Same selected starters | 70% lost velocity; 85% lost resultant distance; 83% lost height | E17 | Unknown | SC + API; free | No | Medium descriptive |
| Reliever no-rest penalty | Zero days vs same pitchers' rested appearances, composition matched | +0.2 runs allowed per nine innings; 2021; exact BF/appearance count not given in inspected comparison | E16 | Unknown: no full-game/F5 residual-price test | API prior game pitch counts/BF; free | No | Medium |

**High confidence:** no universal mph-to-next-start-K coefficient was verified. The velocity study selected a later-inning minimum and surviving starters, so it cannot identify a causal fatigue penalty [E17]. **High confidence:** Stuff+ predictive crossover and reliability do not quantify how a sportsbook misprices a strikeout line [E10].

## Catcher framing, umpire zones, and ABS

The fatigue-study ± values above reproduce the author's reported dispersion; its text does not explicitly identify the uncertainty convention for every mean [E17]. Do not read them as confidence intervals. **Confidence: High** for this limitation.

Framing coefficients below are historical. Cross's regressions express K and BB changes as **rate fractions per framing run per nine innings**; converting those slopes to percentage points is arithmetic, not a new estimate [E12]. His attribution model omitted umpire random effects. The retrospective framing table covers 2008–2018; the exact regression-observation count and separately delimited regression era are not supplied in the inspected prose [E12]. A catcher season total is not the adjustment to a single starter's projection. **Confidence: High.**

| Factor | Exact granularity bucket | Quantified effect / sample / years | Source | Priced? | Endpoint + cost | Code | Confidence |
|---|---|---|---|---|---|---|---|
| Extra called strike → runs | Historical framing model | 0.135 saved runs per additional called strike | E12 | Unknown for props; separate umpire test E19 | FR + SC takes; free | No | Medium model convention |
| Framing → pitcher K rate | Per framing run / nine innings | Regression slope +0.03932 rate fraction = +3.932 percentage points; SE 0.001081; historical model | E12 | Unknown; not a betting study | FR + SC; free | No | Medium historical association |
| Framing → pitcher BB rate | Same denominator | −0.03881 = −3.881 percentage points; SE 0.0009144 | E12 | Unknown | FR + SC; free | No | Medium |
| Framing → estimator gap | xFIP minus adjusted framing-neutral xxFIP | −0.8884 runs; SE 0.02031 per framing run/nine | E12 | Unknown | FR + SC; free | No | Medium |
| Framing season value | Jonathan Lucroy, 2011 | +42.4 framing runs; retrospective estimate, not forecast | E12 | Unknown | FR; free public, historical metric differs | No | Medium |
| Framing season value | Tyler Flowers, 2017 | +31.9 runs | E12 | Unknown | FR; free | No | Medium |
| Framing season value | Ryan Doumit, 2008 | −57.8 runs | E12 | Unknown | FR; free | No | Medium |
| Framing forecast | Yasmani Grandal, 2019 | +17.5 runs in projected 120 caught games; 7,599 called pitches | E12 | Unknown | FR + API expected catcher; free | No | Medium |
| Framing forecast | Tyler Flowers, 2019 | +15.4 runs in 74 games; +24.8 per 120 games | E12 | Unknown | FR + API; free | No | Medium |
| Zone expansion | RHB, 2008→2014 | Approximate +34 square inches of called zone | E13 | Partly historically: umpire-information study E19, not this trend coefficient | SC location/zone/takes; free | No | Medium |
| Zone expansion | LHB, 2008→2014 | Approximate +30 square inches | E13 | Partly historically, E19 | SC; free | No | Medium |
| Zone enforcement → scoring | Aggregate historical change, 2008→2014 | About 0.3–0.5 fewer combined runs/game attributed to calls; broader scoring decline not wholly zone-driven | E13 | Partly historically, E19; not current edge | SC + API; free | No | Medium historical attribution |
| Low-zone called strike | At knee-hollow boundary, 2008 vs 2015 | Roughly 25%→over 60% call probability | E13 | Unknown for this specific location | SC `plate_z`, `sz_bot`, takes; free | No | Medium |
| Umpire behavioral heterogeneity | Assignment information disclosure | Partial price adjustment; exact betting ROI and subgroup cutoffs not quantified in the opened abstract | E19 | Partly, historical MLB totals test | API officials + SC zone; free; odds archive price unverified | No | High abstract finding / Low current edge |
| Umpire discrimination | Pitcher/umpire ethnic match and scrutiny | Directional behavior verified; effect size not quantified in opened abstract | E35 | Unknown; AER study is not a totals strategy | SC + API officials; free; no ethnicity endpoint adopted | No | High limitation |

The following annual zone table is descriptive, **not** a causal per-square-inch K multiplier [E14]. Scoring is runs per team-game, whereas the aggregate scoring row above is combined scoring [E13,E14].

| Factor | Year | Zone area, square inches | Area below 21 inches | K% | BB% | R/G | Source | Priced? | Endpoint + cost | Code | Confidence |
|---|---|---:|---:|---:|---:|---:|---|---|---|---|---|
| Called-zone regime | 2009 | 435 | 0 | 18.0 | 8.9 | 4.61 | E14 | Unknown | SC + API; free | No | Medium descriptive |
| Called-zone regime | 2010 | 436 | 6 | 18.5 | 8.5 | 4.38 | E14 | Unknown | SC + API; free | No | Medium descriptive |
| Called-zone regime | 2011 | 448 | 11 | 18.6 | 8.1 | 4.28 | E14 | Unknown | SC + API; free | No | Medium descriptive |
| Called-zone regime | 2012 | 456 | 19 | 19.8 | 8.0 | 4.32 | E14 | Unknown | SC + API; free | No | Medium descriptive |
| Called-zone regime | 2013 | 459 | 30 | 19.9 | 7.9 | 4.17 | E14 | Unknown | SC + API; free | No | Medium descriptive |
| Called-zone regime | 2014 | 475 | 47 | 20.4 | 7.6 | 4.07 | E14 | Unknown | SC + API; free | No | Medium descriptive |
| Called-zone regime | 2015 | 478 | 50 | 20.4 | 7.7 | 4.25 | E14 | Unknown | SC + API; free | No | Medium descriptive |
| Called-zone regime | 2016 | 474 | 45 | 21.1 | 8.2 | 4.48 | E14 | Unknown | SC + API; free | No | Medium descriptive |

ABS: the verified granular comparison below concerns **Triple-A in 2025**, not a measured causal MLB effect [E27]. Do not transport challenge success into a proportional framing discount. **Confidence: High.**

| Factor | Exact bucket | Quantified effect (challenge success) | Source | Priced? | Endpoint + cost | Code | Confidence |
|---|---|---|---|---|---|---|---|
| ABS overturn | Batter, all counts | 45% | E27 | Unknown | ABS; free | No | Medium; Triple-A |
| ABS overturn | Batter, two strikes | 36% | E27 | Unknown | ABS; free | No | Medium; Triple-A |
| ABS overturn | Batter, full count | 34% | E27 | Unknown | ABS; free | No | Medium; Triple-A |
| ABS overturn | Batter, other counts | 51% | E27 | Unknown | ABS; free | No | Medium; Triple-A |

These are overlapping conditioning sets, not disjoint probabilities to add [E27]. Exact subgroup challenge counts were not reproduced in the inspected article. MLB next-season K/BB/total effects remain unquantified here.

## Travel and jet lag: retain the direction and home/away split

Song et al. analyze **46,535 games, 1992–2011**, with **4,919 team instances** of residual jet lag of at least **two hours**, assuming adaptation of about **one hour/day** [E15]. Thus a time-zone crossing is not automatically a jet-lag game. Coefficients are adjusted associations, not causal penalties; the authors use directional one-tailed tests. **Confidence: High** for sample/design; **Medium** for external transport. The rows below preserve opposing home/away and east/west patterns instead of inventing a universal travel tax.

| Factor | Bucket | Quantified coefficient ± SE; rate or count per team-game | Source | Priced? | Endpoint + cost | Code | Confidence |
|---|---|---|---|---|---|---|---|
| Jet lag → wins | Home, east / west | −3.5±1.9 / −2.0±1.6 percentage points | E15 | Unknown | API schedule/venues; free | No | Medium |
| Jet lag → wins | Away, east / west | −2.1±1.5 / −1.0±1.3 percentage points | E15 | Unknown | API; free | No | Medium |
| Jet lag → own runs | Home, east / west | −0.150±0.121 / −0.098±0.104 | E15 | Unknown | API; free | No | Medium |
| Jet lag → own runs | Away, east / west | −0.011±0.096 / −0.018±0.087 | E15 | Unknown | API; free | No | Medium |
| Jet lag → own doubles | Home, east / west | −0.146±0.053 / −0.015±0.045 | E15 | Unknown | API; free | No | Medium |
| Jet lag → own triples | Home, east / west | −0.031±0.018 / −0.003±0.015 | E15 | Unknown | API; free | No | Medium |
| Jet lag → own SB | Home, east / west | −0.062±0.036 / −0.040±0.031 | E15 | Unknown | API; free | No | Medium |
| Jet lag → own GIDP | Home, east / west | +0.062±0.032 / +0.032±0.028 | E15 | Unknown | API; free | No | Medium |
| Jet lag → runs allowed | Home, east / west | +0.197±0.124 / −0.083±0.106 | E15 | Unknown | API; free | No | Medium |
| Jet lag → runs allowed | Away, east / west | +0.162±0.093 / +0.069±0.084 | E15 | Unknown | API; free | No | Medium |
| Jet lag → HR allowed | Home, east / west | +0.107±0.041 / −0.023±0.036 | E15 | Unknown | API; free | No | Medium |
| Jet lag → HR allowed | Away, east / west | +0.073±0.031 / −0.004±0.028 | E15 | Unknown | API; free | No | Medium |
| Home advantage | All games in study | Home win frequency 53.9%, not an extra probability on top of the market | E15 | Unknown: not tested against odds | API; free | No | Medium historical |

## Wind × park: corrected live vendor register

**Low confidence for causal effect or edge; High for transcription.** These are OverUnderWeather's own observational results, not peer-reviewed replication. The source measures game runs relative to each park-season mean and compares wind out versus in at **at least 5 mph**, with a minimum **40 games per group**, during **2021–2026** [E25]. It does not fully adjust the matchup, temperature, selection of roof state, or forecast error. The source's significance labels are uncorrected for searching parks. Do not call a selected park a proven edge.

Data key **WD** below means API `gameData.weather`/plays plus WX forecasts and ODDS (free public study tables; original vendor weather-archive bulk endpoint and odds-export cost **not verified**). API outcomes/weather can reconstruct an independent test; it is not asserted to be the vendor's exact raw archive.

| Factor | Exact park; out / in game counts | Out−in park-season-adjusted combined runs/game; t | Wind-out runs minus closing total | Source | Priced? | Endpoint + cost | Code | Confidence |
|---|---|---|---|---|---|---|---|---|
| Wind out vs in | Wrigley; 106 / 176 | +4.04; 6.62 | +1.62 | E25 | Partly? selected residual, not proof | WD; public tables free; raw price unverified | No | Low causal/edge |
| Wind out vs in | Fenway; 137 / 76 | +2.23; 3.75 | +0.91 | E25 | Unknown; selected split | WD | No | Low |
| Wind out vs in | Busch; 70 / 43 | +1.47; 2.11 | +0.39 | E25 | Unknown | WD | No | Low |
| Wind out vs in | PNC; 139 / 43 | +1.41; 2.05 | +1.49 | E25 | Unknown | WD | No | Low |
| Wind out vs in | Yankee; 96 / 56 | +1.10; 1.57 | +0.46 | E25 | Unknown | WD | No | Low |
| Wind out vs in | Kauffman; 97 / 69 | +1.07; 1.57 | +0.11 | E25 | Unknown | WD | No | Low |
| Wind out vs in | Nationals; 93 / 49 | +1.00; 1.16 | +1.55 | E25 | Unknown | WD | No | Low |
| Wind out vs in | Guaranteed Rate; 52 / 90 | +0.57; 0.67 | +0.25 | E25 | Unknown | WD | No | Low |
| Wind out vs in | Citi; 167 / 40 | +0.42; 0.48 | +0.81 | E25 | Unknown | WD | No | Low |
| Wind out vs in | Comerica; 84 / 67 | +0.24; 0.34 | +0.60 | E25 | Unknown | WD | No | Low |
| Wind out vs in | American Family; 41 / 76 | +0.13; 0.18 | +0.09 | E25 | Unknown | WD | No | Low |
| Wind out vs in | Progressive; 52 / 158 | −0.13; −0.22 | −0.10 | E25 | Unknown | WD | No | Low |
| Wind out vs in | Rogers; 95 / 47 | −0.17; −0.25 | +0.41 | E25 | Unknown | WD | No | Low |
| Wind out vs in | Citizens Bank; 156 / 51 | −0.19; −0.22 | +0.73 | E25 | Unknown | WD | No | Low |
| Wind out vs in | Truist; 104 / 73 | −0.20; −0.29 | +0.43 | E25 | Unknown | WD | No | Low |
| Wind out vs in | Target; 88 / 78 | −0.41; −0.58 | +0.45 | E25 | Unknown | WD | No | Low |
| Wind out vs in | Coors; 45 / 134 | −0.54; −0.68 | −0.90 | E25 | Unknown | WD | No | Low |
| Wind out vs in | Great American; 117 / 43 | −0.72; −0.79 | +0.25 | E25 | Unknown | WD | No | Low |

**High confidence:** the market-residual column is an absolute mean residual, not an incremental effect against a matched non-wind group or an ROI. It cannot be converted to a win rate from these means. Different weather sources and corrected bearings change bucket membership; archive source versions before evaluating a rule.

### Wind-speed buckets against closing totals

Source [E24], corrected live main table: **11,547** outdoor games with closing totals, **2021–2026**. “Residual difference” below is group mean of runs−close minus the all-game mean, **+0.45 runs**; it is not a causal run adjustment. The prereported main test is wind out **10+ mph**, **1,377 games**, **662 overs / 671 unders / 44 pushes**, **49.7%** over among decisions, difference against other games **+0.11 runs**, **t=0.90** [E24]. **Medium confidence** in the reported null; **Low confidence** in profitability or raw-data reproducibility.

| Factor | Exact wind bucket | Games | Residual difference; t | Over rate, decisions | Source | Priced? | Endpoint + cost | Code | Confidence |
|---|---|---:|---|---:|---|---|---|---|---|
| Wind → close residual | Out, 5–9 mph | 2,149 | +0.12; 1.26 | 50.4% | E24 | Yes (sample), no detected gap | WD; public free, raw price unverified | No | Medium null / Low edge |
| Wind → close residual | Out, 10–14 mph | 1,020 | +0.12; 0.87 | 49.9% | E24 | Yes (sample) | WD | No | Medium null / Low edge |
| Wind → close residual | Out, 15+ mph | 357 | +0.05; 0.20 | 49.0% | E24 | Yes (sample) | WD | No | Medium null / Low edge |
| Wind → close residual | In, 5–9 mph | 1,046 | +0.06; 0.43 | 49.9% | E24 | Yes (sample) | WD | No | Medium null / Low edge |
| Wind → close residual | In, 10–14 mph | 359 | −0.36; −1.69 | 46.7% | E24 | Unknown; weak selected directional estimate | WD | No | Low |
| Wind → close residual | In, 15+ mph | 84 | −0.02; −0.05 | 51.8% | E24 | Yes (sample), low power | WD | No | Low |
| Wind → close residual | Cross-field, 5–9 mph | 2,665 | +0.01; 0.12 | 49.1% | E24 | Yes (sample) | WD | No | Medium null / Low edge |
| Wind → close residual | Cross-field, 10–14 mph | 1,080 | −0.12; −0.83 | 47.9% | E24 | Yes (sample) | WD | No | Medium null / Low edge |
| Wind → close residual | Cross-field, 15+ mph | 263 | −0.35; −1.35 | 49.0% | E24 | Yes (sample) | WD | No | Medium null / Low edge |
| Wind → close residual | Calm, under 5 mph | 2,524 | −0.06; −0.63 | 48.7% | E24 | Yes (sample) | WD | No | Medium null / Low edge |

Version warning: the same live page's FAQ retained **1,250 games / 597 overs / 612 unders / t=0.53**, inconsistent with its updated main table [E24]. Its correction note explicitly retracts the earlier wind-in significance after correcting park directions. This register uses the main table; the old FAQ/sample and the earlier first-pass wind-in significance are **excluded from inference**. **Confidence: High** for observed inconsistency; **Low** for any selected betting claim from this vendor. No independently replicated ROI is claimed.

## Roof state × park

Source [E26]: **2021–2026**, **3,281 games**, **3,278** with a closing total. Park-season-adjusted open-minus-closed effects: **+0.13 combined runs** (t **0.87**), **+0.07 HR** (t **1.26**), and **−0.10 runs relative to close** (t **−0.66**) [E26]. Per-park values below are **raw descriptive means**, not adjusted effects. Roof closure is selected by weather. **Confidence: Medium** for the pooled null, **Low** for individual-park causal effects.

| Factor | Exact park; open / closed sample | Combined runs open / closed | HR open / closed | Runs−close open / closed | Source | Priced? | Endpoint + cost | Code | Confidence |
|---|---|---|---|---|---|---|---|---|---|
| Roof state | American Family; 258 / 218 | 8.60 / 8.51 | 2.38 / 2.25 | +0.44 / +0.57 | E26 | Unknown per park; pooled null | API weather roof + ODDS; public tables free, raw price unverified | No | Low causal |
| Roof state | Chase; 118 / 356 | 9.74 / 9.44 | 2.14 / 2.05 | +0.73 / +0.68 | E26 | Unknown per park | API + ODDS | No | Low |
| Roof state | Globe Life; 59 / 415 | 9.36 / 8.53 | 2.51 / 2.39 | +0.77 / +0.26 | E26 | Unknown per park | API + ODDS | No | Low |
| Roof state | Marlins; 42 / 432 | 8.69 / 8.58 | 1.79 / 1.99 | +0.48 / +0.75 | E26 | Unknown per park | API + ODDS | No | Low |
| Roof state | Minute Maid; 11 / 466 | 9.27 / 8.71 | 2.73 / 2.46 | +0.50 / +0.45 | E26 | Unknown; thin open group | API + ODDS | No | Low |
| Roof state | Rogers; 269 / 163 | 8.86 / 8.66 | 2.48 / 2.25 | +0.44 / +0.38 | E26 | Unknown per park | API + ODDS | No | Low |
| Roof state | T-Mobile; 402 / 72 | 7.83 / 7.75 | 2.35 / 2.18 | +0.21 / +0.29 | E26 | Unknown per park | API + ODDS | No | Low |

## Market-pricing tests

This table lists the directly relevant studies verified in this search; it is not a claim to have located every published MLB efficiency paper. Abstract-only sources do not support invented strategy buckets, prices, sample counts, or ROI. Closing-total residuals are not returns. **Confidence: High.**

| Study / factor | Market, rule and era | Sample / exact result verified | ROI / hit rate and price qualification | Later disappearance / limitation | Source / confidence |
|---|---|---|---|---|---|
| Air density | MLB totals, atmospheric conditions, 2012 | Publisher appendix: 2,430 observations; abstract reports residual relationship and positive-return rules | Effect size not quantified in sources inspected: ROI, hit rate, density cutoffs and price schedule inaccessible | No verified later identical-rule replication; modern wind null is not a replication of an air-density rule | E18; Medium historical direction, Low current edge; abstract + appendix only |
| Umpire behavior / assignment disclosure | MLB totals; micro-level zone information | Over 2.5 million decisions; abstract reports partial adjustment and exploitable information | Effect size not quantified in opened abstract; exact ROI, bet count, assignment subset and test era not verified | Current ABS regime changes the mapping. No verified current replication | E19; High abstract conclusion, Low executable edge; abstract only |
| Favorite–longshot bias | MLB moneylines; within/across odds bins; original study | Reverse bias; original sample years/count not verified from opened abstract | Deviations explicitly insufficient for profit after commissions; exact ROI/hit rate not quantified | Later update retains bias; do not confuse bias with profitable underdog rule | E20; High interpretation; abstract only |
| Favorite–longshot update | MLB moneylines, 1990–1999 | Additional decade, bias strength described as similar; exact game count unavailable | Effect size not quantified in opened abstract | Authors call bias persistent; does not verify modern profitability | E21; Medium historical persistence; abstract only |
| Totals streak rule | MLB over/under, 1996–2000 | Profitable in 1997, not other inspected seasons; exact bet counts unavailable | Effect size not quantified in opened abstract | Disappearance within the same sample; do not reuse its speculative league-change explanation as causal proof | E22; High reported transience; abstract only |
| Information assimilation / line movement | MLB moneyline, 1977–2018 | More than 88,000 games; improved forecast accuracy, larger relative moves less accurate on average | No verified deployable ROI or movement threshold in opened abstract | Supports quote-path collection; not proof of “fade the move” | E23; Medium; thesis abstract only |
| Wind out, primary rule | Outdoor MLB totals, out 10+ mph, 2021–2026 | 1,377 games; 662 W / 671 L / 44 pushes | Over 49.7% of decisions; actual-priced ROI not given; +0.11-run residual gap vs other games, t=0.90 | Null in current corrected table; FAQ still inconsistent | E24; Medium null, Low reproducibility |
| Wind in, selected band | Outdoor totals, in 10–14 mph, same era | 359 games; 162 overs / 185 unders; remaining outcomes pushes | Under wins 185/347 = 53.3% (calculated from source counts); no actual-priced ROI verified | Corrected t=−1.69; older t=−2.10 withdrawn; selection among bands weakens inference | E24; Low edge |
| Park-specific wind | Wrigley wind out, same era | 106 out / 176 in for outcome comparison; +1.62 runs−close in out games, t=3.02 | Hit rate, actual price ROI and market-eligible subset count not tabulated in inspected park table | Selected after examining parks; not independently replicated; residual mean ≠ profit | E25; Low edge |
| Roof state | Retractable-roof MLB totals, 2021–2026 | Open 1,159 / closed 2,122 games; close-eligible sample 3,278 | Over rates open 50.0% / closed 50.1%; adjusted close-residual difference −0.10, t=−0.66; actual-priced ROI unavailable | No detectable pooled edge in this vendor sample | E26; Medium pooled null / Low reproducibility |
| First-five markets | F5 sides / totals; starter, bullpen and TTOP features | No verified factor-specific price test with reproducible sample found | Effect size not quantified in sources | A probability-of-leading model is not evidence of profitable F5 wagering | Search gap; Low |
| Pitcher strikeout props | Weather, umpire, CSW, pitch shape and lineup | No verified peer-reviewed factor-by-closing-K-price test found | Effect size not quantified in sources | Repositories, vendor advice, and local seasonal results are not independent validation | Search gap; Low |
| Batter hits/TB/HR props | Park × hand, lineup, pitch mix and weather | No verified factor-specific current closing-price test found | Effect size not quantified in sources | Do not infer prop efficiency or inefficiency from full-game totals | Search gap; Low |

Dollar arithmetic only, **not an empirical return**: under a hypothetical common price of −110, risking **$110** to win **$100**, break-even among decisions is **110/210 = 52.38%**. The corrected wind-out record above would yield **662×$100 − 671×$110 = −$7,610**, a hypothetical return of **−5.19%** on **$146,630** decided-bet stakes. Push stakes would change the denominator. Actual offers were not verified, so this is not the vendor strategy's observed ROI [E24, counts; arithmetic and stipulated price]. **Confidence: High** for conditional arithmetic, **Low** for actual execution relevance.

## Requested buckets without a defensible coefficient

These gaps matter. An exhaustive register should expose them, not populate them with plausible numbers. Each row records the finest requested distinction still missing. **Low confidence** in any fixed adjustment; **High confidence** that this search did not verify one.

| Factor | Exact bucket requested | Quantified effect / missing evidence | Source or inspected evidence | Priced? | Endpoint + cost | Code | Confidence |
|---|---|---|---|---|---|---|---|
| Reliever rest | No rest / one / two / at least three days off | Only no-rest vs pooled rested estimate verified above; no separate intermediate-rest coefficients found | E16 | Unknown | API prior appearances/pitch counts; free | No | Low fixed coefficient |
| Bullpen workload | Previous day's pitches; rolling prior-three-day workload; leverage arm availability | No quantified evidence found for a universal per-pitch or workload-bucket scoring multiplier | E16; search gap | Unknown | API pitch counts, appearances, roles; free | No | Low |
| Starter rest | Short / usual rotation interval / extended rest, role specific | No quantified evidence found for K, BB, HR or outs coefficients by exact rest day | E07,E17 do not estimate this | Unknown | API schedule + starter logs; free | No | Low |
| Day after night | Starter fresh vs returning hitters; catcher/bench rotation; getaway overlap | No fully opened, usable causal coefficient or current-priced rule verified | Carleton/SABR lead; source body inaccessible; excluded below | Unknown | API start times/lineups; free | No | Low |
| Travel | Residual single-hour shift vs larger shift; adaptation-day buckets | E15 pools larger residual shifts; no separately supported per-day/per-zone prop coefficient here | E15 | Unknown | API schedule/venues; free | No | Low |
| Wind | Separate strong-wind tails beyond vendor's pooled high-speed bucket | No quantified evidence found; do not subdivide pooled tail with invented numbers | E24,E25 | Unknown | API weather + WX; free public; forecast archive cost unverified | No | Low |
| Wrigley wind × batter | LF/RF direction × actual batting hand × fly-ball role | No reproducible hand-specific or per-mph coefficient verified | E25 only park-wide comparison | Unknown | SC spray/hand + API weather; free | No | Low |
| Air pressure | Pressure bands independent of park altitude and temperature | No quantified standalone coefficient verified | E18 abstract; E02 temperature study | Unknown | WX pressure; free NWS forecast; station coverage varies | No | Low |
| Ambient humidity | Weather RH independent of temperature/pressure | No quantified standalone game adjustment verified; lab storage RH is different | E02,E03 | Unknown | WX RH; free | No | Low |
| Coors altitude | Altitude alone, separated from geometry/contact/pitch movement | No isolated current causal run/HR multiplier verified; use observed hand/event park indices, not an additive altitude tax | E03,E04 | Unknown for isolated altitude | PF-L/R + SC; free | No | Low isolated / High park extraction |
| Humidor history | Coors adoption vs later settings; league-wide adoption; park-by-month responses | No verified isolated causal before/after coefficient for each regime; lab estimate is not that result | E03; E04 already contains average park regime | Unknown | SC + API venue; settings archive endpoint not verified | No | Low causal |
| Catcher replacement | Framing × pitcher handedness × count × umpire × challenge inventory | No verified current-regime per-game coefficient | E12 historical; E27 Triple-A; E32 current dashboard | Unknown | SC + FR + ABS + API; free | No | Low |
| Umpire totals records | Named-umpire raw over/under streaks, Covers-style | No timestamp-safe matched-price strategy verified; raw record not zone-adjusted skill | E19 abstract supports mechanism, not a raw-record rule | Unknown | API officials + SC; free; odds vendor price unverified | No | Low |
| Defense/OAA | Actual defenders × infield/outfield × contact direction/speed | No universal OAA-season-total→next-game hit/total/outs coefficient verified | E31 definition/leaderboard only | Unknown | OAA + SC contact + API lineup; free | No | Low coefficient |
| Pitch-type matchup | Batter vs opposing arsenal, hand × count × location × usage | Martin validates pitcher-level annual skill, not batter-by-arsenal prop adjustments; no transferable matchup coefficient found | E34 | Unknown | SC `pitch_type`, hands, location and terminal outcomes; free | No | Low matchup uplift |
| Hook/removal | Pitch count × runs × inning × leverage × bullpen/manager | No universal threshold-bucket effect verified; conditional survival model needed | E07 continuous trend; not hook model | Unknown | API play sequence / pitching changes; free | No | Low fixed coefficient |
| Blowout game state | Favorite/underdog strength × margin threshold × starter/reliever role | No quantified margin/odds-bucket removal or prop adjustment found | Search gap | Unknown | API score state; ODDS price archive unverified | No | Low |
| First-five derivative | Starter dominance vs bullpen independence; opener/bulk exceptions | No verified universal percentage of variance explained or executable F5 effect size | E07,E34 do not test F5 prices | Unknown | API pitching sequence + actual F5 offers; game data free, odds price unverified | No | Low |
| ABS net scoring/K effect | MLB current regime; original vs reviewed call, count, role, hand and challenge stock | No verified causal per-game totals or pitcher-prop coefficient | E27 is Triple-A; E32 live descriptive dashboard | Unknown | ABS + SC + API; free | No | Low coefficient |

## Unverified leads (excluded)

| Lead | Verification outcome / exclusion reason | Consequence |
|---|---|---|
| Remembered Nathan carry slope larger than the registered value | Opened Nathan note supplies a different specified-trajectory slope [E01] | Use registered number; no extrapolation to every launch angle. |
| “Kovalchik” weather–HR paper | No matching primary MLB study verified under that author lead | Do not invent author/title or an effect estimate. Callahan et al. provide the verified peer-reviewed weather result [E02]. |
| Coors humidor retrospective attributed to Nathan in Baseball Prospectus | Relevant page discovered, but direct read blocked by firewall | Do not import its retrospective rates or uncertainty interval; use opened laboratory paper [E03]. |
| Blanket league-wide humidor-adoption run penalty | Commentary and preliminary comparisons found; no isolated, controlled coefficient verified | Exclude fixed league/park percentage. |
| Wrigley HR multiplier attributed to meteorologist commentary | Secondary quotation found; original sample, years, hand/direction definitions and independent price test not verified | Exclude the remembered multiplier; vendor park comparison is explicitly lower-confidence [E25]. |
| Old OverUnderWeather significance and samples | Corrected main table differs from stale FAQ, and page notes direction corrections [E24] | Exclude older significance; preserve current table and version warning. |
| The Book full platoon/TTOP tables | Full book not opened | Attribute historical TTOP to Brill's explicit secondary report [E07], and regression summary to Cameron [E09]; do not pretend to have read underlying book tables. |
| Lichtman day-after-night / pinch-hitter / DH penalties | Discovered WordPress article returned Gone on open | Exclude numerical effects; no dead URL listed as a verified source. |
| Carleton day-game-after-night-game study | SABR excerpt identifies a relevant analysis, but full numerical study not inspected | Exclude coefficient and betting-return claims. |
| Mills–Salaga maximum betting return | Publisher search preview exposes a maximum-return highlight; direct publisher full-text/abstract opens blocked while RePEc abstract resolves [E19] | Exclude the maximum number and strategy cutoffs from verified effects; abstract supports historical partial adjustment only. |
| Ryan–Celestin, *Game over?* | Relevant study discovered; direct publisher opens blocked, no complete return table verified | Exclude numerical ROI/disappearance claims drawn only from previews; a separate, verified streak-transience abstract is registered [E22]. |
| Pitcher-K prop profitability studies / code repositories | Search found practitioner guides and repositories, without an independently verified factor-by-price study | No scientific ROI claimed. |
| ABS tracker net-K totals | Third-party tracker found with limited captured-event coverage and unclear completeness | Exclude its net-K claim from league-wide inference; use official dashboard and explicitly labeled Triple-A evidence [E27,E32]. |

## Sources

Verification date: October 21, 2026. **Opened** means substantive page/PDF/data inspected successfully through the web tool or direct HTTP. A later blocked route does not erase a successful web open; route discrepancies are noted. **Abstract only** limits inference to the inspected summary. Sources are counted as bibliography entries, not every URL variant. Numerical data extraction is factual transcription, with no long prose quotation.

| ID | Author(s), year, title, venue, URL | Verification note |
|---|---|---|
| E01 | Alan M. Nathan (2023). **The Effect of Temperature on Home Run Production (Revisited).** University of Illinois physics research note. https://baseball.physics.illinois.edu/HRProbTemp.pdf | Opened full PDF; trajectory assumptions and seasonal table inspected. |
| E02 | Christopher W. Callahan, Nathaniel J. Dominy, Jeremy M. DeSilva, Justin S. Mankin (2023). **Global Warming, Home Runs, and the Future of America's Pastime.** Bulletin of the American Meteorological Society. https://journals.ametsoc.org/view/journals/bams/104/5/BAMS-D-22-0235.1.xml ; author-hosted published PDF https://bpb-us-e1.wpmucdn.com/sites.dartmouth.edu/dist/f/2053/files/2025/08/2023_Callaghan_bams-BAMS-D-22-0235.1.pdf | Opened; PDF fetched HTTP 200 and full text extracted. Used published PDF, not earlier prepublication abstract's smaller BBE count. |
| E03 | Alan M. Nathan, Lloyd V. Smith, Warren L. Faber, Daniel A. Russell (2011). **Corked bats, juiced balls, and humidors: The physics of cheating in baseball.** American Journal of Physics. https://www.acs.psu.edu/drussell/bats/Papers/CheatingPaper.pdf | Opened full published PDF; HTTP 200; laboratory groups, humidity/temperature and modeled carry effects inspected. |
| E04 | MLB Advanced Media / Baseball Savant (n.d., live data accessed 2026). **Statcast Park Factors.** Baseball Savant. https://baseballsavant.mlb.com/leaderboard/statcast-park-factors ; filtered https://baseballsavant.mlb.com/leaderboard/statcast-park-factors?year=2025&batSide=L ; https://baseballsavant.mlb.com/leaderboard/statcast-park-factors?year=2025&batSide=R | All HTTP 200; method inspected; embedded JSON parsed; actual hand, year range, exposure and event indices used. Dynamic default differs from filtered historical window. |
| E05 | Joe Douglas (2017). **Ottoneu 101: Plate Appearances by Lineup Spot.** FanGraphs RotoGraphs. https://fantasy.fangraphs.com/buying-generic-plate-appearances-by-lineup-spot/ | Opened full article via direct HTTP 200; tables and denominator caveat inspected; article explicitly identifies data season. |
| E06 | Eamon Sinclair (2021). **Weighted Runs Batted In Efficiency.** FanGraphs Community Research. https://community.fangraphs.com/weighted-runs-batted-in-efficiency/ | Opened HTTP 200; occupancy table inspected. Community analysis, not peer reviewed. |
| E07 | Ryan S. Brill, Sameer K. Deshpande, Abraham J. Wyner (2023 revision; initial preprint 2022). **A Bayesian analysis of the time through the order penalty in baseball.** arXiv; accepted to Journal of Quantitative Analysis in Sports per manuscript. https://arxiv.org/html/2210.06724v2 | Opened full text HTTP 200; sample, TTOP contrasts, tables of handedness/home and quality, uncertainty definitions inspected. |
| E08 | Piper Slowinski; updated by Neil Weinberg (2010; update 2017). **Sample Size.** FanGraphs Sabermetrics Library. https://library.fangraphs.com/principles/sample-size/ | Opened full article HTTP 200; hitter/pitcher reliability tables and continuous-reliability caveat inspected. |
| E09 | Dave Cameron (2013). **Justin Upton Is Not a Park Effect Mirage.** FanGraphs. https://blogs.fangraphs.com/justin-upton-is-not-a-park-effect-mirage/ | Opened full article HTTP 200; platoon shrinkage summary and aggregate home/away comparison inspected. Secondary report of Book framework. |
| E10 | Owen McGrattan (2023). **Stuff+, Location+, and Pitching+ Primer.** FanGraphs Sabermetrics Library. https://library.fangraphs.com/pitching/stuff-location-and-pitching-primer/ | Opened full article HTTP 200; role-specific dispersion, reliability and forecasting crossover inspected. Model-maintainer analysis, not independent betting validation. |
| E11 | Ariel Cohen (2020). **wPDI & CSW: Strikeout Rate.** FanGraphs RotoGraphs. https://fantasy.fangraphs.com/wpdi-csw-strikeout-rate/ | Opened full article HTTP 200; same-season association and descriptive ratio discussion inspected. |
| E12 | Jared Cross (2019). **FanGraphs Pitch Framing.** FanGraphs. https://blogs.fangraphs.com/fangraphs-pitch-framing/ | Opened full article HTTP 200; regression slopes/SE, run convention, retrospective and projected catcher tables inspected. |
| E13 | Brian M. Mills (2017). **Umpire Analytics.** The SABR Book of Umpires and Umpiring; Society for American Baseball Research. https://sabr.org/journal/article/umpire-analytics/ | Opened full chapter; primary author's synthesis of zone research. Historical effects, not current ABS coefficients. |
| E14 | Jon Roegele (2016). **The 2016 Strike Zone.** The Hardball Times / FanGraphs. https://tht.fangraphs.com/the-2016-strike-zone/ | Opened; annual zone/K/BB/scoring table inspected. Descriptive series. |
| E15 | Alex Song, Thomas Severini, Ravi Allada (2017). **How jet lag impairs Major League Baseball performance.** Proceedings of the National Academy of Sciences. https://pmc.ncbi.nlm.nih.gov/articles/PMC5307448/ | Full article fetched HTTP 200 using requests; all main tables and design inspected. Browser route displayed challenge page. Observational coefficients, not betting returns. |
| E16 | Ben Clemens (2022). **How Bigger Bullpens Are Constraining Offense.** FanGraphs. https://blogs.fangraphs.com/how-bigger-bullpens-are-constraining-offense/ | Opened full article HTTP 200; composition-matched no-rest comparison inspected. |
| E17 | Mike Sonne (2015). **Can PitchFX Data Be Used to Identify Muscle Fatigue?** FanGraphs Community Research. https://community.fangraphs.com/can-pitchfx-data-be-used-to-identify-muscle-fatigue/ | Opened full article HTTP 200; sample selection, means, dispersion and standardized effects inspected. Community observational study. |
| E18 | Rodney J. Paul, Andrew P. Weinbach, Chris Weinbach (2014). **The Impact of Atmospheric Conditions on the Baseball Totals Market.** International Journal of Sport Finance. https://journals.sagepub.com/doi/abs/10.1177/155862351400900305 ; abstract record https://ideas.repec.org/a/jsf/intjsf/v9y2014i3p249-260.html | Opened **abstract only**, plus publisher's visible sample-frequency appendix. No ROI/regression-coefficient table access. |
| E19 | Brian M. Mills, Steven Salaga (2018). **A natural experiment for efficient markets: Information quality and influential agents.** Journal of Financial Markets. https://ideas.repec.org/a/eee/finmar/v40y2018icp23-39.html | Opened HTTP 200, **abstract only**. Publisher blocked on direct open; no maximum-return highlight adopted. |
| E20 | Linda M. Woodland, Bill M. Woodland (1994). **Market Efficiency and the Favorite-Longshot Bias: The Baseball Betting Market.** Journal of Finance. https://onlinelibrary.wiley.com/doi/abs/10.1111/j.1540-6261.1994.tb04429.x | Opened via web, **abstract only**; direct requests blocked. Explicit no-profit-after-commission conclusion inspected. |
| E21 | Linda M. Woodland, Bill M. Woodland (2003). **The Reverse Favourite–longshot Bias and Market Efficiency in Major League Baseball: An Update.** Bulletin of Economic Research. https://onlinelibrary.wiley.com/doi/abs/10.1111/1467-8586.00165 | Opened via web, **abstract only**; direct requests blocked. Update era and persistence claim inspected. |
| E22 | Kenneth H. Brown, Fred J. Abraham (2002). **Testing Market Efficiency in the Major League Baseball Over-Under Betting Market.** Journal of Sports Economics. https://ideas.repec.org/a/sae/jospec/v3y2002i4p311-319.html | Opened, **abstract only**. Era/profit transience verified; exact strategy returns unavailable. |
| E23 | Matthew Bouchard (2019). **Information and Market Efficiency: Evidence From the Major League Baseball Betting Market.** Harvard College bachelor's thesis. https://dash.harvard.edu/entities/publication/434dc6e1-ce30-401a-9a71-4fd161085ec9 | Opened repository page, **abstract only**; download request rate-limited. No exact strategy ROI adopted. |
| E24 | OverUnderWeather Research Desk (2026; methodology reviewer Kerry G. Kauffman). **Wind Blowing Out vs the MLB Betting Line.** OverUnderWeather. https://overunderweather.com/research/mlb-wind-blowing-out-vs-betting-line | Opened full live page HTTP 200; corrected main table, primary test, correction note and conflicting stale FAQ inspected. Vendor analysis; raw archive not independently reproduced. |
| E25 | OverUnderWeather Research Desk (2026; methodology reviewer Kerry G. Kauffman). **MLB Ballpark Wind Sensitivity: Which Parks Wind Actually Moves.** OverUnderWeather. https://overunderweather.com/research/mlb-ballpark-wind-sensitivity-study | Opened full page HTTP 200; park table, wind threshold, sample restrictions and selected-market-residual warning inspected. |
| E26 | OverUnderWeather Research Desk (2026; methodology reviewer Kerry G. Kauffman). **MLB Retractable Roofs: Open vs Closed Makes No Measurable Difference.** OverUnderWeather. https://overunderweather.com/research/mlb-roof-open-vs-closed-study | Opened full page HTTP 200; pooled adjusted null and raw park rows inspected. Causal effects not established. |
| E27 | Mike Petriello (2026). **There's loads of ABS data from last season. What does it all mean?** MLB.com. https://www.mlb.com/news/abs-challenge-system-statistical-breakdown-2025 | Opened full article via requests HTTP 200; author/date verified from page JSON. Registered numbers refer to Triple-A, not MLB. |
| E28 | MLB Advanced Media / Baseball Savant (n.d.). **Statcast Search CSV Documentation and CSV export.** Baseball Savant. https://baseballsavant.mlb.com/csv-docs ; sample https://baseballsavant.mlb.com/statcast_search/csv?all=true&type=pitcher&game_date_gt=2025-07-01&game_date_lt=2025-07-01 | Documentation and sample export fetched HTTP 200. Schema/data service, not empirical effect study. |
| E29 | MLB Advanced Media (n.d.). **StatsAPI schedule and live-game response.** MLB public data endpoints. https://statsapi.mlb.com/api/v1/schedule?sportId=1&date=2025-07-01 ; https://statsapi.mlb.com/api/v1.1/game/777283/feed/live | Both HTTP 200; source of reusable endpoint family/fields. Final game record is not a pregame-vintage snapshot. |
| E30 | MLB Advanced Media / Baseball Savant (n.d.). **Statcast Catcher Framing Leaderboard.** Baseball Savant. https://baseballsavant.mlb.com/leaderboard/catcher-framing | Opened HTTP 200; public operational data source; does not validate historical coefficient transfer. |
| E31 | MLB Advanced Media / Baseball Savant (n.d.). **Statcast Outs Above Average Leaderboard.** Baseball Savant. https://baseballsavant.mlb.com/leaderboard/outs_above_average | Opened HTTP 200; metric/leaderboard verified, universal next-game elasticity not supplied. |
| E32 | MLB Advanced Media / Baseball Savant (2026 live dashboard). **ABS Challenge Dashboard.** Baseball Savant. https://baseballsavant.mlb.com/abs | Opened HTTP 200; current challenge-data source. No fitted causal next-game coefficient extracted. |
| E33 | NOAA / National Weather Service (n.d.). **API Web Service.** National Weather Service documentation. https://www.weather.gov/documentation/services-web-api ; sample https://api.weather.gov/points/41.9484,-87.6553 | Documentation and points example HTTP 200; free service and endpoint routing verified. Forecast accuracy inside a stadium not asserted. |
| E34 | Eric P. Martin (2019). **Predicting Major League Baseball Strikeout Rates from Differences in Velocity and Movement Among Player Pitch Types.** MIT Sloan Sports Analytics Conference Research Papers Competition. https://www.sloansportsconference.com/research-papers/predicting-major-league-baseball-strikeout-rates-from-differences-in-velocity-and-movement-among-player-pitch-types ; full paper https://cdn.prod.website-files.com/68d6be744d7efccc2207f571/68d6be744d7efccc2207fa9f_Predicting-Major-League-Baseball-Strikeout-Rates-Update.pdf | Landing page and full paper HTTP 200. Full PDF confirms competition year, annual sample, train/test split, mean versus median error and control comparison. |
| E35 | Christopher A. Parsons, Johan Sulaeman, Michael C. Yates, Daniel S. Hamermesh (2011). **Strike Three: Discrimination, Incentives, and Evaluation.** American Economic Review. https://www.aeaweb.org/articles?id=10.1257/aer.101.4.1410 | Opened via web, **abstract only**; PDF link leads to access page. No numerical discrimination coefficient imported. |

## Implications for our app

| Decision | Quantified basis | Compared with outcome / line uncertainty | Plausibly unpriced? | Confidence |
|---|---|---|---|---|
| Build PA exposure before batter prop modifiers | Historical slot exposure spans 4.65 to 3.77 PA/team-game [E05] | Enough to change the mean counting opportunity materially; confirmed starter/substitution, home-half-inning censoring, and modern rules still needed. No local MLB residual SD is available. | Late lineup/substitution surprises are candidates; no verified price residual for this factor. | High modeling priority; Low edge claim |
| Use separate park × hand × event adjustments | Opposite effects can coexist: Fenway LHB doubles index 145 versus HR 88; Petco LHB HR 89 versus RHB 112, historical window [E04] | A single generic “hitter's park” flag loses relevant stat-specific information. These are frequency ratios, not directly shifts in prop-line SD. | Unknown. Must compare odds-residual calibration separately for hits, TB, HR and K. | High feature definition; Medium projection transport |
| Retain temperature continuously and interact with contact distribution / roof | Day/night HR slopes differ; physics and observed BBE effects agree directionally [E01,E02] | Can materially affect marginal airborne-HR outcomes; effects on singles, K and outs cannot be copied from HR elasticity. No empirical typical HR-prop SD verified. | Historical density underadjustment exists [E18]; current props untested. | High mechanism; Medium coefficient; Low current edge |
| Model BF/removal and gradual within-start decline jointly | TTOP averages increase expected wOBA, without validating an abrupt boundary [E07] | Opportunity uncertainty matters for K/outs; wOBA is not a count SD or an automatic K penalty. | Manager-specific leash surprise plausible but not verified. | High modeling priority; Low current edge |
| Update pitcher skill with shape and location, calibrated by role | Reliability/crossover differs between relievers and starters [E10]; arsenal model beats its control on annual K error [E34] | Forecast-error improvement is not a sportsbook edge; contemporaneous season features must not leak into pregame backtests. | Shape changes may precede public results, but quote-timestamp tests are missing. | Medium projection evidence; Low current edge |
| Refit framing/umpires in the challenge regime | Historical framing/K/BB slopes and umpire underreaction [E12,E19], different challenge system [E27,E32] | Avoid applying an entire catcher season total to one outing or combining baked-in framing with an extra full adjustment. | Historical umpire evidence is the clearest mechanism-level pricing lead; current size unknown. | High regime caution; Medium research priority |
| Shrink travel and bullpen fatigue strongly | Direction-specific travel effects [E15]; matched reliever rest penalty is small [E16] | Identity of unavailable relievers may matter more than a blanket fatigue constant. Do not stack travel, rest, and fatigue coefficients as independent causes. | Unknown; no qualified MLB offer-panel test. | Medium forecast candidate; Low current edge |
| Do not ship blanket wind/roof betting rules | Corrected pooled wind and roof close-residual tests are null [E24,E26] | Mean scoring gaps or selected Wrigley residuals cannot substitute for prices, win distributions and out-of-sample returns [E25]. | Selected park interactions only a hypothesis. | High no-edge-certification; Low selected edge |
| Keep unsupported knobs unset | Missing OAA→prop, pitch-matchup, exact-rest and current ABS coefficients are explicit | No quantified evidence found is preferable to a guessed small adjustment. | Unknown, not “No.” | High |

**The “typical line SD” comparison cannot honestly be completed empirically from the verified evidence.** These papers mostly report means, event rates, model errors, or park indices; the local research audit has no qualified MLB prop-offer/residual panel. Estimate per-market conditional residual SD and distribution shape from future-safe held-out observations before declaring an effect large in standardized units. A small shift can still matter near a fairly priced threshold, while a large physical effect can be completely reflected in the price. **Confidence: High.**

For scale only, consider an explicitly hypothetical independent-count model, **not a measured typical MLB distribution**. Assume a pitcher faces **24 batters** with K probability **25%**: mean **6 K**, binomial SD **sqrt(24×0.25×0.75)=2.12 K**. An assumed **one-percentage-point** K-rate change moves the mean **0.24 K**, or **0.11 SD**; an assumed extra **four BF** moves it **1 K**, or **0.47** of that original SD. For an assumed Poisson game total with mean **9 runs**, SD is **3 runs**; applying the historical matched no-rest coefficient **+0.2 runs/nine** [E16] to an assumed **three relief innings** adds **0.067 runs**, about **0.022 SD**. All sample inputs except the cited fatigue coefficient are stipulated arithmetic examples; actual K/count dispersion, BF variance and bullpen composition can differ. **Confidence: High** for arithmetic; **Low** for empirical transport.

The next useful test is timestamped and contract specific: lineup/BF/shape/park model versus market-only probabilities, then incremental weather, framing/ABS, travel and bullpen blocks on identical future rows. Record offers, prices, availability, pushes, bookmaker settlement rules and closing quotes. Report calibration, proper scores, dollar profit, uncertainty and CLV together. Until that exists, this register supports model design and research prioritization, not a betting recommendation. **Confidence: High.**
