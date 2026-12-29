# Preregistered tests for OPEN playbook claims (v1, frozen Nov 24 2026 ~9:30 PM PT, before any of these tests were run)

Scope: every OPEN claim in [PLAYBOOK.md](PLAYBOOK.md). Executed by Codex lane `playbook_claims` (see research/codex_buckwild_2026-11-17/NEXT_FOCUS.md) and by the specialist lanes named below. Paper only; no orders.

## Common rules (apply to every test unless the test says otherwise)
- **Both directions.** Every test is two-sided; a significant result in the opposite direction moves the claim to REFUTED and spawns the mirror claim as a new OPEN claim.
- **Chronological splits.** Discovery / validation / sealed holdout by PT game date. Data already used to motivate a claim (cited in PLAYBOOK.md) is *exposed*: it may be discovery, never validation or holdout.
- **Unit = game.** Game-clustered standard errors / block bootstrap (2,000+ draws). Report n legs AND n games.
- **Costs.** Taker: real ask + ceil(0.07·P·(1−P)) per contract, plus a +1¢ stress. Maker: Kalshi's current maker fee schedule (verify from the public fee page; record the value used).
- **Multiplicity.** Family = all tests run in one lane round; BY q≤0.10 with the actual count m reported. Untestable tests count as p=1.
- **Status update rule.** CONFIRMED needs: pass on validation AND sealed holdout, same sign, family-corrected. REFUTED needs: holdout CI excludes the claimed effect (or the opposite sign passes). Otherwise stays OPEN with the new n recorded. Never change thresholds after seeing data; new thresholds = new prereg ID (T-Cx.y-v2).
- **Feature spec.** Each test names the model feature/rule it would become; promotion into the live pipeline also requires the gate in [MODEL_INTEGRATION.md](MODEL_INTEGRATION.md).
- **Write results** into round REPORT.md, then update the claim's Status line in PLAYBOOK.md, claims.json and MODEL_INTEGRATION.md (under `flock research/playbook/.lock`).

---

### T-C1.3 Efficiency scales with repetition
- H: across Kalshi series (sport × market type, props and game lines), |mean(hit − mid)| decreases with markets-per-week (and with series age in weeks). Mirror: no relation or positive.
- Data: all settled pregame Kalshi ladder snapshots (decision snapshot 15–480 min pre-tip), Oct 21 → latest; mid at decision.
- Metric: weighted regression of series-level |residual| (game-clustered) on log(markets/week); also signed residual of YES side.
- Splits: estimate on Oct 21–Nov 23 (exposed, discovery); validate on Nov 24–Dec 14; holdout Dec 15–Jan 4.
- Pass: slope < 0, p<0.05 (cluster bootstrap) in validation and holdout.
- Feature: `series_maturity` (log markets/week, weeks live) as a prior-width input in the market-anchored blend; low-maturity series get more model weight.

### T-C1.4 Favorite–longshot on NBA game-line alt rungs
- = frozen forward watch `research/grok_work/nba_edge_2026-11-24/shadow_gameline_no.py` (games from Nov 25; last snapshot 15–480 min pre-tip; YES ask 80–97¢; buy NO at real no_ask + fee).
- Pass: ≥30 fresh games, ROI>0, one-sided game-cluster p<0.05, then the standard OOS promotion rule. Also report YES-side hit − ask (two-sided) for the claim itself.
- Feature: `rung_depth_flb` = YES ask band × sport/market-type bias term in the blend.

### T-C1.6 Maker at/below mid beats adverse selection
- = lane `nba_maker` protocol (resting bids at mid, mid−1¢, mid−2¢, bid+1¢; placed T−6h/−2h/−60m/−15m; conservative fill = price traded strictly through; queue haircut). Both YES and NO.
- Metric: per filled contract, hit − fill price − maker fee; adverse selection = hit(filled) − hit(unfilled) vs mid at placement.
- Pass: validation and holdout edge per fill > 0 with game-cluster 90% LCB > 0 and ≥30 games with fills.
- Feature/rule: `execution_mode = maker_at_mid` for legs passing the blend; a pipeline rule, not a probability feature.

### T-C1.8 Spread width vs mid informativeness
- H: |hit − mid| calibration error (binned ECE) rises with quoted spread width. Mirror: falls or flat.
- Data: NBA/NFL/NHL prop decision snapshots; spread terciles within sport.
- Metric: ECE and Brier of mid per spread tercile; difference top − bottom tercile with cluster CI.
- Splits: discovery ≤ Nov 23 (exposed); validation Nov 24–Dec 14; holdout Dec 15–Jan 4.
- Feature: `spread_width` interaction with model gap in the blend (model weight allowed to rise with spread).

### T-C2.5 Model as a leading indicator of price drift
- H: (logit model − logit mid at T−6h) predicts (mid at T−15m − mid at T−6h) with slope > 0. Mirror: slope ≤ 0.
- Data: fresh NBA prop days from Nov 25 (not the 3 exposed dates in HYPOTHESIS_LEDGER).
- Metric: OLS slope with game-cluster CI; also mean move in ¢ for gap ≥0.10 vs half-spread.
- Pass: slope CI excludes 0 in validation (Nov 25–Dec 8) and holdout (Dec 9–22).
- Feature/rule: `early_gap_signal` drives maker order placement timing (with T-C1.6), never taker entries.

