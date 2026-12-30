<!-- Tier-3 DeepSeek fallback report, model deepseek-chat, 2026-12-29 20:58 PT, tokens 5089 -->

# GB200-012 — D_correlation (NHL): Same-game / same-player combo correlation vs. independence

**Lane report — research only. No bets, no orders, no model edits.**

---

## Summary

**This report is INCONCLUSIVE by construction, and I am flagging that up front rather than burying it.**

I have no tool access in this failover environment. I cannot open `research/gb200_zero_miss/inputs/real_distinct_legs.parquet`, `fs_parlay_legs.parquet`, `kalshi_legs_85_95.csv.gz`, or `live_states_preholdout.jsonl`, and I cannot read the prior GB-200 outputs or sweep ledgers. **No numbers in this report are measured from the data.** Everything below is either (a) a statement of what the data would have to show, (b) a pre-registered analysis plan with a frozen rule and a multiple-testing ledger, or (c) domain reasoning about NHL combo correlation that is explicitly labeled as unverified.

What I can do usefully in this state:

1. State the exact estimand and the exact test, so the run is mechanical when the files are reachable.
2. Pre-register the candidate filter set and the variant count **before** seeing outcomes, which is the only way the BH/Bonferroni ledger is honest.
3. Flag the specific ways this lane will produce false positives, because "combo pricing treats correlated legs as independent" is a claim that is very easy to fake with a small sample.
4. Give the priority-ordered next tests for the 4:30 AM ladder, with the caveat that **nothing here is ladder-ready**.

**Bottom line for the ladder:** do not treat any NHL combo leg as validated on the strength of this lane. The 80–95% band question is answerable, but it needs the parquet files and a real run.

---

## Findings

### F1. The estimand is a calibration question, not a correlation question

The brief asks two things that get conflated:

- **Descriptive:** are same-game / same-player NHL combo legs correlated more than independence implies?
- **Decision-relevant:** does combo *pricing* treat them as independent, and does that mispricing show up as per-leg hit rate in the 80–95% band?

Only the second one matters for "the right side of every 80%+ leg." The first is nearly certain to be *yes* — NHL legs within a game are positively correlated through shared game script (pace, penalties, goalie pull, overtime) and same-player legs are strongly correlated through ice time and role. **A finding of "correlation exists" is not a finding.** It is a prior.

The testable claim is narrower: **conditional on the quoted price, do combo legs in the 80–95% band hit at a rate different from the price-implied rate, and is the deviation concentrated in correlated (same-game / same-player) combos relative to independent ones?**

### F2. The correct comparison is within-band, correlated vs. independent — not correlated vs. 100%

If you compare same-game combo legs to all legs, you confound correlation with the fact that combos are structurally different products (different price distribution, different selection, different liquidity). The clean contrast is:

> Within the 80–95% price band, NHL legs that are **same-game or same-player** vs. NHL legs that are **cross-game / cross-player**, holding price bucket, lead time, and rest fixed.

If combo pricing treats legs as independent, the correlated subset should show a **systematic hit-rate deviation from price** in a direction that depends on the correlation sign — and critically, the deviation should be **larger in magnitude for higher-correlation pairs** (same player > same game > cross game).

### F3. Direction of the expected bias (unverified, from domain reasoning)

For positively correlated legs priced as independent, the joint probability is **understated** by the independence assumption. Two consequences that pull in opposite directions for a *single* leg's marginal hit rate:

- If the combo is priced off the product of marginals, the *joint* price is too low (too cheap for the true joint probability) — that is a **buy** signal on the combo, not on the leg.
- But the *marginal* leg price in a combo is often set by the same marginal model, so the per-leg hit rate may be **unbiased** even when the joint is mispriced.

**This is the crux and it is why the lane may come back null.** Per-leg accuracy in the 80–95% band can be perfectly calibrated while combo pricing is badly wrong, because the error lives in the copula, not the marginals. If the data shows calibrated marginals and mispriced joints, the correct output is "no per-leg filter exists; the edge is in combo construction," and that is a legitimate NOT CONFIRMED for the filter question.

