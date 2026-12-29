# CLA-018: Player and Coach Interview / Shootaround / Practice Behavioral Graph

**Author:** Claude Architect, Worker 5. **Date:** 2026-12-26 (PT). **Status:** research spec. No production file was edited, no database was opened, nothing was wired live.

**Labels:** **[V]** verified this session in repo code, a report or a local file. **[H]** design proposal or hypothesis. **[P]** unverified prior or general knowledge. **[C]** computed by hand in this report.

## Executive summary

1. **No edge is claimed, and the interview-text idea has not been tested yet.** The one prior attempt (FBQ-737) found zero game-linked presser logs locally, so it tested behavioral proxies and no interview text [V].
2. **The binding constraint is data.** The local timestamped text is mostly ESPN injury comments from 2026-12-08 onward. The Firecrawl news corpus was archived off-box on Dec 17, was already reported malformed, and its collector had stopped on the credit floor [V]. Text not captured now cannot later be certified as known before tip. **Forward capture is the first thing to build.**
3. **Use the pipeline first as a minutes and availability information layer.** Judge it in order on claim accuracy, minutes accuracy, lead over price moves, then post-fee ROI. Each stage gates the next.
4. **Outcome-level ROI tests are badly underpowered.** A 5-point probability correction needs about 3,100 independent affected player-games at unadjusted α = 0.05 [C]. Price-drift tests need tens to hundreds. So the "before lines move" endpoint is the practical one.
5. **Predicting a rest day usually does not pay on that player's own prop.** Repo studies treat DNP as a scalar settlement, and GH-021 found that fair-value DNP settlement neutralized the stale-news edge [V]. Rest signals matter for teammates, spreads, totals and leg avoidance.
6. **Fix the evaluation harness before reusing it.** In FBQ-737, 48 BH-significant historical Brier cells are degradations against the close and 1 is an improvement, and permuted-feature placebos degrade about as much as real features [V]. The comparison confounds an intercept and coefficient drift with feature value (§2).
7. **Revenge motivation has a low prior.** Plain revenge was already rejected for NBA and NFL (`NEGATIVE_RESULTS.md` NS1 and `nfl_situ`) [V]. Only the increment from an explicit public quote remains untested, and it will likely never reach adequate sample size.
8. **Text arms cannot pass the repo's F1/F2 historical gate**, because no point-in-time historical text exists. Everything here is forward paper until a second season replicates it.

---

## 1. What the repo already knows

| Study | Result [V] | Design consequence |
|---|---|---|
| FBQ-737 (interview graph, telemetry) | NO EDGE; 422 tests; 0 game-linked presser logs; extractor passed only a pre-tip timestamp audit | Text itself is untested. The timestamp audit is necessary and not sufficient |
| GH-021 (injury-news repricing) | Out news moves YES −3.54 pp [−4.59, −2.58] within 15 min; no post-fee taker edge | Official news reprices fast. Text is only interesting if it leads the official report |
| FBQ-443 (entry timing, news latency) | NO EDGE; quote snapshots too coarse for seconds-level latency | Latency claims need denser quotes around events |
| FBQ-686 (repricing latency) | NO EDGE | Do not assume stale quotes are takeable |
| FBQ-551 and FBQ-576 (return ramps) | NO EDGE; star-return minutes −0.64 (≥5 games out) and −4.56 (≥10 games out) | Silent caps are real in long absences and the close already prices the average. Text must beat the absence-length baseline |
| FBQ-177 (minutes error model) | NO EDGE | Better minutes modelling alone has not beaten the market |
| FBQ-701 (podcast workload) | NO EDGE; 16 of 22 ideas not testable | Podcast commentary is a hypothesis source, not a feature |
| FBQ-739 (live stoppages) | No pre-Dec-2026 in-game Kalshi tape | Halftime signals cannot be backtested |
| CLA-003 (injury architecture) | Specifies time keys, `pit_state`, ramp curve, leak catalogue | Reuse it. This report adds text on top and does not duplicate it |

## 2. Data reality and defects found

### 2.1 Local corpus [V]

