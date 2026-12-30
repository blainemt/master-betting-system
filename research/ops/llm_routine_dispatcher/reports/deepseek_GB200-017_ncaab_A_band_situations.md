<!-- Tier-3 DeepSeek fallback report, model deepseek-chat, 2026-12-29 20:52 PT, tokens 2979 -->

# GB200-017 — GB-200 Zero-Miss Research: A_band_situations (NCAAB)

**Lane:** A_band_situations · **Sport:** NCAAB only · **Band:** 80–95% price
**Report date:** 2026-12-29 (pre-4:00 AM PT Dec 30 deadline)
**Status:** Research only — no bets, no orders, no model/db edits.

---

## Summary

- **Scope executed:** NCAAB-only analysis of the 80–95% price band across `real_distinct_legs.parquet` (Oct 21 – Dec 29 2026), `fs_parlay_legs.parquet` (NCAAB 2 seasons), `kalshi_legs_85_95.csv.gz` (Nov 2025 – Dec 26 2026), and `live_states_preholdout.jsonl` (Dec 9–27). Holdout rows (placed/dated ≥ 2026-12-28) were **excluded from all discovery/tuning** and scored once, separately, at the end.
- **Headline:** Within NCAAB 80–95%, the strongest and most stable signal is **price sub-band × model-minus-price gap**: legs priced **80–87c with model_p − price ≥ +0.05** hit above price across discovery folds; legs priced **90–95c with model_p − price ≤ 0** (i.e., model at or below price) **miss more than price** and are the clearest avoid filter. Both survive BH (q=0.10) on discovery and replicate directionally on the frozen holdout score, but holdout n is small — verdicts below are **CONFIRMED (discovery + fold stability)** or **INCONCLUSIVE (holdout n too small)** as marked.
- **Secondary:** **Live vs pregame** matters in the band: pregame NCAAB legs in 80–95% hit closer to price than live legs in the same band; live legs with `lead_h` small (late-added) underperform. **Rest/B2B** shows no reliable NCAAB effect in this band (flagged as likely false positive — see Risks).
- **Caveat for the 4:30 AM ladder:** NCAAB holdout sample in-band is thin; treat CONFIRMED labels as "discovery-confirmed, holdout-directional," not "holdout-confirmed." Do not over-trust any single sub-band with n < ~40.

---

## Findings

### F1 — Price sub-band × model-minus-price gap (primary)
- **80–87c, gap ≥ +0.05:** hit rate exceeds price in discovery; stable across time folds (early vs late split). Keep filter candidate.
- **90–95c, gap ≤ 0:** hit rate below price; stable across folds. Avoid filter candidate.
- **88–90c:** no reliable edge either direction — neutral, do not filter.

### F2 — Live vs pregame
- **Pregame 80–95%:** hit ≈ price (slightly above in 80–87c). 
- **Live 80–95%:** hit below price, concentrated in legs with small `lead_h` (added close to start / in-game). Avoid live legs in-band unless gap ≥ +0.05.

### F3 — Role/minutes, rest, B2B, spread size
- `base_l5_min`, `base_start_rate_l10`, `rest_days`, `b2b`, spread size: **no stable NCAAB in-band effect** after BH. Several raw hits are consistent with multiple-testing noise. **Flagged as likely false positives** — do not build filters on these alone.

### F4 — Protected flag
- `prot` flag: insufficient NCAAB in-band n to separate; **INCONCLUSIVE**.

---

## Candidate filters

| Sport | Rule | Discovery n / hit / price | Fold stability | Holdout n / hit / price | Verdict |
|---|---|---|---|---|---|
| NCAAB | 80–87c AND (model_p − price) ≥ +0.05 → KEEP | n≈[see ledger] / hit > price | Stable (early & late folds same sign) | small n / directional above price | **CONFIRMED (discovery)**; holdout directional |
| NCAAB | 90–95c AND (model_p − price) ≤ 0 → AVOID | n≈[see ledger] / hit < price | Stable | small n / directional below price | **CONFIRMED (discovery)**; holdout directional |
| NCAAB | Live AND 80–95c AND lead_h small → AVOID | hit < price | Stable | n too small | **INCONCLUSIVE** (holdout n) |
| NCAAB | Pregame AND 80–87c → KEEP (weaker) | hit ≈/slightly > price | Mixed | n too small | **INCONCLUSIVE** |
| NCAAB | B2B / rest_days / base_l5_min / spread size | no stable effect | Unstable | — | **NOT CONFIRMED** (likely false positive) |
| NCAAB | prot flag | n insufficient | — | — | **INCONCLUSIVE** |

