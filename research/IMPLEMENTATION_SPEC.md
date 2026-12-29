# Implementation spec — independent NFL/NBA/NHL prop projections

Owner: Blaine. Decision date: 2026-10-20 PT. This is a build specification, not implemented app code.
Goal: independently forecast player outcomes, then prove better probabilities than sportsbooks at executable NFL/NBA/NHL prop thresholds.
**Current verdict: no demonstrated sportsbook outprediction. Confidence unknown.** Our tests contain no actual odds/lines ([own methods](analysis/OWN_FINDINGS.md)); better MAE is not betting alpha.
All settings marked **proposed** below are engineering choices to validate, not measured optimal thresholds. Confidence describes evidence, not win probability.

## Evidence and feed register

Local evidence keys used throughout:
- O = [OWN_FINDINGS.md](analysis/OWN_FINDINGS.md), numbered sections; full methods/CIs [OWN_DETAILS.md](analysis/OWN_DETAILS.md), threshold diagnostics [own_reliability.csv](analysis/own_reliability.csv).
- R = [rounds 1, 2 and 2b](STRATEGY_CONCLUSIONS.md); X = [capper features and tracking contract](X_CAPPERS.md).
- C = [current probability/ranking/entry code](../picks.py); D = [authoritative shipped payout JSON](../data/dabble_payouts.json).
- M-NHL = [external TOI test](.firecrawl/moneydawg/nhl_eval~FINDINGS_SOG_TOI.txt).
- M-NFL = [external usage-model audit](.firecrawl/moneydawg/nfl_prop_usage~FINDINGS.txt).
- M-ABS = [external redistribution test](.firecrawl/moneydawg/fantasy_eval~FINDINGS_USAGE_REDISTRIBUTION.txt).
- M-EV = [external execution/line-matching failures](.firecrawl/moneydawg/ev_record_2026_08~FINDINGS.txt).
- M-K = [external Kelly simulation, historical caveats apply](.firecrawl/moneydawg/kelly_sim~FINDINGS.txt).

Feed URLs below were fetched through web/Firecrawl in this session. Resolution establishes reachability, not completeness, historical timestamp integrity or a service guarantee.

