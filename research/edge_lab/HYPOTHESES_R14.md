# Edge R14 preregistration — 2026-11-02 PT

Commit this file before constructing R14 features, fits or outcome comparisons.
Six hypotheses, 24 endpoints, ONE Benjamini–Hochberg family at q=.10.
Offline local data only; zero Odds API calls/spend. Research flags OFF.

## Prior review and remaining question

Reviewed the complete negative-results idea index, including Wave G intensity
and O2/direct-Kalshi; R5–R13 registrations, R10–R13 results, all survivors and
FORWARD_CAPTURE; projection protocols/results (including the void leakage run);
iteration scorecards/CHANGELOG, paper-angle review, news_lag/outside_models,
plans, matchup FINAL_REPORT/GAP_REGISTER and the November 2 codex review.
The latter's real-combo losses and overconfident high buckets are motivation,
not new independent evidence. No existing paper angle supplies certified GO.

W31/N already examined announced absences and role effects; W36/N examined
blowout/conditional minutes mixtures, E early-clinch and G intensity. Generic
rest/travel, W37/X4/DEEP recorded movement, W38/X3 explicit-book recalibration
(including easy floors and 80%+ tiers) are also exposed. Do not repeat them.
In particular, absence timing cannot be recovered from final DNP boxes.

Remaining specific question: **does dependence between exposure and production
rate help beyond BOTH marginal distributions?** N's `minutes_mixture` integrates
one fixed rate over minutes; W39 fits residual dispersion. Neither preserves
versus breaks the pairing of the SAME historical minutes/rate observations at
the SAME projected count mean. R14 compares those paired and product mixtures.
It fits no zero hurdle, NB dispersion, absence bump, opponent identity, menu,
clock, form or intensity coefficient. This is one mechanism across six fixed
populations, not six independent discoveries. All historical seasons are exposed;
chronological OOS is not blind confirmation.

## Six fixed populations

| ID | Sport / target | Earlier-history population |
|---|---|---|
| R14-01 | NBA player_points | At least half the last ten played appearances started |
| R14-02 | NBA player_points | Fewer than half the last ten played appearances started |
| R14-03 | NBA player_rebounds | All eligible players |
| R14-04 | NBA player_assists | All eligible players |
| R14-05 | NBA player_threes | All eligible players |
| R14-06 | NHL player_shots_on_goal | All eligible skaters |

Starter status uses only prior boxes, never the target lineup. The disjoint points
populations reflect potentially different exposure/rate dependence in reserves.
Do not substitute unpriced PRA or split any cohort after results. NHL points is
not constructed, scored or retested. Its frozen forward family remains separate.

## Data, timing and exact predictors

Use R5's conservative regular-game, played identity/outcome and original modal
quote construction. Read SQLite URI mode=ro; release the read snapshot after
extraction. Latest per-book quote <=start minus five minutes; half-integer strike,
at least two valid sportsbook books, abs(American price)>=100; exclude fantasy,
exchanges and venues. Original modal chosen by count, mean no-vig proximity to
.5, lower strike, before outcome filters. No remodal after exclusions.
Actual payout independently per side = lower observed median decimal, alphabetical
book tie. p0 = median paired multiplicative no-vig Over probability. Save original
quotes/prices/books/timestamps and raw-box/history receipts.

