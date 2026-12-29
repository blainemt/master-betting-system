# P0 implementation and evidence status

This change implements research infrastructure and evaluates independent families.
It does not establish a sportsbook edge. Every market's validation_gate is false:
local historical training boxes do not contain matched executable player quotes
or verifiable historical publication times. Holdouts were previously inspected.

- P0.1: append-only canonical observation/forecast/quote/decision/fill/settlement
  ledger, content hashes, timestamp/contract replay rejection, explicit unknown
  provenance. Existing immutable pick/ticket logs and raw receipts are retained;
  decision envelopes and regenerated forecasts have frozen ledger records. No
  historical publication times, fills or settlements are invented. Actual fill
  ingestion is unavailable because this application does not place wagers.
- P0.2: expanding date/season folds; family selections frozen before diagnostic
  holdout/live scoring. Retained per-row outputs, paired clustered CV intervals,
  reliability, MAE, Brier, log loss and distribution scores; executable-contract
  proof gate fails closed. NFL clustering uses season-week in the P0 audit.
  No real-line superiority or CLV result is inferred from pseudo lines.
- P0.3: same-season shrunk SOG/minute rate, prior-season anchor, recent L5 TOI,
  train-fitted NB2, opponent and rest ablations versus clean v3 GLM. Cold-history
  records are explicitly distinguishable from >=10 same-season appearances.
  Unknown goalie identity stays unavailable; no invented confirmation/multiplier.
- P0.4: half-life-10 EWMA and L5 minutes × cumulative shrunk stat rate (tau
  0/150/300), points/rebounds/assists/threes and joint PRA. NBA inferred current
  absences are excluded. Empirical residual versus NB distribution ablation uses
  earlier CV. No fixed fatigue or absence bonus. A learned confirmed-absence
  240-minute rotation allocation requires archived active-roster evidence that
  does not exist locally; no validated allocation fit is claimed or enabled.
- P0.5: NFL independent fits remove positional DvP and sportsbook total/implied
  total inputs. Team-pass-attempt share challengers use date-batched same-season
  earlier attempts, kappa 0/30/60 and shrunk catch probability; production-yardage
  predictors remain selectable. Simultaneous target/catch simulation and a new
  pass-attempt regression remain gated experiments, not measured improvements.
- P0.6: NB2/Poisson and empirical residual candidates, exact over/under/push masses,
  integer refund-aware inversion and unavailable-on-failure line conversion are
  provided with synthetic recovery tests. Unknown integer settlement contracts
  are not eligible as priced prop suggestions. PRA fits the joint total rather
  than adding independent variances. Yards retain signed empirical support.
- P0.7: promoted sport/market iterate registry weights take priority; held-out
  market-only w=0 remains eligible. Sparse fallback weights are visibly labeled
  unvalidated defaults. Power/Shin sensitivity and nonnegative book-weight fitting
  are available; equal book weighting remains unvalidated until eligible paired
  source contracts support promotion. Destination evidence is excluded. Existing
  uncalibrated model-only cap remains until validated calibration is available.
- P0.8: confidence requires validated uncertainty/provenance; probability magnitude
  does not set labels. Unvalidated inputs return Unknown. Chronological identity,
  nonnegative-slope Platt and isotonic comparisons, block-refit pipeline interval
  tooling and explicit outcome SD are available. No validated full-pipeline
  interval coverage is claimed; book disagreement alone cannot establish it.

NFL v4: frozen 2026 diagnostic compares pre-2026 refitted v2/v3/v4 bases on the
same eligible rows. Both yard markets pass the requested point-log-loss veto.
The runtime also blocks either market-level or chosen-family `unconfirmed=true`.
The selected independent no-DvP families do not inherit v4's market/DvP ancestry.

Verification uses MB_DB=/tmp/mb_p0.db (copied from data/master.db), SCHEDULER=0,
and direct handlers; no listener, Odds API calls or git commit. Existing capped,
correlated Dabble payout paths remain covered by the complete test suite.

NFL receptions: the chosen no-DvP LightGBM fails the prespecified shuffled-label
check (gain 0.0224 versus a 0.02 limit). It is marked unconfirmed and runtime
promotion is blocked. This failed diagnostic is retained, not waived.
