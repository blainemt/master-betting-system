# Wave A gap audit — 2026-10-30

Read-only Wave A audit; status PRESENT means used live, not independently validated incremental value; WEAK includes crude/stale/partial; MISSING not live. Not-applicable rows explicitly say so.

## Live routing

- app.MODELS -> models.registry.prop_prob -> v2 daily distribution, then v1 fallback only for supported markets
- daily_top50.per_sport -> top_lists.build/model_prob -> daily PMF -> tail_runtime -> hit_prob sorting
- unders_list.build -> qualified market + existing source model -> cal_blend -> ranked eligibility -> sort cal_p
- engine.dabble_less_slips.recommend -> prior-date qualified market -> .60 calibrated pool -> one/game slips
- picks.true_prob -> registry/default model-market blend; not identical to all100 Model
- CFB only outside_models research; DIRS and MODEL_IDS have no CFB; master.events has no CFB

## Code that must not be credited as live prop inputs

- models.projection_v4: research C1/C2 panels, never authoritative daily runtime
- models.nhl_r2: research model/lineup capture; app invokes capture only, not R2 projection
- models.nhl_situ: research/saved OOF replay, not daily selected scorer
- models.nba_situ.live: explanation-only context; no probability update
- nfl_factors rich prop factors: research; alt_dist only reached by NFL game-market fallback
- engine.blend/calibrate: research trust/Beta fitter, not automatic all100 calibrator
- engine.opportunity/news_opp: separate NBA paper news strategy, not generic daily means

## Priority by affected volume × plausible error

Order is a triage judgment, not measured expected profit. Payload skaters include inactive/unqualified candidates; captured contract inventory below is not a claim of executable admission.

| Rank | Gap | Exposure | Error evidence | Next action |
|---:|---|---|---|---|
| 1 | NHL missing split TOI becomes zero | NHL points/SOG; 2376 recent cached player-games missing split stats; tonight133 roster skaters ×2 markets | Observed Mantha mu .28293→.45461; raw P0 .75357→.63470 (−11.89pp) | A6 proper-score screen promising; Best20 worsens and all affected More/other-line/SOG cohorts untested; no promotion |
| 2 | Stale deployment / trade and missing teammate redistribution | NBA348 and NHL133 current roster candidates; NFL latest payload stale/date-specific | Role-sensitive rate×minutes errors plausibly large; no claimed measured EV | Fix requires archived current-team role/status and OOS test; vacated dead end not blindly retried |
| 3 | NHL current goalie / actual PP unit / linemates absent | All current NHL133 skaters, points and SOG; gate coverage not guaranteed | Potential team-dependent error; individual error size unmeasured | Research R2/nhl_situ is not live; new frozen confirmed inputs needed |
| 4 | NFL target weather and scoring-context omissions | Every forecast in selected NFL prop bundles; zero Oct30-date payload | Past wind/temp cannot represent tonight weather; selected cols omit team total | New as-of forecast data required; do not promote historical closing-line leakage |
| 5 | Calibration and provenance differ by route/sport | All ranked More/Less; 3214 graded broad Less diagnostics /59 games | Same displayed Model label can mean raw, tail or cal_blend | Require unified receipt/model_incumbent and same game-bootstrap standard before shared gate |
| 6 | NBA blowout minutes/caps/foul/OT incomplete | NBA348 roster candidates ×5 markets | Mean adjustment currently disabled; specific effect unmeasured | W36/deep blowout corrections already fail, no retuning on exposed holds |
| 7 | Exact-line history sanity check | NHL .5 saved cohort417/22 games; all prop paths missing generic feature | A1 form standalone .6463 for Mantha; >=3/5 gate catches him | W43 broad L5 correction measured worse; targeted A1/gates fail promotion here |
| 8 | Player home/away splits / opponent DVP specificity | All three sports; global home indicators present | Incremental effect beyond current predictors unmeasured | Lower expected incremental EV; requires earlier-only shrinkage |
| 9 | CFB unsupported | 0 CFB events and0 live scored props in current DB | Cannot estimate hit rate/ECE/EV with zero rows | Coverage blocker, not model calibrated to NFL standard |

## NBA

