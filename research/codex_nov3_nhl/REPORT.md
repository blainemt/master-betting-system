# November 3 NHL / CFB pregame combo review

Built 2026-11-03T17:29:29.045438+00:00 (9:29 AM PT).

**Result: none of the three requested tickets can be built under the requested rules.** The three chosen files are explicit infeasibility records with empty `legs`, null multipliers/probability products, and $0 actual stake. They are not completed parlays. No RFQ, combo creation, order, or accept was sent.

| File | Requested posted band | Planned stake | Status | Posted multiplier | Product of blended p |
|---|---:|---:|---|---:|---:|
| [chosen_SAFE.json](../live_snipe/nov3/chosen_SAFE.json) | 8–12× | $2 | Infeasible; no legs | N/A | N/A |
| [chosen_MID.json](../live_snipe/nov3/chosen_MID.json) | 30–60× | $2 | Infeasible; no legs | N/A | N/A |
| [chosen_BIG.json](../live_snipe/nov3/chosen_BIG.json) | 150–300× | $2 | Infeasible; no legs | N/A | N/A |

There are no ticket legs to group by game. The complete evaluated shortlist below is grouped in start order (PT); it records asks, exact lines, teams, model probabilities and capped blends without relabeling rejected legs as a ticket.

## What prevents construction

1. **No SOG series supply:** fully paginated `KXNHLSOG` returned zero open markets. `KXNHLSAVE` returned 10 November 3 markets, but none has event membership in `KXMVECROSSCATEGORY-R`. `KXNHLSAVES` returned zero. NHL team totals returned 110 tonight, with zero eligible events.
2. **Very little high-ask prop supply:** among eligible NHL YES contracts in the 80–96¢ band, only Connor McDavid (EDM) 1+ point is available; no assists contract qualifies on price. The production PMF gives 65.32% against an 81¢ ask, yielding 73.16% after the blend. A different saved sport-priors forecast gives 86.67% and an 83.84% blend, but that unvalidated challenger is not substituted for the production projection. Its most favorable inclusion is quantified below.
3. **Numeric gates fail:** 29 in-range rows have a supported saved exact-contract model; all fail `blended p >= ask`. Other in-range CFB first-half/team-total rows have no supported saved exact-contract model. No skater has a current confirmed local participation snapshot. No calibration-proof requirement was added to the user’s numeric rules.
4. **BIG is impossible even before probability/availability gates:** an exact per-game enumeration of all 42 in-scope, eligible-event, in-range YES markets, including otherwise unsupported CFB team totals and first halves, subject only to ≤4/game, event `size_max`, and one leg/player, gives a maximum standalone-ask product multiplier of **42.92×** using 20 legs. This is below 150×. The looser count-only ceiling is 20 legs at 80¢ each, or 86.74×; NHL totals have `size_max=1`, so nested totals cannot supply extra legs.
5. **Favorable model sensitivity also misses SAFE:** removing the saved game-model CDF calibration layer, waiving participation confirmation and allowing the alternative saved McDavid prior leaves 7 numeric candidates and at most **3.13×**. This is a diagnostic, not a replacement selection policy. There is no supported way to reach 8× by changing only which of these saved forecasts is read.

## Method and JSON compatibility

The current request’s 8–12×, 30–60× and 150–300× bands override the background BLAINE.md preference for ≥250×; that older preference was not used to reject SAFE or MID. `p_blend = min(0.5 × p_model + 0.5 × ask, ask + 0.04)`. Asks must be 0.80–0.96 inclusive; only the selected YES outcome is evaluated. Models, projections and input data are read only. Player N+ uses `1 − sum(PMF[0:N])`. NHL/CFB totals and CFB margin lines use the saved independent `sport_priors` game-model mean, empirical residual CDF and its existing slope/intercept transformation at the exact half-point strike. No fresh fit or tail uplift was performed. These game-line probabilities are not certified at these alt strikes; no NHL model is claimed calibrated.

The production NHL projection was generated 2026-11-02T22:30:00.751060+00:00; its player features are as of November 1, and probabilities are conditional on playing. The alternative sport-priors snapshot is dated early November 3. Missing CFB team-total and first-half models are not imputed from a total/margin forecast; that would require an additional validated joint or period model.

