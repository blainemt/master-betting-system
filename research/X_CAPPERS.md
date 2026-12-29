# X cappers: research inputs, not validated edges

## 1. Bottom line

- Sheets are feature menus: identify workload, matchup, and price variables worth testing ourselves.
- Posts can flag news quickly. Measure latency against official injury/lineup timestamps; a fast wrong claim is worthless.
- Follower counts, screenshots, advertised models, and posted records prove no betting edge. **Every capper record here is UNPROVEN marketing until graded by us.**
- Track prospective, executable picks and prices. Do not backfill a profitable history from winners, recaps, or cherry-picked L5/L10 samples.
- Build separate settlement and value calculations for Dabble pick'em, Kalshi contracts, and Bovada odds; a good-looking pick on another platform is not automatically playable on ours.

Evidence: 112 distinct post IDs across six search files in [.firecrawl/x](.firecrawl/x/), plus one user lookup; post dates span September–October 2026. Counts below are raw snapshot `public_metrics.followers_count`, not live counts. No images or linked pages were inspected. Some API text is visibly truncated; missing continuations remain unknown.
Feature statuses now reflect [our point-in-time tests](analysis/OWN_FINDINGS.md) (§1–8). **Supported means forecast evidence in that sample, never a demonstrated betting edge:** no actual odds or prop lines were available. Refuted applies only to the tested rule/specification; untested components remain explicit. Plausibility rankings are research judgments, not capper endorsements.
Source keys below identify unique filename prefixes: B=`b8137d8e`, U=`22ce360a`, H=`9cc52121`, N=`daf2754b`, R=`142417ee`, S=`f3462a8b`, L=`084c6937` (lookup); all are `.txt` files in that directory. IDs identify exact `data[]` records; join authors through `includes.users[]`.

## 2. Accounts to observe

Sports describe the observed sample; “bio” explicitly means lookup description only. Structured **y** means repeatable numeric inputs, sheet/tool description, or clear pick/record fields in text; it does not certify the unseen asset. Track-worthy **y** means useful for research or prospective auditing, never permission to tail.

| Handle | Followers | Sports | Content type | Structured? | Track-worthy? Why / source |
|---|---:|---|---|:---:|---|
| @DFSnDONUTS | 55,901 | NFL | DvP sheet | y | y: matchup variables; B, Week 6 / TNF sheets |
| @MySpariEdge | 25,824 | NFL | DvP sheet | y | y: compare methodology and freshness; B, Week 5 |
| @Kaz_cbk | 38,994 | NFL | DvP sheet | y | y: explicit ranking cutoff; affiliate of next row, not independent consensus; B |
| @statyxio | 6,583 | NFL; NBA bio | DvP sheet | y | y: prior-week cutoff and ranks; B/L |
| @buildaparlay | 6,825 | NFL | DvP sheet / model output | y | y: freshness audit; explicitly uses last-season data for first three weeks; B |
| @Cgpropz | 4,249 | NHL, NFL; NBA bio | usage tool / model output | y | y: line/PP roles, positional scales, hit charts; tool claims only; B/L |
| @bighatprops | 793 | NBA; NFL bio | picks w/ reasoning | y | y: minutes and playmaking hypotheses, named prices; U/L |
| @HunchoGambles | 34,416 | NBA, NFL | picks w/ reasoning | y | y: routes/targets and role claims; separate narrative from inputs; U/N |
| @RedHottLocks | 2,114 | NBA; NFL bio | picks w/ reasoning | y | y: conditional injury sample with line/odds; U/L |
| @bearpropsdfs | 19,376 | NBA | picks w/ reasoning | y | y: quarter minutes hypothesis; verify injury-to-team linkage before use; U |
| @Cashkeg | 8,395 | NHL | model output / picks w/ reasoning | y | y: model mean, book count, recent hits, rest caveat; H |
| @tkbpicks | 2,954 | NHL | picks w/ reasoning | y | y: explicit line, odds, units and rest/ice-time reasoning; H |
| @MekkaTips | 22 | NHL | model output | y | y: published probability/mean; edge units unclear and text truncated; H |
| @NHLBettingPro | 705 | NHL | record posts / picks | y | y: audit SOG picks separately from mixed sides record; R |
| @DavidBearman | 21,012 | NFL | record posts | y | y: separate props from aggregate sides/totals; recap alone ungradeable; R |
| @PropSims | 232 | NFL | model output / record posts | y | y: includes losing recaps; final-score proximity is not ROI or prop validation; R |
| @Kroenman | 659 | NFL | usage tool | y | y: target/share leader board concept; unseen media not extracted; N |
| @BetIQ_ | 160 | NFL | picks w/ reasoning / usage tool | y | y: target and air-yards shares with window; N |
| @Jlboogy | 3,855 | NFL | picks w/ reasoning | y | y: targets, first-read and snap claims; collapse duplicate posts; N |
| @BTBSportsIntel | 2,544 | NFL | usage tool / DvP sheet | y | y: snap/target/carry/red-zone feature inventory; N |
| @KofSports | 14,991 | NFL | usage tool / DvP sheet | y | y: red-zone and matchup tool inventory, not picks proof; B |
| @Dfs4Everyone | 11,788 | NFL | DvP sheet | y | y: early-season sample-size audit; B |
| @RealStraightFP | 284 | NBA | picks w/ reasoning | y | y: explicit PRA line, book, odds and stake; U |
| @CashoutClubX | 706 | NFL, MLB | picks w/ reasoning / pure hype | y | n: exact URL-stripped NFL copy cluster; N/S |
| @BlackMambaDFS | 13,114 | NFL | picks w/ reasoning | y | n: same NFL copy cluster; attribution unresolved; N |
| @VantaPicksHQ | 2,842 | NFL | picks / pure hype | y | n: duplicate card cluster; N |
| @SophiaTurn4cy | 1,825 | NFL | picks / pure hype | y | n: same duplicate card; N |
| @OLijie62065 | 25 | NFL | picks / pure hype | y | n: overlapping card prefix; shorter body, not confirmed full duplicate; N |
| @AustinRLeo0 | 199 | NHL | picks / pure hype | y | n: identical visible SOG-card prefix to next row; review full assets first; H |
| @okpaseya2736 | 27 | NHL | picks / pure hype | y | n: same visible prefix; full-post equality not established; H |
| @derrah001 | 504 | NFL, MLB | picks / pure hype | y | n: MLB promotional copy cluster; individual NFL picks still separate; N/S |
| @Velourabets | 87 | MLB | pure hype | n | n: same MLB promotional copy cluster; S |
| @AlphaSIPicks | 4 | NFL | pure hype / claimed model output | n | n: visible text sells verification/EV without auditable pick history; R |