| Input | Status | Actual live behavior / gap | Evidence |
|---|---|---|---|
| Recent form 3/5/10 and season | PRESENT | Selected v3 GLMs receive prior10, per-minute last5/25, EWMA half-lives3/7/14; PRA selects last5 minutes × all-history rate with150 pseudo-minutes (the p0 docstring says same-season, but implementation uses all h). Weights were selected historically, not tailored to tonight. | `models/v2/nba/v3_features.py:24` |
| Minutes / starter / role trend | PRESENT | Last3/5/10/25 minutes, min_std10, starter rate and shrinkage; no current coach-reported minute cap. | `models/v2/nba/features.py:93` |
| Lineup / teammate injuries / redistributed usage | MISSING | Daily pipeline constructs explicit OUT features, but selected ordinary v3_glm uses the clean columns excluding sensitive availability features. No active kept vacated artifact exists (PRA artifact research-only). News opportunity scanner is a separate paper book-anchor strategy, not this daily mean. | `models/v2/market/v3_runner.py:113` |
| Opponent defense vs position/stat | PRESENT | Prior25 position G/F/C allowed per possession shrunk with500 possessions. Crude positions and no individual matchup assignment. | `models/v2/nba/features.py:106` |
| Pace / game total | WEAK | Historical team/opponent possession pace features live; current sportsbook total not a mean feature. | `models/v2/nba/features.py:90` |
| Implied team total / spread / blowout benching | WEAK | Current cached spread/total annotates and gates some lists/combos; numeric minutes adjustment disabled. No implied-total daily mean feature. | `engine/blowout.py:11` |
| Rest / back-to-back / travel | PRESENT | Rest/B2B plus travel_km/east_zones/three_in_four in selected feature set; city defaults and missing codes remain. nba_situ notes are context-only. | `models/v2/nba/v3_features.py:15` |
| Home/away split | WEAK | Home indicator enters model; no player-specific shrunken home/road production split. | `models/v2/nba/features.py:87` |
| NHL goalie / PP units | MISSING | Not applicable to NBA; no hockey feature is represented by a basketball analogue. | `models/v2/nba/features.py:12` |
| Weather | MISSING | No weather input; indoor sport normally not material. | `models/v2/nba/features.py:75` |
| Line movement / closing line / CLV | WEAK | CLV tracked after decision; exact-strike PMF is used now. Movement is not a projection input. | `models/pick_tracking.py:16` |
| Small sample / shrinkage | PRESENT | Per-minute150/100 pseudo-minutes, pooled position-role priors, cold-start roster flag and list abstention. Predictive uncertainty explicitly unvalidated. | `models/v2/nba/v3_features.py:27` |
| New team / trade context | WEAK | History keyed by player, carries prior-team rate/minutes across trades. Current roster chooses team/opponent; no new-team reset or adaptation interaction. | `models/v2/nba/features.py:80` |
| Own exact-line hit history | MISSING | PMF answers exact line; no empirical last3/5/10 exact-line history term. W43 broad posterior rejected; not a reason to promote it. | `models/v2/runtime.py:87` |
| Own injury / availability | WEAK | ESPN status snapshot; OUT zeroed and gate blocks injury statuses. Questionable participation/minute risk not explicitly modelled in mean. Tail uses generic historical availability where available. | `models/v2/nba/predict_daily.py:123` |
| Minutes caps / return from injury | MISSING | Historical rest and absence proxy, no explicit current restriction or return ramp. | `models/v2/nba/features.py:92` |
| Foul trouble / rotations / OT | WEAK | Unconditional residual distribution absorbs historical variation; no explicit foul-risk, overtime probability or coach rotation mixture. | `models/v2/market/p0.py:108` |

## NHL