`place_ab.py` consumes `legs`, `ticker`, `event`, `start_utc`, `player`, `price` and `p`; it always refreshes `yes_ask_dollars` and submits `side="yes"`. Consequently a NO leg inserted in this JSON would be interpreted as YES by that reader. NO-side points/assists were not disguised as compatible YES legs. The empty arrays make the existing `leg_floor.check_slip` return `empty_slip`; do not run a placement script on these infeasibility records.

“Posted multiplier” in the supplied builder means `1 / product(selected asks)`, before fees. It is a calculation, not an executable combo quote. Actual same-game pricing, scalar/DNP settlement and fees can differ. Product of blended probabilities would also be an independence calculation, not a calibrated joint win probability. No quote was requested to resolve either uncertainty.

## Market capture and eligibility

Kalshi GET capture: 2026-11-03T17:22:22.189982+00:00 through 2026-11-03T17:22:36.607660+00:00. Authentication was loaded by executing only the requested `place_ab.py` text before `from datetime`. Only GET calls followed. All open-market pages were followed to cursor exhaustion. Associated-event membership and `is_yes_only`/`size_max` were read from `GET /trade-api/v2/multivariate_event_collections/KXMVECROSSCATEGORY-R`, matching [the prior discovery method](../codex_100ideas_2026-11-02/tomorrow.py). Membership establishes event-level eligibility; exact-leg combo acceptance was not tested by creating a market.

| Series | Pages | All open | Nov 3 | Eligible-event Nov 3 |
|---|---:|---:|---:|---:|
| KXNCAAF1H | 1 | 759 | 15 | 15 |
| KXNCAAF1HSPREAD | 2 | 1311 | 42 | 42 |
| KXNCAAF1HTOTAL | 1 | 867 | 27 | 27 |
| KXNCAAFGAME | 1 | 506 | 10 | 10 |
| KXNCAAFSPREAD | 2 | 1858 | 62 | 62 |
| KXNCAAFTEAMTOTAL | 2 | 1440 | 43 | 43 |
| KXNCAAFTOTAL | 2 | 1197 | 38 | 38 |
| KXNHLAST | 1 | 309 | 309 | 309 |
| KXNHLGAME | 1 | 100 | 22 | 22 |
| KXNHLPTS | 1 | 412 | 412 | 412 |
| KXNHLSAVE | 1 | 10 | 10 | 0 |
| KXNHLSAVES | 1 | 0 | 0 | 0 |
| KXNHLSOG | 1 | 0 | 0 | 0 |
| KXNHLTEAMTOTAL | 1 | 150 | 110 | 0 |
| KXNHLTOTAL | 1 | 234 | 99 | 99 |

The CFB API also returned other November 3 events; only OHIO@AKR and BUFF@MOH were admitted. No NBA, NHL spreads, anytime goals or first-goal markets were selected or used to expand the pool.

## Evaluated shortlist, grouped by game

Every row below passed the ask-range and associated-event checks. “Below ask” and missing-model rows are exclusions, not picks. PT starts come from the dated ESPN scoreboard, not market expiration timestamps.

### 4:00 PM PT — COL @ CBJ (NHL)

Goalie context: COL: Scott Wedgewood (confirmed); CBJ: Cam Talbot (confirmed). No goalie prop is admitted.

| Player / participant | Team | Line / YES outcome | Ask | Repo model p | Blended p | Exclusion |
|---|---|---|---:|---:|---:|---|
| Game total | COL/CBJ | Over 3.5 goals scored | 0.88 | 69.52% | 78.76% | blended p below ask |
| Game total | COL/CBJ | Over 4.5 goals scored | 0.80 | 61.28% | 70.64% | blended p below ask |

### 4:00 PM PT — DAL @ WSH (NHL)

Goalie context: DAL: Jake Oettinger (confirmed); WSH: Logan Thompson (confirmed). No goalie prop is admitted.

