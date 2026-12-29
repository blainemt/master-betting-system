# Nov 5 best-mix model comparison

Three speculative ticket files for Blaine [t842u]. **Maximum $1.50 each, $4.50 total extra authorization.** Suggested MIN_MULT values are **100 / 250 / 500**. The builder made authenticated market/collection GETs only: no RFQ, combo creation, order or accept calls.

**No calibrated joint hit chance is available.** The megaparlay pool remains empty and all game-line certification cells remain uncertified. Leg p is an existing model estimate for YES, never an ask. These files do not assert that the probabilities are calibrated for this selected population.

## Published tickets

| File | Legs / games | Posted | 70% quote arithmetic | MIN_MULT | Max stake | Lowest model p |
|---|---:|---:|---:|---:|---:|---:|
| [chosen_B100.json](../live_snipe/nov5/best_mix/chosen_B100.json) | 14 / 14 | 150.40x | 105.28x | 100 | $1.50 | 60.28% |
| [chosen_B250.json](../live_snipe/nov5/best_mix/chosen_B250.json) | 15 / 15 | 380.80x | 266.56x | 250 | $1.50 | 62.98% |
| [chosen_B500.json](../live_snipe/nov5/best_mix/chosen_B500.json) | 17 / 17 | 762.68x | 533.88x | 500 | $1.50 | 60.28% |

Posted multipliers use the selected executable YES asks. The 70% column is arithmetic, not an observed maker quote. Every target clears its requested posted floor and its 70% scenario. Chosen JSON uses exactly the existing `prod_ask` + `legs` root shape; stake limits live in this manifest and must be respected by any separate placement process.

**Concurrency exception:** B100 was published at about 4:21 PM PT and a separate active runner consumed and filled it before the expanded college audit finished. Its consumed inputs were restored and preserved; [concurrency_receipt.json](concurrency_receipt.json) links the source hash. The lower-cost expanded-pool B100 alternative is retained only as [a diagnostic comparator](B100_expanded_pool_comparator.json), not a new order or replacement. Therefore the delivered B100 is the original valid NBA/NFL comparison ticket, **not claimed optimal over the later expanded college pool**. B250 and B500 use the final expanded pool. The separate runner also refreshed some selected prices; the table reflects those published input files. Read-only inspection subsequently confirmed that the separate runner consumed matching B250/B500 inputs too; all three local external logs report FILLED. Its scripts and logs are excluded from this commit.

Independent probability/market validation completed at **04:28:13 PM PT**. Earliest selected start is Nov 5 **5:00 PM PT**, so the 25-minute selection buffer expires at **4:35 PM PT**. An expired selection needs a new review; consumed tickets are never rebuilt by this script.

## COMPARISON

One eligible pool contains **157** active, model-scored markets. Players and game lines enter the same optimization, with no sport quotas and one leg per physical game. Eligible asks are 0.55–0.97, ask ≤ model p, p ≥ the existing 0.60 Kalshi floor, displayed size ≥ 1, and model/ask gap ≤ 15 percentage points. Larger gaps trigger abstention under Blaine’s market-disagreement rule.

| Sport / family | Exact YES rungs scored | Eligible |
|---|---:|---:|
| NBA · player_points | 95 | 0 |
| NBA · player_rebounds | 112 | 0 |
| NBA · player_assists | 89 | 0 |
| NBA · player_threes | 120 | 0 |
| NBA · player_points_rebounds_assists | 77 | 0 |
| NBA · ML | 4 | 1 |
| NBA · SPREAD | 66 | 1 |
| NBA · TOTAL | 58 | 22 |
| NBA · TEAM_TOTAL | 76 | 20 |
| NFL · player_pass_yds | 236 | 4 |
| NFL · player_rush_yds | 463 | 1 |
| NFL · player_reception_yds | 1006 | 4 |
| NFL · player_receptions | 567 | 0 |
| NFL · ML | 30 | 0 |
| NFL · SPREAD | 385 | 7 |
| NFL · TOTAL | 285 | 10 |
| NFL · TEAM_TOTAL | 406 | 39 |
| NHL · player_points | 90 | 3 |
| NHL · ML | 4 | 0 |
| NHL · SPREAD | 8 | 0 |
| NHL · TOTAL | 18 | 0 |
| CBB · ML | 30 | 2 |
| CBB · SPREAD | 187 | 7 |
| CBB · TOTAL | 223 | 21 |
| CFB · ML | 2 | 0 |
| CFB · SPREAD | 32 | 9 |
| CFB · TOTAL | 19 | 0 |
| CFB · TEAM_TOTAL | 25 | 6 |