| Input | Status | Actual live behavior / gap | Evidence |
|---|---|---|---|
| Recent form last3/5/10 vs season | PRESENT | All last3/5/10/20 stat and TOI averages, EWMs, season means, and shrunk rate×TOI h3/7/14 enter current selected v3_glm. Mantha last5 scoring is not absent. | `models/v2/nhl/core.py:38` |
| TOI / role trends | WEAK | Split ES/PP/SH EWMA drives rate×TOI chain; missing complete_stats silently becomes zero for all three modes even with positive box total TOI. A6 isolates this defect. | `models/v2/nhl/v3_features.py:40` |
| Lineup / teammate injuries / usage redistribution | MISSING | No kept NHL vacated artifact. Roster selection is conditional on participation, not confirmed active lines; injury gate may remove known OUTs, does not redistribute teammates usage. | `models/v2/nhl/predict_daily.py:54` |
| Opponent defense vs position/stat | WEAK | Opponent rolling shots/goals allowed and save rate are included; no opponent-vs-forward/defense scoring split, penalty-kill matchup or line matching. | `models/v2/nhl/core.py:49` |
| Pace / game total | WEAK | Rolling shots/goals proxy pace. No current game-total input in the selected model. nhl_situ/R2 has richer research-only context. | `models/v2/nhl/core.py:53` |
| Implied team total / spread / game script | MISSING | No live team scoring total or moneyline strength context in the points projection. NBA-only blowout helper returns empty NHL risk. | `engine/blowout.py:55` |
| Rest / back-to-back / travel | PRESENT | Team and opponent rest/B2B plus arena distance/east zones live; not a validated fatigue adjustment per player. | `models/v2/nhl/v3_features.py:29` |
| Home/away splits | WEAK | Home indicator, no individual venue-specific scoring split. Rink bias lives in research-only nhl_situ/R2. | `models/v2/nhl/core.py:36` |
| Starting goalie / backup goalie | MISSING | predict_daily calls state.make(goalie=None). Current artifact columns also exclude goalie_prior_sv/goalie_known. Team save rate is a proxy, not confirmation. | `models/v2/nhl/predict_daily.py:49` |
| PP1 vs PP2 / PP TOI | WEAK | PP role is prior-history inferred rank, not confirmed current unit. Absent PP TOI becomes0 and cannot prove no power-play role. | `models/v2/nhl/v3_features.py:17` |
| Weather | MISSING | Not applicable indoors. | `models/v2/nhl/core.py:34` |
| Line movement / closing line / CLV | WEAK | Exact-line pricing/CLV captured, movement not a points mean feature. Dabble line_shift has LIVE_VALIDATED=False. | `engine/line_shift.py:14` |
| Small sample / shrinkage | PRESENT | 100 pseudo-minutes position pooling and same-season shrunk10 counts. No validated predictive uncertainty; cold-start handling weaker than NBA. | `models/v2/nhl/v3_features.py:23` |
| New team / trade context | WEAK | Player ID histories carry across teams/seasons. Season mean filters season, not team. PP peers use latest team, not actual current linemates. Mantha prior PIT production carries into NJD. | `models/v2/nhl/core.py:35` |
| Own exact-line hit history | MISSING | No empirical zero-point frequency term/gate in live ranking. Existing recent points counts differ from games-with-any-point. | `models/v2/nhl/core.py:46` |
| Own injury / scratch | WEAK | Shared injury status and explicit confirmed lineup gate in strict combos; roster in daily prediction is not confirmed active participation. Ranked unders allow unknown lineup. | `unders_list.py:127` |
| Linemates / deployment / matchup | MISSING | No confirmed linemate or on-ice scoring partnership feature. Historical PP peer rank is not a line-combination model. | `models/v2/nhl/v3_features.py:16` |
| Empty-net / overtime / goalie pull | MISSING | Historical outcomes absorb these events; no explicit live EN/OT or pull-risk term. nhl_situ team_features computes pull_secs/en_gf only in research. | `models/nhl_situ/features.py:75` |

## NFL