**Copy/spam flags, not identity claims:** after removing `t.co` URLs and collapsing whitespace, N post IDs 2111391264822452235 and 2111391966881587383 have identical Denzel Boston text (@CashoutClubX / @BlackMambaDFS). N IDs 2102972013912453528 and 2103019441663451145 share the same NFL card (@VantaPicksHQ / @SophiaTurn4cy). S IDs 2107389574788100245 and 2107396084976787608 share MLB promotional text (@derrah001 / @Velourabets). Treat these as obvious copy candidates; the sample cannot establish ownership, permission, or bot operation.
B IDs 2107875352865648953 / 2108706601926570215 (@statyxio / @Kaz_cbk) also match after URL removal, but the lookup identifies the founder relationship: syndication, not independent evidence. Same-author duplicates also occur for @buildaparlay, @Jlboogy and @uzi_bets (6,685 followers, U); retain IDs but count the recommendation once. Do not call shared hashtags alone proof of copying.

## 3. Recurring angles → candidate model features

Ranking is plausibility × testability. Every test uses rolling chronological train/validation/held-out periods, only information published before decision time, and historical executable lines/odds. Compare a sport-specific baseline with/without the feature; assess calibration, log loss, prediction error, and after-cost returns. Cluster uncertainty by game and correlated player/slip exposure; freeze feature choices before the held-out test. No full-season ranks or corrected injury reports leaking backward.

