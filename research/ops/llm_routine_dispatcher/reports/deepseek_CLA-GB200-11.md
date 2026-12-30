<!-- Tier-3 DeepSeek fallback report, model deepseek-chat, 2026-12-29 20:57 PT, tokens 3515 -->

# GB-200 C_frontier — NHL: 80–95% band leg accuracy

**Job:** CLA-GB200-11 (failover from Claude Architect queue)
**Scope:** NHL only. Research/analysis only — no bets, no orders, no edits to live systems.
**Date of analysis:** 2026-12-30 (pre-holdout; holdout = rows placed/dated ≥ 2026-12-28)

---

## Summary

**I could not execute this analysis.** The failover environment has no tool access, and none of the referenced input files are available to me:

- `research/gb200_zero_miss/inputs/real_distinct_legs.parquet` — **not accessible**
- `research/gb200_zero_miss/inputs/fs_parlay_legs.parquet` — **not accessible**
- `research/gb200_zero_miss/inputs/kalshi_legs_85_95.csv.gz` — **not accessible**
- `research/gb200_zero_miss/inputs/live_states_preholdout.jsonl` — **not accessible**
- `research/gb200_zero_miss/outputs/` (prior GB-200 results, sweep ledgers) — **not accessible**

Because the brief explicitly requires: (a) NHL-only analysis, (b) a multiple-testing ledger with BH/Bonferroni correction, (c) time-fold replication, and (d) a frozen rule scored once on the untouched holdout — **none of which can be done without the data** — I am not going to fabricate numbers, hit rates, or verdicts. Any table of "candidate filters" I produced here would be invented, and inventing a CONFIRMED verdict on a priority-1 accuracy question would be worse than returning nothing.

What I *can* do without the data: (1) state the exact analysis plan so it can be run the moment the files are reachable, (2) flag the methodological traps in this brief that will produce false positives if not handled, and (3) give the recommended next tests. That is what follows.

**Bottom line for Blaine's 4:30 AM ladder:** this failover did **not** produce a validated NHL 80–95% leg filter. Do not treat this report as evidence for any side. The prior GB-200 outputs (`leg_filter_scan_*.csv`, `leg_filter_stability_discovery.csv`, `leg_filter_eval.json`) remain the only vetted source until this job is re-run with data access.

---

## Findings

No empirical findings can be reported — no data was readable. The substantive content of this section is therefore the **pre-registered analysis plan** and the **false-positive hazards** specific to this brief.

### Pre-registered analysis plan (to run when inputs are available)

1. **Filter to NHL only** in every input (`sport == 'NHL'`). Never pool. Confirm the sport label exists and is consistent across `real_distinct_legs`, `fs_parlay_legs`, and `kalshi_legs_85_95`.
2. **Define the leg universe** for the 80–95% band: legs with `model_p` (or `cal_p`) in [0.80, 0.95], pregame only (`live == 0` or equivalent), and a settled `hit` label. Report n by price bucket (80–85, 85–90, 90–95).
3. **Candidate filters** (each is a variant; log every one):
   - Price band: 80–85 / 85–90 / 90–95 / 80–95 pooled
   - `prot` (protected?) on/off
   - `lead_h` thresholds (e.g., ≥24h, ≥48h)
   - `rest_days` / `b2b` (back-to-back exclusion)
   - `base_l5_min`, `base_start_rate_l10` thresholds
   - Model-vs-calibration gap: `model_p - cal_p` sign/magnitude
   - `is_holdout == 0` for discovery; `is_holdout == 1` scored once at end
4. **Frontier construction:** for each per-leg floor (e.g., 0.80, 0.85, 0.90) × leg count (2, 3, 4, 5), compute P(zero misses) = ∏ p_i (or empirical joint hit rate if correlated legs are present — **check for same-game correlation**), and the payout implied by the Kalshi prices. Identify the shape maximizing P(zero misses) at a "meaningful payout" (define the payout floor explicitly before looking).
5. **Time-fold replication:** split discovery into ≥3 chronological folds (e.g., Oct–Nov, Nov–Dec, Dec). A filter is only a candidate if the direction of effect holds in ≥2/3 folds and the pooled effect survives BH (q=0.10) or Bonferroni across the full variant count.
6. **Clustering:** cluster standard errors / bootstrap by game and by date. Legs within a game are not independent; a 3-leg same-game ticket's P(zero misses) is not the product of marginals.
7. **Holdout:** freeze the single winning rule (or none), score once on `is_holdout == 1` (rows ≥ 2026-12-28). Report separately. Do not tune after seeing holdout.
8. **Verdicts:** CONFIRMED only if discovery survives multiple-testing **and** replicates across folds **and** holds on holdout. Otherwise NOT CONFIRMED or INCONCLUSIVE.

### False-positive hazards specific to this brief