| Player / participant | Team | Line / YES outcome | Ask | Repo model p | Blended p | Exclusion |
|---|---|---|---:|---:|---:|---|
| Game total | DAL/WSH | Over 3.5 goals scored | 0.86 | 69.74% | 77.87% | blended p below ask |

### 4:00 PM PT — DET @ TB (NHL)

Goalie context: DET: John Gibson (unconfirmed); TB: A. Vasilevskiy (unconfirmed). No goalie prop is admitted.

| Player / participant | Team | Line / YES outcome | Ask | Repo model p | Blended p | Exclusion |
|---|---|---|---:|---:|---:|---|
| Game total | DET/TB | Over 3.5 goals scored | 0.88 | 69.95% | 78.97% | blended p below ask |
| Game total | DET/TB | Over 4.5 goals scored | 0.80 | 61.67% | 70.83% | blended p below ask |

### 4:00 PM PT — MIN @ PHI (NHL)

Goalie context: MIN: Jesper Wallstedt (confirmed); PHI: Dan Vladar (confirmed). No goalie prop is admitted.

| Player / participant | Team | Line / YES outcome | Ask | Repo model p | Blended p | Exclusion |
|---|---|---|---:|---:|---:|---|
| Game total | MIN/PHI | Over 3.5 goals scored | 0.86 | 69.60% | 77.80% | blended p below ask |

### 4:00 PM PT — OHIO @ AKR (CFB)

| Player / participant | Team | Line / YES outcome | Ask | Repo model p | Blended p | Exclusion |
|---|---|---|---:|---:|---:|---|
| First-half total | OHIO/AKR | 1H: Over 13.5 points | 0.91 | — | — | no saved model for this team-total or first-half contract; missing exact-contract model probability |
| First-half total | OHIO/AKR | 1H: Over 16.5 points | 0.85 | — | — | no saved model for this team-total or first-half contract; missing exact-contract model probability |
| OHIO | OHIO | Ohio | 0.84 | 51.76% | 67.88% | blended p below ask |
| OHIO | OHIO | Ohio wins by over 1.5 points | 0.82 | 51.65% | 66.83% | blended p below ask |
| OHIO | OHIO | Ohio wins by over 2.5 points | 0.81 | 51.50% | 66.25% | blended p below ask |
| Team total | AKR | Akron over 9.5 points | 0.85 | — | — | no saved model for this team-total or first-half contract; missing exact-contract model probability |
| Team total | OHIO | Ohio over 16.5 points | 0.94 | — | — | no saved model for this team-total or first-half contract; missing exact-contract model probability |
| Team total | OHIO | Ohio over 19.5 points | 0.90 | — | — | no saved model for this team-total or first-half contract; missing exact-contract model probability |
| Team total | OHIO | Ohio over 20.5 points | 0.86 | — | — | no saved model for this team-total or first-half contract; missing exact-contract model probability |
| Team total | OHIO | Ohio over 23.5 points | 0.80 | — | — | no saved model for this team-total or first-half contract; missing exact-contract model probability |
| Game total | OHIO/AKR | Over 29.5 points | 0.95 | 67.94% | 81.47% | blended p below ask |
| Game total | OHIO/AKR | Over 32.5 points | 0.92 | 65.66% | 78.83% | blended p below ask |
| Game total | OHIO/AKR | Over 35.5 points | 0.87 | 62.44% | 74.72% | blended p below ask |
| Game total | OHIO/AKR | Over 38.5 points | 0.82 | 59.74% | 70.87% | blended p below ask |

### 4:00 PM PT — STL @ NYR (NHL)

Goalie context: STL: Joel Hofer (confirmed); NYR: Dylan Garand (confirmed). No goalie prop is admitted.

| Player / participant | Team | Line / YES outcome | Ask | Repo model p | Blended p | Exclusion |
|---|---|---|---:|---:|---:|---|
| Game total | STL/NYR | Over 3.5 goals scored | 0.87 | 69.70% | 78.35% | blended p below ask |

### 4:00 PM PT — UTA @ TOR (NHL)

Goalie context: UTA: Sebastian Cossa (confirmed); TOR: Sergei Bobrovsky (confirmed). No goalie prop is admitted.

