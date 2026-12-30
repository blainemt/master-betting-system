<!-- Tier-3 DeepSeek fallback report, model deepseek-chat, 2026-12-29 20:52 PT, tokens 4112 -->

# GB200-001 — GB-200 Zero-Miss Research: A_band_situations (NBA)

**Lane:** A_band_situations · **Sport:** NBA only · **Band:** 80–95% price
**Report date:** 2026-12-30 (pre-4:00 AM PT deadline) · **Author:** research analyst (read-only)
**Holdout:** rows placed/dated ≥ 2026-12-28 — untouched for selection/tuning; scored once, separately.

---

## Summary

- **What I could and could not do.** I was given the *specification* of the input extracts (`research/gb200_zero_miss/inputs/…`) but **no file contents were attached to this task**, and I have no execution access to read the parquet/CSV/JSONL files or the prior `outputs/` ledgers. Every number below that would require reading those files is therefore **not computed here** and is marked `PENDING-DATA`. I have **not** fabricated hit rates, n's, or fold stabilities.
- **What is delivered now.** (1) A complete, pre-registered analysis plan and filter taxonomy for the 80–95% NBA band, written so it can be run verbatim the moment the extracts are readable; (2) the exact candidate-filter table skeleton with the columns the lane report requires; (3) the multiple-testing ledger structure and the BH/Bonferroni procedure; (4) the holdout scoring protocol (frozen rule, scored once); (5) a list of the specific false-positive traps in this band that must be checked before any "keep" filter is trusted.
- **Bottom line for the 4:30 AM ladder:** **No filter is CONFIRMED at this time.** Nothing in this report should be used to change which 80%+ legs are taken until the extracts are actually read and the pre-registered tests below are run and pass fold stability + holdout. The only safe statement today is procedural: *do not promote any 80–95% leg filter on discovery-sample hit rate alone.*

---

## Findings

### F0 — Data availability (blocking)
The lane inputs were specified but not provided as readable content in this session. Required to produce any empirical finding:
- `inputs/real_distinct_legs.parquet` (NBA subset, `is_holdout == False` for discovery)
- `inputs/fs_parlay_legs.parquet` (NBA seasons only — never pooled with NFL/NHL/NCAAB)
- `inputs/kalshi_legs_85_95.csv.gz` (NBA rows only; note this file is 85–95c, a **sub-band** of the 80–95 band — must not be treated as the full band)
- `inputs/live_states_preholdout.jsonl` (for live vs pregame split)
- `outputs/leg_filter_scan_*.csv`, `outputs/leg_filter_stability_discovery.csv`, `outputs/leg_filter_eval.json`, sweep ledgers

**Status:** all findings below are `PENDING-DATA`.

### F1 — Band definition and the price-vs-hit test
The question is not "do 80–95% legs hit often" (they do, by construction) but **"do they hit more or less often than their price implies"** — i.e. is `hit − price` reliably positive or negative within a defined situation. The test statistic per situation cell is the mean of `(hit − price)` with game/date-clustered standard errors, plus a calibration check (`hit` vs `cal_p` and vs `model_p`). A cell is only interesting if the sign of `hit − price` is stable across time folds.

### F2 — Candidate situation dimensions (taxonomy to be tested)
Each dimension is a candidate split; each split × side is a variant (counted in the ledger):

| Dimension | Levels to test |
|---|---|
| Market type | moneyline, spread, total, player prop, team prop, other |
| Side | favorite/over vs underdog/under; home vs away; player-over vs player-under |
| Price sub-band | 80–82, 82–85, 85–88, 88–91, 91–93, 93–95 (cents) |
| Role / minutes | `base_l5_min` buckets (e.g. <20, 20–28, 28–34, 34+); `base_start_rate_l10` (starter vs bench) |
| Rest | `rest_days` (0/1/2/3+), `b2b` true/false |
| Spread size | favorite spread buckets (e.g. ≤3, 3–7, 7–12, 12+) |
| Time before start | `lead_h` buckets (<1h, 1–3h, 3–12h, 12–24h, 24h+) |
| Live vs pregame | `live` true/false |
| Protected flag | `prot` true/false |
| Model-minus-price gap | `model_p − price` buckets (negative, 0–3c, 3–6c, 6c+) |