### T-C3.2 NHL low-count under clustering
- H: within-game pairwise correlation of NHL points-under (NOT 1+/2+) outcomes > within-game correlation of NBA prop pairs. Mirror: ≤.
- Data: graded paper-trial legs (NBA, NHL), Nov 6 → latest; pair all same-game legs.
- Metric: tetrachoric / phi rho per sport-stat with game-block bootstrap CI; difference NHL-under − NBA.
- Splits: discovery ≤ Nov 23 (exposed); validation Nov 24–Dec 14; holdout Dec 15–Jan 4.
- Feature: `pair_rho[sport, stat, side]` in the joint-probability engine (replaces independence for those pairs).

### T-C3.4 Same-game high-probability joint hits
- H: for legs with ask ≥0.75, same-game k-leg (k=2,3,4) joint hit − Π(ask) > cross-game joint hit − Π(ask). Mirror: <.
- Data: val/holdout legs not used in MASS baseline sims (Nov 24 →); draws matched on Π(ask) decile.
- Metric: difference with game-block bootstrap CI; per k; BY across k=2,3,4.
- Feature: `same_game_bonus[k]` in the joint engine — only if RFQ combo quotes price same-game near independence (check with captured combo quotes).

### T-C3.6 NFL game alts 75%+ underpriced
- = ALT-LADDER forward shadow rule (cal ≥0.75, beats ask + fee + 1¢), NFL game rungs from Nov 26.
- Pass: ≥20 games, ROI>0, Bonferroni p<0.0083, Brier beats ask (existing alt_ladder promotion test).
- Feature: promote the `nfl|game` cell in data/engine/alt_ladder_v1.json `promoted`.

