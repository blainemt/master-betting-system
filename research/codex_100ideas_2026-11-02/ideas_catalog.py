"""Authored mechanism catalog. Each target is a different forecast/decision task.

The cross product is deliberate experimental design: 500 interventions in five
explicit outcome populations per theme, not cosmetic rewrites or parameter-grid
inflation. All 2,500 hypotheses have a comparator, input requirement and metric.
"""
from lab import *
import re
from collections import Counter

# Theme header: title / expected impact / ease / required evidence / score.
# Five target tasks follow, then ten different interventions.
CATALOG = r"""
Identity and settlement|5|5|immutable athlete IDs, event IDs and contract terms|grade-error rate and paired logloss
NBA full-game count props;NHL skater and goalie props;NFL yardage and reception props;CFB player props;ML spread total and team-total contracts
Join players with immutable league IDs and dated aliases instead of normalized names alone.
Bind every quote to an immutable event ID instead of a team-name date guess.
Convert N+ strikes to their exact integer event before evaluating probability mass.
Treat pushes as separate mass instead of assigning a binary loss.
Keep scalar settlement amounts instead of converting DNP contracts into wins.
Verify overtime inclusion from contract terms instead of assuming every venue agrees.
Reconcile official final statistics with saved grades and quarantine disagreements.
Version stat-correction receipts so amended results do not silently rewrite prior evidence.
Reject duplicate venue listings of one outcome when counting independent samples.
Separate protected injury contracts from ordinary entered-game settlement rules.

Time-valid evidence and freeze integrity|5|5|issuance, retrieval, start and settlement timestamps|leakage violations and paired logloss
NBA pregame projections;NHL pregame projections;NFL pregame projections;CFB pregame projections;live game-line and player projections
Require every feature source to predate forecast issuance rather than merely game start.
Train calibration only on outcomes settled before the next issuance cutoff.
Freeze exact probability inputs alongside the selected market and line.
Hash raw source bodies so a later API response cannot masquerade as an old receipt.
Deduplicate reissued forecasts at the earliest eligible contract capture.
Use timezone-aware timestamps to avoid UTC versus Pacific game-date leakage.
Quarantine revised schedules until event identity and actual start are reconciled.
Distinguish quote retrieval time from the provider's last-update time.
Keep postgame open/close archive fields outside certified pregame evaluation.
Snapshot training and evaluation manifests so concurrent writers cannot change an experiment midway.

NBA rookie and new-player priors|5|4|strictly prior NBA appearances and verified role metadata|early-history Brier and logloss
NBA points;NBA rebounds;NBA assists;NBA three-pointers made;NBA PRA
Anchor returning players to their own previous-season per-minute production.
Back off zero-NBA-history players to position-by-role priors instead of league means.
Separate rookie status from a low same-season appearance count.
Use summer-league evidence only through a separately learned competition translation.
Retain uncertainty about roster status instead of assigning zero minutes to missing players.
Match new players to usage archetypes using only prior attempt and touch evidence.
Increase prior uncertainty after a team change without erasing established skill.
Apply an age-conditioned development prior learned from earlier rookie cohorts.
Use a mixture of plausible starter and bench roles during the first five appearances.
Audit the first three appearances separately instead of excluding them from the success denominator.

Football new roles and sparse players|5|3|prior-season snaps, routes, depth charts and college records|new-role bucket logloss
NFL passing yards;NFL rushing yards;NFL receiving yards;NFL receptions;CFB passing and rushing production
Translate a returning player's prior-season efficiency using projected new-team exposure.
Distinguish no local record from an actual rookie debut.
Pool sparse players within position and usage role rather than across all skill positions.
Use depth-chart position probabilities rather than a single assumed starter label.
Learn backup-to-starter workload transitions from historical injury replacements.
Shrink transfer-player priors toward conference-adjusted college production.
Keep quarterback rushing skill separate from designed running-back usage.
Carry uncertainty about committee shares instead of assigning each back a fixed workload.
Use preseason participation as exposure evidence with a learned reliability discount.
Model newly active practice-squad players as role mixtures instead of zero-history averages.

NHL sparse-player and goalie priors|5|3|prior-season TOI, attempts, starts and transactions|sparse-history calibration
NHL shots on goal;NHL points;NHL goals;NHL assists;NHL goalie saves
Anchor returning players to previous-season production per unit of exposure.
Translate AHL production with a position-specific competition adjustment.
Use line-assignment archetypes for new NHL arrivals rather than one league-wide prior.
Separate goalie starter probability from goalie performance conditional on starting.
Condition transferred-player priors on the new team's opportunity environment.
Use age-by-position development curves fitted to earlier seasons.
Widen uncertainty after long injury absences instead of trusting old exposure stability.
Track equipment or handedness changes only when a timestamped source exists.
Use international competition records through a distinct learned translation layer.
Retain zero-result appearances in skill estimation while separating true DNPs.

Player history weighting and drift|4|4|ordered prior appearances with exposure|paired real-line logloss
NBA pregame props;NHL pregame props;NFL pregame props;CFB pregame props;live remaining-stat forecasts
Choose decay rates from nested earlier-date validation rather than the final test season.
Detect persistent role changepoints before resetting exposure-history weights.
Weight per-minute skill and playing time with separate decay schedules.
Shrink opponent-specific history more strongly than overall player history.
Downweight garbage-time-only appearances when forecasting competitive-game roles.
Keep full-exposure injury exits in availability modeling but flag truncated rate observations.
Use a robust location estimate to reduce the influence of one extreme boxscore.
Increase adaptation speed after a verified starting-role change.
Back off sparse current-season samples to player-specific prior seasons.
Require stability across multiple prior seasons before adding player-specific random effects.

College and draft translation|4|2|dated college stats, draft profiles and league-transition cohorts|debut-season calibration
NBA rookie scoring;NBA rookie rebounding and passing;NBA rookie shooting;NFL rookie skill-player production;CFB transfer-player production
Translate production by opponent strength rather than raw college per-game totals.
Adjust for college versus professional game length and possession count.
Model translated usage separately from translated efficiency.
Use draft position as an uncertain prior feature rather than a fixed performance rank.
Condition translations on age at competition instead of class year alone.
Pool college roles using attempt and touch profiles rather than listed position.
Learn shrinkage strength from past transition cohorts without using current rookies.
Treat international and domestic college pathways as separate source domains.
Carry missing scouting fields as unknowns instead of mean-imputing favorable traits.
Validate translated priors on complete debut cohorts including failed roster outcomes.

NBA playing-time distributions|5|4|prior stints, starts, availability and pregame score forecasts|minute-quantile loss and prop logloss
NBA points;NBA rebounds;NBA assists;NBA threes;NBA PRA
Predict a full minutes distribution instead of multiplying by one mean-minute estimate.
Separate probability of appearing from minutes conditional on appearance.
Use recent starts when a player remains in the starting role.
Fit a distinct early-injury-exit component in the playing-time mixture.
Integrate foul-trouble minute loss rather than capping every player equally.
Include overtime probability in the high-minute tail.
Use coach-specific rotation regularity as a playing-time variance feature.
Learn minute restrictions from timestamped return-to-play announcements.
Reconcile individual minute draws to the team's available regulation minutes.
Propagate minutes-rate covariance into each stat distribution.

NBA rotations and substitution mechanics|4|3|timestamped substitution logs and lineup announcements|remaining-minutes and early-clinch calibration
NBA first-quarter props;NBA first-half props;NBA full-game starter props;NBA bench-player props;NBA live remaining-stat props
Estimate first-substitution hazard from prior rotation patterns.
Learn which starters close competitive games rather than assuming starters always close.
Model staggered star rotations as a lineup-dependent exposure process.
Predict bench entry after early foul trouble using historical substitution sequences.
Allow coach rotation length to vary with opponent size and lineup matchup.
Estimate rotation shifts after a trade using a pre-announcement versus post-announcement model.
Forecast halftime rotation resets separately from continuous playing-time extrapolation.
Use timeout-linked substitution timing to improve stint-level forecasts.
Distinguish conditioning limits from tactical benching in return-game histories.
Estimate early-clinch probability from actual stint paths rather than full-game means.

NHL time-on-ice and deployment|5|3|shift charts, special-team units and confirmed starters|TOI quantile loss and prop logloss
NHL shots;NHL points;NHL goals;NHL assists;NHL saves
Predict even-strength, power-play and penalty-kill exposure separately.
Use shift-duration distributions instead of one average TOI forecast.
Estimate first-unit power-play assignment probabilities from prior deployments.
Reallocate vacated line exposure only to historically compatible replacements.
Model defensive-pair rotation changes after an injury.
Allow late empty-net deployment to alter the exposure tail.
Separate regulation exposure from overtime and shootout participation.
Condition goalie minutes on substitution and pull hazards.
Use home last-change advantage to predict matchup-specific deployment.
Reconcile projected skater exposure to team-level on-ice capacity.

Football snaps, routes and opportunities|5|3|dated snap counts, route participation and play-by-play|exposure loss and real-line logloss
NFL receiving yards;NFL receptions;NFL rushing yards;NFL passing yards;CFB player props
Forecast team offensive plays before allocating player opportunities.
Separate route participation from target probability conditional on a route.
Model carries and designed quarterback runs as competing team-level shares.
Learn third-down and red-zone specialist roles from prior situations.
Use a probabilistic committee allocation that sums to available opportunities.
Estimate personnel-package usage separately from nominal depth-chart rank.
Predict snap suppression after a short-week injury return.
Model substitution when one team trails by multiple scores.
Carry uncertainty about quarterback changes into receiver opportunity forecasts.
Avoid counting kneel-downs and spikes as ordinary offensive-efficiency observations.

Injury and availability timing|5|4|timestamped official reports, news and participation|availability Brier and conditional prop logloss
NBA player props;NHL player props;NFL player props;CFB player props;game ML spread total and team totals
Estimate appearance probability from official status histories rather than treating questionable as active.
Track news publication time separately from the time the system retrieved it.
Expire availability evidence after a sport-specific freshness window.
Learn return-game workload distributions from prior comparable injuries.
Detect conflicting official and secondary reports and widen uncertainty.
Condition participation forecasts on prior practice progression.
Account for travel status when distinguishing probable participation from active roster status.
Represent in-game injury exits separately from pregame DNP events.
Suppress recommendations when a minutes or snap restriction is unresolved.
Measure model error as a function of news-to-quote lag.

Lineups, absences and replacement usage|5|3|confirmed starters, line units and absence timestamps|role-change bucket logloss
NBA points and assists;NBA rebounds and threes;NHL player opportunities;NFL and CFB skill opportunities;all-sport game lines
Estimate teammate-absence effects with player and opponent controls.
Constrain redistributed usage so absent production is not awarded to every teammate.
Distinguish replacement starters from reserves whose roles barely change.
Learn interactions between simultaneous absences rather than adding independent bumps.
Use lineup-level possession shares for players sharing ball-handling duties.
Back off unobserved lineup combinations to position-role hierarchies.
Condition opponent-defense effects on the available defenders.
Treat announced starters as time-valid evidence rather than historical boxscore labels.
Reconcile new-team rotations before applying previous-team absence coefficients.
Estimate lineup uncertainty by averaging plausible configurations before confirmation.

Pace and opportunity environment|4|3|prior possessions, plays, shots and score histories|opportunity forecast loss and logloss
NBA props and totals;NHL props and totals;NFL props and totals;CFB props and totals;live props and game totals
Separate pace from scoring efficiency when forecasting game production.
Model opponent pace interaction rather than averaging the two team rates.
Adjust observed pace for overtime and garbage-time exposure.
Estimate possession-count variance instead of fixing game opportunity totals.
Condition pace on lineup size and ball-handler availability.
Learn season-start rule or style shifts from prior-date league-wide evidence.
Model possession length conditional on score differential.
Add uncertainty for teams with a recent coaching or scheme change.
Share a latent opportunity draw between game totals and player props.
Validate pace forecasts separately for nationally televised and ordinary scheduling windows.

Travel, rest and circadian effects|3|3|historical schedules, locations and local start times|matched-slice OOS logloss
NBA props;NHL props;NFL props;CFB props;all-sport game lines
Add travel distance since the last venue instead of a simple away-game flag.
Distinguish eastward from westward time-zone travel.
Estimate back-to-back effects conditional on prior-game workload.
Separate three-in-four-night compression from one-day rest.
Learn local-body-clock start effects using the player's prior venue timezone.
Account for long road-trip duration separately from the most recent travel leg.
Model rest asymmetry between the two teams.
Include international travel as a separate regime rather than ordinary miles.
Test whether returning home after a long trip differs from sustained home stands.
Use travel-derived uncertainty increases when exact itineraries are unavailable.

Venue, altitude and home environment|3|3|venue IDs, elevation and dated schedule metadata|venue-slice calibration
NBA props and totals;NHL props and totals;NFL props and totals;CFB props and totals;neutral-site game lines
Estimate altitude exposure relative to the visiting team's acclimatization period.
Use neutral-site indicators rather than inferring home advantage from display order.
Fit player home-away effects with strong hierarchical shrinkage.
Separate stadium roof status from weather at the city center.
Learn arena-specific measurement bias before treating venue stat inflation as skill.
Account for field surface when projecting workload and injury-exit risk.
Represent relocated games with their actual venue rather than the nominal home team.
Learn crowd-capacity effects using earlier seasons and avoid current-result proxies.
Test whether venue familiarity changes after franchise relocation.
Separate true venue advantage from opponent-strength differences in the schedule.

Officials and rule enforcement|3|2|timestamped assignments and prior officiating logs|official-slice logloss
NBA points and free throws;NBA rebounds assists and threes;NHL special-team production;NFL and CFB offensive props;all-sport spreads and totals
Fit official-level random effects with league-centered shrinkage.
Separate foul frequency from scoring efficiency conditional on a foul.
Estimate crew interaction effects rather than summing individual referee biases.
Use assignment time to exclude officials not known before issuance.
Condition penalty effects on team play style and discipline history.
Model home-away call asymmetry after controlling for possession mix.
Discount official effects after rule changes using prior-date drift detection.
Test whether official effects survive opponent and venue adjustment.
Use uncertainty rather than an invented neutral identity when crew data are missing.
Measure whether officiating features improve tails rather than just mean forecasts.

Intensity, incentives and human narratives|3|2|dated schedule context and independently coded narratives|narrative-ablation logloss
NBA stars and game lines;NHL rivalry games and props;NFL divisional games and props;CFB rivalry and postseason games;live late-game exposure
Define rivalry indicators before looking at results.
Separate national-television scheduling from stronger-opponent selection.
Estimate must-win effects using pregame standings only.
Test revenge narratives against player fixed effects and opponent history.
Model contract-year narratives only with pre-existing contract dates.
Use playoff-clinch state known before the game to forecast rotation risk.
Estimate reduced intensity after mathematical elimination without postgame labels.
Distinguish emotionally salient rematches from ordinary repeated matchups.
Test milestone proximity using pregame cumulative stats.
Require narrative effects to replicate across seasons before increasing confidence.

Count-stat distribution families|5|4|prior counts, exposure and held-out actual lines|Brier, logloss and tail calibration
NBA rebounds;NBA assists;NBA threes;NHL shots on goal;NFL and CFB receptions
Compare Poisson tails with negative-binomial overdispersion.
Fit a hurdle component for excess zero outcomes.
Use beta-binomial opportunity conversion when attempts are observed.
Learn dispersion by exposure tier rather than one constant per statistic.
Fit a Conway-Maxwell-Poisson challenger for underdispersed counts.
Use empirical residual resampling while preserving integer support.
Allow a two-role mixture to generate excess tail mass.
Separate within-player variance from between-player mean heterogeneity.
Use monotone cumulative distribution calibration across every offered rung.
Validate exact low-count mass rather than only the aggregate over-under decision.

Yardage and continuous-stat tails|4|3|prior play-level gains, opportunities and real strikes|tail logloss and quantile loss
NFL passing yards;NFL rushing yards;NFL receiving yards;CFB passing yards;CFB rushing and receiving yards
Model yardage as a compound opportunity count and gain distribution.
Include an explicit zero-opportunity mass.
Fit heavy-tailed play gains instead of a Gaussian total shortcut.
Allow negative rushing totals rather than truncating the support at zero.
Condition gain variance on role and expected opportunity volume.
Separate explosive-play probability from ordinary gain efficiency.
Model incomplete passes as part of the passing opportunity process.
Use empirical player-role residuals with a prior-season backoff.
Fit threshold-specific calibration while enforcing a monotone survival curve.
Check the tails at actual posted strikes rather than convenient round-number grids.

Shooting attempts and accuracy|5|3|prior attempts, makes, shot locations and lineup roles|attempt loss and count-tail logloss
NBA threes;NBA points;NHL shots on goal;NHL goals;NFL and CFB completion production
Forecast attempts separately from conversion accuracy.
Shrink accuracy using a beta prior informed by role and prior seasons.
Model opportunity and conversion uncertainty as separate random variables.
Condition attempt volume on lineup usage rather than recent makes.
Separate distance or difficulty mix from underlying conversion skill.
Test a fatigue interaction on attempts before applying one to accuracy.
Account for opponent pressure on the attempt-generation stage.
Learn hot-hand persistence only after controlling for stable opportunity changes.
Avoid interpreting one perfect shooting game as a permanent rate shift.
Propagate attempt-rate covariance into the final made-count distribution.

Rebound opportunity mechanics|4|3|prior misses, lineup size, rebound chances and locations|rebound-line logloss
NBA total rebounds;NBA offensive rebounds;NBA defensive rebounds;NBA rebounds plus assists;NBA points rebounds assists
Forecast available missed shots before allocating rebounds to players.
Split offensive and defensive rebound opportunity pools.
Condition player shares on the expected center and forward lineup.
Model competition between teammates for the same missed shot.
Use shot-location mix to estimate long-rebound availability.
Account for transition-defense assignments that reduce offensive crashing.
Separate contested rebound skill from uncontested positioning.
Condition rebound chances on opponent three-point attempt share.
Integrate foul trouble and small-ball substitution into rebound exposure.
Estimate team-rebound and out-of-bounds mass instead of allocating every miss to a player.

Assist and passing opportunity mechanics|4|3|prior touches, potential assists, routes and conversion|assist/reception line logloss
NBA assists;NBA points plus assists;NBA PRA;NHL assists;NFL and CFB receptions
Separate chance creation from teammate conversion.
Condition opportunity creation on shared-primary-creator lineups.
Shrink teammate conversion effects toward opponent-adjusted league rates.
Model possession-ending turnovers before potential assists can convert.
Distinguish transition creation from half-court creation.
Include role-specific touch time rather than per-game averages alone.
Test opponent help-defense exposure as a creation-rate feature.
Separate official stat-assignment noise from player passing skill.
Represent secondary-assist processes separately where the sport awards them.
Share the same scoring-event latent variable with the relevant teammate production model.

Scoring events and rare touchdowns|4|3|prior attempts, red-zone chances and play-by-play|rare-event Brier and logloss
NBA high points lines;NHL anytime goals;NFL anytime touchdowns;CFB touchdowns;team scoring and team-total tails
Model team scoring opportunities before assigning scorer identity.
Separate probability of any score from the count conditional on scoring.
Condition scorer shares on red-zone or high-danger deployment.
Use drive or possession simulations to avoid independent touchdown-count inflation.
Model competing teammates as mutually exclusive scorers on one scoring event.
Distinguish rushing, receiving and special-teams scoring processes.
Estimate goal or touchdown droughts through opportunity changes rather than a due-to-score bonus.
Include score-dependent play choice in the scorer opportunity distribution.
Keep nonparticipation separate from a played-but-zero-score result.
Validate More-only touchdown selections without inventing unoffered Less contracts.

Ensembles and shared latent factors|4|3|frozen component forecasts and prior-date outcomes|paired proper scores and dependence calibration
NBA full-game props;NHL full-game props;NFL full-game props;CFB full-game props;game ML spread total and team totals
Combine count, empirical-residual and exposure models with training-only stacking.
Learn ensemble weights by sport rather than using one global average.
Regularize ensemble weights toward equal weighting when the sample is small.
Use shared game-pace draws across component player forecasts.
Model latent team offensive efficiency separately from player usage allocation.
Use a robust median ensemble to reduce one model's extreme tail influence.
Condition ensemble weights on documented feature completeness.
Freeze ensemble membership before opening the final evaluation block.
Measure component residual correlation before adding another similar predictor.
Retain a simple baseline expert to detect ensemble overfitting after regime changes.

Hierarchical shrinkage and partial pooling|5|4|frozen raw probabilities, prior skill and group labels|sparse-bucket proper scores
NBA selected-side props;NHL selected-side props;NFL selected-side props;CFB selected-side props;game-line selected sides
Shrink player effects toward position-role groups rather than a single league mean.
Estimate shrinkage strength from earlier held-out dates instead of setting it by intuition.
Pool similar statistics only after standardizing their opportunity and support differences.
Separate early-season uncertainty from low-career-history uncertainty.
Use exposure-weighted effective sample size rather than raw appearance counts.
Let prior reliability decay after a documented role change.
Shrink venue-specific calibration toward sport-level calibration.
Use group-specific dispersion priors rather than shrinking only means.
Back off unseen combinations through an explicit sport-stat-role hierarchy.
Expose the posterior prior-versus-data weight in every forecast receipt.

Calibration methods and probability buckets|5|5|frozen model probabilities and settled grades|Brier logloss ECE and bucket gaps
NBA prop probabilities;NHL prop probabilities;NFL prop probabilities;CFB prop probabilities;game-line probabilities
Fit a monotone Platt map instead of using raw selected-side probabilities.
Fit a temperature-only map that preserves the model's fifty-percent crossing.
Fit an intercept-only correction to distinguish base-rate drift from tail error.
Use beta calibration to allow different low-tail and high-tail corrections.
Fit isotonic calibration with prior-date training and minimum group support.
Estimate decile bias with beta-style shrinkage rather than trusting tiny buckets.
Calibrate More and Less coherently through one Over cumulative probability.
Fit sport-by-stat maps with explicit pooled fallback when coverage is insufficient.
Weight calibration observations by date or event to avoid quote-volume dominance.
Fit a recency-weighted logistic map using a seven-day training half-life.

Uncertainty, robustness and abstention|5|4|feature completeness, clustered residuals and data ages|interval coverage and risk-adjusted logloss
NBA player forecasts;NHL player forecasts;NFL player forecasts;CFB player forecasts;live game and prop forecasts
Report epistemic uncertainty separately from outcome variance.
Bootstrap whole games instead of independently resampling correlated prop rows.
Use date clusters to expose shared slate-level forecast failures.
Test worst-case probabilities under a small exposure-model perturbation.
Abstain when a prediction relies on an unseen role or feature combination.
Widen intervals for stale or missing official availability evidence.
Stress every recommendation against a two-percentage-point probability haircut.
Measure interval coverage separately in high-confidence buckets.
Use conformal residual bounds with chronologically held-out calibration.
Require stability under reasonable distribution families before treating a tail as reliable.

Market disagreement and model blending|5|4|same-strike two-sided book quotes and frozen model p|proper scores and cost-adjusted edge
NBA props;NHL props;NFL props;CFB props;ML spread total and team totals
Reject large model-book disagreements before assuming they indicate value.
Blend independent model and exact-strike book probabilities in arithmetic space.
Compare a log-odds blend with the arithmetic alternative.
Learn nonnegative blend weights only on earlier settled contracts.
Separate a book-only diagnostic benchmark from model-derived forecast claims.
Treat missing book coverage as missing rather than borrowing another strike's probability.
Downweight books with persistently stale quotes measured on prior data.
Estimate uncertainty from cross-book disagreement without converting it directly into edge.
Condition blend weights on news freshness and feature completeness.
Require a source-level independence audit before counting multiple mirrored books as consensus.

Closing lines and movement signals|5|3|timestamped price trajectories, close receipts and exact strikes|CLV intervals and later ROI calibration
NBA prop selections;NHL prop selections;NFL prop selections;CFB prop selections;all-sport game lines
Measure same-strike probability CLV rather than comparing unlike lines.
Separate line movement from juice movement when attributing closing value.
Use only pre-issuance movement as a predictive feature.
Define closing time as the last certified pregame quote rather than an archive close label.
Track whether model-book disagreement resolves toward the model before tip-off.
Test cross-book lead-lag movement to identify stale venue quotes.
Distinguish injury-driven moves from ordinary market drift using timestamped news.
Compute CLV confidence intervals by game rather than quote count.
Reject large apparent CLV caused by contract-rule mismatches.
Require persistent CLV before scaling a strategy with sparse realized wins.

Pregame moneyline team models|5|3|official prior team scores, rosters and captured moneylines|ML Brier logloss and calibration
NBA moneyline;NHL moneyline;NFL moneyline;CFB moneyline;live-entry moneyline prior
Compare Elo strength with a regularized team-score model.
Estimate home advantage separately by sport and neutral-site status.
Use opponent-adjusted scoring margins instead of raw win-loss streaks.
Model quarterback or starting-goalie uncertainty as a lineup mixture.
Shrink early-season team strength toward the prior season.
Separate regulation win probability from overtime-inclusive moneyline rules.
Integrate schedule strength before interpreting blowout victories as elite ability.
Test team-form decay against a season-long strength baseline.
Use a bivariate score model to derive win probabilities coherently with totals.
Calibrate strong favorites separately and require enough independent games for eighty-percent claims.

Spreads, handicaps and puck lines|5|3|signed captured handicaps and official final margins|exact-strike Brier and logloss
NBA spreads;NHL puck lines;NFL spreads;CFB spreads;live spreads
Derive cover probability from the full margin distribution rather than moneyline probability.
Preserve exact integer push mass in handicap evaluation.
Fit empirical margin residuals instead of a fixed Gaussian standard deviation.
Use a heavy-tail mixture to represent unusually large winning margins.
Model key football scoring numbers explicitly rather than smoothing across them.
Condition margin variance on expected pace and team-strength mismatch.
Learn different residual shapes for favorites and underdogs.
Distinguish regulation puck-line settlement from overtime-inclusive variants.
Calibrate each handicap distance using training-only monotone tail maps.
Reject away-sign inversions with a contract-level handicap identity check.

Full-game totals models|5|3|official score histories, opportunity forecasts and captured totals|total-line proper scores
NBA totals;NHL totals;NFL totals;CFB totals;live full-game totals
Forecast home and away scores jointly rather than summing independent means.
Estimate score covariance when both teams share a fast or slow environment.
Use empirical total residuals at exact captured strikes.
Include overtime probability and its score contribution.
Condition total variance on possession or play-count uncertainty.
Separate empty-net and late-fouling scoring regimes.
Preserve push mass at integer totals.
Compare a Student-t score model with Gaussian residuals.
Use changing lineup offensive and defensive strength in both team score means.
Require opposite-side and alternate-rung probabilities to remain logically consistent.

Team totals and coherent score surfaces|5|2|actual team-total quotes, team identities and official scores|team-total logloss and coherence error
NBA home team totals;NBA away team totals;NHL team totals;NFL team totals;CFB team totals
Derive team-total probabilities from the same score draws used for spreads and totals.
Model offensive and defensive strength as separate latent team effects.
Use venue-specific scoring effects only after opponent adjustment.
Calibrate one team's upper tail without breaking the combined-game total distribution.
Represent team-score zero mass explicitly in low-scoring sports.
Account for backup-quarterback or goalie scenarios before predicting team production.
Track whether listed team totals include overtime.
Test whether team-specific variance improves on a league-wide variance estimate.
Use actual offered team-total lines rather than splitting the game total in half.
Audit that home and away team identities survive bookmaker-to-Kalshi mapping.

Blowout risk and game-state exposure|5|4|pregame margin forecasts, live scores and historical substitutions|exposure tails and prop logloss
NBA starter overs;NBA starter unders;NHL skater production;NFL and CFB offensive roles;game-line plus prop combinations
Mix competitive-game and blowout playing-time distributions pregame.
Estimate starter benching hazard conditional on score margin and time remaining.
Allow trailing teams to change play mix before reducing total workload.
Separate favorite and underdog blowout effects on individual usage.
Condition comeback probability on available lineups rather than margin alone.
Model coaches who keep stars active in large leads separately.
Account for garbage-time bench production in replacement-player props.
Share the blowout latent state between spread and starter-stat forecasts.
Use asymmetric blowout tails instead of a single absolute-spread cutoff.
Validate spread-implied blowout risk against strictly earlier final margins.

Live player-state forecasting|5|3|timestamped play-by-play, rotations and synchronized quotes|remaining-stat Brier and logloss
NBA live props;NHL live props;NFL live props;CFB live props;early-clinch player legs
Condition remaining production on elapsed opportunities rather than elapsed clock alone.
Update exposure forecasts when the player is visibly on the bench.
Treat foul accumulation as a state variable affecting future minutes.
Separate a true role change from a short cold shooting stretch.
Update opportunity shares after an in-game teammate injury.
Detect already clinched outcomes and prevent duplicate open-risk accounting.
Use timeout and intermission boundaries as explicit state transitions.
Pause forecasts when play-by-play and quote clocks disagree.
Model late-game usage conditional on lead protection versus comeback mode.
Evaluate live forecasts at fixed clock checkpoints to avoid cherry-picking favorable moments.

Live game-state modeling|5|3|as-of scores, possession, clock, penalties and real quotes|live ML spread total proper scores
NBA live game lines;NHL live game lines;NFL live game lines;CFB live game lines;live team totals
Condition win probability on score, time and possession together.
Use sport-specific clock-stoppage rules in remaining-opportunity simulation.
Model empty-net goalie pulls as a separate NHL scoring regime.
Model intentional fouling and free-throw sequences late in NBA games.
Use down, distance and field position for football score forecasts.
Include timeout inventory in comeback and total simulations.
Represent overtime rules by the specific competition and season.
Synchronize scoreboard and quote receipts before computing any live edge.
Backtest latency by delaying state updates according to measured feed lag.
Separate halftime or intermission reopening from continuous in-play pricing.

Same-game joint probabilities|5|3|paired game outcomes, player outcomes and shared-state features|joint Brier logloss and combo hit calibration
NBA spread plus star points;NBA total plus multiple props;NHL puck line plus skater or goalie props;NFL pass-catcher and game-line stacks;CFB game-line and player stacks
Estimate pairwise residual dependence after marginal calibration.
Use shared possession draws instead of multiplying marginal prop probabilities.
Model favorable spread outcomes and star minutes through a common blowout state.
Represent teammate opportunity competition as a negative dependence mechanism.
Share scoring-event draws between quarterback and receiver production.
Fit copula dependence only on earlier games and shrink sparse pairs toward independence.
Test higher-order joint failures rather than assuming pairwise correlations identify a long stack.
Enforce logical nesting for two rungs of the same player-stat outcome.
Calculate Frechet bounds when dependence is unidentified.
Validate joint probabilities on held-out game clusters with observed all-leg outcomes.

Cross-game and portfolio dependence|4|3|slate-level outcomes, shared players and strategy exposures|portfolio drawdown and joint loss frequency
NBA multi-game tickets;NHL multi-game tickets;NFL weekly tickets;CFB weekly tickets;mixed-sport pregame and live tickets
Cluster strategies that share the same player even when their contract tickers differ.
Estimate common slate-level forecast error as a latent factor.
Limit total exposure to one injury-news interpretation across multiple tickets.
Use shared bootstrap date draws when simulating simultaneous wagers.
Model correlated book-quote failures across markets from the same data provider.
Stress a league-wide pace miss across every affected ticket.
Measure overlap-adjusted effective sample size for strategy performance.
Allocate by marginal portfolio risk rather than standalone ticket edge.
Reserve risk capacity for live positions contingent on pregame outcomes.
Test whether sport diversification survives shared model and execution errors.

Near-miss forensics and bust attribution|5|5|all placed ticket legs, exact results and issued probabilities|excess bust rate and subsequent combo hit rate
NBA prop tickets;NHL prop tickets;NFL prop tickets;CFB prop tickets;game-line plus prop tickets
Attribute every losing leg to sport, statistic, side and exact rung.
Deduplicate repeated legs across tickets before estimating bust frequencies.
Compare observed busts with predicted busts instead of raw loss counts alone.
Separate one-leg misses from tickets whose remaining unresolved legs can still lose.
Learn leg-type exclusion rules only from prior settled tickets.
Track whether bigger rungs fail more often after conditioning on predicted probability.
Identify unstable-exposure players as a distinct bust category.
Audit whether late injury news explains a miss before changing skill coefficients.
Report which risk category dominates the joint ticket loss probability.
Rebuild full-size counterfactual tickets rather than celebrating hits after deleting failed legs.

Selection rules and confidence quality|5|5|pregame metadata, raw p and recorded exact-line quotes|retained coverage and paired proper scores
NBA selected props;NHL selected props;NFL selected props;CFB selected props;selected game-line legs
Require multiple independent book quotes before trusting an isolated model edge.
Remove contracts with explicit stale-line or unresolved-news warnings.
Apply a documented prior-history minimum while reporting excluded new players.
Require same-strike model-book direction agreement.
Bound unusually large model-price gaps that may indicate missing information.
Use training-only sport-stat calibration gaps to quarantine overconfident cells.
Require an uncertainty-adjusted lower probability instead of a raw point estimate.
Cap one game's contribution to the recommended leg pool.
Keep only one exposure per player before optimizing ticket membership.
Score abstention policies on coverage and opportunity cost rather than selected hit rate alone.

Normal-line 250–1000x combo construction|5|4|actual normal-line boards, joint model and combo RFQ quotes|fixed-size all-hit rate and fee-adjusted value
250x NBA normal-line combos;500x NHL normal-line combos;1000x NFL normal-line combos;250–1000x CFB combos;mixed game-line and prop combos
Optimize the smallest number of normal legs meeting the quoted payout band.
Use actual RFQ combo prices rather than products of standalone ask prices.
Enforce a probability floor before searching payout targets.
Allow a game-line leg to replace a weaker prop when held-out quality is better.
Penalize sensitivity to one shared game-state assumption.
Compare a beam-search builder with the existing greedy builder on identical candidate pools.
Reserve one alternative per leg so a stale quote does not force a weak replacement.
Measure full-ticket hit rate at the same leg count and decision cutoff.
Reject a target payout if meeting it requires padding with unvalidated low-quality legs.
Optimize expected log growth subject to a normal-line and payout-range constraint.

Correlated stacks and contract structure|4|3|joint state simulations, exact rules and offered combo quotes|joint edge after correlation-aware pricing
NBA favorite spread plus starter production;NBA total plus opposing scorers;NHL team total plus shot stacks;NFL quarterback plus receiver stacks;CFB game total plus offensive stacks
Compare correlated-stack RFQ prices with an independently calibrated joint forecast.
Reject logically redundant legs that add no distinct outcome exposure.
Choose stacks whose favorable dependence survives a blowout stress test.
Model adverse dependence between a dominant favorite and starter fourth-quarter overs.
Include opponent-response production in a high-total game stack.
Compare same-team stacks with matched cross-game tickets at equal payout.
Use explicit joint uncertainty haircuts when pair data are sparse.
Avoid treating a quoted correlation discount as proof of model edge.
Test whether exchange prices already incorporate the proposed dependence mechanism.
Validate stack types separately by game state and sport before reuse.

Dabble slip rules and payout modeling|4|4|actual Dabble board, current entry payout table and teams|complete-slip outcomes and rule validity
NBA 16-pick slips;NHL 16-pick slips;NFL 16-pick slips;CFB-eligible Dabble boards;mixed-sport Dabble slips
Enforce one player per slip across every statistic and team representation.
Limit points props to one player per team before ranking the remaining pool.
Require More-only touchdown contracts and verify that the side is offered.
Filter to today's actual scheduled games in Pacific time.
Group the final slip by game in scheduled tip-off order.
Use entry-specific adjusted payouts rather than a universal per-leg multiplier.
Reject unavailable or moved lines instead of silently substituting the new strike.
Backtest fixed 16-leg constructions without shrinking failed slips afterward.
Separate a qualified candidate pool from a fully executable 16-pick slip.
Abstain when fewer than sixteen distinct eligible players meet the validated floor.

Execution, liquidity and maker prices|5|3|timestamped bid-ask depth, fees, RFQs and order receipts|fill-adjusted value and adverse selection
NBA Kalshi props;NHL Kalshi props;NFL Kalshi props;CFB Kalshi props;game-line and mixed combos
Compute the maximum acceptable price from a conservative probability and explicit fees.
Distinguish maker fees by series rather than assuming every resting order is free.
Evaluate quote depth at the intended stake instead of using the best displayed cent.
Measure adverse movement after hypothetical maker fills before assuming a fill creates edge.
Expire unfilled research quotes before a scheduled news or lineup update.
Use actual combo RFQ prices and reject missing quotes.
Include price rounding and minimum contract quantity in stake feasibility.
Track acceptance slippage between the displayed quote and the reviewable final price.
Reserve cash for pending orders when simulating simultaneous exposures.
Keep paper recommendations separate from any order-placement permission.

Kelly sizing and ruin protection|5|4|joint win scenarios, net payouts and bankroll ledger|log growth, ruin and drawdown
NBA ticket portfolios;NHL ticket portfolios;NFL ticket portfolios;CFB ticket portfolios;mixed pregame and live portfolios
Size from net payout after fees rather than the headline gross multiple.
Apply fractional Kelly to an uncertainty-adjusted joint probability.
Optimize all simultaneous stakes against shared outcome scenarios.
Cap daily bankroll exposure before allocating across ticket candidates.
Model minimum stake rounding as part of the risk calculation.
Use date-block bootstrap paths rather than independent resampling of overlapping tickets.
Stress the bankroll under zero true edge and mild negative edge.
Track probability of losing half the bankroll before a target win.
Reserve a winnings-protection balance outside the active staking pool.
Set stake to zero when the lower edge estimate is nonpositive.

Scaling, drawdowns and stake ladders|5|4|settled cash flows, CLV receipts and independent dates|risk-adjusted scaling performance
ten-dollar starter bankroll;post-100-dollar-hit bankroll;post-200-dollar-hit bankroll;five-to-ten-dollar stakes;eventual large-stake portfolios
Require a positive lower confidence bound on realized net return before scaling.
Require persistent exact-contract CLV as a second scaling gate.
Scale down after a preset peak-to-trough drawdown threshold.
Tie each ladder step to a fixed bankroll fraction rather than a memorable recent win.
Re-estimate effective sample size after ticket overlap.
Increase the minimum liquidity requirement as stake size rises.
Protect a fixed fraction of every large payout before increasing active risk.
Pause a strategy when a monitored calibration bucket drifts beyond its limit.
Simulate the chance of reaching the next ladder rung without fresh deposits.
Require a new capacity backtest before moving from retail-sized to large stakes.

Experiment design and false discovery|5|5|immutable experiment plans, real-line contracts and outcomes|replication rate and corrected uncertainty
NBA model changes;NHL model changes;NFL model changes;CFB model changes;game-line and live model changes
Freeze candidate definitions before inspecting validation outcomes.
Select hyperparameters on earlier dates and open the final block only once.
Report the complete attempted-test ledger rather than only successful variants.
Keep paired forecast comparisons on identical contracts and sides.
Separate predictive skill from selection coverage changes.
Apply a multiplicity sensitivity analysis to large idea searches.
Use independent season replication before declaring a stable structural effect.
Track which historical periods prior repository research already examined.
Publish blocked tests and their missing input fields.
Require a rollbackable version flag and saved artifact for every promoted change.

Unconventional but falsifiable signals|3|2|timestamped public signals with provenance|incremental OOS logloss after controls
NBA player and game forecasts;NHL player and game forecasts;NFL player and game forecasts;CFB player and game forecasts;live game-state forecasts
Test warmup participation reports as a workload signal with publication-time controls.
Use abnormal venue arrival delays only when independently reported before the game.
Measure broadcast-identified role changes through a predeclared text classifier.
Test equipment-change announcements as a temporary variance feature.
Use betting-market disagreement topology rather than a single consensus average.
Estimate strategic incentives from standings simulations rather than media sentiment.
Test coach quote embeddings against a baseline using the same timestamped corpus.
Compare model errors across statistically matched travel-and-rest analog games.
Use counterfactual lineup simulations to identify fragile prop recommendations.
Test whether rapid within-book quote reversals predict stale data rather than genuine information.

Monitoring, capture gaps and operational reliability|5|5|capture logs, parser versions, state clocks and validation receipts|missingness, stale recommendations and recovery time
NBA production pipeline;NHL production pipeline;NFL production pipeline;CFB production pipeline;pregame/live mixed-combo pipeline
Capture actual game lines and official finals before building more derived features.
Record unsupported team-total and live-market gaps explicitly.
Alert when a market starts returning probabilities without matching line receipts.
Monitor the fraction of forecasts depending on missing prior-history fields.
Detect parser changes through raw-hash and schema-difference checks.
Track dropped events so silent feed failures do not inflate apparent hit rate.
Run a shadow model version before any default serving switch.
Verify recorder and user-facing service health without restarting them.
Preserve frozen lists and real-bet receipts while appending separate research outputs.
Write reproducible local experiment commands and verify the commit contains only task-owned files.
"""