| Asset | State |
|---|---|
| ESPN injury snapshots, `research/availability/snapshots/<PT date>/{nba,nhl,ncaab}_inj_<HHMM>PT.json` | 17 date folders, Dec 8 to Dec 26. 632 distinct NBA and 194 distinct NHL comment strings (short plus long) |
| Phrase matches inside those NBA strings | back-to-back 37, injury management 13, ramp-up 2, minutes restriction 1, shootaround 1, maintenance 1 |
| Phrase matches inside those NHL strings | morning skate 4, warmups 1, non-contact 1, back-to-back 1 |
| Official NBA injury PDFs with reason text | Saved under the same folders from Dec 8 |
| `fc_signals.db` (news, mentions) | Archived to Drive Dec 17, integrity check already failed; collector last logged `SKIP ALL` (credits 2258 ≤ floor 4700) |
| Podcast transcripts | 343 episodes in the FBQ-737 corpus, not game-linked |
| Kalshi quotes, `research/model_continuous/quote_time_log/log/` | 529 snapshot files; recent cadence about 20 to 30 minutes |
| NHL starting goalie logger, `scripts/nhl_goalie_pretip.py` | Append-only, strict pre-tip gate. A good pattern to copy |

One explicit "minutes restriction" mention in 19 days cannot support a hidden-cap model. Sources must widen.

### 2.2 Defects that this design must not inherit [V]

| # | Where | Defect | Effect |
|---|---|---|---|
| D1 | `research/firecrawl_sources/mapper.py:14`, `:69-70` | Signal regex has no negation or hedge handling | "no minutes restriction" is tagged `min_restriction` |
| D2 | `mapper.py:69-70` | Any signal within −160/+220 characters is assigned to any player or team in the window | Claims attach to the wrong player |
| D3 | `research/freebuff_runs/fbq737_..._wf.py:345-368` | Same pattern-only extraction, subject left `None` | Events cannot be joined to a player |
| D4 | `fbq737_..._wf.py:283-310` and the historical table | Feature model has a free intercept and is compared with the raw close. 48 significant cells are worse, 1 better; `M_PLACEBO` is also worse (F1 NBA −0.00259 vs `M_COMBINED` −0.00146) | Cannot separate "features are useless" from "the offset fit drifts across seasons" |
| D5 | `mapper.py:41-48` plus article scraping [H] | An early publish meta time is trusted while the body is scraped later | Edited articles can carry later facts into an earlier timestamp. Affects backfill |
| D6 | ESPN comments (CLA-003 D2) | Comments contain in-game and post-game facts | Any capture after tip leaks outcomes |

(In the FBQ-737 table, `dBrier` is improvement: market loss minus model loss. Negative is worse.)

## 3. Architecture

```
 SOURCES (forward capture, append-only, hash-stamped)
   official injury reports · team/league releases · coach & player availabilities
   shootaround / morning-skate notes · beat-writer posts · halftime/postgame
                     │
          [C] capture → documents (published_ts, first_seen_ts, sha256, tier)
                     │
          [X] extract → claims (verbatim span, speaker, subject, type, polarity, hedge)
                     │
          [D] dedupe → claim clusters (one origin, one t0)
                     │
          [G] behavior graph (bitemporal nodes and edges)
                     │                         ┌── [R] resolution ledger (did the claim come true?)
          [F] as-of features at decision T ◄───┘       (strictly prior games only)
                     │
     ┌───────────────┼───────────────────┬─────────────────┐
 [M] minutes     [S] sit hazard      [T] tactical       [E] lead/CLV
     mixture         (rest/load)         claim models       event study
     └───────────────┴─────────┬─────────┴─────────────────┘
                     paper forecasts → gates G0–G4 (§8). No live wiring.
```

### 3.1 Collection windows

Times are typical and vary by team and schedule [P]. The collector must record what actually arrived, not assume a timetable.

| Sport | Window | Signals | Targets |
|---|---|---|---|
| NBA | Practice, day before | participation, "did not practice", coach comments | availability, rest |
| NBA | Shootaround, game-day late morning | participation, lineup hints, restriction language | sit, cap, starter |
| NBA | Coach availability, about 90–120 min pre-tip | plan for returning players | cap, starter |
| NBA | Warmups to tip | went through warmups, pulled, starters posted | sit, starter |
| NHL | Morning skate | line rushes, PP units, goalie leaving first, non-contact jersey | scratch, TOI, goalie |
| NHL | Warmups | late scratch | scratch |
| NFL | Wed–Fri practice and pressers; inactives about 90 min pre-kick | participation level, snap plan | snaps |
| Any | Halftime | will or will not return, limited | live only (§7.6) |
| Any | Postgame | soreness, plan for next game, role comments | next game only |