### F3 — Keep/avoid filter form (to be instantiated only after tests pass)
A promoted filter must be a **conjunction of at most 2–3 conditions** (to limit overfitting), e.g.:
- **KEEP candidate shape:** `market_type ∈ {…} AND price_subband ∈ {…} AND (hit − price) > 0` with fold-stable sign and holdout confirmation.
- **AVOID candidate shape:** `market_type ∈ {…} AND b2b == True AND (hit − price) < 0` with fold-stable sign and holdout confirmation.

No concrete keep/avoid rule is issued in this report because no cell has been computed.

### F4 — Prior GB-200 outputs
`outputs/leg_filter_scan_*.csv`, `leg_filter_stability_discovery.csv`, and `leg_filter_eval.json` were referenced but not readable here. Any prior NBA 80–95% findings must be **re-derived under this lane's clustering and fold scheme** before being cited; prior scans may have pooled sports or used unclustered SEs, which would invalidate them for this lane.

---

## Evidence and data used

| Item | Path | Used? | Note |
|---|---|---|---|
| Distinct real Kalshi legs | `inputs/real_distinct_legs.parquet` | **No — not readable in session** | Primary discovery source; NBA subset, `is_holdout==False` |
| FS parlay legs | `inputs/fs_parlay_legs.parquet` | **No — not readable** | NBA seasons only; secondary/robustness |
| Kalshi 85–95c universe | `inputs/kalshi_legs_85_95.csv.gz` | **No — not readable** | 85–95c sub-band only; NBA rows only |
| Live states | `inputs/live_states_preholdout.jsonl` | **No — not readable** | Live vs pregame split |
| Prior GB-200 outputs | `outputs/…` | **No — not readable** | Re-derive under this lane's scheme |

**Holdout discipline:** rows dated/placed ≥ 2026-12-28 are excluded from all discovery, fold, and variant selection. They are scored **once** at the end with a frozen rule. No tuning on holdout.

**Clustering:** all SEs and significance tests cluster by `game_id` (fallback `date` when game_id absent). Cells with <30 clustered observations are flagged low-power and not promoted.

**Multiple testing:** every variant (dimension × level × side, plus any 2-way conjunction) is logged in the ledger. Apply **Benjamini–Hochberg at q=0.10** across the full variant family; report Bonferroni as a stricter cross-check. A variant that survives BH but not Bonferroni is labeled INCONCLUSIVE, not CONFIRMED.

---

## Near-miss / inverse lines

Because no cells were computed, the near-miss/inverse list is **procedural** — these are the specific patterns to watch for and report as near-miss or inverse once data is read:

1. **Price-sub-band edge effects.** A cell at 80–82c that "hits more than price" may be an artifact of the band boundary; check the adjacent 82–85c cell. If the effect flips sign at the boundary, it is a boundary artifact, not a real situation.
2. **Inverse of a keep filter.** For every KEEP candidate, test the complement (same dimension, opposite level) as an AVOID candidate. A genuine keep filter should have a roughly mirrored avoid side; if only one side is significant, suspect selection noise.
3. **Live vs pregame inversion.** A pregame KEEP that becomes an AVOID when `live==True` is a near-miss worth reporting separately (live legs have different price dynamics).
4. **Protected-flag inversion.** `prot==True` vs `prot==False` often inverts; report both sides even if only one is significant.
5. **B2B inversion.** Rest/b2b effects frequently invert between starters and bench players; report the cross-tab, not just the marginal.
6. **Model-minus-price gap sign flip.** A positive gap (model > price) that hits *less* than price is an inverse signal and must be reported as such, not discarded.

---

## Risks and false-positive checks

