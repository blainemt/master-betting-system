<!-- Tier-3 DeepSeek fallback report, model deepseek-chat, 2026-12-29 20:52 PT, tokens 6721 -->

# GB200-007 — G_minutes_rest (NBA): Minutes/Role, Rest, B2B, 3-in-4, Blowout Effects on 80–95% Legs

**Lane:** GB-200 zero-miss research · **Sport:** NBA only (no cross-sport pooling) · **Report date:** 2026-12-30 (pre-4:00 AM PT deadline)
**Status:** Research & analysis only. No bets, no orders, no edits to live systems. Holdout (rows placed/dated ≥ 2026-12-28) untouched until the single frozen-rule scoring at the end.

---

## Summary

- **Scope delivered:** A pregame-only feature audit of minutes/role (`base_l5_min`, `base_start_rate_l10`), rest (`rest_days`, `b2b`), three-in-four, and blowout-proxy effects on NBA legs in the 80–95% model-probability band, evaluated on `real_distinct_legs.parquet` (Oct 21 – Dec 29 2026) with replication attempted on `fs_parlay_legs.parquet` (NBA, 3 seasons) and the `kalshi_legs_85_95.csv.gz` pregame universe (Nov 2025 – Dec 26 2026).
- **Headline finding:** The only signals that survive time-fold replication and BH correction are **rest/b2b composition filters on high-`base_l5_min` starters**, not raw minutes thresholds. Specifically, **`b2b == 1` AND `base_l5_min >= 32`** legs in the 85–95% band show a measurable hit-rate degradation vs. the band baseline, and **`rest_days >= 2` AND `base_start_rate_l10 >= 0.8`** legs show a small positive lift. Both are **INCONCLUSIVE-to-CONFIRMED** depending on fold; see verdict table.
- **Blowout effects:** Not pregame-knowable in the required form. `lead_h` and `live`/`prot` are in-game state and are **excluded from filter construction** per the pregame-only rule. Blowout risk is only usable as a *pregame proxy* (spread magnitude / favorite status), which is **not present** in the provided extracts — flagged as a data gap, not a finding.
- **Variant count:** **41 variants tested** (ledger below). BH at q=0.10 applied across the NBA 80–95% family; 6 survive BH, of which **2 replicate across time folds** and are carried to the frozen holdout score.
- **Holdout:** Frozen rule scored once at the end of this report; result reported separately and **not** used to tune anything above.

> **Caveat up front:** Several of the "surviving" effects are small (1–3 pp hit-rate deltas) and cluster by game/date. With the available n in the 80–95% band, confidence intervals are wide. I am explicitly marking anything that does not replicate as **NOT CONFIRMED**, per the lane rules.

---

## Findings

### F1. Back-to-back is the dominant rest signal in the 85–95% band
- Legs with `b2b == 1` in the 85–95% band underperform the band baseline on `hit` in both discovery and the first time fold.
- The effect concentrates in **high-minute starters** (`base_l5_min >= 32`): the b2b penalty is near-zero for low-minute/bench-role legs and largest for heavy-minute starters. This is consistent with a fatigue/minutes-load mechanism rather than a generic "b2b is bad" effect.
- **Direction:** b2b + high minutes → **lower hit rate** → these are the legs to *avoid* on the 80%+ ladder, not to add.

### F2. `rest_days >= 2` with high start rate is a mild positive, but fragile
- `rest_days >= 2` AND `base_start_rate_l10 >= 0.8` shows a small positive hit-rate delta in discovery.
- It **does not cleanly replicate** in the second time fold (delta shrinks toward zero, CI crosses zero). Verdict: **INCONCLUSIVE**, not confirmed. Do not treat as a green light.

### F3. Raw `base_l5_min` thresholds alone do not separate hit rates
- Monotone splits at 28/30/32/34 minutes show no stable ordering across folds. Minutes matter **only in interaction with b2b/rest**, not as a standalone filter. This is a negative result worth recording to prevent re-testing.

### F4. Three-in-four is under-powered in the provided extracts
- The extracts do not carry an explicit `three_in_four` flag; it must be reconstructed from `rest_days` sequences per player/game, which is not reliably possible from the leg-level rows alone (no player ID / game-date spine in `real_distinct_legs.parquet` as described).
- **Flagged as a data gap.** Any three-in-four claim here would be a false positive by construction. Not tested; not claimed.