**NBA:** 416 PTS/REB/AST/3PT rungs plus 77 PRA rungs were scored against 204 game-line rungs. No NBA prop passed all gates; NBA game lines were selected only after this comparison. **NFL:** 2,272 player-prop rungs were scored against 1,106 game-line rungs across TNF, Sunday and Monday. Sunday/Monday use fresh executions of the existing NFL daily forecast recipe, not TNF forecasts reused on other dates. That produced 518 Sunday and 43 Monday forecast distributions while staying below 0.8 GiB observed RSS.

Frozen `props50_nba` / `props50_nfl` seeds had zero available Dabble rows; their absence was not used to exclude Kalshi props. The broader live collection supplied the full supported prop ladder. The existing alt50/spec scorer supplied model and schedule provenance, with every chosen market reverified live.

### NBA soft props considered

| Team / player | YES rung | Model p | Live ask | Exclusion |
|---|---|---:|---:|---|
| PHX · Devin Booker | Devin Booker: 15+ points | 78.28% | 0.93 | ask_above_model_p |
| MIA · Bam Adebayo | Bam Adebayo: 4+ rebounds | 84.11% | 0.94 | ask_above_model_p |
| PHX · Devin Booker | Devin Booker: 2+ assists | 81.13% | 0.96 | ask_above_model_p |
| ORL · Desmond Bane | Desmond Bane: 1+ threes | 75.26% | 0.95 | ask_above_model_p |
| GS · Draymond Green | Draymond Green: 1+ threes | 56.24% | 0.55 | below_existing_kalshi_60pct_floor |

These include the easy star rungs Blaine requested. The model-only Platt transform shrinks the raw production tails; substituting the 0.93–0.95 ask for model p would reverse the comparison incorrectly. For example, Booker 15+ PTS and 2+ AST fail ask ≤ p. Draymond 1+ 3PT has positive quoted edge but fails the existing 60% model floor. Other NBA rows fail stable minutes, depth-starter status or the same ask/model check. Exclusion counts overlap because a rung can fail multiple gates.

### NFL props considered

| Team / player | YES rung | Model p | Ask | Decision |
|---|---|---:|---:|---|
| JAX · Trevor Lawrence | Trevor Lawrence: 225+ passing yards | 63.10% | 0.56 | Eligible; game-line / other-rung combination ranked better at target |
| DET · Jared Goff | Jared Goff: 250+ passing yards | 60.28% | 0.57 | Selected B100, B500 |
| BUF · Josh Allen | Josh Allen: 225+ passing yards | 61.70% | 0.60 | Eligible; game-line / other-rung combination ranked better at target |
| NYJ · Geno Smith | Geno Smith: 200+ passing yards | 60.57% | 0.60 | Eligible; game-line / other-rung combination ranked better at target |
| NYG · Isaiah Likely | Isaiah Likely: 40+ receiving yards | 60.85% | 0.57 | Eligible; game-line / other-rung combination ranked better at target |
| JAX · Brenton Strange | Brenton Strange: 30+ receiving yards | 61.70% | 0.59 | Eligible; game-line / other-rung combination ranked better at target |
| LAC · Quentin Johnston | Quentin Johnston: 25+ receiving yards | 63.66% | 0.61 | Selected B100 |
| NYG · Malachi Fields | Malachi Fields: 25+ receiving yards | 60.85% | 0.59 | Eligible; game-line / other-rung combination ranked better at target |
| NYJ · Breece Hall | Breece Hall: 40+ rushing yards | 63.66% | 0.55 | Selected B100, B250, B500 |
| BUF · Josh Allen | Josh Allen: 150+ passing yards | 72.00% | 0.93 | ask_above_model_p |
| BAL · Zay Flowers | Zay Flowers: 15+ receiving yards | 81.32% | 0.90 | ask_above_model_p |
| NYJ · Braelon Allen | Braelon Allen: 25+ rushing yards | 75.42% | 0.66 | insufficient_recent_snap_role |
| NYG · Isaiah Likely | Isaiah Likely: 2+ receptions | 74.02% | 0.96 | ask_above_model_p, model_family_unconfirmed |

