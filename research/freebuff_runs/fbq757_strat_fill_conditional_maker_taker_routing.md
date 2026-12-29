# FBQ-757 — Fill-conditional maker versus taker routing

**Verdict: INCONCLUSIVE** — no router EDGE or deployment claim is made.

Research only. No trades, order/RFQ calls, live wiring, or SQLite access. All new artifacts are in `research/freebuff_runs/`.

## Scope and fixed-split status

The required router target is a prior-trained choice among maker, taker, or abstain, assessed on strict seasonal F1/F2 folds and a frozen prior-season F3 check. The local quote-time snapshots are Dec-2026 only: there are no comparable 2023-24/2024-25/2025-26 quote/fill labels with which to train and evaluate those routing choices. F1/F2 historical closing-price rows cannot reconstruct sibling quote moves, maker fills, or time-to-tip limits.

- Quote-time archive: 532 parquet snapshots; filename range `snap_20261203T0610Z.parquet` to `snap_20261226T2240Z.parquet`.
- Joined F3 panel: 960,368 valid pregame quote rows, 58,849 ticker-side legs, 937 games, 20 America/New_York slate dates (2026-12-03–2026-12-25). Coverage gate (15+ dates and 23k+ legs): **True**.
- F1/F2 route folds: **not estimable**; there is no archived seasonal quote trajectory/fill panel. No Nov 28–29 fitting and no F3-date fitting was used.

## F3 T-90 NBA execution check

One nearest pregame quote per settled NBA player-prop ticker-side in (75, 135] minutes to tip; dates are ET-converted from `game_start_utc`; DNPs are excluded by joining box-score participants on ET date and normalized player name. Market baselines are real Kalshi mid and ask, not translated zero-vig prices. `model_p` is the recorded quote-log forecast and was not fitted by FBQ-757.

- Evaluation rows: 26,202; dates=17 (2026-12-03–2026-12-25), games=103.
- Brier: logged model=0.13832, Kalshi mid=0.13480, real ask=0.13488; model-minus-mid=0.00352, game CI=[0.00197, 0.00495], date CI=[0.00270, 0.00428].
- Log loss: logged model=0.44246, Kalshi mid=0.43164, real ask=0.43205; model-minus-mid=0.01082, game CI=[0.00629, 0.01509], date CI=[0.00803, 0.01339].
- Always-taker reference at actual asks with exact ceil fee: contracts=26,202, total cost=$13676.17000, P/L=$-585.17000, ROI=-4.28%, game CI=[-4.34%, -4.22%], date CI=[-4.36%, -4.19%]. This is a market execution reference, not a selected-router result.

## F1/F2 parent benchmark context (not rerun as router folds)

The parent reports provide real-vig `B1_market_close` model checks, but they do not have time-series quote/fill labels to form a maker/taker router target. Values below are quoted from FBQ-714 and are context only; FBQ-757 does not relabel them as new route results.

| Parent fold | Δ Brier model−B1 | game CI | date CI | Δ log loss | taker ROI all | model-gated ROI (n) |
|---|---:|---|---|---:|---:|---:|
| F1: 2023-24 → 2024-25 | +0.00001 | [-0.0000232, 0.0000482] | [-0.0000277, 0.0000513] | +0.00002 | -9.30% | -8.61% (62) |
| F2: prior seasons → 2025-26 | -0.00002 | [-0.0000565, 0.0000137] | [-0.0000549, 0.0000099] | -0.00010 | -9.27% | +2.79% (3) |

## Maker adverse-selection diagnostic (not a maker ROI claim)

`maker_fill_simulator.py` ran against `research/freebuff_runs/fbq404_work/shadow_sim.parquet` with strict future-min-ask crossing. Cache: 9,989 rows / 10 ET dates (2026-12-08–2026-12-21); below the 15-date promotion floor. Cached metrics are diagnostic only; no maker-priced ROI/EDGE claim is made.

| Passive limit | quotes | strict fills (min ask ≤ L) | E[y | fill at L] | E[y | all] | fill−all delta | fill rate |
|---|---:|---:|---:|---:|---:|---:|
| bid | 9,989 | 1,260 | 0.52698 | 0.50566 | 0.02133 | 0.12614 |
| passive bid + 1¢ | 9,989 | 2,508 | 0.51037 | 0.50566 | 0.00471 | 0.25108 |

At the strict ask-crosses-bid condition specifically (`future_min_ask <= bid`), E[y|fill]=0.52698 across 1,260 fills; the bid+1¢ arm separately uses `future_min_ask <= passive L_1c`.

## Candidate-variable discovery and counterargument

Two mechanism-relevant candidates identified for a future properly trained comparison are (1) prior own-market three-update price volatility and (2) prior sibling-market quote stability / one-sided move. They were not selected or evaluated as router features because the fixed prior-season maker-fill labels needed for F1/F2 and frozen F3 training are absent locally. The available November 2026 PBP/box snapshots cannot supply season-complete historical predecision features for those folds.

Strongest counterargument: the parent FBQ-714 report found early-window adverse-selection reduction in some cells but negative fill-conditional maker returns; its shadow cache had only 10 dates. FBQ-729 found no strategy passing all F1/F2/F3 confirmations and no model-selection ROI pass. These findings argue against assuming the proposed route is profitable, but they do not substitute for an FBQ-757 router test.

## Verdict and limitations

**INCONCLUSIVE.** F3 quote/results coverage is sufficient for an execution check, but no strict seasonal maker-versus-taker router can be trained/evaluated without historical quote/fill labels for F1/F2 and a frozen prior-season F3 router fit. No maker ROI claim is made from the cached diagnostic. No taker EDGE claim is made from the logged-model baseline. The required candidate-variable WF tests and the policy-vs-parent/market route comparison therefore remain unestimable.

## Artifacts

- Script: `fbq757_strat_fill_conditional_maker_taker_routing.py`
- Metrics: `fbq757_strat_fill_conditional_maker_taker_routing.json`
- OOS execution-check rows: `fbq757_strat_fill_conditional_maker_taker_routing_preds.csv` (columns `p_model,p_market,outcome,date,gid`; F3 logged-model snapshot only).
- Five-line verified summary appended to `MASTER_FINDINGS.md`.

### Guardrails

- `translated_main_fair` was not read; F3 prices are actual Kalshi bid/ask/mid. No synthetic-ask ROI.
- UTC game starts were converted to America/New_York `slate_date` before coverage and box-score joins; Nov 28–29 excluded; DNPs excluded from NBA execution rows.
- Maker fill simulator used strict `future_min_ask <= limit`; cached maker results are diagnostic only, never promotion evidence.
- No SQLite databases opened; no secrets/environment variables read; no database, live process, model, recorder, or trading API modified or called.
