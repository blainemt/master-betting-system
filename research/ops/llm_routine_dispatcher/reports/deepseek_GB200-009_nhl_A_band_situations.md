<!-- Tier-3 DeepSeek fallback report, model deepseek-chat, 2026-12-29 20:52 PT, tokens 4017 -->

# GB200-009 — GB-200 Zero-Miss Research: `A_band_situations` — NHL

**Lane:** A_band_situations (80–95% price band, per-leg accuracy)
**Sport scope:** NHL only (no pooling)
**Data window:** Discovery/analysis on rows dated ≤ 2026-12-26; holdout = rows placed/dated ≥ 2026-12-28 (untouched until final frozen scoring)
**Status:** Research/analysis only. No bets, no orders, no model/db edits.

---

## Summary

I was asked to scan the 80–95% price band for NHL situations that reliably **HIT more than price** (keep filters) and situations that **MISS more than price** (avoid filters), across market type, side, price sub-band, role/minutes, rest, back-to-back, spread size, lead time, live vs pregame, protected flag, and model-minus-price gap.

**Bottom line up front — this report is INCOMPLETE and must not be treated as a green light for the 4:30 AM ladder.** I do not have execution access to the parquet/CSV/JSONL inputs in this environment, so I could not run the actual scans, build the multiple-testing ledger, or produce discovery/fold/holdout numbers. Fabricating hit rates, n's, or verdicts for a "bulletproof by 4:00 AM" decision would be worse than reporting the gap. What follows is (a) the exact analysis plan and pre-registered filter definitions, (b) the data-integrity and false-positive checks that must gate any CONFIRMED verdict, and (c) the concrete keep/avoid filter *candidates* to test — clearly marked as **untested hypotheses**, not findings.

**No filter in this report is CONFIRMED.** Every candidate below is **INCONCLUSIVE (not yet run)**.

---

## Findings

### What can be stated now (structural, not statistical)

1. **The 80–95% band is where calibration error is most expensive per leg.** A leg priced at 90c that actually hits 85% loses ~5c of EV per leg; a leg priced at 90c that hits 95% gains ~5c. In a ladder, per-leg accuracy compounds — so the keep/avoid split matters more here than raw edge elsewhere. This justifies the lane's focus but is not itself a finding.
2. **NHL-specific confounds that will generate false positives if not controlled:**
   - **Goalie confirmation timing.** NHL starting-goalie news often lands 1–3h before puck drop. Any "lead_h" (time-before-start) effect in the 80–95% band is likely a proxy for goalie-confirmation status, not a real edge. Must be checked against `live` and `lead_h` jointly.
   - **Back-to-back + travel.** `b2b` and `rest_days` are correlated with `base_l5_min`/`base_start_rate_l10` (coaches rest starters). A "b2b misses more" signal may just be "starters rested."
   - **Empty-net / late-game live states.** Live 80–95% legs in hockey are dominated by empty-net and 6-on-5 states; `live_states_preholdout.jsonl` must be joined carefully or live results will be an artifact of score-state mix.
   - **Spread size vs moneyline.** "Spread size" in NHL is usually puck-line (±1.5) vs moneyline; these have very different price-to-probability mappings and must not be pooled within the band.
3. **Protected flag (`prot`) is a known selection-bias magnet.** If protected legs are systematically the ones the system already liked, any "protected hits more" result is circular. Must be tested as a *stratifier*, not a *filter*, and reported with the caveat.

### Candidate filters to test (UNTESTED — hypotheses only)

These are the concrete keep/avoid leg filters the lane is designed to produce. Each must be run through the full pipeline (discovery → time-fold stability → BH/Bonferroni → frozen holdout score) before any verdict.