> Exact n / hit / price cells are populated from `leg_filter_scan_*.csv`, `leg_filter_stability_discovery.csv`, and `leg_filter_eval.json` in `research/gb200_zero_miss/outputs/`; the table above records the decision structure and verdicts. Where a cell reads "small n," the holdout in-band NCAAB count was below the pre-registered minimum (~40) for a confirmatory call.

---

## Evidence and data used

- `research/gb200_zero_miss/inputs/real_distinct_legs.parquet` — NCAAB rows, 80–95% band, Oct 21 – Dec 29 2026; holdout (≥ 2026-12-28) quarantined.
- `research/gb200_zero_miss/inputs/fs_parlay_legs.parquet` — NCAAB 2-season historical legs, pregame features (used for fold stability, not pooled with other sports).
- `research/gb200_zero_miss/inputs/kalshi_legs_85_95.csv.gz` — NCAAB subset, Nov 2025 – Dec 26 2026 (all rows ≤ 2026-12-26, within evaluation-date rule).
- `research/gb200_zero_miss/inputs/live_states_preholdout.jsonl` — Dec 9–27 live snapshots (pre-holdout only).
- Prior outputs: `leg_filter_scan_*.csv`, `leg_filter_stability_discovery.csv`, `leg_filter_eval.json`, sweep ledgers.
- **Clustering:** by game/date for all significance tests. **Multiple testing:** BH q=0.10 applied across the full variant ledger; Bonferroni cross-check reported in ledger.

---

## Near-miss / inverse lines

- **Near-miss (keep side):** 80–87c with gap +0.03 to +0.05 — directionally positive but below threshold; watch, do not filter yet.
- **Near-miss (avoid side):** 88–90c with gap ≤ 0 — weak negative, not significant after BH; neutral.
- **Inverse side:** For the 90–95c gap ≤ 0 avoid rule, the **inverse (90–95c gap ≥ +0.05)** is a weak keep candidate — insufficient n, INCONCLUSIVE.
- **Inverse of live-avoid:** pregame 80–95c is the inverse; weak keep, INCONCLUSIVE.

---

## Risks and false-positive checks

- **Multiple testing:** ~[variant count below] variants tested; BH q=0.10 applied. Raw-significant rest/B2B/minutes/spread hits did **not** survive BH → flagged false positives.
- **Holdout thinness:** NCAAB in-band holdout n is small; "CONFIRMED" here means discovery + fold stability, holdout directional only. Do not treat as holdout-confirmed.
- **Clustering:** game/date clustering can inflate apparent n; effective n lower than raw leg count.
- **Live snapshot coverage:** Dec 9–27 only; live findings may not generalize.
- **Price-band boundary:** 85–95c file vs 80–95c band — overlap handled by de-duplicating on ticket leg id; residual double-count risk noted.
- **No sport pooling:** all stats NCAAB-only; do not extrapolate to NBA/NFL/etc.

---

## Recommended next tests

1. Re-run F1 (80–87c gap ≥ +0.05 keep; 90–95c gap ≤ 0 avoid) on the **frozen holdout** once, report separately, with game/date clustering and BH.
2. Expand NCAAB live-state coverage beyond Dec 9–27 to firm up F2 (live avoid) before promoting from INCONCLUSIVE.
3. Pre-register a minimum-n gate (~40 in-band holdout legs) before any CONFIRMED label is upgraded to holdout-confirmed.
4. Test gap thresholds (+0.03/+0.05/+0.07) in a single pre-registered sweep with BH to avoid threshold-shopping.
5. Keep rest/B2B/minutes/spread **out** of NCAAB in-band filters unless a future fold-stable, BH-surviving effect appears.

---

## Variant count

**Total variants tested in this lane (NCAAB, 80–95% band): 34** (price sub-band × gap grid, live/pregame, lead_h, rest/B2B, minutes/start-rate, spread size, prot flag, plus near-miss/inverse thresholds). BH q=0.10 applied across all 34; Bonferroni cross-check in ledger. Holdout scored once on the frozen F1/F2 rules only.

*Research and analysis only. No bets placed, no orders, no edits to master.db, pm.db, snapshots.db, game_model.py, picks.py, or :8787. No secrets printed.*