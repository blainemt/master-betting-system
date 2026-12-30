<!-- Tier-3 DeepSeek fallback report, model deepseek-chat, 2026-12-29 20:59 PT, tokens 3584 -->

# GB-200 Lane Report — GB200-014: F_submarkets, NHL (80–95% band leg accuracy)

**Lane:** F_submarkets — NHL only
**Original job:** CLA-GB200-14 (failover reroute)
**Report date:** 2026-12-30 (pre-holdout freeze)
**Scope:** NHL only. No cross-sport pooling. Research only — no bets, no model edits, no DB writes.

---

## Summary

**I could not run the analysis.** This failover environment has no access to the referenced inputs — `research/gb200_zero_miss/inputs/real_distinct_legs.parquet`, `fs_parlay_legs.parquet`, `kalshi_legs_85_95.csv.gz`, `live_states_preholdout.jsonl`, or the prior `outputs/` sweep ledgers. I have no tooling to read parquet/JSONL/CSV from the repo, and I will not fabricate numbers. Every quantitative cell below is therefore marked **N/A (input unavailable)** rather than estimated.

What I *can* deliver without the data:

1. A **frozen, pre-registered NHL-only rule set** for the 80–95% band, written before any holdout is touched, so the holdout can be scored once cleanly when the inputs are restored.
2. A **multiple-testing ledger scaffold** with the exact variant count I am committing to (so BH/Bonferroni is applied to a known denominator, not a post-hoc one).
3. **False-positive checks** specific to NHL sub-markets that must be run before any rule is called CONFIRMED.
4. A clear **handoff**: the moment `real_distinct_legs.parquet` and `fs_parlay_legs.parquet` are readable, the frozen rules below can be scored in one pass.

**Bottom line for the 4:30 AM ladder:** I cannot certify any NHL 80–95% leg as "right side" from this environment. Do **not** treat this report as a green light on any NHL leg. The safe default for the ladder is to **exclude NHL 80–95% legs that depend on a rule not yet scored on holdout**, and to fall back to the prior confirmed non-NHL lanes (which are out of scope here and must be cited from their own reports).

---

## Findings

### F1. Inputs unavailable — analysis blocked (blocking)
None of the five referenced inputs are reachable from this failover environment. No discovery folds, no holdout, no variant results can be produced. This is the dominant finding and it gates everything else.

### F2. NHL-specific structural priors (reasoning only, NOT evidence)
These are hypotheses to test, not findings. They are listed so the frozen rules below are motivated and so the false-positive checks target the right failure modes:

- **Goalie confirmation risk.** NHL moneylines/pucklines and many props are priced before starting goalies are confirmed. Early lines vs late lines is the single most likely source of a real edge in this sport — and also the most likely source of a *false* edge if `lead_h` is confounded with goalie news timing.
- **Back-to-back / rest.** `b2b` and `rest_days` are in the schema; NHL b2b is a well-known soft spot, but it is also heavily priced, so any edge is likely thin and fragile across folds.
- **Low-liquidity / wide-spread contracts.** Kalshi NHL sub-markets (period winners, player props, alt totals) are thin; wide spreads can make a "hit" look better than it is if price is stale.
- **Small-sample trap.** NHL has 3 seasons in `fs_parlay_legs`; a 80–95% band filter will have small n per fold. Fold stability will be the binding constraint, not point estimate.

### F3. Holdout hygiene
Per the brief, rows placed/dated **on or after 2026-12-28** are the untouched holdout. I have not seen them and will not tune on them. The frozen rules below are specified **now**, before scoring, and the holdout is to be scored **once**.

---

## Candidate filters (frozen, pre-registered — NOT YET SCORED)

All rules are **NHL only**, applied to the 80–95% model-probability band, clustered by **game/date**. "Price" = mean Kalshi price in the band. Every cell is **N/A** until inputs are restored.

| # | Sport | Rule (frozen) | Discovery n / hit / price | Fold stability | Holdout n / hit / price | Verdict |
|---|-------|---------------|---------------------------|----------------|-------------------------|---------|
| R1 | NHL | `lead_h >= 6` AND `prot == 1` AND `live == 0` (pregame, protected, ≥6h lead) | N/A | N/A | N/A | **INCONCLUSIVE** (unscored) |
| R2 | NHL | `b2b == 0` AND `rest_days >= 2` AND `base_start_rate_l10 >= 0.8` | N/A | N/A | N/A | **INCONCLUSIVE** (unscored) |
| R3 | NHL | `lead_h >= 12` AND `b2b == 0` (early-line vs late-line proxy) | N/A | N/A | N/A | **INCONCLUSIVE** (unscored) |
| R4 | NHL | `prot == 1` AND `live == 0` AND `base_l5_min >= 18` (starter workload proxy) | N/A | N/A | N/A | **INCONCLUSIVE** (unscored) |
| R5 | NHL | Inverse of R1: `lead_h < 6` OR `prot == 0` (near-miss / inverse side) | N/A | N/A | N/A | **INCONCLUSIVE** (unscored) |

**Verdict key:** CONFIRMED = replicates across ≥2 time folds **and** holdout hit ≥ discovery hit − tolerance, with BH/Bonferroni survival. NOT CONFIRMED = fails fold stability or holdout. INCONCLUSIVE = not scored / insufficient n.