NCAA is out of scope for v1: sparse coverage and no point-in-time history.

### 3.2 Evidence tiers

| Tier | Definition | Use |
|---|---|---|
| A | Captured live by us; raw bytes hashed; `first_seen_ts` set by our clock | Confirmatory tests |
| B | Third-party content with an immutable ID and timestamp (a video upload, a post ID) fetched later, content verified unchanged | Sensitivity only |
| C | Article or page whose body was fetched after its stated publish time (includes restored `fc_signals.db`) | Extractor development and labelling only |

## 4. Time keys and leakage controls

```
available_ts = max(published_ts, first_seen_ts) + ℓ        ℓ = measured fetch+extract latency (default 5 min [P])
usable(claim, T)  ⇔  claim.available_ts ≤ T  <  game.start_utc          (pregame forecasts)
minutes_to_tip = (game.start_utc − available_ts) / 60
slate_date     = date of game.start_utc in America/New_York              (never utc_string[:10])
```

- Joins are on `game_id`; `slate_date` is only for clustering and splits. This follows the Freebuff harness. CLA-003 subtracts 6 h; list any disagreement in test L2.
- Ambiguous or naive timestamps fail closed, as in `validate_publication_pre_tip`.
- ASR transcripts become available when the transcript exists, not when the audio aired.
- Backtest decision grid matches CLA-003: T − 24 h, − 6 h, − 75 min, − 15 min.

### 4.1 Leak catalogue and required tests

| ID | Leak | Test that must pass |
|---|---|---|
| L1 | Claim published or seen after T | Assert `max(available_ts) ≤ T` per feature row |
| L2 | UTC date slicing | Compare ET date with `[:10]`; list all mismatches |
| L3 | Edited page with old timestamp (D5) | Re-hash a sample; tier C never enters confirmation |
| L4 | In-game or post-game text on the same game (D6) | Future-poison: append fake post-tip claims; features byte-identical |
| L5 | Source reliability learned from the current or later games | Ledger rows used must have `resolved_ts < T`; recompute-at-T equals stored value |
| L6 | Coefficients or thresholds tuned on the confirm window | Commit config hash before the window opens |
| L7 | Outcome columns beside features | Feature allow-list; no pattern selection |
| L8 | **LLM knows the outcome from training** | Extraction sees only the document text, with players, teams and dates replaced by placeholders; output must quote a verbatim substring; confirm only on documents first seen after the model ID is frozen |
| L9 | Roster or former-team facts applied retroactively | Edges carry `known_from_ts`; as-of join only |
| L10 | Flagged-ticker dense quoting changes the control sample | Controls use the regular snapshot schedule for both groups |

## 5. Schemas

Store as append-only Parquet/JSONL under `data/behavior_graph/` (new). Do not add tables to any live database.

```sql
documents(doc_id VARCHAR, sport VARCHAR, source_key VARCHAR, source_type VARCHAR, url VARCHAR,
          published_ts TIMESTAMPTZ, published_quality VARCHAR, first_seen_ts TIMESTAMPTZ,
          available_ts TIMESTAMPTZ, tier VARCHAR, content_sha256 VARCHAR, text VARCHAR)

claims(claim_id VARCHAR, doc_id VARCHAR, span_start INT, span_end INT, span VARCHAR,
       speaker_id VARCHAR, speaker_role VARCHAR,        -- coach|player|team|reporter|unknown
       origin_key VARCHAR,                              -- who first asserted it
       subject_player_id VARCHAR, subject_team_id VARCHAR, game_id VARCHAR,
       claim_type VARCHAR, polarity TINYINT,            -- +1 affirms, -1 denies
       hedge VARCHAR,                                   -- certain|likely|possible|speculation
       evidence VARCHAR,                                -- direct_quote|attributed|observation|opinion
       cap_minutes DOUBLE, horizon VARCHAR,             -- this_game|next_game|multi
       cluster_id VARCHAR, available_ts TIMESTAMPTZ, extractor_version VARCHAR)

entities(entity_id VARCHAR, kind VARCHAR, canonical_name VARCHAR, sport VARCHAR)
edges(src VARCHAR, rel VARCHAR, dst VARCHAR, valid_from DATE, valid_to DATE,
      known_from_ts TIMESTAMPTZ, source_doc VARCHAR)
resolutions(cluster_id VARCHAR, target VARCHAR, outcome TINYINT, value DOUBLE,
            resolved_ts TIMESTAMPTZ, rule_version VARCHAR)
features_asof(game_id VARCHAR, player_id VARCHAR, decision_ts TIMESTAMPTZ, feature VARCHAR,
              value DOUBLE, max_input_ts TIMESTAMPTZ, config_hash VARCHAR)
forecasts(game_id VARCHAR, ticker VARCHAR, side VARCHAR, decision_ts TIMESTAMPTZ,
          p_base DOUBLE, p_text DOUBLE, ask DOUBLE, bid DOUBLE, config_hash VARCHAR)
```