| Rank / feature | Definition / formula | Proposed data source | Point-in-time test | Status |
|---|---|---|---|---|
| 1. Minutes / role changes | NBA expected stat = projected minutes × shrunk per-minute rate; NHL = projected TOI × per-minute rate, separating PP/EV; role delta versus prior rolling mean | nba_api/ESPN boxes, NHL API shifts/boxes, timestamped injury/line reports | Predict next-game minutes/TOI using prior rotation, starts and known absences; ablate role delta; do not substitute realized minutes | supported (partial): NBA minutes×rate narrowly best for assists; NHL rate×L5 TOI is a tested baseline, not an ablation win. PP/EV separation and role-delta uplift untested. Confidence moderate; [own §1/4](analysis/OWN_FINDINGS.md). |
| 2. NFL target / air-yards share & routes | TS = player targets / team targets; AYS = player targeted air yards / team targeted air yards; route participation = player routes / team pass dropbacks; targets/route separate | nflverse play-by-play + participation data where available; verified route provider otherwise | Lag rolling opportunity-weighted windows; control QB, dropbacks, availability; audit denominator coverage and near-zero air-yard totals; missing routes stay null | supported (partial): share×team attempts best single-feature target forecast; L3 targets beat L3 yards, but STD yards slightly win WR/TE yards. Routes/air-yards untested. Confidence moderate; [own §7](analysis/OWN_FINDINGS.md). |
| 3. Usage when star sits | NBA USG proxy = 100 × (FGA + .44 FTA + TOV) / team total of same events during matching on-court exposure; feature = shrunk absent-minus-present usage and minutes delta | nba_api play-by-play/lineups, ESPN box fallback, timestamped official injuries | Train on earlier absence/lineup stints; score only after contemporaneous absence announcement; box-only proxy cannot establish on/off usage | supported (partial): participating bench +3.2113 minutes versus starters +0.1634; refuted as simple proportional allocation (FGA MAE 3.1398 versus zero-change 3.1345). Timestamped absence/on-off USG untested. Confidence low; [own §5](analysis/OWN_FINDINGS.md). |
| 4. NFL snap share trend | share = player offensive snaps / team offensive snaps; trend = last-game share − prior-three-game mean, plus rolling share | nflverse snap counts/participation, injury reports | Lag publication times; control position, injury return, team pace and garbage time; compare to stable-role baseline | untested: no snap-trend ablation in [own §7](analysis/OWN_FINDINGS.md). Confidence unknown. |
| 5. Line shopping / book consensus | For matched thresholds de-vig each two-way book: pMore = (1/dMore) / [(1/dMore)+(1/dLess)]; robust consensus p minus executable break-even p | Timestamped book feeds/Bovada quotes, Dabble board/payout snapshots, Kalshi order book/fees; not box-score APIs | Match market, period, line and settlement; remove stale/duplicate feeds; simulate actual price/size at timestamp; hold closing prices out of features | untested: no odds/real lines in [own methods](analysis/OWN_FINDINGS.md). Confidence unknown for own betting edge. |
| 6. Goalie confirmation | Confirmed-starter indicator plus goalie-specific shrunk save ability; projected saves ≈ projected shots faced × save probability | NHL API rosters/boxes, MoneyPuck shot/xG data, timestamped official starter reports | Only use confirmation available at posting; separate confirmed/unconfirmed and changed-starter cases; test saves and skater goals separately | untested for confirmation uplift: goalie changed in 805/868 B2Bs (92.7419%), supporting identity capture, not goalie-ability or news-edge validation. Confidence moderate descriptively; [own §1](analysis/OWN_FINDINGS.md). |
| 7. Pace-up | NBA pace delta = projected matchup possessions − team baseline; NFL = projected plays/dropbacks versus baseline; NHL = projected shot-attempt rate versus baseline | nba_api/ESPN, nflverse, NHL API/MoneyPuck | Estimate pace from prior games, opponent, rest and known lineup; compare exposure-adjusted prop distributions; raw fast-opponent label insufficient | untested: no pace ablation in [own tests](analysis/OWN_FINDINGS.md). Confidence unknown. |
| 8. NFL weather | Kickoff-forecast wind, gusts, precipitation, temperature; interactions with pass depth/kicking and outdoor/retractable roof state | Timestamped weather forecast archive + nflverse venue/game IDs + official roof reports | Use forecast issued before decision, not observed final weather; test passing/receiving separately with venue and season controls | untested: no forecast-weather ablation in [own tests](analysis/OWN_FINDINGS.md). Confidence unknown. |
| 9. Back-to-back: NHL skater / goalie | Team consecutive-day indicator, individual prior-night TOI, goalie consecutive starts and rest hours; interactions with travel | NHL API schedule/boxes, MoneyPuck, starter reports | Separate skater shot volume from goalie workload/save rate; goalie exposure depends on known starter; control team/opponent and selection | supported (partial): own-B2B skater residual −0.0626 versus rested −0.0221; team −1.0694 versus −0.2152. Individual TOI/travel/causal penalties untested. Confidence moderate descriptive, low causal; [own §1](analysis/OWN_FINDINGS.md). |
| 10. NBA back-to-back | Consecutive-day games, rest hours, prior minutes and travel; expected-minute and efficiency interactions | nba_api/ESPN schedule/boxes, injury reports | Test within-player, controlling injury designation, expected rotation and opponent; no blanket automatic under | refuted as blanket fatigue penalty: participating B2B minutes residual +1.2753, rested +0.4171; availability effect untested. Confidence moderate descriptive, low causal; [own §6](analysis/OWN_FINDINGS.md). |
| 11. DvP by position | Shrunk opponent stat allowed per possession/play/TOI versus role/position baseline; residualize opponent offensive quality | nflverse; nba_api/ESPN; NHL API/MoneyPuck | Rebuild ranks through previous games only; compare adjusted rates vs raw ranks; account for changing roles/positions and early-season shrinkage | refuted for tested NFL receiving-yards adjustment: all delta-MAE CIs include zero; default coefficient zero. NHL opponent shots allowed separately supported (MAE −0.0030), not positional DvP. NBA/NHL positional ranks untested. Confidence moderate; [own §3/8](analysis/OWN_FINDINGS.md). |
| 12. L5/L10 hit rates | h(k,L) = count(prior stat > current line L) / k; keep push count separately; contrast with historical-line hit rate | Sport box scores + archived lines | Compute using only preceding eligible games and line known now; test incremental value beyond minutes/usage/mean; prevent window selection after outcome | supported only as calibrated NBA feature (points log loss 0.6847→0.6787); refuted as raw fair price: ≥70% NBA points history realizes 62.77%, NHL L10 loses to NB. Actual-line edge untested. Confidence moderate forecast, low betting inference; [own §2/4](analysis/OWN_FINDINGS.md). |
| 13. Home / away splits | Shrunk player home-minus-away rate, adjusted for exposure and opponent; distinguish venue from travel/rest | nflverse, nba_api/ESPN, NHL API/MoneyPuck | Predeclare window; require both exposures; test interaction beyond baseline venue effect and schedule strength | untested: no venue-split ablation in [own tests](analysis/OWN_FINDINGS.md). Confidence unknown. |
| 14. Revenge / narrative | Predeclared former-team indicator; contract-year indicator only with verified pregame contract data | Official roster/transaction histories, injury/team reports; boxes for outcomes | Freeze tags before results, control role/opponent, correct multiple testing; reject post-hoc storytelling | untested: no narrative ablation in [own tests](analysis/OWN_FINDINGS.md). Confidence unknown. |

