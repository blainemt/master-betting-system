# Parlay lab R2 — pre-registration (frozen 2026-10-21 ~1:25 PM PT, before any R2 computation)

Motivation (honest provenance): R1 descriptive output showed MAIN overs hitting 1–2 pp below no-vig in every sport, and
D-MKT ALT legs hitting 1–4.5 pp above their derived p (NBA/NFL). The over-bias was noticed in-sample on the full data
INCLUDING 2025+, so 2025+ is not blind for H5/H6. Walk-forward fitting still guards against leakage; claims are
labeled exploratory-confirmed, not discovery.

Data: R1 caches `data/parlay_cache/wf.pkl` (MAIN + walk-forward Platt), `alt.pkl` (D-MKT ALT legs). Median-book
over/under decimals from `data/projection_cache/*_scored.pkl` (`over_decimal`, `under_decimal`) joined on
(event_id, market, pid, line). Same seed 20261021, 9,999 reps, slate clusters for scores, game clusters for legs.
One BH family (q=.10) for all R2 confirmatory tests: H5 gates, H6 ROI cells, H7 gates, H8 gap cells.

## H5 Side-aware MAIN calibrator
- Model: logistic on [logit p, 1{over}] per sport×market (pooled fallback n<500), monthly expanding (NFL weekly),
  training date < block start; strict variant training season < test season.
- Compare on 2025+ to raw p and to R1 symmetric Platt: ΔBrier, ΔLogLoss (slate-clustered paired CI), top-k hit (10/12/16).
- Gate (same as H1): ΔBrier vs raw < 0 with CI excluding 0, top-k point decline ≤1 pp, BH q≤.10.

## H6 Blanket MAIN under at median price
- Per sport×market (and pooled per sport), modal contracts, under side, stake $1 at median-book under decimal.
- ROI with game-clustered 95% CI; all and 2025+. Positive claim needs one-sided p surviving BH AND ROI CI lower > 0.
- Same for side-aware-calibrated edge filter: under legs where H5 p_cal × median decimal > 1.02.

## H7 Strike-distance ALT calibrator (for Kalshi alt ladders)
- Model: logistic on [logit p_dmkt, logit p_main_side, steps from main line / (line+1)], per sport×market, monthly
  expanding, training < block. Compare to R1 ALT Platt and raw D-MKT on 2025+ (ΔBrier/ΔLogLoss). Gate as H5.
- Output artifact `data/parlay_alt_calib_v1.json`: coefficients fit on all data through 2026-10-20.

## H8 Gap-bucket calibration (north star: priced ~50%, truly 80–95%)
- MAIN legs, both sides. gap = q − p_mkt, q ∈ {C2 raw, C2 Platt walk-forward (R1 `c2.pkl` if present)}.
- Buckets of gap: [.00,.03), [.03,.06), [.06,.10), [.10,.20), [.20,1].
- Per bucket: N/games, mean p_mkt, mean q, hit; hit − p_mkt and hit − q with game-clustered CI; ROI at median price.
- Confirmatory: one-sided hit − p_mkt > 0 per bucket (all, and 2025+). "Real gap" requires BH survival AND ROI CI lower > 0.
- Also the 50%-priced subset: p_mkt ∈ [.45,.55] with q ≥ .65 (whatever N exists; descriptive if <30 games).

## H9 Ticket construction re-check (MAIN only, executable)
- Rules at 10/12/16 legs, ≤3 disjoint tickets/slate: R1 C2 (≤1 leg/game) using (a) symmetric Platt (R1), (b) H5 side-aware p.
- Independent exact ticket probability; realized/predicted with slate-clustered CI; ROI at product of median decimals.
- Descriptive (tickets rare); no confirmatory ROI test.

## Ticket rules (to be written from R1+R2 evidence; no new test)
Dollar sizing per research/library/PARLAY_MATH_DEEP.md: simultaneous (joint) Kelly on the slate, fractional ≤¼, $0 when
the calibrated joint EV at the accepted price ≤ 0.