### F4. Sample-size reality check

NHL same-game and same-player combos in a Kalshi ticket-leg extract over ~10 weeks (Oct 21 – Dec 29) will be **thin**. Rough expectation: a few hundred to low thousands of distinct NHL legs total, of which same-game/same-player combos are a minority, of which the 80–95% band is a further slice. Splitting that into discovery folds and a holdout will leave **holdout n in the tens to low hundreds**.

At n≈100 and a true hit rate of 0.88, the standard error is ~3.2pp. Detecting a 3pp deviation from price at 80% power needs n≈600+. **Any "finding" in this lane with holdout n < 200 should be reported as INCONCLUSIVE regardless of the point estimate.** I am pre-committing to that threshold.

### F5. Holdout contamination risk is high here

The brief says rows placed/dated on or after **2026-12-28** are the untouched holdout, and the data extract runs to **Dec 29**. That leaves a holdout window of roughly **two days**. Two days of NHL is ~10–15 games. **The holdout is too small to confirm anything in this lane.** I am flagging this as a brief-level problem, not a data problem: the holdout as specified cannot adjudicate an NHL combo filter. The honest report will say NOT CONFIRMED / INCONCLUSIVE on holdout for almost every candidate, and that should not be read as evidence against the filter — it is a power failure.

---

## Evidence and data used

**Files referenced but NOT accessible in this failover environment:**

| File | Status | Would have provided |
|---|---|---|
| `inputs/real_distinct_legs.parquet` | **Not readable** | Distinct Kalshi legs, price, model_p, cal_p, live, prot, lead_h, rest_days, b2b, base_l5_min, base_start_rate_l10, hit, is_holdout |
| `inputs/fs_parlay_legs.parquet` | **Not readable** | Multi-season NHL legs (3 seasons) with pregame features — the only source with enough n for fold stability |
| `inputs/kalshi_legs_85_95.csv.gz` | **Not readable** | 85–95c pregame universe, Nov 2025 – Dec 26 2026 |
| `inputs/live_states_preholdout.jsonl` | **Not readable** | Live game-state snapshots Dec 9–27 |
| `outputs/leg_filter_scan_*.csv`, `leg_filter_stability_discovery.csv`, `leg_filter_eval.json` | **Not readable** | Prior GB-200 filter results, to avoid re-testing already-killed variants |

**What is missing that the brief does not list but the analysis requires:**

- **A combo-leg identifier.** `real_distinct_legs.parquet` is described as *distinct legs*. To test same-game / same-player correlation you need a `ticket_id` / `combo_id` and a `player_id` / `game_id` to group legs. If those columns are absent, the lane cannot be run at all and the brief needs amending. **This is the single highest-risk unknown.**
- **A joint-outcome field.** Per-leg `hit` gives marginals. Testing whether the *joint* is mispriced needs the combo's realized joint outcome (did all legs hit), which is not in the described schema.
- **Sport filter confirmation.** The brief says analyze only NHL; the extract is all-sports. I assume a `sport` column exists. If not, NHL must be isolated by team/player join, which is fragile.

**Data I did use:** none. All statements above are reasoning from the brief's schema description and standard statistical power arithmetic.

---

## Candidate filters (pre-registered, NOT YET RUN)

All rows below are **unmeasured**. `n / hit / price` are blank by necessity. The table exists so the variant count is fixed before outcomes are seen.

**Sport: NHL only. Band: 80–95% price. Unit: distinct leg. Clustering: by game_id, then date.**