| Player / participant | Team | Line / YES outcome | Ask | Repo model p | Blended p | Exclusion |
|---|---|---|---:|---:|---:|---|
| Game total | UTA/TOR | Over 3.5 goals scored | 0.92 | 69.96% | 80.98% | blended p below ask |
| Game total | UTA/TOR | Over 4.5 goals scored | 0.85 | 61.67% | 73.33% | blended p below ask |

### 4:00 PM PT — VGK @ PIT (NHL)

Goalie context: VGK: Adin Hill (unconfirmed); PIT: Arturs Silovs (confirmed). No goalie prop is admitted.

| Player / participant | Team | Line / YES outcome | Ask | Repo model p | Blended p | Exclusion |
|---|---|---|---:|---:|---:|---|
| Game total | VGK/PIT | Over 3.5 goals scored | 0.91 | 69.89% | 80.45% | blended p below ask |
| Game total | VGK/PIT | Over 4.5 goals scored | 0.83 | 61.59% | 72.30% | blended p below ask |

### 4:00 PM PT — WPG @ MTL (NHL)

Goalie context: WPG: Stuart Skinner (unconfirmed); MTL: Jacob Fowler (confirmed). No goalie prop is admitted.

| Player / participant | Team | Line / YES outcome | Ask | Repo model p | Blended p | Exclusion |
|---|---|---|---:|---:|---:|---|
| Game total | WPG/MTL | Over 3.5 goals scored | 0.86 | 69.56% | 77.78% | blended p below ask |

### 4:30 PM PT — EDM @ NJ (NHL)

Goalie context: EDM: Tristan Jarry (confirmed); NJ: C. Hellebuyck (confirmed). No goalie prop is admitted.

| Player / participant | Team | Line / YES outcome | Ask | Repo model p | Blended p | Exclusion |
|---|---|---|---:|---:|---:|---|
| Connor McDavid | EDM | Connor McDavid: 1+ | 0.81 | 65.32% | 73.16% | no current confirmed skater participation in local snapshots; blended p below ask |
| Game total | EDM/NJ | Over 3.5 goals scored | 0.87 | 69.68% | 78.34% | blended p below ask |
| Game total | EDM/NJ | Over 4.5 goals scored | 0.80 | 61.52% | 70.76% | blended p below ask |

### 5:00 PM PT — BUFF @ MOH (CFB)

| Player / participant | Team | Line / YES outcome | Ask | Repo model p | Blended p | Exclusion |
|---|---|---|---:|---:|---:|---|
| First-half total | BUFF/MOH | 1H: Over 9.5 points | 0.92 | — | — | no saved model for this team-total or first-half contract; missing exact-contract model probability |
| First-half total | BUFF/MOH | 1H: Over 13.5 points | 0.82 | — | — | no saved model for this team-total or first-half contract; missing exact-contract model probability |
| Team total | BUFF | Buffalo over 9.5 points | 0.86 | — | — | no saved model for this team-total or first-half contract; missing exact-contract model probability |
| Team total | BUFF | Buffalo over 6.5 points | 0.94 | — | — | no saved model for this team-total or first-half contract; missing exact-contract model probability |
| Team total | MOH | Miami (OH) over 13.5 points | 0.89 | — | — | no saved model for this team-total or first-half contract; missing exact-contract model probability |
| Team total | MOH | Miami (OH) over 16.5 points | 0.82 | — | — | no saved model for this team-total or first-half contract; missing exact-contract model probability |
| Game total | BUFF/MOH | Over 25.5 points | 0.93 | 69.85% | 81.42% | blended p below ask |
| Game total | BUFF/MOH | Over 28.5 points | 0.88 | 67.07% | 77.53% | blended p below ask |
| Game total | BUFF/MOH | Over 31.5 points | 0.82 | 64.70% | 73.35% | blended p below ask |

### 5:00 PM PT — CAR @ NSH (NHL)

Goalie context: CAR: Pyotr Kochetkov (unconfirmed); NSH: Juuse Saros (confirmed). No goalie prop is admitted.