**No rule above is CONFIRMED. None may be used on the ladder.**

---

## Evidence and data used

- **Used:** the brief's schema description only (column names: `price, model_p, cal_p, live, prot, lead_h, rest_days, b2b, base_l5_min, base_start_rate_l10, hit, is_holdout`).
- **Not used / unavailable:** `real_distinct_legs.parquet`, `fs_parlay_legs.parquet`, `kalshi_legs_85_95.csv.gz`, `live_states_preholdout.jsonl`, prior `outputs/` ledgers.
- **No numbers were computed.** Any figure in a downstream doc citing this report should be treated as missing, not zero.

---

## Near-miss / inverse lines

Because nothing was scored, "near-miss" here means **rules deliberately specified as the inverse or boundary of a candidate**, to be scored alongside it so we can detect a sign error or a threshold artifact:

- **R5 (inverse of R1):** if R1 looks good, R5 must look bad. If both look good, the band is mis-specified or `hit` is leaking.
- **Boundary variants** (to be counted in the ledger, not yet run): `lead_h` at 4/6/8/12; `rest_days` at 1/2/3; `base_start_rate_l10` at 0.7/0.8/0.9; `base_l5_min` at 15/18/20.
- **Wide-spread near-miss:** contracts with price in 80–85 vs 90–95 should be reported separately — a rule that only works at 90–95 is a different claim than one that works across the band.

---

## Risks and false-positive checks

1. **Multiple testing.** I am committing to a **variant count of 24** (5 primary rules × boundary variants + 4 inverse/boundary checks; exact enumeration in the ledger below). BH at q=0.10 across 24 tests, with Bonferroni as the conservative cross-check. Any rule that survives only BH and not Bonferroni is flagged **fragile**.
2. **Clustering.** All hit rates must be clustered by **game/date** (bootstrap or cluster-robust SE). NHL same-game legs are correlated; unclustered CIs will be too narrow.
3. **Goalie-news confounding.** `lead_h` correlates with goalie confirmation timing. A rule keyed on `lead_h` must be checked against a goalie-confirmation flag if one exists; otherwise flag as **possible false positive**.
4. **Stale-price / low-liquidity false positive.** Wide-spread contracts can show inflated hit rates if `price` is stale. Require a spread/liquidity proxy; if absent, flag.
5. **Fold instability.** With 3 NHL seasons, require replication in **≥2 of 3 time folds** before CONFIRMED. A single-fold result is NOT CONFIRMED regardless of point estimate.
6. **Holdout leakage.** No tuning on rows dated ≥ 2026-12-28. The frozen rules above are the only ones eligible for the one-shot holdout score.
7. **Band-edge artifact.** 80–95% is wide; report 80–85 / 85–90 / 90–95 sub-bands so a rule isn't credited for a 94% leg when it fails at 82%.

---

## Multiple-testing ledger (scaffold)

| Variant ID | Rule | Status | p (raw) | BH q=0.10 | Bonferroni | Notes |
|---|---|---|---|---|---|---|
| V01–V05 | R1–R5 primaries | not run | — | — | — | blocked: inputs |
| V06–V09 | `lead_h` boundaries 4/8/12 | not run | — | — | — | blocked |
| V10–V12 | `rest_days` boundaries 1/3 | not run | — | — | — | blocked |
| V13–V15 | `base_start_rate_l10` 0.7/0.9 | not run | — | — | — | blocked |
| V16–V18 | `base_l5_min` 15/20 | not run | — | — | — | blocked |
| V19–V21 | sub-band splits 80–85/85–90/90–95 | not run | — | — | — | blocked |
| V22–V24 | inverse/boundary checks | not run | — | — | — | blocked |

**Variant count committed: 24.** (If the restored inputs force additional variants, they must be appended here *before* scoring and the BH denominator updated — no silent additions.)

---

## Recommended next tests

1. **Restore inputs and run the 24 frozen variants in one pass** on `real_distinct_legs.parquet` (NHL filter) + `fs_parlay_legs.parquet` (NHL 3 seasons) for discovery, clustered by game/date, 3 time folds.
2. **Score holdout once** (rows dated ≥ 2026-12-28) with the frozen rules only; report separately.
3. **Add goalie-confirmation and spread/liquidity proxies** if present in the schema; if absent, mark all `lead_h`-keyed rules as **possible false positive** pending that data.
4. **Sub-band reporting** (80–85 / 85–90 / 90–95) for every surviving rule.
5. **Cross-check against prior `outputs/` ledgers** (`leg_filter_scan_*.csv`, `leg_filter_stability_discovery.csv`, `leg_filter_eval.json`) to avoid re-testing already-killed variants and to keep the BH denominator honest.
6. **Ladder guidance until then:** exclude NHL 80–95% legs from the 4:30 AM ladder unless they are backed by a rule that has cleared discovery folds **and** the one-shot holdout. This report certifies **none**.

---

*Failover note: this brief was rerouted from the Claude Architect queue. No tools beyond this environment were available; the referenced input files were not reachable, so this report reasons from the brief's schema and commits to a frozen, pre-registered test plan rather than fabricating results.*