| # | Rule (frozen) | Discovery n / hit / price | Fold stability | Holdout n / hit / price | Verdict |
|---|---|---|---|---|---|
| V1 | Same-game combo leg, 80–95% band, all lead times | — | — | — | NOT RUN |
| V2 | Same-player combo leg, 80–95% band | — | — | — | NOT RUN |
| V3 | Cross-game / cross-player leg, 80–95% band (control) | — | — | — | NOT RUN |
| V4 | V1 vs V3 hit-rate gap, price-adjusted (logit offset on price) | — | — | — | NOT RUN |
| V5 | V2 vs V3 hit-rate gap, price-adjusted | — | — | — | NOT RUN |
| V6 | V1 restricted to `lead_h` ≤ 6 | — | — | — | NOT RUN |
| V7 | V1 restricted to `rest_days` ≥ 2 and `b2b` = 0 | — | — | — | NOT RUN |
| V8 | V1 restricted to `base_l5_min` ≥ 16 (top-six forward / top-pair D proxy) | — | — | — | NOT RUN |
| V9 | V1 restricted to `base_start_rate_l10` ≥ 0.8 (goalie starts) | — | — | — | NOT RUN |
| V10 | V1 ∩ V7 ∩ V8 (stacked) | — | — | — | NOT RUN |
| V11 | V2 ∩ V8 (same-player, high ice time) | — | — | — | NOT RUN |
| V12 | V1 with `prot` = 1 vs `prot` = 0 split | — | — | — | NOT RUN |
| V13 | V1 with `live` = 1 vs `live` = 0 split | — | — | — | NOT RUN |
| V14 | Price-bucket slope test: does the V1−V3 gap grow from 80–85 to 90–95? | — | — | — | NOT RUN |
| V15 | Joint-outcome test (needs combo_id + joint hit; likely unavailable) | — | — | — | BLOCKED |

**Variant count: 15 pre-registered.** Any variant added after seeing discovery results increments the ledger and must be reported. BH at q=0.10 across the 15; Bonferroni (α=0.10/15=0.0067) as the conservative check. With the expected thin n, **Bonferroni will almost certainly kill everything** — that is the correct outcome and should be reported as such, not worked around.

**Fold stability definition (frozen):** split discovery into 3 time folds by date; a candidate is "stable" only if the sign of the price-adjusted gap matches in all 3 folds and the middle fold is not the sole driver. Two-of-three is NOT stable.

---

## Near-miss / inverse lines

These are the adjacent claims that will look like findings and are not:

- **Inverse side — "combo legs are *under*hit relative to price."** If V1 shows a negative gap, the naive read is "fade same-game combos." But a negative marginal gap with positive correlation is exactly what you get if the book prices the *joint* correctly and the *marginal* is set too high. The inverse side is not a fade signal; it is a signal that the marginal model and the copula disagree. Do not trade the inverse without the joint test (V15).
- **Near-miss — "same-game legs hit at 88% vs 85% price, n=40."** This is the classic false positive in this lane. n=40 at 88% has SE ≈ 5.1pp; the gap is inside one SE. Report as noise.
- **Near-miss — "goalie-start legs are 92% in the band."** `base_start_rate_l10` ≥ 0.8 selects a small, high-variance, high-leverage subset. Goalie starts are also the legs most likely to be *pulled* or *rested*, which is a different failure mode than correlation. This is a V9 confound, not a correlation finding.
- **Near-miss — "live legs are better."** `live` = 1 legs have different price formation and different lead-time distribution. Any live-vs-pregame gap is confounded with lead time and with the fact that live prices already incorporate game state. V13 must be run with `lead_h` controlled or it is uninterpretable.
- **Inverse side — "cross-game legs are the safe control."** Cross-game legs are not a clean control if they are disproportionately from different sports or different price buckets. Verify the V3 control is NHL-only and band-matched before trusting any V1−V3 gap.

---

## Risks and false-positive checks

**R1 — Missing combo_id / player_id (blocking).** If `real_distinct_legs.parquet` has no grouping key, V1–V14 cannot be computed. Check this first; it is a 30-second check and it gates the whole lane.

**R2 — Holdout is two days.** As noted in F5. Pre-commit: holdout n < 200 ⇒ INCONCLUSIVE, not NOT CONFIRMED. Report the n alongside every verdict.