| Player / participant | Team | Line / YES outcome | Ask | Repo model p | Blended p | Exclusion |
|---|---|---|---:|---:|---:|---|
| Game total | CAR/NSH | Over 3.5 goals scored | 0.88 | 69.68% | 78.84% | blended p below ask |
| Game total | CAR/NSH | Over 4.5 goals scored | 0.80 | 61.52% | 70.76% | blended p below ask |

### 6:00 PM PT — ANA @ VAN (NHL)

Goalie context: ANA: Lukas Dostal (unconfirmed); VAN: Leevi Merilainen (unconfirmed). No goalie prop is admitted.

| Player / participant | Team | Line / YES outcome | Ask | Repo model p | Blended p | Exclusion |
|---|---|---|---:|---:|---:|---|
| Game total | ANA/VAN | Over 3.5 goals scored | 0.92 | 69.77% | 80.88% | blended p below ask |
| Game total | ANA/VAN | Over 4.5 goals scored | 0.85 | 61.55% | 73.28% | blended p below ask |

## Portfolio overlap and limitations

The [portfolio study](../codex_portfolio_2026-11-02/REPORT.md) and [builder](../codex_portfolio_2026-11-02/build_portfolio.py) motivate distributing failures across partly overlapping tickets, tracking each player across stat types and stressing same-game dependence. With exactly three equal $2 tickets, a shared leg necessarily exposes $4 of $6 (66.7%); the prior study’s 40% stake cap cannot coexist with any shared leg in this three-ticket request. The applicable design would cap every leg/player at two tickets, retain at least one shared leg per pair, avoid a universal anchor, use one leg per player per ticket and ≤4/game. One failed leg could then eliminate at most two tickets. No such portfolio was emitted because the numeric pool and payout bands are infeasible. No combined “chance any cashes” or Kelly allocation is invented.

The supplied real-leg history (totals 19/24, spreads 2/12, goals 5/42, ML 3/5) informs the exclusions; it is not a calibrated probability for a new strike. Samples are small and selected, and shared ticket legs are dependent. “SAFE” is the requested tier name, not a claim of safety or high ticket win probability.

Availability evidence: the read-only local morning extract contains 130 NHL injury observations and no current NHL lineup or goalie snapshots. The captured [RotoWire lineup page](https://www.rotowire.com/hockey/nhl-lineups.php) provides the goalie labels above; expected starters were not promoted to confirmed. Sources can disagree and labels can change before puck drop. The official [Devils game preview](https://www.nhl.com/devils/news/topic/game-day/njd-vs-edm/11-03-2026/2026020239/preview-2026020239) was also checked for the Edmonton/New Jersey matchup. No lineup claim rescues a leg that fails the numeric gate.

## Artifacts and verification

- `candidate_audit.json`: exact tickers, fields compatible with the reader, probability provenance and rejection reasons.
- `summary.json`: per-game exhaustive price-only upper bound and favorable-model sensitivity bound.
- `favorable_sensitivity.json`: diagnostic candidate list; not tickets.
- `capture_20261103/`: full tonight market payloads, collection membership, pagination inventory and GET receipts.
- `context_20261103/`: fresh dated schedules, RotoWire response and read-only local participation extract.
- `model_input_hashes.json`, `protected_before_nov3.json`, `protection_audit.json`: source/protected-file verification.

The three chosen JSON files load through the existing reader’s `json.load(...)["legs"]` interface. Null ticket-level probabilities distinguish infeasibility from the misleading empty-product value of 1. No existing file was overwritten by this builder. This task wrote only new research artifacts and the three new chosen files. All existing `data/real_bets` hashes match. Ten protected list files changed concurrently outside this task; they were left untouched and excluded from this commit, with paths recorded in `protection_audit.json`. No service/recorder restart, deletion, push or trading write was performed. All task artifacts are committed locally only.

Verification passed: an independent binary integer program reproduced the **42.91571280395054×** price-only ceiling; all probability blends and exclusions matched their rules; all three empty records trigger the existing `empty_slip` guard; every model-input hash remained unchanged. The Kalshi receipt log contains **20 GET requests and zero mutation requests**. Details are in `validation.json`.