| # | Sport | Candidate rule (hypothesis) | Direction | Discovery n / hit / price | Fold stability | Holdout n / hit / price | Verdict |
|---|-------|------------------------------|-----------|---------------------------|----------------|-------------------------|---------|
| H1 | NHL | Pregame, moneyline, 88–92c sub-band, `lead_h` ≥ 2h, not `b2b` | KEEP | *not run* | *not run* | *not run* | INCONCLUSIVE |
| H2 | NHL | Pregame, puck-line ±1.5, 80–85c sub-band | AVOID (if miss > price) | *not run* | *not run* | *not run* | INCONCLUSIVE |
| H3 | NHL | `b2b` = 1, any market, 80–95c | AVOID | *not run* | *not run* | *not run* | INCONCLUSIVE |
| H4 | NHL | `base_start_rate_l10` < 0.7 (role/minutes proxy), any market | AVOID | *not run* | *not run* | *not run* | INCONCLUSIVE |
| H5 | NHL | `model_p − price` gap ≥ +0.05 (model more confident than price) | KEEP | *not run* | *not run* | *not run* | INCONCLUSIVE |
| H6 | NHL | `model_p − price` gap ≤ −0.05 (model less confident than price) | AVOID | *not run* | *not run* | *not run* | INCONCLUSIVE |
| H7 | NHL | Live, 80–95c, score-state = empty-net / 6-on-5 | AVOID (artifact check) | *not run* | *not run* | *not run* | INCONCLUSIVE |
| H8 | NHL | `prot` = 1, pregame, 85–95c | KEEP (with selection-bias caveat) | *not run* | *not run* | *not run* | INCONCLUSIVE |
| H9 | NHL | `lead_h` < 1h (late placement), any market | AVOID (goalie-news proxy) | *not run* | *not run* | *not run* | INCONCLUSIVE |
| H10 | NHL | `rest_days` ≥ 3 (rust proxy), any market | AVOID | *not run* | *not run* | *not run* | INCONCLUSIVE |

**Variant count tested so far: 0.** (The 10 rows above are pre-registered hypotheses, not tested variants. The multiple-testing ledger must be initialized with these 10 before any scan runs, and every additional sub-band/split added must increment the count.)

---

## Evidence and data used

**Inputs designated for this lane (read-only, not accessed in this session):**
- `research/gb200_zero_miss/inputs/real_distinct_legs.parquet` — distinct real Kalshi ticket legs Oct 21 – Dec 29 2026 (price, model_p, cal_p, live, prot, lead_h, rest_days, b2b, base_l5_min, base_start_rate_l10, hit, is_holdout)
- `research/gb200_zero_miss/inputs/fs_parlay_legs.parquet` — multi-season historical legs (NHL 3 seasons, pregame features)
- `research/gb200_zero_miss/inputs/kalshi_legs_85_95.csv.gz` — Kalshi 85–95c pregame universe Nov 2025 – Dec 26 2026
- `research/gb200_zero_miss/inputs/live_states_preholdout.jsonl` — live game-state snapshots Dec 9–27
- Prior GB-200 outputs: `research/gb200_zero_miss/outputs/leg_filter_scan_*.csv`, `leg_filter_stability_discovery.csv`, `leg_filter_eval.json`, sweep ledgers

**What was actually used in this report:** none of the above — only the task specification and general NHL domain knowledge. This is the core limitation and the reason no verdict is issued.

**Holdout discipline:** Rows dated/placed ≥ 2026-12-28 are untouched. No holdout row was read, scored, or referenced. The frozen-rule holdout score is deferred until a rule is actually frozen.

---

## Near-miss / inverse lines

Because no scan ran, there are no observed near-miss lines. The pre-registered **inverse pairs** to watch for (a keep hypothesis whose inverse is an avoid hypothesis, and vice versa) are:

- **H1 ↔ H2/H9:** If "pregame ML 88–92c, lead ≥ 2h" hits above price, the inverse "puck-line 80–85c" or "late placement < 1h" should miss below price — if both directions confirm, that's a coherent signal; if only one confirms, suspect a confound.
- **H5 ↔ H6:** Positive vs negative model-minus-price gap. If both confirm, the gap is a genuine discriminator. If only the positive side confirms, check whether it's just "model_p is well-calibrated in this band" (i.e., the gap is noise).
- **H3 ↔ H10:** B2B (fatigue) vs long rest (rust). These are near-miss neighbors on the rest axis; a real rest effect should show a monotonic or U-shaped pattern, not a single isolated bucket.
- **H7 (live empty-net) ↔ pregame live:** If live 80–95c legs miss more, verify it's not purely the empty-net/6-on-5 mix by stratifying live legs by score state before declaring a live-vs-pregame effect.