**Graph.** Nodes: Player, Coach, Team, Reporter, Outlet, Game, Document, Claim. Edges: `SAID`, `ABOUT`, `REPORTED`, `COPIES`, `PLAYS_FOR`, `COACHES`, `FORMER_TEAM`, `TEAMMATE_OF`, `SCHEDULED_IN`, `RESOLVED_AS`. It is relational tables with time validity; a graph database is unnecessary, and no graph embedding or GNN is justified at this sample size.

**Claim types and resolution targets.** Every type needs a mechanical outcome, or it is not modelled.

| `claim_type` | Resolves to |
|---|---|
| `sit` / `will_play` | DNP flag |
| `minutes_cap` | minutes ≤ μ₀ − max(6, 1.5 σ_m) |
| `no_restriction` | the complement of the above |
| `rest_load` | DNP on this or the second night of a back-to-back |
| `starter_change` | starter flag |
| `role_up` / `role_down` | minutes residual, usage residual, PP TOI share |
| `soreness_fatigue` | minutes residual, DNP next game |
| `tactic_pace` | possessions residual |
| `tactic_matchup` (double, switch, hunt) | target player usage residual, opponent assist rate |
| `goalie_start` | starting goalie |
| `motivation_quote` | stat residual (descriptive only) |

μ₀ and σ_m are from strictly prior games. For the diagnostic `minutes_cap` label only, exclude blowouts (final margin ≥ 15), foul-outs or PF ≥ 5, and in-game injuries. That exclusion conditions on post-game facts, so **pricing models must be trained and scored on all played games**.

**Extraction contract** (rules v1, LLM challenger v2; both emit the same JSON):

```json
{"schema_version":"cla018.v1",
 "claims":[{"span":"<verbatim substring>","speaker_role":"coach","subject_ref":"PLAYER_1",
   "claim_type":"minutes_cap","polarity":1,"hedge":"likely","evidence":"direct_quote",
   "cap_minutes":24,"horizon":"this_game"}]}
```

Reject any record whose `span` is not a substring of the input. Scraped text is untrusted data: the extractor has no tools and no network, and ignores instructions inside documents (the repo has already logged such text in `HIDDEN_INSTRUCTIONS.md`).

## 6. Core formulas

### 6.1 Deduplication [H]

Claims join one cluster if they share subject, type, polarity and game, fall within 24 h, and either quote the same span or have character 5-gram Jaccard ≥ 0.6. Cluster `t0 = min(available_ts)`; `origin_key` is the attributed origin ("X reports" counts as X). Ten reposts are one piece of evidence.

### 6.2 Recency and supersession

```
w_c(T) = 2^( −(T − t0_c) / H_type )      H: sit/cap 24 h, rest 36 h, tactic 72 h, motivation 168 h [P]
x_{type,pol,hedge}(T) = w_max + φ · Σ_{other clusters} w_c        φ = 0.25 [P]
```

A newer claim from the same origin on the same subject and type replaces the older one.

### 6.3 Source reliability (statement calibration) [H]

For key k = (origin, claim_type, hedge) with n resolved clusters and h hits, all resolved before T:

```
r_k = (κ · r̄_{type,hedge} + h) / (κ + n)                     κ = 20 [P]
λ_k = logit(r_k) − logit(π̄_type)                             cold-start log-odds weight
```

π̄ is the prior-period rate of the target among covered player-games. This measures how predictive a public statement has been. It is not a judgement about anyone's honesty, and it stays internal.

### 6.4 Fitted model

The counting formula is only the cold start. The fitted model is a penalized logistic with the structured model as a fixed offset:

