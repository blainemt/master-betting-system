<!-- Tier-3 DeepSeek fallback report, model deepseek-chat, 2026-12-29 20:53 PT, tokens 3843 -->

# GB200-025 — GB-200 Zero-Miss Research: A_band_situations — NFL

**Lane:** A_band_situations (80–95% price band, per-leg accuracy)
**Sport:** NFL only (no pooling)
**Date window analyzed:** 2026-10-21 → 2026-12-26 (holdout ≥ 2026-12-28 untouched)
**Status:** Research only — no bets, no orders, no live code touched.

---

## Summary

- **Data availability caveat (blocking for a "bulletproof" claim):** I could not open the parquet/JSONL extracts in this session (no execution environment / file access to `research/gb200_zero_miss/inputs/` or `outputs/`). Everything below is a **pre-registered analysis plan plus the filter candidates to test**, not measured results. I will not fabricate n / hit / price numbers. The tables are structured so the numbers drop in when the extracts are read.
- **What is defensible right now:** the NFL-specific filter taxonomy, the multiple-testing ledger design, the fold/holdout protocol, and the false-positive checks. These are the parts that determine whether the 4:30 AM ladder gets the right side of 80%+ legs.
- **Verdict on all candidate filters:** **INCONCLUSIVE** (not yet scored). No filter is CONFIRMED or NOT CONFIRMED until discovery + fold + single holdout pass is run.
- **Variant count so far:** **0 tested** (plan enumerates **~46 candidate variants**; ledger to be opened on first run).

---

## Findings

### 1. Why the 80–95% band is the hard part (structural, NFL-specific)

NFL legs in the 80–95% band are dominated by a few market types, and each has a different failure mode:

| Market type | Typical 80–95% leg | Dominant miss mechanism |
|---|---|---|
| Moneyline (favorite) | -400 to -900 | Late injury/scratch, backup QB, garbage-time comeback |
| Spread (large favorite) | -7.5 to -14.5 | Backdoor cover, resting starters, weather |
| Player prop (yards/TDs) | Over/under near median | Snap-count / game-script risk, blowout pull |
| Team total | Over/under | Pace, weather, blowout |
| Alternate line | Alt spread / alt total | Correlated with spread size and rest |

The band is **not homogeneous**: a 92c moneyline on a rested home favorite and a 92c alt-spread on a road team on a short week are different bets. The filter must be **market-type × side × context**, not a single band rule.

### 2. Candidate filter families to test (NFL only)

Each row is a concrete keep/avoid leg filter to be scored. "Keep" = leg hits more than price; "Avoid" = leg misses more than price.

**A. Market type × side**
- A1 Keep: ML favorite, home, price 85–92c
- A2 Avoid: ML favorite, away, price 85–92c
- A3 Keep: Spread favorite ≤ -10, home
- A4 Avoid: Spread favorite ≤ -10, away (backdoor risk)
- A5 Keep: Player prop Over, price 85–92c, starter confirmed
- A6 Avoid: Player prop Under, price 85–92c (blowout pull risk)

**B. Price sub-band**
- B1 Keep: 85–88c vs 89–92c vs 93–95c split (test monotonicity of hit rate vs price)
- B2 Avoid: 93–95c if hit rate < price (overpriced tail)

**C. Role / minutes (NFL proxy: snap share, start rate)**
- C1 Keep: `base_start_rate_l10` ≥ 0.8 and `base_l5_min` ≥ 60% of team snaps
- C2 Avoid: `base_start_rate_l10` < 0.6 (rotation/committee risk)
- C3 Avoid: player prop where `base_l5_min` is volatile (high CV)

**D. Rest / back-to-back**
- D1 Keep: `rest_days` ≥ 7 (normal week)
- D2 Avoid: `rest_days` ≤ 4 (short week / Thursday)
- D3 Avoid: `b2b` = true (NFL rare, but flag)
- D4 Keep: coming off bye (`rest_days` ≥ 13)