All 567 NFL receptions rungs were scored, then excluded because the existing selected model marks that family `unconfirmed`; many also fail snaps or value. Positive apparent edges such as Braelon Allen’s soft rushing rungs lose on recent snap-role evidence. Questionable/OUT players and low or missing recent snap/target/carry evidence are excluded explicitly. Missing snap coverage is a data limitation, not proof that a player has a poor real-world role.

The TNF Lawrence 225+ passing candidate was eligible at model 63.10% / ask 0.56. Baltimore over 7.5 team points won that game slot at model 93.82% / ask 0.80. Goff passing and Johnston receiving enter the preserved B100; Goff passing also enters B500, and Hall rushing enters all three. Thus the final result is not restricted to NHL props plus NBA/NFL totals.

### Remaining sports and exclusions

CBB ML/spread/total and CFB ML/spread/total/team total were scored with existing models in the same pool. CBB uses the lower of existing rebuild raw/calibrated probabilities and the retained round-4 estimate when supported. This deflates rather than inflates the existing forecasts. CFB uses the existing joint score model and the lower raw/historical-CDF mass. No certified-file changes or ad hoc probability replacements were made.

All 4 PM NHL games were excluded. VAN@WPG was also excluded because the live ESPN state already said `in`, despite its displayed future start time; the state check takes precedence. ANA@EDM and NSH@COL remained pregame; only the NSH Roman Josi points rung passed the complete model/value/role comparison. UTSA@FAU failed the remaining-time or schedule-mapping checks. Unsupported WBB, half/quarter markets, touchdowns, other prop families, protected duplicates, and contracts lacking an exact date-specific distribution are counted outside the supported exact-model pool. No market-only probabilities fill those gaps.

[exclusion_summary.json](../live_snipe/nov5/best_mix/exclusion_summary.json) records counts by cohort/reason, including unmatched player models and started markets. [near_miss_summary.json](near_miss_summary.json) retains six named comparisons per prop family, and [college_comparison.json](college_comparison.json) records college counts and top rejected examples. No full market dump or compressed bulk capture is retained.

## Teams and chosen legs

| PT start | Matchup | Team / player or market | YES condition | Ask | Model p | Tickets |
|---|---|---|---|---:|---:|---|
| Nov 05 05:00 PM | CBB · ETAM @ RICE | RICE · RICE | Rice | 0.61 | 75.51% | B250, B500 |
| Nov 05 05:00 PM | CFB · JMU @ USM | JMU · JMU | James Madison wins by over 10.5 points | 0.56 | 70.68% | B100, B250, B500 |
| Nov 05 05:00 PM | CBB · JXST @ USA | JXST/USA · Game total | Over 133.5 points | 0.65 | 78.07% | B250, B500 |
| Nov 05 05:00 PM | CBB · NIU @ TLSA | TLSA · TLSA | Tulsa wins by over 8.5 points | 0.73 | 85.92% | B250, B500 |
| Nov 05 05:15 PM | NFL · JAX @ BAL | BAL · BAL team total | Baltimore over 7.5 points scored | 0.80 | 93.82% | B100, B250, B500 |
| Nov 05 05:30 PM | CBB · PENN @ ILL | ILL · ILL | Illinois wins by over 26.5 points | 0.62 | 72.80% | B250, B500 |
| Nov 05 06:00 PM | NBA · ORL @ PHX | ORL · ORL team total | Orlando over 104.5 points scored | 0.72 | 76.41% | B250 |
| Nov 05 06:00 PM | NBA · ORL @ PHX | ORL · ORL team total | Orlando over 106.5 points scored | 0.66 | 70.75% | B500 |
| Nov 05 06:00 PM | NBA · ORL @ PHX | ORL · ORL team total | Orlando over 108.5 points scored | 0.60 | 64.52% | B100 |
| Nov 05 06:00 PM | CBB · TOW @ UTAH | TOW/UTAH · Game total | Over 133.5 points | 0.60 | 70.86% | B250, B500 |
| Nov 05 06:30 PM | NHL · NSH @ COL | NSH · Roman Josi | Roman Josi: 1+ points | 0.55 | 62.98% | B100, B250, B500 |
| Nov 05 07:00 PM | NBA · MIA @ GSW | GSW · GSW team total | Golden State over 114.5 points scored | 0.67 | 74.18% | B500 |
| Nov 05 07:00 PM | NBA · MIA @ GSW | GSW · GSW team total | Golden State over 116.5 points scored | 0.61 | 68.25% | B100, B250 |
| Nov 08 10:00 AM | NFL · DAL @ IND | DAL · DAL team total | Dallas over 3.5 points scored | 0.97 | 99.42% | B100, B250, B500 |
| Nov 08 10:00 AM | NFL · DEN @ CAR | CAR · CAR team total | Carolina over 3.5 points scored | 0.97 | 98.35% | B100, B250, B500 |
| Nov 08 10:00 AM | NFL · DET @ MIA | DET · Jared Goff | Jared Goff: 250+ passing yards | 0.57 | 60.28% | B100, B500 |
| Nov 08 10:00 AM | NFL · NYG @ PHI | PHI · PHI team total | Philadelphia over 14.5 points scored | 0.65 | 72.46% | B100, B250, B500 |
| Nov 08 10:00 AM | NFL · NYJ @ KC | NYJ · Breece Hall | Breece Hall: 40+ rushing yards | 0.55 | 63.66% | B100, B250, B500 |
| Nov 08 01:05 PM | NFL · HOU @ LAC | LAC · Quentin Johnston | Quentin Johnston: 25+ receiving yards | 0.61 | 63.66% | B100 |
| Nov 08 01:25 PM | NFL · ARI @ SEA | SEA · SEA team total | Seattle over 20.5 points scored | 0.67 | 81.90% | B100, B250, B500 |
| Nov 08 05:20 PM | NFL · TB @ CHI | TB · TB team total | Tampa Bay over 10.5 points scored | 0.87 | 88.12% | B500 |
| Nov 08 05:20 PM | NFL · TB @ CHI | TB · TB team total | Tampa Bay over 3.5 points scored | 0.97 | 97.46% | B100 |
| Nov 09 05:15 PM | NFL · BUF @ MIN | MIN · MIN team total | Minnesota over 3.5 points scored | 0.97 | 97.20% | B100 |