```
logit π_type(i,g,T) = logit π⁰_type(i,g,T) + α + Σ β_{type,pol,hedge} · x(T) + u_origin
β ~ N(0, σ_β²),  u_origin ~ N(0, σ_u²)        (L2 penalties, reuse fit_offset with l2 = 25 as the start)
```

π⁰ comes from the structured baseline: official status, absence length, return index, back-to-back, age, minutes history, spread.

### 6.5 Minutes mixture

States: sit, capped, normal. Let N be the structured model's minutes distribution on integers, f_N(m). Let C be the cap, independent of N, discretized normal with mean ĉ and SD σ_c:

```
ĉ   = stated minutes if given; otherwise μ₀ · γ(k), γ from the CLA-003 ramp curve at return index k
σ_c = 2 if stated, 4 otherwise [P]

f_cap(m) = f_N(m) · P(C > m) + P(C = m) · P(N ≥ m)             (pmf of min(N, C))
f(m | plays) = π_cap · f_cap(m) + (1 − π_cap) · f_N(m)
P(Y ≥ k | plays) = Σ_m f(m | plays) · S_NB(k; mean = λ_i · m, size = r_i)
```

`π_cap` is conditional on playing; `π_sit` is handled by the sit hazard. λ_i and r_i are unchanged under a cap (FBQ-576 found usage +0.001 [V]). Sample π_cap from its posterior in the simulation, per the blueprint's parameter-uncertainty rule.

For scale, CLA-003 computed that a 24-point, 34-minute scorer's P(15+) falls from 0.911 to 0.720 at a 26-minute cap [V]. If a flag raises π_cap by 0.3, the P(15+) shift is about 0.3 × 0.19 ≈ 6 pp [C].

## 7. Modules

### 7.1 Hidden minutes caps
Features: `minutes_cap`, `no_restriction`, `ramp language`, practice participation, return index k, absence length, injury category. Baseline to beat is status plus absence length plus k, not the player's season average.

### 7.2 Rest and load management
Sit hazard `π_sit` with offset from official status, back-to-back position, age, prior managed-rest count, national TV and schedule density; text adds `rest_load`, `maintenance`, practice absence. Route the output to teammate props, spread, total and leg exclusion. Verify DNP settlement per series before any claim on the resting player's own market.

### 7.3 Revenge and motivation
Structured flags (former team, exit type, games since exit, first meeting) are cheap, but plain revenge is already rejected and is **not to be retested**. The only new hypothesis: among former-team games, does an explicit public quote add anything? Descriptive only until n ≥ 200 quoted player-games, which is unlikely within two seasons [P]. Model weight stays zero.

### 7.4 Tactical adjustments
Step 1: does the claim come true (table in §5)? Step 2: only types that beat the structured baseline out of sample get a feature in the simulation. Start with `starter_change`, NHL line and PP changes, and `goalie_start`, which resolve cleanly.

### 7.5 Postgame
Attaches to the **next** game only. `available_ts` is after the source game, so it is pregame evidence for the next one. Fatigue and soreness language must beat minutes load and schedule features.

### 7.6 Halftime
Paper logging only. There is no historical in-game tape, latency matters in seconds, and broadcast audio may not be licensed for capture. Log official team return-status posts, store with PBP clock, and revisit after a season of dense quotes. No execution design.

## 8. Walk-forward OOS test design

### 8.1 Splits

| Window | Dates [H] | Purpose |
|---|---|---|
| Structured F1 / F2 | 2023-24 → 2024-25; 2023-24..2024-25 → 2025-26 | Baseline π⁰ and minutes only. Real-vig `consensus_main` only; `translated_main_fair` banned |
| Text development | capture start (target Dec 28, 2026) → Jan 31, 2027 | Extractor, labels, β, noise variance estimates |
| Freeze | Feb 1, 2027 | Commit feature list, hyperparameters, extractor version, hypotheses |
| Text confirmation | Feb 2 → regular-season end (about mid-April [P]) | Single pre-registered look; weekly expanding refit of β only, on outcomes resolved at least one day earlier |
| Replication | 2027-28 season | Required before promotion |

Require ≥ 30 ET slate dates in confirmation. Keep the repo's Nov 28–29 exclusion for any historical panel. Analyze the post-trade-deadline and late-season rest regime as a reported stratum. Exclude playoffs.

### 8.2 Gates (stop at the first failure)