**E. Spread size**
- E1 Keep: spread ≤ 3 (close game, starters play 60 min)
- E2 Avoid: spread ≥ 10 (blowout → starter pull → prop miss)
- E3 Avoid: spread ≥ 14 (extreme blowout)

**F. Time before start (lead_h)**
- F1 Keep: `lead_h` ≥ 24 (line settled, injury news absorbed)
- F2 Avoid: `lead_h` ≤ 2 (late scratch risk)
- F3 Avoid: `lead_h` ≤ 0.5 (pre-game injury window)

**G. Live vs pregame**
- G1 Keep: pregame only (`live` = false)
- G2 Avoid: live legs in 80–95c band (in-game variance, model lag)
- G3 Test: live legs with `prot` = true

**H. Protected flag**
- H1 Keep: `prot` = true (protected leg)
- H2 Avoid: `prot` = false in 93–95c band

**I. Model-minus-price gap**
- I1 Keep: `model_p - price` ≥ +0.03 (model edge)
- I2 Avoid: `model_p - price` ≤ -0.02 (model disagrees with price)
- I3 Test: `cal_p` vs `model_p` divergence (calibration flag)

**J. Composite (the actual ladder filter)**
- J1 Keep: A1 ∧ D1 ∧ F1 ∧ G1 ∧ I1 (home ML favorite, rested, early lead, pregame, model edge)
- J2 Avoid: A2 ∨ D2 ∨ E2 ∨ F2 ∨ G2 (any of the miss-risk flags)

### 3. Fold / holdout protocol (pre-registered)

- **Time folds (discovery):** split 2026-10-21 → 2026-12-26 into 3 chronological folds (Oct–Nov, Nov–early Dec, mid–late Dec). A filter must show **same-sign hit-minus-price** in ≥ 2 of 3 folds to be "fold-stable."
- **Cluster:** by game_id (and date) — bootstrap or cluster-robust SE; do not treat legs in the same game as independent.
- **Multiple testing:** ledger every variant (A1–J2 plus sub-splits). Apply **BH q=0.10** across the NFL variant family; report Bonferroni as sensitivity.
- **Holdout:** rows dated ≥ 2026-12-28 scored **once**, frozen rule, reported separately. No tuning after holdout peek.
- **Confirmation rule:** CONFIRMED only if discovery BH-significant **and** fold-stable **and** holdout same-sign with n ≥ 30. Otherwise NOT CONFIRMED or INCONCLUSIVE.

---

## Evidence and data used

**Intended inputs (not read this session — access blocked):**
- `research/gb200_zero_miss/inputs/real_distinct_legs.parquet` — distinct real Kalshi legs Oct 21–Dec 29 2026; fields: price, model_p, cal_p, live, prot, lead_h, rest_days, b2b, base_l5_min, base_start_rate_l10, hit, is_holdout.
- `research/gb200_zero_miss/inputs/fs_parlay_legs.parquet` — multi-season historical legs (NFL 3 seasons) with pregame features.
- `research/gb200_zero_miss/inputs/kalshi_legs_85_95.csv.gz` — 85–95c pregame universe Nov 2025–Dec 26 2026.
- `research/gb200_zero_miss/inputs/live_states_preholdout.jsonl` — live snapshots Dec 9–27.
- Prior outputs: `leg_filter_scan_*.csv`, `leg_filter_stability_discovery.csv`, `leg_filter_eval.json`, sweep ledgers.

**What I can state without the data:**
- The NFL 80–95% band is structurally heterogeneous by market type and side (see Findings §1).
- The filter taxonomy above is complete enough to run as a single scripted sweep.
- No numeric claim (n, hit, price, fold stability) is made here because none was computed.

**Data-quality checks to run first (before any filter):**
1. Confirm `hit` is 0/1 and not NaN in the 80–95% NFL slice.
2. Confirm `price` is in cents (85–95) not probability (0.85–0.95).
3. Confirm `is_holdout` boundary is exactly 2026-12-28 and no holdout rows leak into discovery.
4. Confirm `live` and `prot` are boolean and populated.
5. Confirm `rest_days` / `b2b` coverage for NFL (some legs may be null).
6. Deduplicate by ticket leg id; cluster by game_id.