The portfolio spans **19 physical games**, with **8 exact legs shared by all three**. Tickets are independently optimized; stronger alternative rungs can replace a lower-target rung, so strict nesting is not forced. A shared-leg miss affects every ticket containing it. The additive negative-log(p) objective is only a marginal ranking cost at the payout constraint; it is not reported as a calibrated product or joint chance.

## Model provenance and validation

NBA/NHL props use the existing daily production count distribution at the exact strike, followed by the existing model-only Platt coefficients. NFL yardage uses the existing exported quantiles, with the same existing Platt map. The NFL wrapper redirects writes to this task only and uses current captured public schedules/injuries; it does not retrain, change the selected family, write shared predictions, or apply a new injury bump.

NBA/NHL/NFL game lines reuse the Nov 5 official-history team-score forecasts and unchanged recovery artifact. The exact empirical residual support is enumerated, with min(raw YES mass, historical calibrated mass); market prices do not enter p. CBB uses its existing mean/covariance and historical CDF map with strictly earlier panel features; it remains speculative. Current player availability is checked separately. Team-score models do not fully represent every current roster change.

Roles: fresh ESPN depth charts plus stable projected NBA minutes / recent NFL workload; NHL uses the published Nov 5 power-play role plus fresh injury checks. These sources establish an advertised role, not an official final active lineup several days in advance. Rechecking availability near game day remains necessary.

[verification.json](verification.json) passes: exact JSON shape, independently recomputed selected p, fresh market status/strike/ask/size, 25-minute buffer, existing leg floor, one leg/game and all multiplier targets. [selected_prop_model_receipt.json](selected_prop_model_receipt.json), [model_hashes.json](model_hashes.json), [cbb_rebuild_panel_receipt.json](cbb_rebuild_panel_receipt.json) and [selected_market_receipt.json](selected_market_receipt.json) preserve small reproducible evidence. Four selected 97%+ team-total estimates also received 100,000 empirical-residual draw consistency checks; this does not certify the tails and does not change their probabilities.

Source receipts: [ESPN NBA schedule](https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates=20261105&limit=1000), [ESPN NFL schedule](https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard?dates=20261108&limit=1000), [ESPN injury reports](https://site.api.espn.com/apis/site/v2/sports/football/nfl/injuries?limit=1000), and [RotoWire NHL roles](https://www.rotowire.com/hockey/nhl-lineups.php). Capture times and team-specific depth URLs are in [public_evidence.json](public_evidence.json).

This run did not alter frozen lists, existing real-bet data, certification files, :8787 or the recorder. Other active runs performed their own authorized actions; their outputs are not included in this builder’s local commit. No push was performed.