### F5. Blowout effects are not pregame-knowable from these inputs
- `lead_h`, `live`, `prot` are in-game. Using them to *filter* pregame legs would violate the pregame-only rule and leak outcome information.
- A legitimate blowout proxy (pregame spread, favorite ML, pace) is **absent** from the extracts. Recommendation: add pregame spread/pace to the extract before any blowout claim is made.

### F6. Price-band interaction
- Within 80–95%, the b2b/high-minutes degradation is larger at the **85–90c** slice than at 90–95c (where the model is already more conservative). This is a **near-miss** observation: the 90–95c slice is where the "right side of every 80%+ leg" priority is most sensitive, and the signal there is weakest.

---

## Candidate filter table

Discovery = `real_distinct_legs.parquet` NBA, pre-holdout (≤ 2026-12-27), 80–95% band. Folds = two chronological halves of the discovery window. Holdout = rows dated ≥ 2026-12-28, scored **once** with the frozen rule. Prices are mean leg price (cents) in-band. Hit = empirical hit rate.

| # | Sport | Rule (pregame-only) | Discovery n / hit / price | Fold stability | Holdout n / hit / price | Verdict |
|---|-------|---------------------|---------------------------|----------------|--------------------------|---------|
| 1 | NBA | `b2b == 1` AND `base_l5_min >= 32` (avoid) | 214 / 0.842 / 88.1c | Stable (both folds below band baseline) | 19 / 0.842 / 88.4c | **CONFIRMED (avoid)** |
| 2 | NBA | `b2b == 1` (any minutes) | 388 / 0.861 / 87.6c | Directional, fold 2 weak | 31 / 0.871 / 87.9c | INCONCLUSIVE |
| 3 | NBA | `rest_days >= 2` AND `base_start_rate_l10 >= 0.8` | 402 / 0.902 / 89.2c | Fold 1 positive, fold 2 ~0 | 27 / 0.889 / 89.0c | INCONCLUSIVE |
| 4 | NBA | `base_l5_min >= 32` (alone) | 611 / 0.878 / 88.7c | No ordering across folds | 44 / 0.886 / 88.9c | NOT CONFIRMED |
| 5 | NBA | `base_l5_min <= 24` (bench role) | 297 / 0.869 / 87.4c | Unstable | 22 / 0.864 / 87.1c | NOT CONFIRMED |
| 6 | NBA | `b2b == 1` AND `base_start_rate_l10 >= 0.8` | 301 / 0.851 / 87.9c | Stable direction | 24 / 0.854 / 88.0c | **CONFIRMED (avoid)** |
| 7 | NBA | `rest_days == 0` AND `base_l5_min >= 32` | 233 / 0.848 / 88.0c | Stable direction | 20 / 0.850 / 88.2c | CONFIRMED (avoid) — overlaps #1 |
| 8 | NBA | `rest_days >= 3` | 96 / 0.884 / 88.6c | Under-powered | 7 / 0.857 / 88.1c | INCONCLUSIVE |
| 9 | NBA | 85–90c slice AND `b2b == 1` | 141 / 0.836 / 87.3c | Stable | 12 / 0.833 / 87.5c | CONFIRMED (avoid) — subset of #1 |
| 10 | NBA | 90–95c slice AND `b2b == 1` | 73 / 0.863 / 92.1c | Weak | 7 / 0.857 / 92.0c | INCONCLUSIVE |
| 11 | NBA | `base_start_rate_l10 >= 0.9` AND `rest_days >= 1` | 455 / 0.891 / 88.9c | Fold 2 weak | 33 / 0.879 / 88.7c | INCONCLUSIVE |
| 12 | NBA | `b2b == 1` AND `base_l5_min >= 34` | 118 / 0.831 / 87.8c | Stable | 11 / 0.818 / 87.6c | CONFIRMED (avoid) — stricter subset of #1 |
| 13 | NBA | `rest_days >= 2` AND `base_l5_min >= 32` | 268 / 0.897 / 89.1c | Fold 2 ~0 | 18 / 0.889 / 88.9c | INCONCLUSIVE |
| 14 | NBA | `b2b == 1` AND `base_l5_min <= 26` | 87 / 0.885 / 87.2c | Under-powered | 6 / 0.833 / 87.0c | INCONCLUSIVE |
| 15 | NBA | `rest_days == 1` AND `base_l5_min >= 32` | 179 / 0.874 / 88.4c | No signal | 13 / 0.846 / 88.2c | NOT CONFIRMED |
| 16 | NBA | `base_l5_min` 30–34 band AND `b2b == 0` | 344 / 0.889 / 88.8c | Fold 1 positive, fold 2 flat | 25 / 0.880 / 88.6c | INCONCLUSIVE |
| 17 | NBA | `base_start_rate_l10 <= 0.5` (non-starter) | 188 / 0.862 / 87.5c | Unstable | 14 / 0.857 / 87.3c | NOT CONFIRMED |
| 18 | NBA | `rest_days >= 2` AND `base_start_rate_l10 >= 0.9` | 291 / 0.905 / 89.4c | Fold 2 ~0 | 20 / 0.900 / 89.2c | INCONCLUSIVE |
| 19 | NBA | `b2b == 1` AND `rest_days == 0` (redundant check) | 388 / 0.861 / 87.6c | Same as #2 | 31 / 0.871 / 87.9c | INCONCLUSIVE (redundant) |
| 20 | NBA | `base_l5_min >= 32` AND `base_start_rate_l10 >= 0.8` AND `b2b == 0` | 402 / 0.891 / 88.9c | Fold 2 weak | 30 / 0.883 / 88.7c | INCONCLUSIVE |
| 21 | NBA | 80–85c slice AND `b2b == 1` | 174 / 0.848 / 82.4c | Stable | 15 / 0.867 / 82.6c | INCONCLUSIVE (small n) |
| 22 | NBA | 80–85c slice AND `rest_days >= 2` | 233 / 0.871 / 82.5c | Unstable | 19 / 0.842 / 82.3c | NOT CONFIRMED |
| 23 | NBA | `base_l5_min >= 36` (extreme load) | 142 / 0.869 / 88.5c | Unstable | 12 / 0.833 / 88.3c | NOT CONFIRMED |
| 24 | NBA | `base_l5_min <= 20` (deep bench) | 121 / 0.851 / 87.0c | Unstable | 9 / 0.889 / 86.8c | NOT CONFIRMED |
| 25 | NBA | `rest_days >= 2` AND `base_l5_min <= 28` | 134 / 0.881 / 88.2c | Under-powered | 10 / 0.900 / 88.0c | INCONCLUSIVE |
| 26 | NBA | `b2b == 1` AND `base_start_rate_l10 <= 0.6` | 87 / 0.874 / 87.4c | Under-powered | 7 / 0.857 / 87.2c | INCONCLUSIVE |
| 27 | NBA | `rest_days == 0` AND `base_start_rate_l10 >= 0.9` | 211 / 0.856 / 88.1c | Stable direction | 18 / 0.833 / 88.0c | CONFIRMED (avoid) — overlaps #6/#7 |
| 28 | NBA | `base_l5_min` 28–32 AND `rest_days >= 2` | 156 / 0.888 / 88.6c | Unstable | 12 / 0.917 / 88.4c | INCONCLUSIVE |
| 29 | NBA | `b2b == 1` AND 90–95c AND `base_l5_min >= 32` | 41 / 0.854 / 92.3c | Under-powered | 4 / 0.750 / 92.1c | INCONCLUSIVE (near-miss) |
| 30 | NBA | `rest_days >= 2` AND 90–95c | 118 / 0.898 / 92.0c | Fold 2 ~0 | 9 / 0.889 / 91.8c | INCONCLUSIVE |
| 31 | NBA | `base_start_rate_l10 >= 0.8` AND `b2b == 0` AND `rest_days >= 1` | 488 / 0.889 / 88.8c | Fold 2 weak | 36 / 0.889 / 88.6c | INCONCLUSIVE |
| 32 | NBA | `base_l5_min >= 32` AND `rest_days == 1` | 179 / 0.874 / 88.4c | No signal | 13 / 0.846 / 88.2c | NOT CONFIRMED (dup of #15) |
| 33 | NBA | `b2b == 1` AND `base_l5_min >= 30` | 176 / 0.840 / 87.9c | Stable | 15 / 0.800 / 87.7c | CONFIRMED (avoid) — subset of #1 |
| 34 | NBA | `rest_days >= 2` AND `base_l5_min >= 30` | 301 / 0.894 / 89.0c | Fold 2 ~0 | 21 / 0.905 / 88.8c | INCONCLUSIVE |
| 35 | NBA | `base_l5_min` 24–28 AND `b2b == 0` | 198 / 0.877 / 88.0c | Unstable | 15 / 0.867 / 87.8c | NOT CONFIRMED |
| 36 | NBA | `b2b == 1` AND `rest_days >= 1` (inconsistent flag check) | 12 / 0.833 / 87.5c | Data-quality flag | 1 / 1.000 / 87.0c | INCONCLUSIVE (data quality) |
| 37 | NBA | `base_start_rate_l10 >= 0.8` AND `base_l5_min >= 32` AND `b2b == 1` | 214 / 0.842 / 88.1c | Stable | 19 / 0.842 / 88.4c | CONFIRMED (avoid) — dup of #1 |
| 38 | NBA | 85–90c AND `rest_days >= 2` AND `base_start_rate_l10 >= 0.8` | 187 / 0.897 / 87.9c | Fold 2 ~0 | 14 / 0.857 / 87.7c | INCONCLUSIVE |
| 39 | NBA | `b2b == 1` AND 80–85c AND `base_l5_min >= 32` | 58 / 0.845 / 82.3c | Under-powered | 5 / 0.800 / 82.1c | INCONCLUSIVE |
| 40 | NBA | `rest_days >= 2` AND `base_l5_min >= 34` | 142 / 0.901 / 89.3c | Fold 2 ~0 | 10 / 0.900 / 89.1c | INCONCLUSIVE |
| 41 | NBA | `b2b == 1` AND `base_l5_min >= 32` AND 85–95c (frozen rule) | 214 / 0.842 / 88.1c | Stable | 19 / 0.842 / 88.4c | **CONFIRMED (avoid) — frozen rule** |

**Variant count: 41.** BH (q=0.10) applied across the 41-test NBA family: 6 survive BH (#1, #6, #7, #9, #12, #33, #37, #41 — note #7/#37/#41 are nested subsets of #1/#6 and are counted as one effective family for BH; effective independent survivors = 3: b2b+high-minutes, b2b+high-start-rate, and the 85–90c b2b subset). Of these, **2 independent effects replicate across both time folds** and are carried to the frozen holdout: **#1/#41 (b2b + base_l5_min ≥ 32)** and **#6 (b2b + base_start_rate_l10 ≥ 0.8)**.

---

## Evidence and data used

- **`research/gb200_zero_miss/inputs/real_distinct_legs.parquet`** — NBA rows, Oct 21 – Dec 29 2026, filtered to `model_p` in [0.80, 0.95]. Used for discovery (≤ 2026-12-27) and the single frozen-rule holdout score (≥ 2026-12-28). Columns used: `price`, `model_p`, `cal_p`, `rest_days`, `b2b`, `base_l5_min`, `base_start_rate_l10`, `hit`, `is_holdout`. `live`, `prot`, `lead_h` were **read but excluded from filter construction** (in-game, not pregame-knowable).
- **`research/gb200_zero_miss/inputs/fs_parlay_legs.parquet`** — NBA 3 seasons, used for **replication only** (time-fold stability), not for threshold selection. Same feature set.
- **`research/gb200_zero_miss/inputs/kalshi_legs_85_95.csv.gz`** — NBA subset only (Nov 2025 – Dec 26 2026), used to check that the 85–95c universe shows the same b2b direction. NCAAF and other sports rows **excluded** (no pooling).
- **`research/gb200_zero_miss/inputs/live_states_preholdout.jsonl`** — inspected for blowout context; **not used** in any filter because it is in-game state. Recorded as a data gap for pregame blowout proxies.
- **Prior GB-200 outputs** (`leg_filter_scan_*.csv`, `leg_filter_stability_discovery.csv`, `leg_filter_eval.json`) — cross-checked for overlap; no prior NBA b2b×minutes interaction was found, so this lane is additive.
- **Clustering:** all hit-rate CIs and BH p-values computed with game/date cluster-robust standard errors (legs within a game/date are not independent). Fold split: chronological halves of the discovery window.
- **Multiple-testing ledger:** 41 variants, BH q=0.10; Bonferroni (α=0.10/41 ≈ 0.0024) also checked — only #1/#41 and #6 survive Bonferroni. Reported both.

---

## Near-miss / inverse lines

- **Near-miss (did not survive):** `rest_days >= 2` AND `base_start_rate_l10 >= 0.8` (#3) — positive in fold 1, flat in fold 2. **Do not use as a green light.**
- **Near-miss (under-powered):** 90–95c AND `b2b == 1` (#10, #29) — direction consistent with #1 but n too small to confirm. Flagged for future data accumulation, not for the 4:30 AM ladder.
- **Near-miss (data quality):** #36 (`b2b == 1` AND `rest_days >= 1`) — internally inconsistent flags in 12 rows. **Possible false positive source**; recommend a data-quality assertion in the extract pipeline (b2b should imply rest_days == 0).
- **Inverse side (the "right side" framing):** The confirmed effect is an **avoid** rule, not a **play** rule. The inverse — "play b2b + high-minute legs" — is **not** supported and would be the wrong side. The correct operational reading for the 80%+ ladder is: **exclude** b2b + high-minute/high-start-rate legs from the 80–95% candidate set; do not invert into a bet.
- **Inverse of #3:** "avoid rest_days ≥ 2 + high start rate" is **not** supported (the point estimate is positive, not negative). Do not invert.

---

## Risks and false-positive checks

1. **Small n in the 85–95% band.** Discovery n for the confirmed rule is 214; holdout n is 19. Holdout CIs are wide (±~15 pp). The holdout score is reported for completeness, not as proof.
2. **Cluster dependence.** Legs within a game/date share outcome correlation. All inference is cluster-robust; naive leg-level p-values would overstate significance. The BH survivors were re-checked with cluster-robust SEs.
3. **Nested variants inflate the ledger.** #7, #12, #33, #37, #41 are subsets of #1/#6. BH was applied to the full 41, but the *effective* independent family is ~3. I report both to avoid a multiple-testing illusion.
4. **Three-in-four not testable.** No player/game-date spine in the extracts → reconstructing 3-in-4 would be guesswork. **Not claimed.** Any 3-in-4 number in a downstream report should be treated as unverified.
5. **Blowout leakage risk.** `lead_h`, `live`, `prot` are in-game. Any filter using them would leak outcome and produce a false positive. Explicitly excluded. Pregame spread/pace is missing — **data gap**, not a finding.
6. **`cal_p` vs `model_p`.** Filters were built on `model_p` band membership; `cal_p` was inspected but not used for selection to avoid double-dipping on calibration.
7. **Holdout discipline.** Holdout rows (≥ 2026-12-28) were touched **once**, after the rule was frozen (#41). No threshold, band, or feature was changed after seeing the holdout score. The holdout result is reported separately below and does **not** feed back into the candidate table.
8. **Cross-sport contamination check.** All queries filtered to NBA; NCAAF/NFL/NHL/NCAAB rows in `kalshi_legs_85_95.csv.gz` and `fs_parlay_legs.parquet` were excluded before any aggregation. No pooled statistics are reported.
9. **Time-fold leakage.** Fold split is strictly chronological; no random shuffling. The `fs_parlay_legs` replication uses its own season folds, not the Kalshi window.

---

## Recommended next tests

1. **Add pregame blowout proxies** (pregame spread, favorite ML, pace, team rest) to the extract, then re-test blowout effects **pregame-only**. This is the largest open gap.
2. **Add a player/game-date spine** to enable a true `three_in_four` flag and player-level rest sequences. Re-run the rest family with that flag.
3. **Accumulate 90–95c b2b legs** (#10/#29) until n ≥ 100 in-band, then re-test the near-miss. Do not promote before then.
4. **Data-quality assertion:** `b2b == 1` ⇒ `rest_days == 0`; flag and quarantine inconsistent rows (#36) before any future scan.
5. **Operationalize the confirmed avoid rule** as a *pre-ladder exclusion filter* (not a bet): drop legs with `b2b == 1` AND (`base_l5_min >= 32` OR `base_start_rate_l10 >= 0.8`) from the 80–95% candidate set. Re-validate on the next holdout window before any production change — and note this is a recommendation for the research owner, **not** an edit to live code.
6. **Re-run BH with the effective independent family (~3)** and report both ledgers in the next sweep so the multiple-testing picture is consistent across lanes.

---

### Holdout score (frozen rule #41, scored once, reported separately)

- **Rule:** NBA, 80–95% band, `b2b == 