**Raw anchors (claims, not facts independently checked):** U/2112443620192301402 links Cunningham's 24.5-point pick to 10/12 without Harris; U/2112023319381766343 links Reaves assists to playmaking role. U/2112283967135355370 links Vassell's first-quarter minutes to a Harris absence: validate team/player relevance rather than importing that causal claim. N/2106542794039029783 cites 32% target and 47% air-yards share; N/2100452494841131395 cites six targets on 22 routes. N/2107161137686921380 discusses garbage-time-adjusted snap share. B/2109124284551487874 advertises NHL line/PP roles and DvP.
H/2112617613331210366 says **“9 books lean More”**, projects Stankoven at 2.45 SOG and notes a back-to-back. Counting books neither measures consensus strength nor establishes positive EV; a mean above a line does not identify P(over). H/2109398062661574795 gives DeBrusk a 50.1% model probability and goalie context; its trailing sentence is truncated. H/2110741509582864480 uses rest and recent Meier shots. H's @tuffpicks (4,546 followers) uses home hit rates. B's @DBG__Sports (142 followers) introduces a revenge angle.
No explicit pace-up or weather analysis was established in the visible sample; those rows are requested research extensions, not attributed capper quotations. NBA back-to-back is likewise a proposed extension of the observed NHL rest theme.

## 4. Pick-tracking specification

**Ingest, read only.** Use the app's `x` namespace adapter for X API v2 search and user timelines; this is a proposed interface, not a claim that an `x` tool is available in this session. Implement `x.search` over `GET /2/tweets/search/recent` and `x.user_timeline` over `GET /2/users/{id}/tweets`; historical backfill requires the appropriate archive access. Pin stable author IDs, not mutable handles. Search discovers accounts; full prospective timelines reduce winner-only search selection. Retain recaps and losing posts as evidence, not as new bets. Official references: [recent search](https://github.com/xdevplatform/docs/blob/main/x-api/posts/search/quickstart/recent-search.mdx), [timeline endpoint](https://developer.x.com/apitools/api?endpoint=%2F2%2Fusers%2F%7Bid%7D%2Ftweets&method=get).
Request `tweet.fields=id,text,author_id,created_at,entities,attachments,referenced_tweets,edit_history_tweet_ids,public_metrics`; `expansions=author_id,attachments.media_keys`; `user.fields=id,username,public_metrics`; `media.fields=type,url,preview_image_url`. Preserve raw responses, pagination tokens/checkpoints, query, requested fields, fetched_at UTC and follower-snapshot time. Poll with overlap and idempotent post-ID storage; paginate completely within access limits, log gaps/rate limits, and retry with backoff. Preserve original versions and edits; never silently replace an old pick.