| Input | Status | Actual live behavior / gap | Evidence |
|---|---|---|---|
| Recent form last3/5/10 vs season | WEAK | Selected means use last3/8 and EWMA shares, opportunity/rate chains. No literal L5/L10 season weighting for every stat; new-team spell bounded365d. | `models/v2/nfl/core.py:53` |
| Snap share / targets / role trend | WEAK | Prior snap3/8 EWMA and route proxy=dropbacks×snap share; no actual routes. Missing snap stats filled0. | `models/v2/nfl/core.py:31` |
| Lineup / teammate injury usage redistribution | MISSING | ACT weekly roster does not establish game-day active. No kept NFL vacated artifact; current QB/OL/receiver absences not applied to other players means. | `models/v2/nfl/predict_daily.py:55` |
| Opponent defense vs position/stat | WEAK | Selected *_no_dvp drops raw opponent target/yards and role DVP, but opponent_pass_epa remains. No current CB/coverage assignment. | `models/v2/nfl/v3_features.py:35` |
| Pace / game total | WEAK | Historical attempts/passrate/dropbacks enter means. Selected no_dvp bundles omit total_line/implied_total as well as DVP fields; merely computing them in core does not make them live. | `models/v2/nfl/core.py:58` |
| Implied team total / spread / blowout | MISSING | Core constructs imputed total44/spread0 and implied total, but selected artifact cols omit these. No live football blowout-risk adjustment. | `models/v2/nfl/core.py:57` |
| Rest / B2B / travel | WEAK | Rest days selected. No travel/time-zone/short-week interaction; B2B not a literal football schedule concept. | `models/v2/nfl/core.py:55` |
| Home/away splits | WEAK | Home indicator only, not player-specific shrinkage. | `models/v2/nfl/core.py:50` |
| NHL goalie / PP units | MISSING | Not applicable. | `models/v2/nfl/core.py:19` |
| Weather / roof / wind | WEAK | Roof selected but wind/temp are averages of prior games, NOT the target stadium forecast. Wind may be relevant to both Less and More. | `models/v2/nfl/core.py:67` |
| Line movement / closing line / CLV | WEAK | Tracked after event; not an independent prop mean feature. Future schedule lines can be missing and imputed before excluded by selected cols. | `models/pick_tracking.py:16` |
| Small sample / shrinkage | PRESENT | Same-team minimum3 games, target/catch/yards shrinkage. Excludes new-team first3 rather than reliably projecting them. | `models/v2/nfl/core.py:49` |
| New team / trades | WEAK | Contiguous same-team history resets on trade; no predictions until3 same-team games. QB fallback in v1 can carry cross-team attempt history. | `models/v2/nfl/core.py:46` |
| Own exact-line hit history | MISSING | No generic exact-line hit-rate input. v1 targets6 classifier counts prior>=6 only for that one market. | `models/nfl.py:53` |
| Own injury / participation | WEAK | Weekly ACT roster plus shared injury gate; NFL daily payload has no per-player current injury status. Missing feed can prevent strict soft admission. | `models/v2/nfl/predict_daily.py:29` |
| QB change / OL / red-zone / matchup | MISSING | No explicit target-game starter-QB change, offensive line health, pass blocker matchup or TD/red-zone deployment term. Rich nfl_factors research is not selected daily prop scoring. | `models/v2/nfl/v3_features.py:8` |
| Injury snap cap / return / benching / OT | MISSING | No explicit cap or participation mixture; distributions reflect historical residuals. | `models/v2/nfl/predict_daily.py:55` |

## CFB