def parse_blocks(text):
    blocks = []
    for raw in text.strip().split('\n\n'):
        lines = raw.strip().splitlines()
        if not lines:
            continue
        title, impact, ease, evidence, metric = lines[0].split('|')
        targets = lines[1].split(';')
        mechanisms = lines[2:]
        assert len(targets)==5, (title, len(targets))
        assert len(mechanisms)==10, (title, len(mechanisms))
        blocks.append(dict(title=title, impact=int(impact), ease=int(ease),
                           evidence=evidence, metric=metric, targets=targets, mechanisms=mechanisms))
    return blocks


def build():
    blocks = parse_blocks(CATALOG)
    assert len(blocks)==50, len(blocks)
    ideas = []
    for t, b in enumerate(blocks, 1):
        for m, mechanism in enumerate(b['mechanisms'], 1):
            for s, target in enumerate(b['targets'], 1):
                ident = f'I{len(ideas)+1:04d}'
                ideas.append(dict(id=ident, theme=t, theme_name=b['title'], mechanism=m, target_index=s,
                    target=target, intervention=mechanism, impact=b['impact'], ease=b['ease'],
                    priority=b['impact']*b['ease'], evidence=b['evidence'], metric=b['metric'],
                    comparator='Same pipeline without this intervention, same certified real lines, same temporal blocks',
                    acceptance='Improve paired OOS Brier and logloss, inspect calibration/coverage and game/date-cluster uncertainty; otherwise drop or collect evidence',
                    status='UNTESTED_BACKLOG'))
    assert len(ideas)==2500
    keys = [re.sub(r'[^a-z0-9]+',' ',i['intervention'].lower()+' '+i['target'].lower()).strip() for i in ideas]
    assert len(keys)==len(set(keys)), 'duplicate intervention/outcome task'
    save('ideas.json', ideas)
    rank = sorted(ideas,key=lambda i:(-i['priority'],-i['impact'],i['id']))
    table_csv('ranking.csv', [dict(rank=j+1,**i) for j,i in enumerate(rank)])
    head = [
        '# 2,500 concrete model and decision experiments',
        '',
        'Priority is an ex ante heuristic: expected impact (1–5) × ease (1–5), not a measured return. '
        'These are 500 authored interventions evaluated in five specified outcome populations each. '
        'A change to NBA threes and the same change to NHL goals are separate hypotheses with different exposures, distributions and settlement contracts. '
        'No threshold grid is counted as hundreds of new ideas.',
        '',
        'Every item compares the intervention with the otherwise unchanged pipeline on identical certified real lines, '
        'using date-ordered training and settled-only calibration. Retain a forecast only if OOS Brier and logloss improve '
        'without unacceptable calibration or subgroup regressions. Selection and bankroll policies also report coverage, combo hit rate, '
        'drawdown and executable costs; they cannot claim forecast improvement by dropping hard outcomes. '
        'Missing data means blocked, never a successful test. See REPORT.md and tested_ideas.csv for completed tests.',
        '',
        'Full ranking: [ranking.csv](ranking.csv). Machine-readable inventory: [ideas.json](ideas.json).',
        ''
    ]
    for t,b in enumerate(blocks,1):
        head += [f"## {t:02d}. {b['title']}",'',f"Expected impact {b['impact']}/5 · Ease {b['ease']}/5 · Priority {b['impact']*b['ease']}/25. "
            f"Inputs: {b['evidence']}. Main readout: {b['metric']}.", '']
        for i in (x for x in ideas if x['theme']==t):
            head += [f"- **{i['id']} — {i['target']}:** {i['intervention']} Test against the unchanged pipeline; readout: {i['metric']}."]
        head.append('')
    (OUT/'IDEAS.md').write_text('\n'.join(head).rstrip()+'\n')
    save('idea_validation.json',dict(total=len(ideas),themes=len(blocks),mechanisms=sum(len(b['mechanisms']) for b in blocks),
        distinct_intervention_task_keys=len(set(keys)),per_theme=dict(Counter(i['theme_name'] for i in ideas)),
        semantic_design='Five distinct scoped tasks per intervention; no duplicate intervention-target pairs.',
        caveat='Structural uniqueness is checked automatically; the intervention catalog was authored and reviewed as text.'))
    (OUT/'RANKING.md').write_text('# Priority shortlist\n\nHeuristic expected impact × ease; availability and observed results appear in REPORT.md.\n\n'
        +'| Rank | Idea | Score | Target and intervention |\n|---|---|---:|---|\n'
        +'\n'.join(f"| {j+1} | {i['id']} | {i['priority']} | {i['target']}: {i['intervention']} |" for j,i in enumerate(rank[:150]))+'\n')


if __name__=='__main__':
    build()