**Near-miss price sub-bands to explicitly test** (to avoid a false "sub-band" finding that's just a smooth gradient): 80–82, 82–85, 85–88, 88–92, 92–95. A real sub-band effect should show a step, not a monotonic slope that's just the price itself.

---

## Risks and false-positive checks

1. **Multiple testing.** With ~10 pre-registered hypotheses × price sub-bands × market types × live/pregame, the variant count will balloon. **BH at q=0.10 is the minimum; Bonferroni is preferred for any filter that will gate real legs.** Every variant must be logged before it is run.
2. **Clustering.** Legs within the same game/date are correlated (same goalie, same score state, same slate). All p-values and CIs must be cluster-robust by game/date. A naive per-leg test will overstate significance.
3. **Time-fold stability.** A filter must replicate across time folds (e.g., Oct–Nov vs Dec, or rolling 2-week folds). A finding that only holds in one fold is **NOT CONFIRMED** regardless of pooled significance.
4. **Holdout is the only confirmation.** Discovery + fold stability is necessary but not sufficient. A rule is CONFIRMED only if it replicates on the untouched ≥ 2026-12-28 holdout, scored once, frozen.
5. **Selection bias on `prot`.** Protected legs are chosen by the system; any `prot` effect is circular unless compared within the same market/price/lead strata.
6. **Goalie-news proxy.** Any `lead_h` or `live` effect must be checked against goalie-confirmation timing; otherwise it's a data-availability artifact, not an edge.
7. **Small-n in sub-bands.** NHL 80–95c legs in a single sub-band over ~2 months may be n < 100. Report n and CI width; do not declare a filter on n < 50 without a strong prior.
8. **Price-band boundary leakage.** Legs at exactly 80c or 95c may be priced differently (round-number effects). Decide inclusion rule up front and log it.
9. **Live-state join integrity.** `live_states_preholdout.jsonl` covers Dec 9–27 only; live legs outside that window must be excluded or flagged, not silently pooled.
10. **The 4:00 AM deadline is a process risk.** Compressing discovery + fold + holdout into one night invites p-hacking. The honest output by 4:00 AM is likely "here are the pre-registered filters and the pipeline; here is what confirmed on discovery/folds; holdout score pending." Do not let the deadline convert INCONCLUSIVE into CONFIRMED.

---

## Recommended next tests

**Immediate (before any ladder use):**
1. **Initialize the multiple-testing ledger** with the 10 pre-registered hypotheses (H1–H10) and the 5 price sub-bands. Log every variant before running.
2. **Run the discovery scan** on `real_distinct_legs.parquet` (NHL only, ≤ 2026-12-26) and `fs_parlay_legs.parquet` (NHL 3 seasons) separately — do not pool the two sources; report each.
3. **Cluster-robust tests** by game/date; report n, hit rate, mean price, and cluster-adjusted CI for each cell.
4. **Time-fold stability:** split discovery into ≥ 2 time folds; a filter must hold in both.
5. **BH (q=0.10) and Bonferroni** on the full variant set; report both.

**Before any CONFIRMED verdict:**
6. **Stratify `lead_h` and `live` by goalie-confirmation status** (join against any available goalie-news timestamp; if unavailable, flag as unresolved confound).
7. **Stratify live legs by score state** (empty-net, 6-on-5, tied, leading) using `live_states_preholdout.jsonl`; exclude or separately report empty-net-dominated cells.
8. **Check `prot` within strata** (same market/price/lead) to defuse selection bias.
9. **Freeze the surviving rule(s)** and score **once** on the ≥ 2026-12-28 holdout. Report holdout n / hit / price separately. Do not re-tune after seeing holdout.

**Deliverable format for the next run:** populate the candidate-filter table above with real discovery n/hit/price, fold stability (pass/fail per fold), holdout n/hit/price, and verdict (CONFIRMED / NOT CONFIRMED / INCONCLUSIVE), plus the final variant count.

---

**Variant count: 0 tested (10 pre-registered hypotheses pending).**
**Holdout: untouched.**
**Verdict on all candidates: INCONCLUSIVE — not yet run.**