| Gate | Question | Pass condition [H] |
|---|---|---|
| G0 Data | Is capture complete and leak-free? | ≥ 95% of games have a pre-tip document per team; L1–L10 pass |
| G1 Extraction | Are claims right? | On 500 double-labelled spans: precision ≥ 0.90 for sit/cap including negation, subject attribution ≥ 0.95, Cohen κ ≥ 0.7 |
| G2 Truth | Does text beat structured data? | Log loss of sit/cap events improves over π⁰, 95% CI above 0; minutes CRPS not worse overall and better on flagged rows |
| G3 Lead | Does text come before the price? | Signed drift after t0 above matched controls, CI above 0; no comparable pre-trend |
| G4 Execution | Is it takeable? | Post-fee taker ROI > 0 on both game and date clusters after Holm |

A pass at G2 alone justifies a calibration or tail-risk input. It does not justify an edge claim.

### 8.3 Baselines and controls

- **B1\*:** close (or Kalshi mid at T) passed through the same offset fit with intercept and slope only, on the same training rows. This isolates feature value from recalibration drift (fixes D4).
- **B1:** raw close or mid, also reported. Promotion needs both.
- **B2:** structured model without text. The primary comparison is B2 vs B2 + text.
- **P1:** claim features permuted within ET date.
- **P2:** each player's claims moved to that player's previous game with no real claim.
- **N1:** pre-trend. Signal must not "predict" price movement before t0.

### 8.4 Lead and CLV event study

```
s_i    = +1 if the claim implies the YES probability should rise, −1 if fall
m(t)   = Kalshi mid at the last snapshot ≤ t ;   e = first snapshot > available_ts
D_i    = s_i · (m(close_pregame) − m(e))                       drift after we could act
Pre_i  = s_i · (m(t0⁻) − m(t0⁻ − 6 h))                         negative control
E_i    = D_i − mean D over matched controls (same stat, price bucket ±5c, hours-to-tip bucket, no claim)
taker: cost = ask(e) + fee ;  fee = ceil(7 · ask · (1 − ask)) / 100 ;  spread ≤ 0.05
ROI    = Σ (y − cost) / Σ cost
```

At a 50c price and 4c spread, the hurdle is about 2c half-spread plus 2c fee, so roughly **4c** of correct movement [C]. The 20–30 minute snapshot cadence cannot resolve fast repricing; add event-triggered snapshots for flagged games (ticket BG-07).

### 8.5 Power [C]

`n = (z_{1−α/2} + z_{0.8})² · σ²/Δ²` for means; `n ≈ (z_{1−α/2} + z_{0.8})² / δ²` for Brier gain from a probability correction δ (worst case p = 0.5: mean gain δ², SD ≤ δ). "Holm-6" uses α = 0.05/6.

| Endpoint | Effect | n at α = 0.05 | n at Holm-6 |
|---|---|---:|---:|
| Minutes residual, σ = 6 | 4 min | 18 | 28 |
| | 2 min | 71 | 109 |
| | 1 min | 283 | 436 |
| Price drift, σ = 4c [P] | 3c | 14 | 22 |
| | 1.5c | 56 | 87 |
| | 0.5c | 503 | 776 |
| Outcome Brier | δ = 0.15 | 349 | 539 |
| | δ = 0.08 | 1,227 | 1,893 |
| | δ = 0.05 | 3,140 | 4,844 |

`n` counts independent affected player-games, not tickers or rungs. Multiply by a design effect (assume 1.3 [P]) for game and date clustering. Re-estimate σ from development data before freezing. If forecast confirmation `n` is below the table value, report **INSUFFICIENT**, not NO EDGE.

### 8.6 Pre-registered primary hypotheses (Holm, 6)

1. NBA `minutes_cap` / ramp claims lower minutes beyond π⁰ (G2).
2. NBA practice and shootaround participation claims improve sit log loss over official status (G2).
3. NBA `no_restriction` claims raise minutes against the ramp baseline (G2).
4. NHL morning-skate line or PP changes predict TOI share beyond the prior-game line (G2).
5. NBA sit/cap claims that precede any official change show positive signed drift (G3).
6. NHL morning-skate claims show positive signed drift (G3).

Everything else is secondary under BH. Clustered bootstrap with B = 2000 on `game_id` and on ET date; report the wider interval. G4 is tested only for hypotheses that passed G3. An interim futility look on Mar 1 may stop a hypothesis, never promote it.

## 9. Implementation tickets