**Extract.** Regex first for explicit `O/U/Over/Under/More/Less`, decimal lines, American odds `[-+]\d{3,4}`, units `\d*\.?\d+\s*(u|units?)`, book aliases and ladders such as `3+`. LLM resolves market/player spans only from available text, returning evidence offsets and confidence; unknowns are null, never inferred from a modern roster or promotional link. Normalize book and market names and resolve athlete/event IDs against the schedule valid at post time. Keep nickname ambiguity, contradictory side text, unsupported team linkage, unspecified date/period or threshold semantics in review. Preserve ladder operator `>=` versus over `>`; “2+” and “over 2” settle differently. Split multi-pick posts into legs, keep slip IDs and stakes at slip level, and never multiply a slip stake across legs. Record posts cannot become executable picks without their original pregame evidence.

**Images.** OCR is optional and explicitly flagged; preserve media ID/URL and text provenance. Route OCR-only numbers, cropped slips, ambiguous odds and changed media to human review. Unread or truncated material remains incomplete, never a guessed pick. Do not count a sheet as fully parsed because its caption is structured.

**Dedupe.** First post ID/edit lineage; then normalized-text hash removing URLs/whitespace noise, with conservative semantic checks on event, player, market, side, line, price and time. Link cross-author copies into a cluster retaining all source IDs, earliest observed time and uncertain origin; identical partial prefixes trigger review, not automatic equality. Use one economic recommendation per cluster for aggregate evidence, preserve author-specific attribution, and count independent historical reposts only under a predeclared policy. Do not let copy networks manufacture sample size or consensus.

**Price at post time.** Store quote timestamp, captured_at and availability/limit evidence. Backfills without an archived quote get `unavailable`, never today's price. Preserve posted line/odds and contemporaneous executable destination quote separately; log reaction latency and slippage. “Line at post time” is the last archived quote at/before the post with declared staleness limit, not a later favorable quote. Define closing snapshot as last eligible quote before actual event start, with fixed rules and source. Compare only identical contracts/thresholds; line changes require a distribution or a separate line-movement metric.

**Platform adapters.** Bovada: posted American odds and actual accepted odds, stake/return, push/void rules. Dabble: archive the exact entry payout table, entry format, all legs, correlation restrictions and push/DNP rules; evaluate entry ROI, with leg hit rates descriptive only. Kalshi: map exact event/contract wording and resolution source, record Yes/No side, price, quantity, bid/ask, executable depth, fees and settlement; do not translate a prop into a contract without checking thresholds. Platform rules are snapshot inputs to implement and verify, not assumed constants. A nine-book lean or generic 50% hit rate supplies no universal Dabble/Kalshi break-even threshold.

**Grade.** Match event IDs and period to nflverse/official NFL boxes, nba_api/ESPN NBA boxes, NHL API boxes (MoneyPuck as modeling enrichment); use the destination's official settlement rules and Kalshi resolution terms. Store score source/version, observed stat, settle time and correction history. Separate win/loss/push/void/DNP/pending, full game/quarter and regulation/overtime; missing IDs, missing rules or contradictory sources go to review. Freeze the pregame denominator so deleted/edited posts, unparseable picks and missing prices remain visible coverage statistics.

**Metrics.** For conventional odds d, net units = stake × (d−1) on wins, −stake on losses, zero on pushes/voids; ROI = total net / total settled risk, with denominator convention disclosed. Show flat-stake ROI and advertised-stake ROI separately, never invented odds or units. Report real platform cash-flow ROI after fees and payouts separately from capper posted-odds ROI. CLV at fixed line = posted decimal odds / closing fair decimal odds − 1; disclose de-vig method. Kalshi CLV uses comparable executable contract price in side-adjusted cents, with fees/slippage separate. No synthetic leg-price CLV for a Dabble entry.
Report wins/(wins+losses), pushes/voids separately, and hit rate minus mean posted break-even probability (American +a: 100/(a+100), −a: a/(a+100)); de-vig when both sides exist. Varying odds require per-pick residuals and uncertainty, not an aggregate hit-rate boast. **Minimum n=200 independently graded recommendations before even considering trust**, with prices, capture coverage and game/slip-clustered intervals; 200 is a floor, not proof. Segment by sport/market/platform and disclose selection/multiple-testing effects. Beta-binomial shrinkage `(wins+α)/(wins+losses+α+β)` uses a predeclared pooled prior; heterogeneous prices require a hierarchical model of outcome versus implied probability. Publish posterior intervals/probability of positive after-cost edge, CLV and drawdown; shrink small account/segment samples toward the pooled baseline. Recap accuracy and final-score closeness are not these metrics.