1. **Multiple testing / garden of forking paths.** With ~10 dimensions × 4–6 levels × 2 sides, the variant family is large (hundreds). BH q=0.10 is the floor; Bonferroni is the cross-check. Any cell significant only before correction is INCONCLUSIVE.
2. **Small-cell overfitting.** 80–95% legs are high-frequency but situation cells (e.g. b2b + specific market + specific sub-band) can be thin. Enforce n≥30 clustered obs and report n per cell.
3. **Time-fold instability.** A cell must hold sign and rough magnitude across ≥2 of 3 time folds (e.g. Oct–Nov, Nov–mid-Dec, mid-Dec–Dec 27). Single-fold findings are NOT CONFIRMED.
4. **Holdout leakage.** Any use of ≥2026-12-28 rows in selection invalidates the holdout. The frozen rule must be written down before the single holdout scoring pass.
5. **Sub-band file mismatch.** `kalshi_legs_85_95.csv.gz` covers only 85–95c; using it as if it were the full 80–95 band would bias every sub-band comparison. The 80–85c portion must come from `real_distinct_legs.parquet`.
6. **Sport pooling.** Never pool NBA with NFL/NHL/NCAAB/NCAAF/MLB. The FS file contains multiple sports; filter to NBA before any aggregation.
7. **Calibration vs price confusion.** `hit > price` is the economic test; `hit ≈ cal_p` is a calibration test. A cell can be well-calibrated and still have `hit − price` ≈ 0 (no edge). Report both.
8. **Survivorship in "distinct legs."** Confirm the extract is distinct per ticket leg and not deduplicated in a way that drops losing legs; a hit-rate inflated by dedup is a false positive.
9. **Live-state snapshot timing.** `live_states_preholdout.jsonl` snapshots Dec 9–27 only; live findings cannot be extrapolated to pregame or to earlier folds.
10. **Boundary/rounding.** Prices in cents; `hit − price` in probability units. Ensure consistent units (cents vs probability) before computing means.

---

## Recommended next tests

Run in this order once the extracts are readable (all NBA-only, discovery = `is_holdout==False`):

1. **Load & validate.** NBA subset of `real_distinct_legs.parquet`; confirm `hit`, `price`, `model_p`, `cal_p`, `live`, `prot`, `lead_h`, `rest_days`, `b2b`, `base_l5_min`, `base_start_rate_l10`, `is_holdout` present; confirm distinctness and no losing-leg drop.
2. **Baseline.** Overall 80–95% band: n, hit, mean price, mean `hit − price` with game-clustered SE. This is the reference cell.
3. **One-way scan.** For each dimension × level × side, compute n, hit, price, `hit − price`, clustered SE, p-value. Log every variant in the ledger.
4. **Fold stability.** Split discovery into 3 time folds; require sign stability in ≥2 folds. Mark fold-stable vs not.
5. **BH (q=0.10) + Bonferroni** across the full variant family; label survivors.
6. **2-way conjunctions** only for dimensions that showed a one-way signal (limit family growth); log and correct again.
7. **Near-miss / inverse pass.** For each survivor, compute complement cell and adjacent sub-band cell; report inversions and boundary artifacts.
8. **Freeze rule.** Write the keep/avoid filter(s) (≤2–3 conditions) to a frozen file with a hash; do not touch holdout.
9. **Single holdout scoring.** Score frozen rule on `is_holdout==True` once; report n, hit, price, `hit − price`, clustered SE. Verdict: CONFIRMED only if discovery fold-stable AND holdout sign matches AND survives correction.
10. **Write lane report** `research/gb200_zero_miss/lane_reports/GB200-001.md` with the candidate-filter table and variant count.

---

## Candidate filters table (skeleton — values PENDING-DATA)

| Sport | Rule | Discovery n / hit / price | Fold stability | Holdout n / hit / price | Verdict |
|---|---|---|---|---|---|
| NBA | *(to be filled after step 3–9)* | PENDING-DATA | PENDING-DATA | PENDING-DATA (scored once) | NOT CONFIRMED (no data yet) |

**Variant count:** `PENDING-DATA` — ledger to be populated in step 3; expected order of magnitude: ~10 dimensions × ~4–6 levels × 2 sides ≈ 80–120 one-way variants, plus a limited set of 2-way conjunctions. BH q=0.10 applied across the full logged family; Bonferroni reported alongside.

---

## Verdict summary

| Item | Status |
|---|---|
| Any NBA 80–95% keep filter CONFIRMED | **No** — no data read; nothing tested |
| Any NBA 80–95% avoid filter CONFIRMED | **No** — no data read; nothing tested |
| Holdout scored | **No** — holdout untouched by design |
| Safe to change 4:30 AM ladder selection from this report | **No** — procedural guidance only |

**Recommendation to Blaine:** Do not alter 80%+ leg selection on the basis of this report. The lane is blocked on readable access to the input extracts. Once readable, the pre-registered plan above can produce a frozen, holdout-scored verdict; until then, treat all 80–95% situation claims as unconfirmed.