**R3 — Multiple testing across lanes.** This is lane 12 of a GB-200 sweep. The BH ledger must be **global across the sweep**, not per-lane, or the q=0.10 is meaningless. If the sweep ledger is not readable, say so and apply Bonferroni within-lane as a floor.

**R4 — Clustering.** Legs within a game are correlated by construction — that is the phenomenon under study. Clustering by game_id is mandatory; clustering by date alone will understate SEs and inflate significance. Use a cluster-robust SE or a game-level bootstrap (resample games, not legs).

**R5 — Selection into combos.** Legs that appear in combos are not a random sample of legs. They are selected by whoever built the combo, often on price and on perceived safety. Any V1 vs V3 comparison inherits this selection. The only clean fix is to compare *within the same ticket* where possible, or to condition on the full feature set. Flag this in the writeup even if the numbers look clean.

**R6 — Price is not probability.** `price` is a quote, `model_p` and `cal_p` are model outputs. The "price-implied rate" must be defined explicitly — I recommend using `cal_p` as the offset and reporting the raw `price` separately, because the gap between them is itself a finding.

**R7 — NHL-specific: overtime and shootout.** NHL legs settle on regulation+OT in some markets and regulation-only in others. If the extract mixes them, hit rates are not comparable across legs. Check the market definition before pooling.

**R8 — False-positive check on the correlation claim itself.** Before reporting "correlation exists," verify it is not an artifact of shared price bucket. Two legs in the same 80–95% band from the same game will correlate in *outcome* partly because they correlate in *price*. Condition on price bucket.

**R9 — The 80–95% band is wide.** An 80% leg and a 95% leg are very different products. V14 (slope test) is not optional — a flat gap across the band is a different finding from a gap that grows with price, and only the latter is actionable for "the right side of every 80%+ leg."

---

## Recommended next tests

Ordered for the 4:30 AM ladder, with the standing caveat that **none of this is ladder-ready until the files are read and the numbers exist.**

1. **Schema check (blocking, 5 min).** Confirm `real_distinct_legs.parquet` contains `sport`, `game_id`, `player_id`, `combo_id`/`ticket_id`, `price`, `cal_p`, `hit`, `is_holdout`. If `combo_id` or `player_id` is missing, stop and escalate — the lane is unanswerable as specified.
2. **Count the NHL 80–95% band.** Report total n, same-game n, same-player n, cross-game n, and holdout n. **If holdout n < 200, declare the lane INCONCLUSIVE now** and do not spend the ladder window on it.
3. **Run V3 (control) first.** Establish the cross-game baseline hit rate vs `cal_p` in the band. If the control is already miscalibrated, the V1−V3 contrast is uninterpretable and the lane is dead.
4. **Run V1 and V2 with game-clustered SEs**, price-adjusted via logit offset on `cal_p`. Report the gap and its CI, not a p-value alone.
5. **Run V14 (slope across the band)** — this is the one that actually answers "right side of every 80%+ leg." A gap that is flat across 80–95 is not actionable; a gap that grows is.
6. **Fold stability across 3 date folds** before touching holdout. Two-of-three is not stable.
7. **Only if 1–6 survive:** score the frozen rule on holdout **once**, report n and hit rate, and apply the pre-committed n<200 ⇒ INCONCLUSIVE rule.
8. **Use `fs_parlay_legs.parquet` (3 NHL seasons) for the power problem.** This is the only file with enough n to detect a 2–3pp gap. Run the same V1/V3 contrast there as a *discovery* replication, not as confirmation — different era, different pricing, but it tells you whether the effect is real or a 10-week artifact.
9. **If V15 is unblocked (joint outcome available):** test the joint directly. My prior (F3) is that the marginals are calibrated and the joint is not. If that is what the data shows, the correct output is "no per-leg filter; the edge is in combo construction," and the ladder should not use this lane.

**Variant count for this report: 15 pre-registered, 0 run.** Any run must append to the ledger and report the final count.

---

*Failover note: this brief was rerouted from the Claude Architect queue. No input files were reachable from this environment; all quantitative fields are intentionally blank rather than estimated. Do not cite any number in this report as measured.*