### T-C4.5b Blaine's full NFL ML history vs prices
- H: across all his unique ML sides (27/48 to date), wins − Σ(ask at entry) ≠ 0.
- Data: read-only Kalshi fills + pregame quotes nearest entry (blaine_nfl_ml_2026-11-24 pullers).
- Metric: Poisson-binomial two-sided p; flat-$1 ROI at ask + fee.
- (Not an OPEN chapter claim; strengthens C4.5's generality. Descriptive only.)

### T-C4.6 Cash-out vs hold
- = lane `nba_cashout` prereg: at each mid-slate observation of an open parlay with ≥1 leg settled, compare executable exit bid (after fee) vs eventual hold value; conditional joint fair value from mids of remaining legs.
- Metric: mean(sale − hold) per decision with decision-cluster CI; two-sided.
- Pass to CONFIRMED (as stated, "EV-neutral minus spread"): CI contains 0 and mean ≈ −(exit spread) within CI over ≥30 decisions / ≥15 slates; REFUTED if sale−hold significantly ≠ −spread.
- Feature/rule: `exit_policy` (hold / sell when bid ≥ conditional fair + fee).

### T-C4.7 Media picks carry unpriced info at receipt
- = research/firecrawl_sources/PREREG_FIRECRAWL.md families F1 (picks) with our receipt timestamp ≥30 min pre-tip; follow AND fade.
- Metric: hit − mid at receipt; ROI at ask + fee.
- Pass: validation + holdout per that prereg (BY across its families).
- Feature: `media_pick_follow` / `media_pick_fade` as signed blend inputs.

### T-C4.9 Trend decay
- H: for each catalogued historical trend (from research/historical_trends/), ROI(2021+) < ROI(≤2016). Mirror: ≥.
- Data: nflverse game_lines.db 2006–2025 (NFL), plus whatever NBA/NHL/CFB/CBB history the trends job collects; trend rules frozen from their published wording BEFORE computing ROI.
- Metric: per-trend ROI by era at posted price; sign test + paired Wilcoxon across trends of (recent − old); report how many trends hold / faded / flipped.
- Pass (claim CONFIRMED): recent − old < 0 with p<0.05 across ≥15 trends.
- Feature: none directly; result sets the prior that any "classic trend" input starts with weight 0 in the blend.

### T-C5.3 Late-released information (referees)
- H: NBA referee-crew tendencies (prior-season fouls/pace per game, frozen formula) predict FTA-heavy props / totals residual vs mid at capture, after the assignment is published. Mirror: no or negative.
- Data: forward NBA games from first capture of official assignments (receipt timestamp ≥30 min pre-tip); mids at receipt.
- Metric: hit − mid for totals over/under and points props by crew-tendency tercile; cluster by game.
- Splits: discovery first 3 weeks of capture; validation next 3; holdout next 3.
- Feature: `ref_crew_pace`, `ref_crew_fouls` in the totals / points blend.

### T-C5.4 Travel and workload
- = lane `nba_human` protocol (third+ road game, ≥2-zone east/west travel, road b2b into DEN/UT; minutes ≥108 over 3, ≤60 over 3, ≥40 last game; both sides).
- Pass: validation + holdout BY q≤0.10, ≥30 games per cell.
- Feature: `travel_load`, `workload_3g` in the minutes model.

### T-C5.5 Low-threes rungs overpriced
- H: Kalshi NBA "1+ threes" and "2+ threes" YES rungs hit < ask (mid) on held-out days. Mirror: ≥.
- Data: all NBA threes rungs at the decision snapshot, Nov 25 → (Nov 20 is exposed and excluded).
- Metric: hit − mid and hit − ask with game-cluster CI; NO-side ROI at ask + fee.
- Splits: validation Nov 25–Dec 8; holdout Dec 9–22.
- Feature: `threes_low_rung` bias term (sport/stat/rung) in the blend; live risk rule already drops threes rungs where model is 5+ pts below ask.

### T-C6.4 P5 NFL prop NO 15–60¢
- = R127 prereg `db2e401a` (receptions, rec/rush/pass yds, NO ask [15c,60c), Thanksgiving–Dec 21). Sealed until Dec 22 8:00 AM PT; gate ≥40 games and 90% LCB > 0.
- Feature: promote `nfl_prop_no_15_60` cell to LIVE in the builder.

### T-C7.3 Mid-relative residual mass search
- H: some mass-search cells have hit − mid ≠ 0 (forecasting skill independent of execution cost). Mirror: none.
- Data/procedure: identical to research/mass_search PREREG v1 (cells, splits, clustering, BH q=0.10, sealed holdout, bootstrap) but statistic = mean(hit − mid) per contract (two-sided) instead of taker ROI. Implemented as a separate script in the lane folder; never edits or restarts the mass_search daemon.
- Pass: BH pass on discovery + same-sign validation and holdout with cluster bootstrap CI excluding 0.
- Feature: each survivor becomes a `cell_mid_bias` term that only the maker execution path can use (|bias| < half-spread) or the taker path (|bias| > half-spread + fee).

### T-C-R229-SCHEMA — prospective shot-column disagreement
Freeze source-column definitions against a primary provider specification and native venue shot/void/correction rules before enrollment. On future NHL games only after that authentication and a separately timestamped operational enrollment prereg, capture final source labels and native contract outcomes plus pregame prediction and ask/size receipt. Require unique player, team, game and contract joins, explicit finality, correction cutoff and executable chronology. Two-sided paired endpoint: native-settlement disagreement rate using authenticated shots-on-goal column minus the competing column, clustered by physical game; either direction is possible. Report missingness and all exclusions. Run at least 200 eligible settled unique legs across at least 30 games and two separated forward blocks; game-cluster 95% CI and replication block must support the same direction before changing grading semantics. Treat this as integrity evidence only; subsequent model improvement or ROI must separately pass a preregistered, post-fee OOS promotion test with contemporaneous executable prices. Multiple hypotheses are BY-adjusted at q=0.10 within the prespecified schema-comparison family. If a provider definition, native settlement, enough final games or timestamps are unavailable, leave OPEN; no inference from grade matching alone. Paper only; protected pools excluded.

### T-C5.Q1–Q6 Quirky edges (research/quirky_edges/PREREG.md v1 b4042e65, v2 6c39dfcd)
- Q1: capture 1H/2H NBA totals pregame (books via Firecrawl / Kalshi if listed); model = team road/home half splits ± visitor flip habit; gate: flip term adds OOS log-loss/ROI vs half lines on >=200 games.
- Q2: arena-adjusted assist/block projections vs pregame Kalshi/Dabble prop mids; >=150 legs; 90% LCB of (hit − no-vig) > 0; window rule: 2026-27 forward only.
- Q6: NBA |spread|>=13 overs tracked on 2026-27 forward at closing totals; promote only if cumulative 2026-27 >= 53% on >=80 games and q<0.10 with PRIMARY.
- Q3/Q5 refuted; Q4 confirmed (no regime-lag bets).


### T-C8.1–C8.8 Book evolution / blind spots (research/book_evolution/PREREG.md v1 36143f86, v2 71d1c3eb)
- C8.5 (F1): capture Pinnacle guest ML/spread/total (last pregame) + Kalshi game-line bid/ask for NBA/NHL/NFL; ≥150 games; paired game-cluster log-loss CI; P3-style bets at ask+fee. Two-sided.
- C8.6 (F7): build preseason-only scoring-drift forecast (rule changes, preseason pace, roster turnover) per sport; bet week 1–2 totals; PRIMARY 2021–24 + OOS 2025 + current-season holdout; BH; kill if hit ≤52.4%.
- C8.7 (B18): NHL home ML when road team is on night 2 of a back-to-back; forward 2026-27 Kalshi NHL ML at ask+fee; ≥150 games; 90% LCB>0; add goalie-start control when timestamps exist.
- C8.1–C8.4, C8.8 confirmed; re-run E1/E2/P1 each new season (F4, F5, F11) and revise if they flip.

### T-R483-ROTATION — OPEN; prospective protocol required before enrollment
Original claim: state-specific Q4 starter usage may improve future player-workload and native prop forecasts in either direction, or may merely encode unstable roster/coach composition. Freeze player eligibility, verified prior Q4 state/coach/lineup and availability, training windows and unchanged benchmark before observation; separately evaluate two future chronological blocks, paired log loss/Brier and calibration, date/game clustered CIs, and family-wide BY including both signs. Economic comparison requires prequote model custody, exact native ask and displayed depth, rules and final settlement, taker fee and +1 cent stress; promotion requires at least 200 independent forward legs or at least 100 with positive one-sided 90% cost-adjusted lower bound, independent replication, and a calibrated joint at actual payout for tickets. The exposed team-level R483 replay is neither an enrolled cohort nor a venue-market test.

## T-C-MC6-CBB-RELATIVE-TRAVEL (OPEN; not enrolled)

One signed distance feature; verify campus and actual venue as-of inputs, independently custody baseline and challenger before native asks, then assess paired Brier and log loss on a fresh settled cohort under unchanged gates. [Protocol](../model_continuous/round_6/PREREG.md).

## T-C-MC7-SHARED-ROUTES (OPEN; not enrolled)

Test the two-sided prior same-play route overlap feature against an independently frozen baseline and fresh, settled exact-contract native prices, following the research sketch in [round 7](../model_continuous/round_7/PREREG.md). Authenticate complete play-level routes, pregame eligibility, contract rules and independent custody; freeze a complete operational protocol before enrollment. No claim of a joint economic edge without a real joint quote and unchanged gates.

## T-C-MC10-REST-CONCENTRATION (OPEN; not enrolled)

Test the signed sum-of-squared absent-player shot shares controlling for total absent share and count, with confirmed B2B official reasons and eligible teammate availability. Freeze a complete model, historical training and genuinely fresh later cohort, receipt and candidate rules before enrollment. Compare both native sides via paired Brier and log loss, date-cluster intervals, and family correction; require native depth, settlement, fees and slippage and unchanged promotion gates. Details and limitations: [round 10 protocol](../model_continuous/round_10/PREREG.md). No empirical result exists.


## T-C-MC12-GOALIE-REBOUND-SHOTS (OPEN; not enrolled)

Authenticate prior shot and rebound sequences, goalie identity, skater exposure and prequote starter confirmation. Seal an additive baseline, signed interaction, training data and a fresh cohort before enrollment; compare paired Brier and log loss on exact native SOG sides, with date clustering, family correction, fees and unchanged promotion gates. A failed fixed comparison falsifies this specific proposed advantage. [Sketch](../model_continuous/round_12/COACH_AS_BLAINE.md).

### T-MC13-TRANSITION — transition workload and opponent style
- Two-sided, price-free baseline and fixed interaction; verified possession classification and prequote lineups, player availability and source custody required. Seal model and fresh cohort first; compare native player-points asks and settlement with paired Brier and log loss, clustered uncertainty and unchanged promotion gates. Full feasibility protocol: `research/model_continuous/round_13/PREREG.md`. No predictive test has run.


### T-MC14-ROLE-REST — OPEN; prospective protocol required

Verify prior-game participation and reception timestamps, team identity and prequote role and availability. Seal a complete baseline, signed interaction, training split, and fresh cohort; compare paired Brier and log loss and exact native player-yard asks and settlements, with date/game clustering, multiplicity, fees and unchanged promotion gates. A suitably powered fixed interaction with no incremental gain falsifies the proposed advantage. No test has run. [Sketch](../model_continuous/round_14/PREREG.md).


### Model continuous round 21 — QB overtime dropbacks × recovery

**OPEN / BLOCKED:** validate prequote legal play counts, player identity, training forecasts and exact-side native quotes; fit the fixed additive and interaction specifications on earlier seasons, seal before an untouched holdout and compare Brier and log loss with exact asks under unchanged gates. No predictive test or OOS comparison was made. See [preregistration](../model_continuous/round_21/PREREG.md).


### C-MC23-TOTAL-DISAGREEMENT — open research lead

Compare a fixed signed interaction with an additive baseline on settled, held-out NHL player points-NO legs and real same-side asks after verifying synchronized game/team-total prices and comparable settlement rules. Cluster games and nights and keep existing promotion gates. This is a future test sketch only; no cohort is preregistered and no effect is measured. [Coach note](../model_continuous/round_23/COACH_AS_BLAINE.md).

### MC24-DISPLACEMENT — open research sketch, not a preregistered capture
Compare a fixed switch-on/off optimizer on untouched frozen candidate pools, measuring the day-level cross-sport selection displacement and same-side Brier and log-loss changes against recorded asks and grades. Authenticate pools and chronology; assess date/game dependence. Define the population and decision thresholds before any future test. Exposed round 24 cannot validate the claim. No prospective capture is registered here.

### MC25-MARGINAL-DISAGREEMENT — open research sketch

On a genuinely untouched, settled cohort, fit an additive joint baseline and a prespecified signed model-versus-ask disagreement interaction using earlier data, control the stat pair and marginals, then compare held-out joint Brier and log loss with player/game/date dependence and repeated ladders accounted for. Score individual recorded model probabilities against exact-side native asks; actual joint quotes and fees are required for economic claims. No interaction has been fit or tested. [Coach note](../model_continuous/round_25/COACH_AS_BLAINE.md).

### MC26-METHOD-LINEAGE — OPEN; method provenance

Match immutable original candidates to saved grades by exact ticker, side, date and version; verify the join and completeness, then evaluate original recorded method strata against the same-side asks and binary outcomes. Leave unmatched or unlabeled rows unknown. A demonstrated independently verified method label within the grade export itself would refute the claim that the export alone is insufficient. No such join was tested in round 26. [Coach note](../model_continuous/round_26/COACH_AS_BLAINE.md).


### MC27-COMPONENT-LOGIC — OPEN; contract semantics and joint scores

Independently verify thresholds, time period, stat definitions, voids and settlement for same-player component and aggregate contracts; mechanically check implied impossible outcomes. On a fresh settled cohort compare a fixed constraint-aware forecast with an unconstrained joint baseline using clustered proper scores. Require actual joint quotes and fees for economics. No predictive or market test has run. [Coach note](../model_continuous/round_27/COACH_AS_BLAINE.md).

### T-R519-SIGNED-MINUTES — OPEN test sketch, no prospective data enrolled

Freeze a separate detailed protocol before collecting/scoring: pregame-custodied official active lists, coach identity and previous player substitution intervals binned by signed live lead/deficit and time remaining, with minutes/availability and signed-state main effects in both models. Train on 2022–24, developmental evaluation 2024–26, independent subsequent forward season after a separately frozen cutoff; current held-out records remain sealed until then. Compare both signs and 10+/20+ exact player points, baseline versus interaction paired log loss/Brier and calibration, date and game clusters, report repeated-player/team dependence and two-sided multiplicity across thresholds and sides. The economic test requires independent prequote probability/feature custody, simultaneous exact native YES/NO ask/depth, official settlement, taker fees, +1¢ stress, and the >=200 or >=100 with positive one-sided 90% lower-bound forward gate. Falsify the asserted incremental predictive or economic benefit if the fixed gates fail; no production promotion from historical replay alone.

### T-R565-REPLACEMENT-POSITION — OPEN test sketch

Before observing a new cohort, preregister exact official pregame active lineups, replacement rebound-position role and absent teammate's prior shot volume; compare an additive baseline with the signed interaction for 3+/5+ rebounds, train on earlier seasons and separately evaluate chronological seasons and a genuinely fresh post-freeze cohort. Assess both signs, LL/Brier and calibration with game/date clusters, repeated-player dependence and multiplicity across floors and sides. Economics require exact native same-side timestamped asks and positive depth after prequote forecast custody, compatible binary settlement, rounded fees, +1¢ stress and the ≥200 or ≥100 with positive one-sided 90% lower-bound forward gate. Falsify predictive or economic advantage if its fixed gate fails. No effect is established by R565.

### Round 734 proposed future test — lineup-confirmed continuity [OURS]

Status: OPEN; design proposal, not a frozen cohort or a claim of execution. Before enrollment, freeze previous-ten top-five minute-rank overlap, separately timestamped confirmed current lineup, bench scoring share and their interaction; specify discovery, validation and sealed forward dates. Model both directions with main effects and appropriate team-strength, rest and matchup controls; cluster by game/date, compare exact-sided native sized asks with 0.07*p*(1-p) taker fee rounded per contract and +1¢ stress; correct the complete tested family with BY and require positive lower confidence bound and independent forward replication before promotion. R734's already-exposed seasons are development only.

### Round 736 proposed future test — compatible player-floor basket versus team ceiling

Before any outcomes or enrollment, specify only contracts with identical event, full-game/OT rules and compatible participation/void treatment, capture timestamped depth and both market sides, freeze forecasts and exact inequality, and evaluate both directions on a new fully settled cohort with date/game clustering, fees, +1¢ stress and global multiplicity control. A mathematical contradiction is not executable unless both legs' available asks and size overlap in time and settlement rules are authenticated. This is a proposal, not an enrolled preregistration or an edge.

### T-R743-STOPPAGE-STYLE — OPEN proposed test, not enrolled

Before viewing a fresh cohort, freeze eligible games, historical-only per-team free-throw stoppage rates and opponent pregame perimeter-attempt shares, controls for possession pace, roster availability, team form and main effects, interaction treatment and date boundaries. Compare paired baseline/challenger log loss and Brier in both directions, assess game/date clustering and repeated-team dependence, and correct the entire candidate family with BY. Independently custodied prequote forecasts must match exact native sides, sized asks, settlement rules and final grades; charge taker fees and +1¢ stress. Require independent replication and the standing n≥200 or n≥100 with positive one-sided 90% lower bound on net cost-adjusted returns before promotion. Falsify the proposed gain if its preregistered predictive or economic gates fail. No prospective cohort is yet enrolled.

### Round 174 — threshold-limit-preserving marginal calibration (proposed, not preregistered)
Fit constrained and uniform transforms on earlier independent games; seal both before later games. Authenticate same-player simultaneous marginal forecasts, contract settlement compatibility, joint outcomes and native combo asks, then compare joint Brier/log loss and cost-adjusted ask performance with clustered uncertainty. No sign is presumed; not a current test or a promotion. See `research/model_continuous/round_174/`.

### Model continuous round 176 — conditional contribution within a component interval (proposed, not enrolled)

On strictly earlier independent games fit a fixed conditional probability of PRA<m given k≤component<m, then freeze before a sealed later cohort. Authenticate pregame information, matching stat/void rules, simultaneous component and PRA forecasts and native sized joint asks. Compare capped and conditional joint proper scores and fee-adjusted economics with game/date clustering and multiplicity controls. No prospective test or edge is claimed. [Report](../model_continuous/round_176/REPORT.md).

### Model continuous round 177 — remaining PRA allowance (OPEN test sketch)

Fit a prespecified mapping from remaining PRA allowance to the distribution of the other components on independent earlier games. Before a separate prospective cohort, freeze the rules, exact contracts and predictions, authenticate synchronized sized combo asks and settlement compatibility, and compare the mapping with the pooled conditional model using joint Brier/log loss, fees, game/date clustering and multiplicity controls. This is not an enrolled cohort. [Report](../model_continuous/round_177/REPORT.md).

- OPEN, round 178: Test intermediate-rung component mass against uniform within-interval allocation on fresh, independently timed compatible forecasts and outcomes; estimate dependence on prior games, compare actual sized joint asks after fees, and cluster by game and date. No result or promotion is claimed.

### Model continuous round 186 — conference familiarity × home-crowd variability (OPEN, proposed)
Freeze the interaction and main effects using game-date authenticated conference membership and prior-only attendance on earlier games. Evaluate a separate sealed cohort against the simpler model and timestamped native sized asks with fees and game/date clustering. This is a test sketch, not an enrolled cohort.

### Round 190 — exposure-adjusted returning matchup contests (OPEN)
Estimate a fixed signed coefficient for prior direct blocks between returning opponents per their shared-court opposing shot opportunity, with authenticated stints and prequote availability. Compare with continuity-only controls on an independently frozen later cohort against native sized asks and fees, with game/date clustering. Round 190's sparse raw-block proxy is exposed and does not test the normalized claim.

### Round 191 — Prior post-block shooter adaptation (OPEN, proposed)

Authenticate earlier ordered shot locations and shared-court stints, plus prequote availability; fit a fixed signed post-block adaptation interaction with main effects on earlier games. Evaluate a separately frozen later cohort against its simpler comparator and exact-side native sized asks, including fees and game/date clustering. This is a test sketch, not an enrolled cohort.

### Round 192 — scoring-run lineup response × opposing bench shooting (OPEN, proposed)

Test a fixed interaction against its additive control using authenticated earlier stints and scoring-run sequences, earlier opponent bench shooting, and prequote availability. Require a separately frozen future cohort with exact-side sized native asks, fees, game/date clustering and independent replication. No cohort is enrolled and no edge is claimed.

### Model continuous round 203 — kicker accuracy × forecast wind (OPEN, proposed)

Authenticate prior individual kicks and weather, prequote forecast wind and kicker/coach identity. Fit fixed main effects and their interaction only on earlier games, and compare against timed, sized exact-side native team-total asks and settlements on a separately frozen future cohort, after fees and with game/date clustering and multiplicity control. No cohort is enrolled; round 203 does not test this claim.

### Round 275 — Timeout response × accumulated travel burden (OPEN, untested)

A coach's prior timeout response to opponent scoring runs may interact with pregame accumulated team travel burden to predict late-game pace and total tails beyond additive effects; either direction is possible. Authenticate earlier timeout sequences, stints, travel and prequote availability; fit fixed interaction and main effects on earlier games and score a separately frozen cohort against additive controls and timed sized native asks after fees, clustering by game and date. No cohort is enrolled and round 275 provides no evidence for this claim. `research/model_continuous/round_275/COACH_AS_BLAINE.md`.

### Round 277 — Foul-to-give use × after-timeout inbound design (OPEN, untested)

A coach's earlier foul-to-give use before a final possession may interact with the opponent's earlier after-timeout inbound scoring design in predicting final-possession points and tight-game total tails; either direction is possible. Authenticate earlier foul context, game clock, possession, coaching tenure and play identity, fit fixed interaction and main effects on earlier games, and score a separately frozen cohort against additive controls and timed sized exact-side asks after fees with game/date clustering. No cohort is enrolled; round 277 supplies no evidence. `research/model_continuous/round_277/COACH_AS_BLAINE.md`.

### Round 283 — First-down clock stoppage × defensive timeout use (OPEN, untested)

An offense's no-huddle response after a clock-stopping first down may interact with the opponent's prior defensive timeout use when predicting passing-volume tails. Authenticate ordered plays and stoppages, timeout timing, coach tenure and prequote information; train the interaction and main effects on earlier games, then score a separately frozen later exact-side passing-prop cohort against timed, sized native asks with fees, game/date clustering and independent replication. No cohort is enrolled, and round 283 supplies no evidence for this claim.

### Round 314 — Quote disappearance × scheduled injury announcement (OPEN, untested)

Authenticate announcement timestamps, full sequenced book updates and cancellations, prequote model issuance, exact-side timed asks and game starts. Fit price-move and announcement main effects and their interaction on earlier games; score a separately frozen multi-date cohort after fees with game/date clustering and multiplicity control. The direction is unknown; round 314 did not measure this mechanism. See `research/model_continuous/round_314/COACH_AS_BLAINE.md`.

### Round 317 — Post-substitution quick-shot exposure × opponent response (OPEN, untested)

Authenticate substitutions, lineups, possessions, opportunity denominators, coach continuity and prequote availability. Fit both main effects and their interaction only on earlier games; score a separately frozen later multi-date cohort against timed, sized exact-side Kalshi asks after fees, with game/date clustering and multiplicity correction. Round 317 provides no test of this mechanism. See `research/model_continuous/round_317/COACH_AS_BLAINE.md`.

### Round 320 — Defensive-rebound outlet delay × backcourt pressure (OPEN, untested)
Authenticate possession, outlet and pressure events, game state, lineup and coach continuity, opportunity denominators and prequote custody. Fit main effects and interaction on earlier games and score a separately frozen later cohort against timed sized exact-side Kalshi asks after fees, using game/date clustering and multiplicity correction. No cohort is enrolled and round 320 supplies no evidence for this claim.

### Round 330 — Coach's challenge lineup response × opponent post-review scoring (OPEN, untested)
Authenticate review outcome and game state, possession, lineups, coach continuity and prequote custody. Fit main effects and interaction on earlier games, then compare a separately frozen later cohort against additive controls and timed, sized exact-side Kalshi asks after fees, using game/date clustering and multiplicity correction. No cohort is enrolled; this is an untested idea, not a preregistered prospective capture or evidence of an edge.

### Round 331 — Review interruption length × free-throw routine (OPEN, untested)
A player's earlier free-throw performance following unusually long video-review stoppages may interact with their prior performance after ordinary dead-ball stoppages, affecting player scoring tails; either sign is possible, and selection into reviewed fouls can confound the association. Authenticate wall-clock review duration, shooter identity, review and foul context, lineup and prequote custody. Fit main effects and interaction on earlier games, then score a separately frozen later cohort against timed, sized exact-side asks after fees with game/date clustering and multiplicity correction. Round 331 provides no evidence for this claim. `research/model_continuous/round_331/COACH_AS_BLAINE.md`.

### Round 332 — Defensive timeout before free throws × shooter routine (OPEN, untested)
Authenticate timeout ownership, timing relative to the free-throw sequence, shooter, foul and game context, coach continuity and prequote custody. Fit main effects and their interaction on earlier games; score a separately frozen future cohort against timed, sized exact-side asks after fees, with game/date clustering and multiplicity control. Selection by game state and foul type is a competing explanation. No cohort is enrolled; round 332 supplies no evidence for this claim. See `research/model_continuous/round_332/COACH_AS_BLAINE.md`.

### Round 333 — Free-throw substitution × missed-final-attempt rebound (OPEN, untested)
Authenticate ordered substitutions and final attempts, possession, lineups, coaching continuity and prequote custody. Fit both main effects and their interaction on earlier games; evaluate a separately frozen future cohort versus timed, sized exact-side Kalshi asks after fees with game/date clustering and multiplicity control. No cohort is enrolled; round 333 supplies no evidence.

### Round 336 — Inbound-screen switching × screener targeting (OPEN, untested)
A defense’s earlier tendency to switch after an inbound screen may interact with its opponent’s earlier rate of targeting the screener in forecasting scoring tails. Authenticate assignments, lineups, inbound location, screen and subsequent action, coach continuity and prequote custody; fit main effects and interaction on earlier games and evaluate a separately frozen later cohort against timed sized exact-side asks after fees, with game/date clustering and multiplicity control. Either sign is possible; game-state and personnel selection can confound the association. Round 336 provides no evidence for this idea. `research/model_continuous/round_336/COACH_AS_BLAINE.md`.

Round 337 OPEN claim — same-price post-depletion recovery × midpoint movement; test complete sequenced quote/trade events and prequote forecasts, fit earlier main effects and interaction, score a separately frozen later exact-side sized-ask cohort after fees, game/date clustering and multiplicity correction. No cohort enrolled. See `research/model_continuous/round_337/COACH_AS_BLAINE.md`.

### Round 339 — Adjacent-rung depth disagreement × threshold spacing (OPEN, untested)
Authenticate synchronized sequenced books, contract rules and prequote issuance. Fit main effects and interaction using earlier games only, then score a separately frozen future multi-date cohort against timed, sized exact-side asks after fees, with game/date clustering and multiplicity control. No cohort is enrolled and round 339 did not test this claim. See `research/model_continuous/round_339/COACH_AS_BLAINE.md`.


### Round 340 — Defensive-three-seconds lineup response × technical shooter selection (OPEN, untested)

A team’s prior lineup response to defensive-three-seconds whistles may interact with its opponent’s prior technical free-throw shooter selection when forecasting player scoring tails. Either sign is possible; selection by game state and personnel can confound it. Authenticate whistle, lineup, shooter, roster and coaching continuity and prequote custody; fit both main effects and interaction on earlier games and evaluate a separately frozen future cohort against timed, sized exact-side Kalshi asks after fees, with game/date clustering and multiplicity correction. Round 340 provides no evidence; `research/model_continuous/round_340/COACH_AS_BLAINE.md`.

### Round 366 — Skater changes after disallowed goals × opponent response (OPEN, untested)

After an NHL goal is disallowed, a team's historical skater changes before the ensuing faceoff may interact with the opponent's prior response to that stoppage, in either direction. Faceoff location, review reason, game state, fatigue and selection can confound it, and markets may already price it. Authenticate review outcomes, player changes, faceoff location, possessions and prequote histories; fit main effects and interaction only on earlier games and evaluate a separately frozen later cohort against timed, sized exact-side Kalshi asks after fees with game/date clustering and multiplicity control. No cohort was enrolled and round 366 did not test the hypothesis; `research/model_continuous/round_366/COACH_AS_BLAINE.md`.

### Round 370 — Goalie lost-stick defense × opponent attack (OPEN, untested)

An NHL team's prior defensive response when its goalie loses a stick may interact with the opponent's prior sustained zone pressure after that event, affecting scoring tails in either direction. Goalie skill, delayed penalties, skater fatigue and selection into pressure can confound it. Authenticate lost-stick interval, possession, lineups, recovery or stoppage, shooter opportunities and prequote history; fit earlier main effects and interaction, then score a separately frozen later multi-date cohort against timed, sized exact-side Kalshi asks after fees with game/date clustering and multiplicity control. No cohort or observation was enrolled; `research/model_continuous/round_370/COACH_AS_BLAINE.md`.


### Round 417 — Overtime load × opponent early scoring (OPEN; historical look invalid for inference)
A team's recent overtime exposure may interact with its opponent's prior early-game scoring environment when forecasting college first-half totals, in either direction. Overtime selection, team strength and the market may explain the association. Round 417's 45 reused sides overlap an already repeatedly examined market family and are not evidence. For any later independent test, authenticate period counts and availability, fix main effects and the interaction before games, and compare timed exact-side Kalshi asks after fees with game/date uncertainty and multiplicity control. Do not reuse the Exp 54 archive. See `research/model_continuous/round_417/REPORT.md`.

### Round 421 — Overtime × short-rest rotation concentration (OPEN; exposed test did not support improvement)
Prior overtime may interact with rotation concentration and a short turnaround in forecasting a team's next game, but the prior minutes proxy may fail and prices can already reflect the schedule. The fixed historical comparison and its descriptive limits are in [round 421](../model_continuous/round_421/REPORT.md); it did not demonstrate improvement. Before any promotion, require a new frozen prospective evaluation with authenticated prior-game inputs, actual timed exact-side Kalshi asks and settlement. Status remains OPEN.

### Round 423 — Short-rest rotation response and timeout adaptation (OPEN)
The short-rest bench-share interaction in [round 423](../model_continuous/round_423/REPORT.md) produced exposed historical results that do not establish improvement; it is not causal or Kalshi evidence. The separate timeout-lineup adaptation idea in [the coach note](../model_continuous/round_423/COACH_AS_BLAINE.md) is untested. A valid later test requires authenticated timeouts, possession and substitutions, prequote feature custody, a rule frozen before the games, and timed sized exact-side Kalshi asks and settlement, with clustered uncertainty and multiplicity control. Neither idea is promoted.

### Round 424 — Prior foul pressure and subsequent rotation (OPEN)

The exposed historical foul-pressure × bench-share response test in [round 424](../model_continuous/round_424/REPORT.md) does not establish improvement against an intercept or bookmaker close; it has no authenticated Kalshi comparison. The separate early-foul-protection × opponent foul-drawing claim is OPEN and untested. A later independent test requires authenticated event order, lineups and prequote custody, a frozen rule, timed sized exact-side Kalshi asks and settlement, fees, clustered uncertainty and multiplicity control. No cohort has been enrolled.

### Round 427 — Bench rotation and perimeter substitution (OPEN, untested)
The exposed prior bench-minute-share × bench-three-point-attempt-share diagnostic in [round 427](../model_continuous/round_427/REPORT.md) cannot demonstrate an edge. The separate quick-shot-after-substitution × opponent contest hypothesis is untested; require authenticated substitutions, lineups, shot and contest timing, prequote custody, a prospectively frozen rule, timed sized exact-side Kalshi asks, terminal settlement, fees, clustered uncertainty and multiplicity control. No cohort is enrolled.

### Round 430 — Venue change and short turnaround (OPEN; exposed proxy did not demonstrate improvement)
The study in [round 430](../model_continuous/round_430/REPORT.md) uses venue IDs and elapsed schedule time, not authenticated travel. Its historical exposed comparisons do not establish improvement or a real-Kalshi edge. The separate late-arrival × time-zone-crossing hypothesis is OPEN and untested: authenticate actual arrival, body-clock mismatch, rosters and prequote custody; freeze the rule and evaluate a future cohort against timed, sized exact-side Kalshi asks and terminal settlements, with fees, game/date uncertainty and multiplicity control. No cohort is enrolled.

### Round 434 — Blowout starter workload and withdrawal timing (OPEN)

The exposed previous-blowout × starter-share home-win diagnostic is documented in [round 434](../model_continuous/round_434/REPORT.md); it does not measure intentional starter withdrawal or a real-Kalshi edge. The separate timing × opponent comeback idea in [the coach note](../model_continuous/round_434/COACH_AS_BLAINE.md) is untested. Authenticate scoring and substitution order, lineups, coaching continuity and prequote custody; fit earlier main effects and interaction and evaluate a separately frozen future cohort against timed, sized exact-side asks and terminal settlement after fees with clustered uncertainty and multiplicity control. No cohort has been enrolled.