Parse NBA minutes/counts/starter from cached ESPN boxes and NHL TOI/SOG from
cached official boxes, using the regular-game file precedence in r5_run. Use
all earlier appearances, including unquoted games. Exclude DNP/zero exposure;
missing statistics are missing, not zero. Counts must be finite nonnegative
integers; exposure finite and positive. No final injury/absence/lineup labels.
Per target use last25 valid earlier-UTC-day appearances, min10, no future games.
Cutoff is min(target UTC date, every retained quote's UTC date). No same-day
box is eligible. Historical revision/publication vintage is uncertified and
prevents claiming as-issued causal evidence. Duplicate identities/games abstain.

For history i=1..n, minutes/TOI m_i, target count c_i:

* rbar=sum(c_i)/sum(m_i), mu=mean(c_i).
* Smoothed rate r_i=(c_i+60*rbar)/(m_i+60). Fixed60 prior minutes, no tuning.
* Paired intensities J_i=m_i*r_i; product intensities I_ij=m_i*r_j.
* Rescale J and I SEPARATELY to mean mu: J*=J*mu/mean(J),
  I*=I*mu/mean(I). Thus BOTH mixed count distributions have exact mean mu.
* pJ=mean_i P(Poisson(J*_i)>line); pI=mean_ij P(Poisson(I*_ij)>line).
  Uniform weights; exact finite mixture, no Monte Carlo/shuffling randomness.
  For mu=0 set both tails to zero before clipping. Clip tails [1e-6,1-1e-6].

The base already receives the entire independent exposure/rate mixture through
its exact-strike tail. Candidate adds only the paired-minus-independent logit
tail. Both retain the same marginal source observations, smoothing and mean;
dependence can change variance and higher moments. No claim of moment-matched
shape isolation, causal minutes intervention or full current-live parity.

Base raw features=[log(line+.5), logit(pI)-logit(p0)]. Candidate adds
logit(pJ)-logit(pI). Unit logit(p0) offset; intercept plus features, fixed summed
binary LL+10*||beta||² (ridge20 including intercept). Train-only mean/SD,
SD floor1e-6, standardized features clipped +/-5. L-BFGS-B maxiter2000,
ftol1e-12/gtol1e-7, probabilities clipped [1e-6,1-1e-6]. No player coefficients,
hyperparameter search or rescue fits. Min500 training rows/50 games.

Fit coefficients ONCE on season-start2023/2024; completed season-start2025 OOS
only, July boundary. Earlier OOS boxes may update trailing predictors for later
games, always strictly before quote dates; no OOS coefficient fitting or outcome-
dependent history/window selection. No October2026 tests or added calibrator.

## Policy, inference and gates

A=LL(p0)-LL(candidate), B=LL(base)-LL(candidate), D=Brier(base)-Brier(candidate),
all eligible identical OOS rows. C=actual median-price flat-unit selected ROI.
Select side with highest candidate p_side*decimal-1 (Over ties); enter only when
EV>=.03 AND abs(candidate-p0)>=.03. One modal player/game/market bet per test.
Report proper scores, N/games/dates, selections/W–L, exclusions and coefficients.
Descriptive only: Over contracts p0>=.80 and standard easy N+ rungs (NBA points10+,
rebounds2+/4+, assists2+/4+, threes1+, NHL SOG1+/2+), and per-side 80%+ buckets;
no new hypothesis/threshold/CI claim from these, no synthetic ladder prices.

9,999 PCG64 bootstrap draws of WHOLE sorted (sport,event_id) games, all within-game
rows retained. Ratio sampled sums/counts; marginal95% percentile CIs. Seed
20261102+100*h+e, h1..6, e=A1/B2/C3/D4. Centered one-sided
p=(1+count(draw_mean-observed>=observed))/10000. Empty/failed/<30games/constant
contributions have p=1 placeholders. ONE BH adjustment over ALL24 endpoints,
including placeholders. Fixed-fit inference omits training parameter uncertainty.

Record any positive C with q<=.10 in R14_SURVIVOR.md, even if NOT_GO. GO requires
>=200 bets/100 selected games AND all A/B/C/D q<=.10 and lower95% CIs>0.
Promotion additionally requires paired timestamp-safe CURRENT-LIVE OOS forecasts,
positive LL/Brier lower CIs, side/decile calibration and selector noninferiority.
Base is not live; missing live receipts fail promotion. These historical quotes
are closing proxies, not independent later closes: no measured CLV claim.
If qualified, promote for NEXT slate with flag ON and required logs/docs;
otherwise all R14 flags OFF and append negatives. No frozen pick, bet, placement,
forward-model/protocol/ledger or scheduled-output edits.

Independent validation must reconstruct raw histories and mixture tails, check
quote/outcome/payout receipts, scaling/fitted gradients/forecasts, whole-game
bootstrap and all24 BH values without calling the R14 feature/fitter/inference
implementation. Save canonical results_r14.json plus the requested basename
results_r13.json INSIDE the new R14 run directory, preserving the prior R13
canonical artifact. Final summary goes to the explicitly requested
research/loop_runs/edge_r13_2026-10-31/STATUS.md with R14 clearly labeled.
Run unmodified forward_capture.py exactly once at start/end; full pytest at end.
Stage own paths only; local commits, no push.