| Input | Status | Actual live behavior / gap | Evidence |
|---|---|---|---|
| Recent form last3/5/10 vs season | MISSING | No active CFB prop model/list path. Outside-model CFB research is not live scoring. No same-standard calibration evidence or active CFB event rows in master.db. | `models/v2/runtime.py:7`; `outside_models/espn.py:11` |
| Snap share / targets / role trend | MISSING | No active CFB prop model/list path. Outside-model CFB research is not live scoring. No same-standard calibration evidence or active CFB event rows in master.db. | `models/v2/runtime.py:7`; `outside_models/espn.py:11` |
| Lineup / teammate injury usage redistribution | MISSING | No active CFB prop model/list path. Outside-model CFB research is not live scoring. No same-standard calibration evidence or active CFB event rows in master.db. | `models/v2/runtime.py:7`; `outside_models/espn.py:11` |
| Opponent defense vs position/stat | MISSING | No active CFB prop model/list path. Outside-model CFB research is not live scoring. No same-standard calibration evidence or active CFB event rows in master.db. | `models/v2/runtime.py:7`; `outside_models/espn.py:11` |
| Pace / game total | MISSING | No active CFB prop model/list path. Outside-model CFB research is not live scoring. No same-standard calibration evidence or active CFB event rows in master.db. | `models/v2/runtime.py:7`; `outside_models/espn.py:11` |
| Implied team total / spread / blowout | MISSING | No active CFB prop model/list path. Outside-model CFB research is not live scoring. No same-standard calibration evidence or active CFB event rows in master.db. | `models/v2/runtime.py:7`; `outside_models/espn.py:11` |
| Rest / B2B / travel | MISSING | No active CFB prop model/list path. Outside-model CFB research is not live scoring. No same-standard calibration evidence or active CFB event rows in master.db. | `models/v2/runtime.py:7`; `outside_models/espn.py:11` |
| Home/away splits | MISSING | No active CFB prop model/list path. Outside-model CFB research is not live scoring. No same-standard calibration evidence or active CFB event rows in master.db. | `models/v2/runtime.py:7`; `outside_models/espn.py:11` |
| NHL goalie / PP units | MISSING | No active CFB prop model/list path. Outside-model CFB research is not live scoring. No same-standard calibration evidence or active CFB event rows in master.db. | `models/v2/runtime.py:7`; `outside_models/espn.py:11` |
| Weather / roof / wind | MISSING | No active CFB prop model/list path. Outside-model CFB research is not live scoring. No same-standard calibration evidence or active CFB event rows in master.db. | `models/v2/runtime.py:7`; `outside_models/espn.py:11` |
| Line movement / closing line / CLV | MISSING | No active CFB prop model/list path. Outside-model CFB research is not live scoring. No same-standard calibration evidence or active CFB event rows in master.db. | `models/v2/runtime.py:7`; `outside_models/espn.py:11` |
| Small sample / shrinkage | MISSING | No active CFB prop model/list path. Outside-model CFB research is not live scoring. No same-standard calibration evidence or active CFB event rows in master.db. | `models/v2/runtime.py:7`; `outside_models/espn.py:11` |
| New team / trades | MISSING | No active CFB prop model/list path. Outside-model CFB research is not live scoring. No same-standard calibration evidence or active CFB event rows in master.db. | `models/v2/runtime.py:7`; `outside_models/espn.py:11` |
| Own exact-line hit history | MISSING | No active CFB prop model/list path. Outside-model CFB research is not live scoring. No same-standard calibration evidence or active CFB event rows in master.db. | `models/v2/runtime.py:7`; `outside_models/espn.py:11` |
| Own injury / participation | MISSING | No active CFB prop model/list path. Outside-model CFB research is not live scoring. No same-standard calibration evidence or active CFB event rows in master.db. | `models/v2/runtime.py:7`; `outside_models/espn.py:11` |
| QB change / OL / red-zone / matchup | MISSING | No active CFB prop model/list path. Outside-model CFB research is not live scoring. No same-standard calibration evidence or active CFB event rows in master.db. | `models/v2/runtime.py:7`; `outside_models/espn.py:11` |
| Injury snap cap / return / benching / OT | MISSING | No active CFB prop model/list path. Outside-model CFB research is not live scoring. No same-standard calibration evidence or active CFB event rows in master.db. | `models/v2/runtime.py:7`; `outside_models/espn.py:11` |

## Prop More/Less