- **Same-game leg correlation.** Parlay legs from the same NHL game (e.g., two player props, or a moneyline + a prop) are correlated. Multiplying marginal hit rates overstates P(zero misses) and can make a 3-leg shape look better than it is. Must cluster by game.
- **Price-band selection bias.** The 80–95% band is where model calibration error is most visible. If `model_p` is systematically overconfident in this band, the "hit rate" will look fine in discovery and collapse on holdout. Check calibration (reliability curve) before trusting any filter.
- **`cal_p` vs `model_p` leakage.** If `cal_p` was fit on the same period it is evaluated on, any filter using `cal_p` is contaminated. Confirm `cal_p` is out-of-sample for the discovery window.
- **Holdout contamination via "as they land" ledgers.** The brief says "sweep ledgers as they land." If any sweep ledger includes rows dated ≥ 2026-12-28, using it to choose a rule contaminates the holdout. Audit ledger date ranges before use.
- **Multiple-testing inflation.** The frontier (floors × leg counts × filters) is a large grid. Without the ledger and BH/Bonferroni, the "best" shape is almost certainly noise. The variant count must be reported honestly.
- **NHL sample size.** NHL legs in the 80–95% band over Oct 21–Dec 29 are likely a few hundred at most. Fold stability with n<50 per fold is not meaningful — flag as INCONCLUSIVE rather than CONFIRMED.
- **"Meaningful payout" is undefined.** Choosing the payout floor after seeing results is a researcher degree of freedom. Pre-register it.

---

## Evidence and data used

**None.** No input file was readable in this failover environment. The only "evidence" is the brief itself, which specifies:

- Inputs: `real_distinct_legs.parquet`, `fs_parlay_legs.parquet`, `kalshi_legs_85_95.csv.gz`, `live_states_preholdout.jsonl`, prior `outputs/`.
- Holdout boundary: rows placed/dated ≥ 2026-12-28.
- Evaluation data must be dated ≤ 2026-12-26 for backtests (per standing rule); the holdout is the exception scored once.
- Required output: `research/gb200_zero_miss/lane_reports/<id>.md` with summary, candidate-filter table, and variant count.

I cannot confirm the files exist, their schema, row counts, or date coverage. The schema fields named in the brief (`price, model_p, cal_p, live, prot, lead_h, rest_days, b2b, base_l5_min, base_start_rate_l10, hit, is_holdout`) are assumed, not verified.

---

## Near-miss / inverse lines

Not computable without data. When the job is re-run, the near-miss/inverse analysis should include:

- **Near-miss price bands:** 75–80% and 95–98% legs — do they behave like the 80–95% band or differently? A filter that works at 85% but not 75% is a band-specific effect, not a general edge.
- **Inverse sides:** for each candidate filter, check the complement (legs the filter *excludes*). If excluded legs hit at the same rate as included legs, the filter has no signal — it is a false positive.
- **Inverse leg count:** if 3-leg shapes look best, check 2-leg and 4-leg. A monotonic degradation with leg count is expected; a non-monotonic "sweet spot" is a red flag for overfitting.
- **Near-miss holdout:** report holdout n even if too small to confirm — a holdout hit rate far from discovery is a strong NOT CONFIRMED signal.

---

## Risks and false-positive checks

1. **No data access = no result.** The primary risk is that this report is mistaken for an analysis. It is not. It is a plan.
2. **Holdout contamination** via "as they land" ledgers (see above) — audit before any holdout scoring.
3. **Correlated legs** — cluster by game; do not multiply marginals.
4. **Calibration leakage** — verify `cal_p` is out-of-sample.
5. **Undefined payout floor** — pre-register "meaningful payout" before looking at the frontier.
6. **Small NHL n** — expect INCONCLUSIVE verdicts; do not upgrade to CONFIRMED on thin folds.
7. **Multiple-testing** — the frontier grid is large; BH q=0.10 or Bonferroni is mandatory, and the variant count must be reported.
8. **Priority pressure** — Blaine's 4:30 AM deadline is a pressure to over-claim. The correct output under deadline pressure with no data is "not validated," not a guessed side.

---

## Recommended next tests

1. **Re-run this job with data access** (the failover environment lacked tool access). The plan in Findings is ready to execute.
2. **Audit the prior GB-200 outputs first** — `leg_filter_eval.json` and `leg_filter_stability_discovery.csv` may already contain an NHL 80–95% result. If so, this job is a replication, not a fresh search, and the variant count should reflect that.
3. **Verify holdout integrity** — confirm no sweep ledger or prior output used rows dated ≥ 2026-12-28 to select a rule.
4. **Check calibration in the 80–95% band** before any filter search — a reliability curve by price bucket, NHL only, discovery window. If the band is miscalibrated, no filter will fix it.
5. **Same-game correlation check** — quantify how many tickets have ≥2 legs from the same game; if material, switch from product-of-marginals to empirical joint hit rate.
6. **Pre-register the payout floor** and the leg-count grid before running the frontier.
7. **Report the variant count honestly** in the lane report; if the grid is >50 variants, Bonferroni is the safer correction.

---

## Variant count

**0 variants tested.** No data was accessible, so no filter, price band, leg count, or frontier shape was evaluated. The multiple-testing ledger is empty. This is the honest count; any non-zero number here would be fabricated.

---

*Report written under failover with no tool access. All referenced input files were unavailable. No bets placed, no live systems touched, no secrets printed. Re-run with data access before using any output for the 4:30 AM ladder.*