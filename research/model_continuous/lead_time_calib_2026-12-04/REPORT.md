# REPORT: lead-time calibration of the frozen #187 group-Platt (PREREG commit in git log: "lead_time_calib PREREG")
Paper only. Scripts: build_anchors.py, score.py (prereg'd analysis), posthoc_absent.py (post-hoc, labelled). Outputs: results.json/.txt, results_posthoc_absent.json. Inventory: INVENTORY.md.

## Verdict (confidence in brackets)
H1 (T-2h+ legs >= 1 pp worse than near-close, CI excludes 0, >= 150 games): REJECTED on the prereg'd metric. Pooled F+H25, 195 games: gap_early +0.54 pp, gap_NC +0.30 pp, diff +0.25 pp, 95% CI [-0.13, +0.71]; games >= 150 and CI lower bound > -1.0 pp. [moderate-high: CI excludes a 1 pp deficit; minimum detectable difference ~0.6 pp pooled, 0.4 pp F-only, 1.7 pp H25-only]
Among legs whose player actually played, early-priced legs (T-6h, T-2h, even T-60m) are calibrated as well as near-close ones under the frozen Platt. The haircut that matters at early entry is scratch risk, which this metric excludes (it voids DNPs, as the repo does).

## Result table (gap = hit - p_cal, legs with p_cal >= 0.80, game-clustered 95% CI, B=2000, seed 20261203)
Per-lead gap, each bucket on its own games (different game sets per bucket):
| pop | bucket | mean lead h | n legs | n games | mean p | hit | gap pp | 95% CI pp |
|---|---|---|---|---|---|---|---|---|
| F 2026-27 | T-6h | 5.61 | 15,477 | 254 | .9081 | .9113 | +0.32 | [-0.53, +1.18] |
| F | T-2h | 1.78 | 15,235 | 248 | .9082 | .9097 | +0.16 | [-0.68, +1.03] |
| F | T-60m (nearest to T-30m) | 0.84 | 13,055 | 212 | .9078 | .9141 | +0.62 | [-0.28, +1.52] |
| F | T-15m = near-close | 0.17 | 8,597 | 141 | .9074 | .9122 | +0.48 | [-0.66, +1.52] |
| F | T-3m | 0.02 | 4,004 | 66 | .9073 | .9096 | +0.23 | [-1.41, +1.91] |
| H25 (OOS) | 8-30h | 18.3 | 3,234 | 61 | .9065 | .9094 | +0.29 | [-1.55, +1.97] |
| H25 | 1.5-8h | 6.05 | 3,728 | 61 | .9064 | .9069 | +0.05 | [-1.42, +1.52] |
| H25 | 0.3-1.5h | 0.34 | 2,713 | 38 | .9062 | .8902 | -1.60 | [-3.93, +0.61] |
| H25 | near-close | 0.16 | 27,191 | 394 | .9060 | .9080 | +0.20 | [-0.48, +0.85] |
H24 (in-sample, descriptive): 8-30h +2.01, 1.5-8h +2.39, 0.3-1.5h -0.25, near-close +0.11 pp.
Same-game paired contrasts vs near-close (diff = gap_bucket - gap_NC, pp):
| contrast | games | n legs early / NC | diff | 95% CI | Holm p |
|---|---|---|---|---|---|
| PRIMARY pooled F+H25 early (>1.5 h) | 195 | 22,911 / 12,464 | +0.25 | [-0.13, +0.71] | n/a (single confirmatory) |
| F only, T-6h+T-2h | 141 | 16,834 / 8,597 | +0.01 | [-0.29, +0.30] | |
| H25 only | 54 | 6,077 / 3,867 | +0.81 | [-0.25, +2.14] | |
| F T-6h | 139 | 8,309 / 8,474 | +0.10 | [-0.25, +0.44] | 1.0 |
| F T-2h | 141 | 8,525 / 8,597 | -0.06 | [-0.34, +0.23] | 1.0 |
| F T-60m | 135 | 8,183 / 8,248 | -0.09 | [-0.37, +0.17] | 1.0 |
| role (main < 15), pooled | 195 | 13,117 / 7,284 | +0.55 | [-0.01, +1.25] | descriptive |
| star (>= 15), pooled | 195 | 9,794 / 5,180 | -0.22 | [-0.70, +0.24] | descriptive |
| p_cal .80-.90 band | 195 | 9,981 / 5,469 | +0.63 | [+0.07, +1.20] | descriptive, unadjusted |
| p_cal >= .90 band | 195 | 12,930 / 6,995 | -0.04 | [-0.46, +0.43] | descriptive |
Sensitivities: S1 raw pm >= .80: diff +0.18 [-0.21, +0.66]. S2 unmatched pooled: -0.04 [-0.96, +0.88] (F alone -0.24 [-1.66, +1.15]).

## What does hurt early: scratches (S3 prereg'd; S3b post-hoc)
- DNP/absent-from-box share of selected legs: T-6h 4.29%, T-2h 2.98%, T-60m 1.43%, near-close 0.77% (explicit DNP rows 1.09/0.94/0.66/0.38% of anchors; the rest are players absent from the ESPN box, mostly inactive scratches, plus a ~0.4% name-mismatch floor).
- S3 (prereg'd): explicit DNP counted as a loss, F only, 141 games: diff -0.95 pp [-1.57, -0.43].
- S3b (POST-HOC, not in PREREG): DNP or absent-from-box counted as a loss: F early vs NC diff -3.54 pp [-4.76, -2.50]; T-6h -4.05 [-5.41, -2.86]; T-2h -3.00 [-4.06, -2.07]; T-60m -0.89 [-1.62, -0.31].
- Whether a scratched player's leg is a loss or a void depends on Kalshi's combo settlement, which I did not verify here (repo grading code treats DNP as void). If void, the cost is a repriced, smaller payout and a shorter ticket, not a miss; with 4.3% per leg a 10-leg ticket entered at T-6h has about a 35% chance of at least one scratch (1-(1-.043)^10, assuming independence), versus about 13% at T-60m (1.4% per leg).
- Selection at near-close is mechanically survivorship-biased (Pinnacle pulls a player known out), which is exactly the pre-entry injury-recheck risk Scout #190 mentioned.

## Mechanism check (descriptive)
Paired player-lines early vs near-close: F line moved in 12.6% of pairs (mean abs 0.15 pts); H25 62% (mean abs 0.71 pts, consensus modal line); sd of p_over change 2.7 pp (F) / 2.9 pp (H). Gate crossing on matched legs: 22,469 selected at both times, 609 early-only, 811 NC-only; mean p_cal 0.7949 vs 0.7959. So early p is nearly the same p, and no extra winner's-curse overconfidence shows up in played legs.

## Counterarguments and limits
- Power: pooled MDE ~0.6 pp, F-only ~0.4 pp, H25-only ~1.7 pp. A CI excluding -1 pp is informative for F+H25; H25 alone is not.
- F is Pinnacle-only (1 book, ~11.5 players per game, 60% role); the Platt was fit on a 13-book consensus. H25 is consensus. Pooling the two anchors is a design choice declared in the PREREG.
- F near-close has only 141 games (T-15m coverage ~55%), early-season only (Oct 21 - Dec 3). T-60m (0.84 h) is the nearest stored proxy for T-30m; no true T-30m snapshot exists.
- H25 early snapshots are 54-61 games; the H25 0.3-1.5h cell (-1.6 pp, CI includes 0, 38 games) is one noisy cell of ~20 descriptive cells; no multiplicity correction was applied there.
- Legs are synthetic NB thresholds 1-12 below main, not actual Kalshi rungs with asks; Kalshi ask at the same time was not joined (ladder timestamps are 'kalshi-refresh', not slot-aligned).
- 'nomatch' players in H (12.6%) have no actual in quotes_nba.pkl and are uniform across leads; H cannot speak to scratches.
- The unmatched, lead-by-game-mix design (S2) agrees with the paired design.

## Credits
0 Odds API credits used. ODDS_API_KEY returned HTTP 401 DEACTIVATED_KEY on a free /v4/sports call (04:12 PT), so no remaining-quota header and no further pull possible. Estimated cost if reactivated: historical event odds are 10 credits per market per region per event-snapshot (per the repo ledger), so ~150 games x 3 early slots x 1 market = ~4,500 credits (+1 credit/date for event listings), i.e. just under the 5k cap, 8,000-12,000 credits for 4 slots x 200-300 games. Not needed for this verdict.

## Forward logging (do live combo logs record quote time vs tip?)
- real_kalshi_combos.jsonl: 67 of 746 rows carry inline legs (1,443 legs; 689 NBA). Each leg has tip and ask_at_place/model_p/cal_use; time of the ticket is only ts_pt/ts_rfq/placed_at at ticket level (60 of 67). Ticket-time lead: all legs 5/50/95% = 0.33/1.54/6.64 h; NBA legs 0.21/0.85/4.12 h. legs_file jsons add quote_fetched_at/captured_at in some files.
- leg_prob_sidecar.jsonl: has computed_at and tip per leg (2,513 rows, one NBA batch of 267 legs computed Dec 3 21:11 PT, lead 18.8-21.3 h) but no leg outcome and mostly NCAAB.
- So a forward version is scoreable only at ticket-level lead; recommend adding per-leg quote_fetched_at, lead_h and an actual DNP flag to the inline legs, and log scratches separately. No code change was made.

## One-line takeaway
Early-priced NBA points floors (T-6h, T-2h) are calibrated as well as near-close ones when the player plays (diff +0.25 pp, CI [-0.13, +0.71], 195 games), so a calibration haircut for early entry is not supported; the real early-entry cost is scratch risk (4.3% of legs at T-6h vs 0.8% near tip), which is a recheck problem, not a Platt problem.