| Input | Status | Actual live behavior / gap | Evidence |
|---|---|---|---|
| More and Less exact-side distribution | PRESENT | Saved PMF/quantiles evaluated at exact strike; integer pushes separate in top_lists. Registry UI fallback uses 1-P(over), which includes integer push in Under: semantic divergence. Half .5 has no push. | `models/v2/runtime.py:87` |
| Actual live list route | PRESENT | daily_top50.per_sport -> top_lists.build -> model_prob -> v2 daily PMF -> tail_runtime.adjust -> rank hit_prob; all100 includes games, props50 Dabble. Original v1 files are fallback/UI/forecast capture, not authoritative all100 props. | `top_lists.py:407` |
| Recent form / role gate | WEAK | Inherited daily distribution has history, but no universal recent-line-hit sanity check or missing-exposure fail-closed rule across More/Less routes. | `top_lists.py:250` |
| Lineup / teammate news | WEAK | Injury gate blocks explicit statuses; strict combo participation gates differ from ranked unders (unknown allowed). Separate news_opp paper strategy cannot be credited as model-wide redistribution. | `engine/news_opp.py:19` |
| Opponent / pace / totals / implied scoring | WEAK | Inherited only if selected artifact uses it; book comparison is not equivalent to independent model feature. NHL total/team total missing, NFL selected removes line fields. | `top_lists.py:274` |
| Rest / home / travel | WEAK | Daily mean inherits sport-specific coverage; blanket NBA B2B gates are selection policy. No uniform football/hockey fatigue model. | `engine/parlay_rules.py:30` |
| NHL goalie / PP evidence | WEAK | Confirmed IN participation distinct from goalie confirmation/PP unit. Neither current goalie nor actual PP1 is supplied to points scorer. | `engine/parlay_rules.py:72` |
| Weather | MISSING | No target-game weather adjustment in generic More/Less pipeline. NFL past weather is not forecast. | `models/v2/nfl/core.py:69` |
| Calibration / equal sport standard | WEAK | all100 uses tail maps; unders ranks cal_blend; picks uses registry market-safety blend. NHL points has no fitted tail map (proxy fallback), NFL no fitted league map falls raw. Historical studies use inconsistent 1000/2000/3000 resamples/date clusters; not evidence of this standing 5000 game-paired standard. | `engine/tail_runtime.py:37` |
| Selection qualification / Best-N | WEAK | Official Less board requires prior qualified market; current builder report() qualification reads full graded history, not an as-of-date training API. Paper slips have separate earlier-date qualification. Bespoke slip path in prohibited active directory uninspected. | `unders_list.py:50` |
| Line movement / CLV / changed Dabble strike | WEAK | CLV tracking live; line_shift repricer report-only with LIVE_VALIDATED=False. Exact strike mismatch handling is not independent movement signal. | `engine/line_shift.py:14` |
| Small sample / trade / new team | WEAK | NBA observed history metadata implemented; other leagues unknown. Player-name roster matching/date fallback can carry yesterday distribution without exact event/team freshness assertion. | `models/history_metadata.py:36` |
| Own exact-line history | MISSING | No universal empirical line hit-rate or frequency-vs-model check; W43 rejected broad posterior, so missing is an unvalidated hypothesis rather than instruction to hard-code form. | `top_lists.py:250` |
| Own injury / DNP vs loss / cap | WEAK | OUT filtered; strict soft gate needs fresh same-PT-date feed. Generic DNP multiplier differs from conditional-on-participation PMF and is not a current minute cap. | `engine/injury_gate.py:68` |
| Venue payout / strike / dependency | WEAK | Venue exact pricing and payout table exist; paper ticket standard payout verification and one-game cap matter. Marginal calibration cannot validate a joint ticket. | `engine/dabble_less_slips.py:104` |
| Starting lineups / foul trouble / EN / OT | MISSING | No universal causal model for these risks; distributional historical variation is not explicit situational evidence. | `models/v2/market/p0.py:7` |
| Stale daily projection / team-event consistency | WEAK | model_prob tries slate date then previous date without bounding generated age or requiring player team/event match to target row. Tail probability transformations cannot repair stale deployment. | `top_lists.py:256` |

## Inventory at audit time

UTC 2026-10-30T23:27:10.637290+00:00. All SQLite reads explicitly mode=ro. Captured contracts count unique player/market/side/line/event scheduled after audit time and before Oct31 PT midnight; stale quotes and failed gates may be included.

| Sport | Pregame captured contracts | Games | Players | Latest payload players | Payload |
|---|---:|---:|---:|---:|---|
| nba | 1879 | 9 | 354 | 348 | data/predictions/nba_2026-10-30.json |
| nhl | 79 | 1 | 44 | 133 | data/predictions/nhl_2026-10-30.json |
| nfl | 0 | 0 | 0 | 25 | data/predictions/nfl_2026-10-29.json |
| cfb | 0 | 0 | 0 | 0 | None |

## Same calibration standard

No feature is promoted because it sounds like table stakes. Every sport needs strictly earlier PT-date fitting, retained incumbent provenance, paired whole-game bootstrap>=4000 draws for both proper scores, affected-cohort decile reliability/ECE, and nonworsening Best-N for a selector. This wave applies5000 draws to NHL; NBA/NFL/CFB have code audits only, so before/after calibration is unmeasured, not asserted equal. CFB has no live cohort. Full NHL before/after deciles are in A_SUMMARY.md and the JSON metrics.

Current NHL split fallback is a concrete implementation defect but remains unpromoted: marginal proper-score CIs are promising after excluding copied market probabilities, but Best-N falls; a general daily-builder patch affects More, other points lines and SOG beyond this tested cohort. Logging/research evidence is completed without altering existing lists, bets, or the active slip workspace.