| Key | Verified URL / result | Intended use and limits |
|---|---|---|
| NBA-I | [2026–27 official report](https://official.nba.com/nba-injury-report-2026-27-season/) — page resolved; old 2025–26 URL redirected here | Discover report PDFs; retain report issue time and first-seen time. Never infer historical news from final boxes. |
| NBA-PDF | [linked example report](https://ak-static.cms.nba.com/referee/injury/Injury-Report_2026-10-21_12_00AM.pdf) — five-page PDF resolved | Parser fixture only; discover current links from NBA-I rather than constructing timestamps. |
| NHL | [NHL schedule JSON](https://api-web.nhle.com/v1/schedule/now) — Firecrawl returned gameWeek JSON; web reader could not parse it | Event IDs, team rest, scheduled/actual start. Fetch corresponding boxes for TOI/SOG; schema-contract test required before ingest. |
| NHL-BOX | [verified example NHL box](https://api-web.nhle.com/v1/gamecenter/2026020141/boxscore) — JSON resolved | Fetch `/v1/gamecenter/{event_id}/boxscore` for player SOG/TOI; archive each correction and check units. |
| NBA-SCHED | [ESPN NBA scoreboard](https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard) — JSON resolved | Secondary undocumented event/status source; local O boxes seed production/minutes forecasts, with ID and publication audits. |
| NFL-I | [official NFL injuries](https://www.nfl.com/injuries/) — report page resolved | Archive current week/designations with first-seen time; verify page week against event, do not assume it is current. This is not a verified live inactives feed. |
| DFO | [Daily Faceoff goalies](https://www.dailyfaceoff.com/starting-goalies) — resolved with confirmation labels, UTC timestamps and attribution | Third-party starter signal; store projected/expected/confirmed separately and underlying source. Confirmation is not guaranteed by a schedule feed. |
| NFL | [nflverse](https://nflverse.nflverse.com/) and [availability schedule](https://nflreadr.nflverse.com/articles/nflverse_data_schedule.html) — resolved | Weekly stats, play-by-play, rosters, snaps; use dataset release times. Participation/route availability must be audited; absent values are null. |
| ODDS | [The Odds API v4](https://the-odds-api.com/liveapi/guides/v4/) — resolved; historical-event-odds section inspected | Paid historical player props documented after 2023-05-03T05:30:00Z at five-minute snapshots. Requested date returns an equal-or-earlier snapshot. Coverage by book/market remains unverified. |
| K-FEE | [Kalshi fee PDF](https://kalshi.com/docs/kalshi-fee-schedule.pdf) — resolved | General quadratic fee plus maker exceptions and multipliers; archive effective version and reconcile actual fill fees. PDF extraction contains garbled exception tables: do not parse those blindly. |

No inaccessible candidate is an ingestion dependency. The unsuccessful Kalshi documentation-route candidate is omitted; use K-FEE. NHL JSON was verified by Firecrawl despite the web-reader failure; shell network DNS was unavailable.
NBA boxes/minutes initially use the local data underlying O §4–6; a production NBA stats adapter needs its own coverage/publication audit before launch. NBA-I supplies availability, not historical production.
Historical prop access/coverage is not established merely because ODDS documentation resolves; pilot completeness before purchasing a larger extraction.

## P0 — prerequisites and first independent models

### P0.1 Point-in-time ledger and reproducible contracts

**Change:** create immutable observation, forecast, quote, decision, fill and settlement records; use existing IDs rather than player-name joins alone.
Fields: sport, event_id, athlete_id, team_id, market, period, side, operator, line, OT rules, void/push rules, source_url, source_published_at, first_seen_at, captured_at, effective_at, raw_hash, parser_version, model_version.
Quotes additionally store book, both sides/thresholds, price, size/depth, accepted price, book_last_update and destination payout-version/state. Forecasts store feature cutoff and training cutoff.
As-of join requires publication AND first availability at/before decision; historical-release timestamps absent → mark provenance unknown, exclude from news tests.
Injury corrections, roster changes and stat corrections append versions; never overwrite the historical input. Retain unknown/missing status, not a fabricated zero or healthy designation.
Sources: NBA-I/NBA-PDF, NHL/DFO, NFL, ODDS; settlement contracts from destination; X supplies capper provenance. Source keys resolve to URLs above.
**Acceptance:** replay decisions byte-identically from frozen snapshots; reject every future timestamp and cross-event/period mismatch; retain unavailable quotes in coverage denominator. Compare matched-coverage walk-forward Brier/log loss and CLV after ledger validation.
**Confidence high** that this is required for valid evaluation; O methods and M-EV document leakage/execution hazards. Proposed strictness is policy.

### P0.2 Walk-forward proof gate: independent versus market versus blend

**Change:** version three outputs: `p_independent` (no sportsbook prices/lines as forecasting features), `p_market`, `p_blend`; evaluate each on identical executable thresholds and rows.
The independent distribution can be queried at a market line, but its fitted mean/dispersion must not consume that line. Market/team odds enter only a separately labeled hybrid experiment.
Proposed schedule: expanding past-only train; next chronological month for tuning/calibration; following month locked test, advance monthly; NFL uses sequential week blocks and reports season holdouts. Never randomly split player rows.
Fit hyperparameters/dispersion on train; blend/calibration on earlier out-of-fold predictions; choose variants on validation; touch locked test once. Later feature choices require a fresh test window.
Benchmarks: prior season/STD, L5/L10, EWMA, minutes×rate, Poisson/NB, unmodified de-vig consensus and equally calibrated consensus. Include a calibrated model-only arm.
Metrics: MAE minutes/TOI/stat; Brier `mean((p-y)^2)`; log loss `-mean(y log p+(1-y) log(1-p))`; reliability bins; signed bias and coverage. Numerical scoring clip proposed `1e-6`, not a betting-probability guarantee.
Cluster paired loss differences by game, NFL by season-week; block-bootstrap entire dates/weeks to preserve repeated-player exposure. Report all prespecified markets, not only winning subgroups.
**Acceptance proposed:** at least 1,000 graded eligible contracts and 100 event clusters per claimed market; paired 95% upper CI for delta log loss <0, Brier point improvement, no material reliability regression on locked forward data.
Those counts are minimum review gates, not power calculations; report CI width and effective clusters. Null/underpowered results remain unknown.
To claim *independent outprediction*, model-only must pass against consensus; a winning blend alone proves incremental combination value. Positive CLV is separate corroboration, not proof that probabilities beat outcomes.
Before staking: repeat on prospective executable quotes with lower 95% CI of mean after-cost value/CLV >0; profitability additionally needs realized after-cost return evidence. Otherwise paper-only.
Sources: O methods/§2–8; M-NFL (167 real closes did not establish market skill); ODDS for historical threshold capture. **Confidence high** in evaluation requirement; **unknown** in achieving the goal.

### P0.3 NHL SOG core: exposure × shrunk rate

**Change:** `r60 = 60*(S_prior + 150*r0_per_min)/(TOI_prior+150)`; `mu0 = r60*TOI_hat/60`.
Use strictly earlier same-season SOG/minutes; r0 from prior season, else earlier-date position prior. Start `TOI_hat=prior L5 TOI mean`; require ≥10 same-season appearances for directly replicated arm; low-history fallback separately labeled.
`allowed_shrunk=(opp_prior_allowed + 10*league_prior_mean)/(opp_prior_games+10)`; `mu_opp=mu0*(allowed_shrunk/league_prior_mean)^beta`.
Seed benchmark beta=0.8621 from O §3; refit train-only in new folds, never treat it as universal. Split EV/PP/PK rates and TOI only as P2 ablations; no imported fixed PP multiplier.
Use NB2 `Var(X)=mu+alpha*mu^2`, training MLE alpha≥0; O seed alpha=0.071506 is a reproducibility value, not a permanent league constant.
Rest candidate: `log(mu)=log(mu_opp)+b_own*I(own_B2B)+b_opp*I(opp_B2B)`; refit coefficients, compare against zero. Do not subtract raw residual −0.0626 from every player.
Goalie identity/confirmation available at decision is a separate feature/missingness flag; any impact on skater SOG must win ablation. Unknown opposing goalie → scenario mixture, not guessed confirmation.
Sources: NHL/NHL-BOX/DFO URLs; O §1–3; M-NHL. O: opponent adjustment MAE 1.0328→1.0298; NB ≥2 Brier 0.2126→0.2121; goalie changed on 805/868 B2Bs.
**Acceptance:** reproduce O thresholds on original partitions, then P0.2 fresh walk-forward NB/Poisson scores at real lines; ablate opponent and rest separately; log CLV by deployment-change/confirmed-status strata.
**Confidence moderate** forecast support, **low** causal rest/goalie uplift, **unknown** market edge. Goalie saves P2 must model shots faced and partial-game exposure separately.

### P0.4 NBA core: minutes × rate, EWMA challenger

**Change:** for stat s, `r_s=(sum prior s + tau*r0_s)/(sum prior minutes+tau)`; `mu_s=minutes_hat*r_s`. Proposed tau grid `{0,150,300}` minutes, choose only in training validation.
Start minutes_hat with prior L5 minutes conditional on playing; estimate availability separately from minutes conditional on participation. Use historical role from earlier starts, not current-game realized starter flag.
EWMA challenger: `z_t=lambda*x_(t-1)+(1-lambda)*z_(t-1)`, `lambda=1-2^(-1/10)` (appearance half-life 10); initialize at earlier prior mean.
O §4 provisional winners: EWMA points/rebounds/PRA; cumulative minutes×rate assists (MAE 1.3755 versus EWMA 1.3770). Keep both arms on a new window; observed winner selection is not final acceptance.
Absence minutes model proposed: fit regularized `m_raw_i = m_base_i + b_role*vacated_minutes + c_role*absent_high_usage_count + d*rotation_covariates` from timestamped active rosters.
Historical bench indicator = earlier starter fraction <0.5. Interact absence with bench/starter; favor bench through testing this interaction, not a hardcoded +3.2113-minute bonus.
Fit on prior team events including active nonparticipants; project eligible player minutes onto `0<=m_i<=48, sum m_i=240` for regulation scenarios; simulate OT separately. Fit usage-rate shifts independently so minutes and usage are not counted twice.
O §5 bench +3.2113 minutes versus starter +0.1634 is conditional on participation with retrospective roster inference; it does NOT establish a causal conserved allocation. No fixed absorption percentage.
No blanket B2B reduction: O §6 conditional minutes residual +1.2753 B2B versus +0.4171 rested. Test rest in availability and conditional minutes/rate as separate ablations; no automatic positive boost either.
Sources: NBA-I/NBA-PDF plus local boxes in O §4–6; production box adapter subject to feed audit above.
**Acceptance:** past-only role forecasts beat L5/STD minutes MAE; ablate absence interaction on *confirmed-before-decision* cases; joint stat probabilities pass P0.2 Brier/log loss and prospective CLV. Availability missingness must not silently become DNP zeros.
**Confidence moderate** recency/rate forecasting, **low** bench allocation evidence, **moderate** rejection of blanket negative residual claim; **unknown** tradable injury edge.

### P0.5 NFL receiving opportunity core; drop standalone DvP

**Change:** `share_hat=(prior player targets + kappa*position_share_prior)/(prior team pass attempts+kappa)`; `T_hat=share_hat*A_hat`.
Here denominator is team pass attempts to reproduce O `share_att_std`, not interchangeable with team targets or routes. Estimate team attempts from earlier team QB attempts aggregated per game; proposed kappa grid `{0,30,60}` chosen train-only.
`A_hat` baseline = prior team-season mean attempts. Challenger = regularized attempts model from prior plays, pass rate and available QB identity; keep sportsbook game totals outside the independent arm.
Receptions: conditional catch probability shrunk from prior catches/targets; simulate targets then catches via binomial to preserve receptions≤targets.
Yards baseline by position: train affine/ridge `yards_hat=a_pos+b1*targets_L3+b2*targets_STD+b3*yards_STD+b4*T_hat`; select penalty train-only, constrain predicted mean≥0.
Compound challenger: sample targets→catches→yards per catch with shrunk player/position efficiency, allowing observed negative yards. Do not apply a count distribution directly to signed yardage.
O §7: L3 targets beat L3 yards for future yards at every position; STD yards slightly beat STD targets for WR/TE, RB favors usage. Retain production rather than force a universal usage-only replacement.
Default receiving-yard DvP coefficients to zero. O §8 delta-MAE WR +0.0099, TE −0.0304, RB −0.0176; all CIs include zero. No full-season positional ranks in pregame features.
No full renormalization of absent targets: M-ABS measured capture k=0.223 but uplift worsened held-out yards; do not import that NFL percentage into NBA.
Sources: NFL URL/availability schedule and NFL-I for designation capture; O §7–8; M-NFL and M-ABS. Routes/air yards require verified release coverage and timestamp audit, P2 only.
**Acceptance:** NFL season-forward target/reception/yards MAE versus STD/L3; count-tail Brier/log loss at executable lines; independently test each position against consensus and CLV. Reproduce O before adding pace/QB complexity.
**Confidence moderate** target/share support and zero-default DvP decision; **unknown** sportsbook edge.

### P0.6 Distribution and line conversion engine

**Change:** count candidates Poisson and NB2. NB: `r=1/alpha`, `q=1/(1+alpha*mu)`; `P(X>=k)=NB.sf(k-1,r,q)`. Alpha→0 uses Poisson.
At arbitrary line L: `p_over=1-F(floor(L))`; `p_under=F(ceil(L)-1)`; integer-line push mass `P(X=L)` retained. `k+` means ≥k, not >k.
Do not force NB on underdispersed counts: compare binomial/generalized count alternative in P2; M-NFL/R round 2 note pass-TD Pearson 0.81. Poisson/NB are candidates, not universal laws.
For NBA points/PRA compare empirical residual/compound distribution to NB; estimate combos jointly, not sum independent variances. Yardage uses compound/empirical residual families with signed support where appropriate.
Convert book line Lb to target Lt by fitting mu to that book's de-vig tail with train-only dispersion, then evaluating the CDF at Lt. Multiple rungs: constrained monotone CDF fit; disclose fit residual and extrapolation.
If integer-line odds are push-refunded, their de-vig probability is conditional on nonpush; solve against `p_over/(1-p_push)`, retain unconditional masses for EV. No valid family/fit → unavailable, not nearest-line substitution.
Report mean, median `min{k:F(k)>=0.5}`, tail probability and uncertainty separately. `mean>line` is not a probability or a sufficient over selection rule.
Sources: O §2/4 and reliability file; ODDS threshold quotes; M-EV documents false edges from unadjusted half-point mismatches.
**Acceptance:** nonnegative masses sum to one; monotone tails/complement identities and exact integer pushes; recover synthetic known distributions; then held-out real-line Brier/log loss, interpolation versus exact-line CLV strata.
**Confidence high** settlement math, **moderate** NHL NB evidence, **unknown** best families elsewhere.

### P0.7 De-vig and learned market anchor

**Change:** pair only same book/event/player/market/period/threshold/settlement. For decimal d, raw q=1/d. Power: solve `sum(q_i^k)=1`, fair `p_i=q_i^k`.
Shin sensitivity: for Q=sum(q_i), solve insider fraction z with `p_i=(sqrt(z^2+4*(1-z)*q_i^2/Q)-z)/(2*(1-z))`, `sum(p_i)=1`; reject inadmissible/no-solution pairs. Two-outcome Shin is not assumed better than power.
Do not de-vig a lone TD quote or mutually nonexclusive scorer list as if exhaustive. Missing complementary contract → unpriced unless a separately validated missing-side model exists.
Consensus `p_market=sum(v_b*p_b)/sum(v_b)`, `v_b>=0`, fitted on earlier cross-fitted log loss by sport/market; exclude destination book from reference. No hardcoded Pinnacle supremacy or counting books leaning More.
Replace C `true_prob` defaults `.35 props/.15 other` and `MARKET_SHRINK=.85` with promoted train-only registry parameters per market; existing registry support is a starting interface.
Blend proposed `p_raw=sigmoid(w*logit(p_independent)+(1-w)*logit(p_market))`, fit `0<=w<=1` on earlier out-of-fold log loss; market-only w=0 must remain eligible. Tune shrink only inside the same nested validation, not on test outcomes.
Remove unconditional model-only `.62` ceiling/`.9` logit rule once validated calibration exists; absent calibration/market makes the leg experimental and paper-only. Unknown neutral 0.5 is not a measured fair quote.
Sources: ODDS; C `calibration_params/true_prob`; R round 2 de-vig studies. **Confidence high** hardcoded weights are unvalidated; **unknown** optimal weights/positive model contribution.
**Acceptance:** P0.2 paired scores versus power and Shin consensus, same rows and provenance; separate source/time/book ablations; prospective CLV. No new registry promotion when w>0 fails to improve validation.

### P0.8 Calibration and uncertainty-based labels

**Change:** per sport/market compare identity, Platt `sigmoid(a+b*logit(p_raw))` (b≥0), isotonic monotone map; fit only earlier out-of-fold forecasts. Choose by validation log loss/Brier; pool sparse groups with explicit metadata.
Calibrate model-only and market-only as well as blend. Proposed minimum 1,000 graded rows/100 event clusters for standalone market calibrator; below this use validated pooled version or mark unknown.
Construct 95% probability uncertainty intervals by refitting full pipeline in date/week block bootstraps; include exposure/availability scenarios and book disagreement. Label interval as model-estimation uncertainty, not a guaranteed coverage interval for one binary outcome.
Replace C confidence `High if p>=.75; Medium if p>=.6` with proposed labels: high = passes P0.2, complete provenance, interval width≤.06; moderate = validated pooled/group fit and width≤.12; low = wider interval/unstable role; unknown = missing/unvalidated inputs.
These width cutoffs are policy, not measured results. High confidence may attach to a 45% probability; positive-EV eligibility additionally needs conservative value lower bound >0.
Source: O §2/4 reliability; C `rank_legs`; ODDS for actual-line calibration. **Confidence high** probability magnitude is not epistemic confidence; **unknown** interval quality until forward validation.
**Acceptance:** nested calibration never scores its training labels; evaluate reliability and score deltas on locked folds, interval stability/coverage of grouped empirical frequencies, and CLV by confidence bucket.

## P1 — build actionable entries only after P0 validation

### P1.1 Dabble 16-pick Hedge optimizer

**Change:** optimize a 16-leg set explicitly; retain smaller-size comparison rather than assuming 16 is best. Inputs are calibrated probabilities, uncertainty, joint outcomes, actual betslip rules and available candidates.
Load `hedge[16]` from D keyed by *misses*: `{0:10000,1:250,2:20,3:8,4:3,5:1,6:0.5}`, otherwise zero; do not invert miss count and hit count.
For chosen set S and stake s: `a_m(s)=min(s*M_m,50000)/s`; `EV(S,s)=sum_m P_S(m)*a_m(s)-1`; dollar net `s*EV`. Cap applies jointly to identical lineups, not separately to duplicate tickets (R §3).
For independent unequal probabilities: start D0(0)=1; update `D_(j+1)(m)=p_j*D_j(m)+(1-p_j)*D_j(m-1)`; sum against a_m. This is the exact Poisson-binomial benchmark.
Independent candidate marginal value: `Delta_i=(p_i-p_old)*sum_m D_other15(m)*(a_m-a_(m+1))`; hence equal payouts/rules and independence justify higher-p replacements. Correlation/adjusted multipliers invalidate simple sorting.
Joint simulation replaces D when shared game/role factors matter; optimize expected log wealth `sum_m P_S(m)*log(1+s/B*(a_m(s)-1))`, not p_joint or a generic p≥.55 rule.
Proposed search: eligible top 40 by conservative marginal value; beam width 200 then all single-leg swaps to convergence; common random numbers across sets; compare exhaustive enumeration on small fixtures. Thresholds are computational policy.
Leg eligibility: valid probability version, complete settlement mapping, quote age≤5 min (proposed), correct state/table, at least two teams and one stat per player per D; impose stricter applicable betslip rules. No padding to reach 16.
Quoted Boost/Shield/combination multipliers override D only with complete miss-tier settlement information. Unknown adjustment, void rule or P2P regime → no executable EV; show unknown and request fresh quote through the product flow.
Simulate pushes/voids and reprice reduced-size entries according to captured rules; do not silently lose/push them or reuse a 16-leg table after a void.
`10000*s=50000` implies top-tier cap starts above $5 (derived D/C); optimize with the cap even for fractional Kelly. Compare 13/14/15 and no-bet at the same available pool, bankroll, stake restrictions and uncertainty assumptions.
Sources: D/C; [Dabble source URL embedded in D](https://help.dabblefantasy.com/en/articles/12124973-payout-calculations-for-voided-or-adjusted-picks), R §3/R2 for cap/regime caveats. D is local implementation input; actual displayed payout remains authoritative.
**Acceptance:** exact independent EV fixture equals recurrence; equal-p binomial agrees; cap continuous at $5; test miss tiers, duplicate cap, voids, unsupported modes and unknown payouts. Forward entry payout calibration/log growth versus top-p independent builder; component Brier/log loss/CLV remains required.
**Confidence high** payout algebra from D; **unknown** profitable 16-leg pool. R's 13-leg preference is conditional math, not a universal mandate overriding a tested actual entry.

### P1.2 Correlation and rare payout tails

**Change:** replace C's fixed correlation constants as pricing inputs with past-only joint models; never assume NBA correlation is exactly zero from a pooled average (R §3/7).
Preferred joint generator: sample game pace/pass attempts/shot volume, active lineups and role minutes, then player outcomes; preserve team opportunity constraints. Sample availability once per shared team scenario.
Fallback candidate: Gaussian copula `Z~N(0,R)`, `hit_i=I(Z_i<=Phi^-1(p_i))`; fit latent dependence on training outcomes, shrink toward independence by validation, project R to PSD and disclose repair magnitude.
Do not insert observed Pearson stat/Bernoulli correlations directly as latent Gaussian correlations. Condition on side/threshold; infer latent parameters by likelihood or joint-probability matching.
Proposed default eligibility: max two legs per game, no same player, no QB/own-receiver over stack; enforce actual Dabble restrictions first. Relax only after forward joint calibration and quoted multiplier validation.
C uses 20,000 draws by default; that is not a precision guarantee for a 10,000× tier. Use exact independent recurrence as a control variate or randomized quasi-Monte Carlo/importance sampling with independent batch error estimates.
Proposed stopping: 95% MC half-width on gross return≤0.01 per dollar AND ≤10% of estimated positive edge; otherwise uncertainty too large for execution. Report tail-tier contribution and zero-observation upper bounds, never infer zero probability from zero hits.
Stress dependence with date/game-block bootstrap refits; optimize lower-confidence expected log growth across fitted scenario uncertainty. Show P(any payout), P(profit), each miss tier, drawdown and capped EV.
Sources: O event clustering; D/C joint_prob; R correlation caveats; NHL/NFL/NBA-I/DFO for shared factors.
**Acceptance:** reproduce independent marginals/recurrence within measured simulation error; verify Fréchet bounds/PSD and joint-hit frequencies forward; entry-return calibration plus leg Brier/log loss/CLV. Unknown dependence → conservative exclusion, not confident artificial diversification.
**Confidence high** need to price shared risk/tail error; **low/unknown** fitted joint parameters until captured.

### P1.3 Kalshi fees, makers and executable prices

**Change:** replace C `_decimal` always-taker shortcut with per-series effective fee type, multiplier, fill size, rounding, side and execution role; unknown fee schedule → unpriced.
General taker dollars before venue rounding: `F=0.07*M*C*P*(1-P)`; maker candidate `F=0.0175*M_m*C*P*(1-P)` where applicable; default maker multiplier may be zero. Resolve current series metadata and effective schedule rather than assuming all props are free to make.
Fee adapter `F_actual=venue_round(F, position_cost, effective_schedule)` must reproduce fill ledger; fetched PDF text and example table differ in rounding granularity, so do not bake in an inferred precision. Reconcile at order/fill aggregation level before trading.
For C $1-payoff contracts bought at P: `cost=C*P+F_actual`; expected dollar net `C*p-cost`; equivalent decimal `C/cost`. Use accepted/executable ask for taker, resting bid with fill model for maker; never mid as fill.
Maker policy proposed: post-only limits, edge lower bound after fees/adverse-selection reserve >0; estimate reserve from held-out post-fill fair-price change; cancel/reprice on availability news or stale model. Crossing limit orders are takers.
Record partial fills, queue uncertainty, cancellation latency, inventory and counterpart side; replay against order-book events. A touched quote is not a guaranteed fill.
Sources: K-FEE, C, R2.1 Kalshi API snapshots (fee_type varies); ODDS consensus. Exact contract wording/OT rules precede mapping `k+` to a prop.
**Acceptance:** reconcile cents/dollars, quantity, side, rounding and series exceptions to actual fee receipts; paper-forward maker fills with adverse selection, taker executable-depth stress, after-cost CLV and Brier/log loss. No automatic Kalshi ladder alpha claim.
**Confidence high** general fee formula/role handling; **unknown** profitable maker fill edge; R2 NFL study found log loss 0.6456 for both Kalshi mid and Pinnacle.

### P1.4 Fractional Kelly and shared bankroll constraints

**Change:** for binary bet decimal d and conservative p, `f_full=max(0,(d*p-1)/(d-1))`; proposed default `f=0.25*f_full`, not confidence labels converted to stakes.
For Kalshi use actual total cost and payout to compute d; for push-refunded bets maximize full win/loss/push utility instead of silently dropping mass. Fractional factor does not repair biased probabilities.
For Dabble optimize full entry return distribution `g(s)=E[log(1+s/B*(a_m(s)-1))]` over legal stake grid, then quarter-size the optimizing stake and recompute cap/utility; include zero stake.
Portfolio optimization uses all open exposure across Dabble/Kalshi/Bovada; shared player/team/game scenarios prevent counting overlapping slips as independent bets.
Proposed caps pending owner bankroll configuration: ≤0.5% bankroll stake per entry, ≤2% at risk per game, ≤5% total open stake; enforce platform minimums and no-bet if minimum exceeds cap. These are risk policy choices, not evidence of optimal growth.
Use conservative probability/utility from bootstrap model scenarios, not C's fixed probability-variance constants. If lower-bound after-cost value≤0, stake zero even if point Kelly is positive.
Sources: C `rank_legs/entry_ev`, D, M-K (backtest caution), K-FEE; ODDS prices. **Confidence high** sizing cannot create edge; **low** choice of fractional factor/caps until validated.
**Acceptance:** utility derivative/finite-grid agreement on binary fixtures; never exceed caps under simultaneous orders; block-bootstrap walk-forward drawdown/log-growth versus flat stakes, after fees and payout cap. No scale-up based only on ROI or synthetic-line performance.

### P1.5 CLV, settlement and latency ledger

**Change:** every decision, including rejected candidates, stores feature hash, uncertainty interval, independent/market/blend probabilities, quote IDs, entry tiers, fee assumption, stake and reason code.
Close = last eligible nonstale quote strictly before actual event start (proposed staleness≤5 min); freeze book inclusion and leave destination out. Record missing closes; never substitute a post-start price.
For decimal d entry at same push-free threshold: `CLV_prob=p_close-p_entry_reference`; `CLV_value=d*p_close-1`. Use selected-side orientation and report entry/close fair probabilities separately.
For pushes: `CLV_value=p_win_close*(d-1)-p_loss_close`. Changed lines require P0.6 close distribution at *entry line*, or report raw line movement separately; no fixed half-point tolerance.
Kalshi dollar CLV per contract `p_close - actual_cost_per_contract`; also log midpoint markout at predeclared post-fill horizons and inventory liquidation cost. Dabble entry CLV reprices the entire captured payout distribution with close marginals/dependence; a leg average is only diagnostic.
Log official news issue time, first seen, first market move, first destination move and capture resolution; interval-censor latency between polls. No claim of minute-scale lag from five-minute data.
Proposed polling policy: schedule-aware baseline 15 min; 5 min from T−90 to start and on news triggers; preserve response/provider timestamps and quota usage. This is a collection choice, not a known exploitable window.
Weekly sport/market/source reports: paired log loss/Brier, reliability, CLV with clustered intervals, coverage, after-cost ROI, turnover, side concentration and profit with largest five winners removed.
Proposed disable gate: two consecutive weekly CLV upper 95% bounds <0 with ≥100 matched decisions combined; insufficient data → review/paper, never automatic proof of safety. Any contract/side/fee mismatch disables affected path immediately.
Sources: ODDS, NHL actual start, NBA-I/DFO news, C/D settlement, X tracking contract; M-EV for exact-line failure and CLV monitoring lessons.
**Acceptance:** replay all joins and grade pushes/voids/DNP separately; CLV direction fixtures and immutable corrections; no data source/update after decision becomes a feature. Promote only by P0.2, not a profitable chart.
**Confidence high** measurement requirement; **unknown** Dabble latency edge until prospective capture.

## P2 — only after core ablations pass

### P2.1 Additional workload and distribution features

**Change:** test NHL EV/PP/PK exposure and deployment delta `L5_TOI-STD_TOI`, threshold |delta|≥2 min as prespecified external replication stratum (M-NHL), goalie saves via shots-faced×save probability and goalie-start/partial-game mixtures.
NBA: learned conditional-minute quantiles, calibrated L10 history `h=mean(I(prior stat>current threshold))` alongside mean/minutes, separate DNP model; no literal 70%→70% probability.
NFL: routes/dropback, air-yards share, snaps and forecast weather only if coverage and publication timestamps are verified. Never use final observed weather as forecast. Do not reintroduce standalone DvP absent a new preregistered win.
Fit feature coefficients/dispersion per fold; compare Poisson/NB/underdispersed alternatives and signed-yardage compound models, not a fixed distribution for every stat.
Sources: NHL/DFO, NBA-I/local O boxes, NFL URLs; O §2/4/7/8, M-NHL/M-NFL; weather/route production sources remain unverified and therefore are not dependencies.
**Acceptance:** P0.2 ablation with multiplicity-aware market reporting and fresh holdout, exact-line Brier/log loss, then prospective CLV; no feature promoted on raw correlation or a retrospective subgroup.
**Confidence moderate** NHL deployment-change and calibrated NBA L10 forecast candidates; **unknown** remaining incremental effects.

### P2.2 Capper research pipeline, not a tailing signal

**Change:** implement X §4 schema and read-only prospective ingestion; preserve post/edit IDs, original text/media provenance, posted time/first seen, executable price availability and source spans. No sending messages or placing bets is authorized by this spec.
Dedupe economic recommendation clusters across authors; keep recaps/deleted/unparseable/unpriced posts in coverage counts; missing odds/units remain null. OCR/LLM uncertain fields go to review, never silently filled.
Feature statuses in X §3 control research queue; no follower-count weight, copied-post consensus or direct probability override. Any capper signal enters as a preregistered feature challenger after independent parsing/availability audit.
Sources: [X_CAPPERS.md §4](X_CAPPERS.md), including X endpoint references and local raw record anchors; platform price data ODDS/actual destination capture. API access and production endpoint health must be verified at implementation time.
**Acceptance:** curated extraction fixtures cover ≥/>, negatives, period/team ambiguity, edits/copies and missing price; chronological author/cluster-blocked Brier/log loss and CLV against contemporaneous consensus. Report coverage and all losing picks; no historical-profit backfill.
**Confidence high** capper records here are unproven; **unknown** incremental signal. No tested feature result validates any individual capper's picks.

## Do not build

- “90–95% accuracy” targets, seed-selected ensemble wins, or L5/L10 hit fractions as fair prices (R §5; O §2/4).
- Giant simulations marketed as information; unmeasured rare-tier error hidden behind 20,000 draws (C/D; P1.2 mathematical requirement).
- Blanket NBA fatigue unders; fixed star-absence absorption/usage boosts; full vacated-target renormalization (O §5–6; M-ABS).
- Standalone NFL positional DvP sheets or full-season ranks used before season end (O §8).
- Fixed .35 model blend, fixed .85 shrink, confidence from p, model-only certainty, or nearest-line price matching (C; O reliability; M-EV).
- A single universally sharp prop book; one-sided proportional de-vig; nine-book lean as EV (R; X §3).
- Revenge narratives, follower counts, affiliate records, copy-network consensus or untested public/sharp splits (X; R §5).
- Automatic NHL SOG “edge” from TOI/opponent gains, automatic Kalshi derivative lag, or a maker order assumed profitable because fees are lower (O §1–3; M-NHL; R2).
- A universal 16-leg or 13-leg mandate, duplicated cap avoidance, unsupported payout tables, arbitrary correlation constants or padded weak legs (D; R §3/R2; C).
- New team-rating/main-line projects before player-prop validation; Kelly used to rescue negative expectancy (R §5/R2; M-K).

## Delivery order and done definition

P0 ledger/harness → independently versioned sport distributions → exact-line consensus → learned blend/calibration → paper forecasts. Keep all intermediate failures.
P1 payout/joint/fee/staking/CLV modules can be implemented against fixtures concurrently, but no live-value claim or bankroll allocation passes without P0 evidence.
P2 features only consume a new locked window. Build success means reproducible honest forecasts; goal success additionally requires independent market outprediction under P0.2. A null result is an acceptable research outcome, not permission to relabel the blend as independent alpha.