### JSON Schema: normalized pick leg (design contract, not fabricated data)

Unknowns are explicit nulls; linked quote/slip/grade records are immutable versioned objects. This schema validates extraction and audit fields; application validation additionally enforces event matching, market units, side/operator compatibility, valid quote schemas and settlement transitions.

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "CapperPickLeg",
  "type": "object",
  "additionalProperties": false,
  "required": ["post_id", "author_id", "handle", "posted_at", "fetched_at", "raw_ref", "leg_index", "sport", "event_id", "player", "market", "period", "side", "operator", "line", "book", "odds", "units", "parse", "dedupe_cluster", "snapshots", "grade"],
  "properties": {
    "post_id": {"type": "string", "pattern": "^[0-9]+$"},
    "author_id": {"type": "string", "pattern": "^[0-9]+$"},
    "handle": {"type": "string"},
    "posted_at": {"type": "string", "format": "date-time"},
    "fetched_at": {"type": "string", "format": "date-time"},
    "raw_ref": {"type": "string"},
    "edit_ids": {"type": "array", "items": {"type": "string"}},
    "leg_index": {"type": "integer", "minimum": 0},
    "slip_id": {"type": ["string", "null"]},
    "sport": {"enum": ["NFL", "NBA", "NHL", null]},
    "event_id": {"type": ["string", "null"]},
    "player": {
      "type": "object", "additionalProperties": false,
      "required": ["raw_name", "athlete_id"],
      "properties": {"raw_name": {"type": ["string", "null"]}, "athlete_id": {"type": ["string", "null"]}}
    },
    "market": {"type": ["string", "null"]},
    "period": {"type": ["string", "null"]},
    "side": {"enum": ["over", "under", "more", "less", "yes", "no", null]},
    "operator": {"enum": [">", "<", ">=", "<=", "contract", null]},
    "line": {"type": ["number", "null"]},
    "book": {"type": ["string", "null"]},
    "odds": {
      "type": "object", "additionalProperties": false,
      "required": ["format", "value"],
      "properties": {
        "format": {"enum": ["american", "decimal", "contract_cents", null]},
        "value": {"type": ["number", "null"]}
      }
    },
    "units": {"type": ["number", "null"], "minimum": 0},
    "parse": {
      "type": "object", "additionalProperties": false,
      "required": ["method", "confidence", "evidence", "review_reasons"],
      "properties": {
        "method": {"enum": ["regex", "llm", "ocr", "human", "mixed"]},
        "confidence": {"type": "number", "minimum": 0, "maximum": 1},
        "evidence": {"type": "array", "items": {
          "type": "object", "additionalProperties": false,
          "required": ["field", "start", "end", "source_ref"],
          "properties": {"field": {"type": "string"}, "start": {"type": "integer", "minimum": 0}, "end": {"type": "integer", "minimum": 0}, "source_ref": {"type": "string"}}
        }},
        "review_reasons": {"type": "array", "items": {"type": "string"}}
      }
    },
    "dedupe_cluster": {"type": ["string", "null"]},
    "snapshots": {
      "type": "object", "additionalProperties": false,
      "required": ["at_post_ref", "destination_ref", "close_ref", "availability"],
      "properties": {
        "at_post_ref": {"type": ["string", "null"]},
        "destination_ref": {"type": ["string", "null"]},
        "close_ref": {"type": ["string", "null"]},
        "availability": {"enum": ["verified", "stale", "unavailable", "unknown"]}
      }
    },
    "grade": {
      "type": "object", "additionalProperties": false,
      "required": ["status", "actual", "settlement_ref"],
      "properties": {
        "status": {"enum": ["pending", "review", "win", "loss", "push", "void", "dnp"]},
        "actual": {"type": ["number", "null"]},
        "settlement_ref": {"type": ["string", "null"]}
      }
    }
  }
}
```