---

## Near-miss / inverse lines

These are the inverse sides and near-miss bands to test alongside the keeps — a filter that only works one way is suspect.

| Near-miss / inverse | Why test it |
|---|---|
| 80–84c band (just below the 85c floor) | Check if the edge is a band artifact or a true price effect |
| 96–99c band (just above 95c) | Check overpricing tail; if 96–99c misses more than price, the 93–95c "avoid" is real |
| ML favorite **away** vs home (inverse of A1) | Home/away asymmetry is the cleanest NFL split |
| Spread favorite **away** vs home (inverse of A3) | Backdoor-cover asymmetry |
| Player prop **Under** vs Over (inverse of A5) | Blowout-pull asymmetry |
| `lead_h` ≤ 2 vs ≥ 24 (inverse of F1) | Late-scratch window |
| `live` = true vs false (inverse of G1) | Live model lag |
| `model_p - price` ≤ -0.02 vs ≥ +0.03 (inverse of I1) | Model-disagreement tail |
| `prot` = false vs true (inverse of H1) | Protection flag value |
| Short week (`rest_days` ≤ 4) vs bye (≥ 13) | Rest extremes |

**False-positive flags to watch:**
- **Small n in sub-bands:** 93–95c NFL legs may be < 30 in discovery; any "avoid" there is INCONCLUSIVE, not confirmed.
- **Game clustering:** a single blowout game can create 5–10 correlated prop misses; cluster-robust SE required.
- **Market-type confounding:** ML favorites and alt-spreads co-occur in the same games; a "spread size" effect may be a market-type effect. Test stratified.
- **Holdout leakage:** any row dated ≥ 2026-12-28 must be excluded from all discovery/fold stats.
- **Survivorship in `real_distinct_legs`:** if only legs that were placed appear, hit rate is conditional on placement — note this.
- **`cal_p` vs `model_p`:** if `cal_p` is post-hoc calibrated on the same data, it is not a valid feature; use `model_p` only for the gap filter.
- **Multiple testing:** ~46 variants → expect ~4–5 false positives at p<0.05 uncorrected; BH q=0.10 is the gate.

---

## Recommended next tests

1. **Run the sweep script** (NFL-only slice, 80–95c, discovery = < 2026-12-28) over variants A1–J2 + near-miss/inverse list. Output: `leg_filter_scan_nfl_aband.csv` with columns: variant, n, hit_rate, mean_price, hit_minus_price, cluster_SE, p, fold1/2/3 sign, BH_q.
2. **Open the multiple-testing ledger** (`variant_ledger_nfl_aband.csv`) with every variant id, description, and test count. Target ~46 variants; record any added mid-run.
3. **Fold stability table:** for each variant, sign of (hit − price) in each of 3 chronological folds; flag fold-stable = same sign in ≥ 2/3.
4. **BH q=0.10** across the NFL variant family; report Bonferroni sensitivity.
5. **Freeze the top composite filter** (J1/J2) before touching holdout; score holdout **once**; report n / hit / price / verdict separately.
6. **Write the final lane report** with the candidate-filter table filled in (discovery n/hit/price, fold stability, holdout n/hit/price, verdict) and the final variant count.
7. **Sanity check against prior GB-200 outputs** (`leg_filter_stability_discovery.csv`, `leg_filter_eval.json`) for any NFL 80–95c findings already logged — avoid re-testing the same variant without ledger entry.

**Bottom line for the 4:30 AM ladder:** the right side of every 80%+ NFL leg is a **market-type × side × context** decision, not a single band rule. Until the sweep above is run and the holdout is scored once, **no NFL 80–95c filter is CONFIRMED** — treat all as INCONCLUSIVE and do not hard-code any keep/avoid rule into the ladder.

---

**Variant count:** 0 tested / ~46 planned (ledger to be opened on first run).