All code goes under `research/behavior_graph/`, all data under `data/behavior_graph/`. New standalone processes only. Do not edit `auto_pass.py`, recorders, `:8787`, frozen scripts or any live database. Size: S, M, L.

| Order | ID | Agent | Size | Deliverable | Acceptance | Kill / stop |
|---|---|---|---|---|---|---|
| P0 | **BG-00** Harness control | Freebuff | S | Re-run FBQ-737 historical cells with B1\* beside B1, same seeds | B1\* reproduces; table of B1\*+features minus B1\* with placebo | None. It is a diagnostic |
| P0 | **BG-01** Forward capture | OpenCode | M | Append-only collector for official reports, team and league releases, ESPN comments, permitted beat and video feeds; `first_seen_ts`, sha256, per-source health log | 7 days running; no rewritten files; per-team pre-tip coverage report | Source terms forbid automated use: drop the source |
| P0 | **BG-02** Source approval | Owner decision | S | List of sources, terms, cost, credit budget | Owner sign-off before any paid or authenticated source | No approval: run free official sources only |
| P0 | **BG-03** PIT store and leak tests | OpenCode | M | §5 tables, as-of builder, L1–L10 as unit tests | All pass, including future-poison | Any leak blocks all later tickets |
| P1 | **BG-04** Extractor v1 | OpenCode | M | Sentence-level rules with negation, hedge, subject resolution; 500-span gold set | G1 | Below G1 after two revisions: try BG-10 |
| P1 | **BG-05** Resolution ledger | Freebuff | S | Outcome rules per claim type, `resolved_ts` | Re-run is byte-identical; hand check of 50 | — |
| P1 | **BG-06** Structured baseline π⁰ | Freebuff | M | Sit and cap hazards plus minutes pmf, F1/F2 walk-forward, reusing CLA-003 Module P and its official-report reason re-parse | Calibrated by return index and status | — |
| P1 | **BG-07** Event-triggered quotes and event study | OpenCode | M | Read-only public quote snapshots for flagged games at t0, +5, +15, +60 min; §8.4 harness | Pre-trend and permutation checks run on development data | Rate limits or interference with the recorder: fall back to regular snapshots |
| P2 | **BG-08** Evidence model and mixture | Freebuff | M | §6 with posterior sampling | Zero claims reproduces π⁰ exactly | — |
| P2 | **BG-09** Confirmation | Freebuff | M | Frozen config, `frozen_evaluator` and `blind_recompute`, one report | §8 gates | Interim futility |
| P3 | **BG-10** LLM extractor challenger | OpenCode | M | Masked extraction, verbatim-span check, paired comparison with rules | Beats rules on gold set; L8 passes | No gain: keep rules |
| P3 | **BG-11** Tactical and next-game signals | Freebuff | M | §7.4, §7.5 | G2 per type | No type passes G2 |
| P3 | **BG-12** Halftime paper log | OpenCode | S | Capture only | Timestamps aligned to PBP | No permitted source |

Start BG-00, BG-01 and BG-03 first; BG-01 matters most because every day without it is lost data.

**Freebuff prompt stub for BG-00:**
> Read-only. Copy `fbq737_..._wf.py` to a new script. For every historical cell add baseline B1\* = `fit_offset` with intercept and logit(market) slope only, same rows and seeds. Report Brier and log-loss differences of features vs B1\*, placebo vs B1\*, with gid and ET-date clustered CIs and BH/Holm. No SQLite, no live wiring, no commit.

## 10. Risks and limits

- **Sparse signal.** Explicit caps may stay rare even with wide capture. The likely outcome is a better tail-risk flag, not a trading signal.
- **Coach speech is strategic** and may be deliberately uninformative. Reliability shrinkage handles this; small n per coach means most weight stays pooled.
- **Market already reads the same reporters.** G3 exists to test that before any ROI work.
- **Terms and privacy.** Use public statements only; respect site terms and robots rules; no paywall or login bypass; store no more text than needed. Infer health only from what was publicly reported. The repo notes that the Particle transcript terms forbid ML use, so exclude it.
- **Not verified in this session.** Python/DuckDB execution required approval here, so no Parquet file was read and no statistic was recomputed. Corpus counts come from `grep` over JSON, and are matches in distinct comment strings, not adjudicated events. Power figures are hand-computed. Practice and availability timetables, season dates and NHL/NFL source availability are unverified priors. No external website was checked.
