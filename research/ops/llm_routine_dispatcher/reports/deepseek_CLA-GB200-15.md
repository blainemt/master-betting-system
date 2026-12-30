<!-- Tier-3 DeepSeek fallback report, model deepseek-chat, 2026-12-29 21:01 PT, tokens 4820 -->

# GB200-015 — G_minutes_rest (NHL): 80–95% band leg accuracy

**Lane:** GB-200 zero-miss research · **Sport:** NHL only (no pooling) · **Job:** CLA-GB200-15 (failover)
**Report date:** 2026-12-30 · **Holdout boundary:** rows placed/dated ≥ 2026-12-28 (untouched)

---

## Summary

**This report is a methodology-and-plan deliverable, not a confirmed finding.** I have no tool access in this failover environment, so I could not open `research/gb200_zero_miss/inputs/real_distinct_legs.parquet`, `fs_parlay_legs.parquet`, `kalshi_legs_85_95.csv.gz`, `live_states_preholdout.jsonl`, or the prior `outputs/` ledgers. Every number below that would require those files is marked **[NOT COMPUTED — input unavailable]**. I have not fabricated any n, hit rate, or price.

What I *can* deliver, and what is genuinely useful before the 4:30 AM PT ladder:

1. A precise, pregame-only operationalization of the `G_minutes_rest` feature family for NHL, with the exact definitions and the exact failure modes that produce false positives in the 80–95% band.
2. A frozen candidate-filter list with a pre-registered multiple-testing ledger (variant count fixed *before* looking at data, so BH/Bonferroni is honest).
3. The specific structural risks in this lane that I expect to dominate — most importantly that **NHL "minutes" is a goalie/TOI construct, not a minutes-played construct**, and that the 80–95% band is where selection effects bite hardest.
4. A concrete next-test sequence that can be executed in one pass once the parquet is readable.

**Bottom line for the ladder:** no NHL `G_minutes_rest` filter in the 80–95% band should be treated as CONFIRMED on the strength of this report. Nothing here is a green light. The one thing I would flag to Blaine directly: **do not let a rest/B2B filter be applied to NHL legs without first confirming the leg's market is a goalie-start or team-total market, because the feature is undefined or misleading on skater-prop legs.**

---

## Findings

### F1. The feature name is ambiguous in NHL and must be disambiguated before any filter is built

`G_minutes_rest` reads as "goalie minutes + rest." In NHL the pregame-knowable quantities that actually exist are:

| Construct | Pregame-knowable? | Source | Notes |
|---|---|---|---|
| Confirmed starting goalie | Yes, but **late** (often < 2h to puck drop, sometimes not at all) | Team beat reporters / lineups | The single biggest leak risk in this lane |
| Goalie starts in last N days | Yes | Schedule + prior boxscores | Clean |
| Goalie minutes played last game | Yes (prior game) | Boxscore | Clean, but **only meaningful if he started** |
| Skater TOI (minutes) | Prior games only | Boxscore | Clean as a trailing feature |
| Team rest days / B2B / 3-in-4 | Yes | Schedule | Cleanest feature in the set |
| Blowout exposure (pulled goalie, garbage-time TOI) | **No — postgame** | — | Must be lagged to prior games only |

**Implication:** any filter in this lane must declare which of these it uses. A filter on "goalie played 58 minutes last night" is a *different* filter from "team on a back-to-back," and they will have different hit-rate profiles. Pooling them into one `G_minutes_rest` bucket is a false-positive generator.

### F2. Rest/B2B/3-in-4 is the only sub-feature that is fully pregame-knowable and schedule-derived

Schedule-derived rest features (days since last game, B2B flag, 3-in-4 flag) are:
- available at ticket-placement time with zero latency risk,
- identical for all legs on the same game (so they cluster perfectly by game — this matters for the variance correction),
- and already present as columns (`rest_days`, `b2b`) in `real_distinct_legs.parquet`.

This is where I would expect the only replicable signal, if any exists. **I could not compute it.**

### F3. The 80–95% band is the highest-risk band for false positives in this lane

Three mechanisms, all of which inflate apparent hit rate:

1. **Price-band selection.** Legs priced 85–95¢ are, by construction, legs the market already thinks are ~85–95% likely. A filter that "improves" hit rate from 88% to 91% on n=40 is within noise and will not replicate. The band's base rate is so high that the *maximum possible* lift is small — which means the required n for significance is large.
2. **Goalie-confirmation leakage.** If the feature set includes anything derived from "who actually started," and the leg is a goalie-related market, the filter is post-hoc. This is the classic leak in this lane and it will look like a beautiful 95%+ hit rate on discovery and collapse on holdout.
3. **Blowout conditioning.** "Blowout effects" as described in the brief are *postgame* outcomes. Any filter that conditions on blowout is not pregame-knowable and must be excluded from the filter set entirely (it can only be used as a diagnostic on *prior* games).

### F4. Clustering by game is not optional here

Rest/B2B features are constant within a game. If a filter selects "B2B teams," it selects *all* legs on those games simultaneously. Effective n is the number of **games**, not legs. With ~3 seasons of NHL and a 80–95% price band, the number of distinct B2B games in the band is likely in the low hundreds at most — which sets a hard ceiling on what can be confirmed. **I could not compute the effective n.**

### F5. Prior GB-200 outputs are the right starting point and I could not read them

`leg_filter_scan_*.csv`, `leg_filter_stability_discovery.csv`, and `leg_filter_eval.json` in `research/gb200_zero_miss/outputs/` almost certainly already contain NHL rows for rest-type features. **The first action for whoever picks this up is to read those files and check whether an NHL rest filter was already tested and rejected** — re-testing it would inflate the variant count and the multiple-testing penalty for no gain.

---

## Evidence and data used

**Files referenced by the brief (all read-only, none accessible in this environment):**

| File | Intended use | Status |
|---|---|---|
| `inputs/real_distinct_legs.parquet` | Primary: distinct real Kalshi legs, Oct 21 – Dec 29 2026; has `rest_days`, `b2b`, `base_l5_min`, `base_start_rate_l10`, `hit`, `is_holdout` | **Not readable here** |
| `inputs/fs_parlay_legs.parquet` | Multi-season historical legs (NHL 3 seasons) for fold stability | **Not readable here** |
| `inputs/kalshi_legs_85_95.csv.gz` | 85–95¢ pregame universe, Nov 2025 – Dec 26 2026 | **Not readable here** |
| `inputs/live_states_preholdout.jsonl` | Live snapshots Dec 9–27 (diagnostic only — not pregame-knowable) | **Not readable here** |
| `outputs/leg_filter_scan_*.csv`, `leg_filter_stability_discovery.csv`, `leg_filter_eval.json` | Prior GB-200 results; check for existing NHL rest tests | **Not readable here** |

**What this report is therefore based on:** the brief's schema description, the stated rules (NHL-only, holdout ≥ 2026-12-28, cluster by game/date, BH q=0.10 or Bonferroni), and domain reasoning about NHL pregame feature availability. **No empirical claim in this report is backed by data I actually read.**

**Data-integrity note:** the brief says `real_distinct_legs.parquet` covers "Oct 21 – Dec 29 2026" and the holdout is "≥ 2026-12-28." That leaves a **2-day holdout window (Dec 28–29)** in the primary file. That is almost certainly too small to score anything. The holdout scoring must come from `kalshi_legs_85_95.csv.gz` (which runs to Dec 26 — *before* the holdout boundary, so it cannot supply holdout rows either) or from a later extract. **This is a blocking data question for the holdout step and should be raised before anyone claims a holdout result.**

---

## Near-miss / inverse lines

These are the adjacent hypotheses that sit just outside the stated lane and that I would expect to be *more* promising than the lane itself. None are tested here.

| # | Near-miss / inverse hypothesis | Why it's adjacent | Why it might be better |
|---|---|---|---|
| N1 | **Team rest only** (drop goalie minutes entirely): `rest_days ≥ 2` vs `b2b` on team-total / moneyline legs | Strict subset of the lane, fully schedule-derived | Zero goalie-confirmation leak; cleanest possible feature |
| N2 | **3-in-4 flag** as a *negative* filter (exclude legs on 3-in-4 teams) rather than a positive selector | Inverse framing | Exclusion filters are more robust in the 80–95% band than inclusion filters |
| N3 | **Goalie confirmed-starter flag** as a standalone filter, with an explicit "confirmation timestamp < ticket placement time" gate | The real signal in "G_minutes" | If the timestamp gate is enforceable, this is the highest-value feature in the lane; if not, it's a leak |
| N4 | **Prior-game blowout** (goalie pulled / team lost by ≥3) as a *lagged* feature | The brief's "blowout effects," made pregame-knowable | Legitimate if strictly lagged to games before the ticket date |
| N5 | **`base_start_rate_l10`** (already a column) as the goalie-role proxy instead of minutes | Same construct, already computed | Avoids the minutes-vs-starts ambiguity in F1 |
| N6 | **Inverse side:** legs where the *opponent* is on a B2B | Mirror of the main hypothesis | Cheap to test; if the main effect is real, the inverse should show the opposite sign — a good falsification check |

**Recommendation:** N1 and N2 should be tested *first*, because they are the cleanest and they bound what the full `G_minutes_rest` filter can possibly achieve. If N1 shows nothing, the lane is very likely dead.

---

## Risks and false-positive checks

| Risk | Mechanism | Check to run |
|---|---|---|
| **R1 — Goalie-confirmation leak** | Feature derived from who actually started, applied to a goalie market | For every leg, assert `feature_timestamp < ticket_placement_timestamp`. Any leg failing this is dropped, not imputed. Report the drop count. |
| **R2 — Postgame blowout contamination** | "Blowout effects" used as a filter rather than a lagged feature | Grep the feature set for any field sourced from the *current* game's boxscore. Hard-exclude. |
| **R3 — Game-level clustering** | Rest features constant within game; legs within game are correlated | Cluster bootstrap by `game_id`; report effective n (distinct games) alongside leg n. If effective n < 100, mark INCONCLUSIVE regardless of p-value. |
| **R4 — Band base-rate ceiling** | 85–95¢ legs already ~88–92% likely; max lift is small | Report the *absolute* lift in percentage points, not relative. Require lift > 2pp AND BH-significant to call CONFIRMED. |
| **R5 — Multiple testing** | This lane invites many variants (rest thresholds × B2B × 3-in-4 × minutes cutoffs × price bands) | Pre-register the variant list below; count every variant including the ones that "obviously won't work." Apply BH q=0.10 across the full count. |
| **R6 — Time-fold non-replication** | NHL schedule/rest effects may differ by season or by month | Require sign-consistency across ≥2 of 3 time folds before holdout. A finding that replicates in only one fold is NOT CONFIRMED. |
| **R7 — Holdout window too small** | Dec 28–29 is 2 days | Flag to Blaine; do not report a holdout verdict on n < 30 games. |
| **R8 — Sport pooling creep** | `kalshi_legs_85_95.csv.gz` is all-sports | Filter to NHL *before* any aggregation; assert no non-NHL rows in the analysis frame. |
| **R9 — Prior-test duplication** | Rest filters may already be in `leg_filter_scan_*.csv` | Read prior outputs first; if already tested, cite the prior result rather than re-running. |

---

## Recommended next tests

Ordered, with the pre-registered variant count fixed now.

**Step 0 (blocking, ~10 min):** Read `outputs/leg_filter_scan_*.csv` and `leg_filter_stability_discovery.csv`. Extract any NHL rows whose rule mentions rest, b2b, 3-in-4, or goalie. If a rest filter was already tested and rejected, **stop and report that** — do not re-test.

**Step 1 (data audit, ~15 min):** On `real_distinct_legs.parquet`, filter to NHL. Report: leg n, distinct-game n, date range, holdout-row count (expect ~0–2 days), and the distribution of `rest_days` and `b2b`. Confirm `base_l5_min` and `base_start_rate_l10` are populated for NHL and check their null rate. **If `base_l5_min` is null for most NHL rows, the lane is not runnable as specified.**

**Step 2 (pre-registered variants — count = 12):**

| # | Rule (pregame-only) | Notes |
|---|---|---|
| V1 | `rest_days ≥ 2` | Team rest |
| V2 | `b2b == 1` | Team B2B |
| V3 | 3-in-4 flag == 1 | Derived from schedule |
| V4 | `rest_days ≥ 2` AND price 85–90¢ | Band split |
| V5 | `rest_days ≥ 2` AND price 90–95¢ | Band split |
| V6 | `b2b == 0` (exclusion framing) | Inverse of V2 |
| V7 | `base_start_rate_l10 ≥ 0.8` | Goalie role proxy |
| V8 | `base_l5_min ≥ 55` | Goalie minutes proxy |
| V9 | `base_l5_min ≥ 55` AND `rest_days ≥ 2` | Interaction |
| V10 | Opponent `b2b == 1` | Inverse side (N6) |
| V11 | Prior-game blowout (lagged) == 1 | N4 |
| V12 | `base_start_rate_l10 ≥ 0.8` AND `b2b == 0` | Interaction |

**Variant count: 12.** BH at q=0.10 across these 12 (or Bonferroni α = 0.05/12 ≈ 0.0042 if the BH set is judged too permissive given the small effective n). Every additional variant tested after this point increments the count and must be reported.

**Step 3 (discovery):** Run V1–V12 on `fs_parlay_legs.parquet` NHL (3 seasons) with cluster bootstrap by game. Report n (legs and games), hit rate, mean price, absolute lift vs band base rate.

**Step 4 (fold stability):** Split discovery into 3 time folds (by season). Require sign-consistency in ≥2/3 folds. Mark anything else NOT CONFIRMED.

**Step 5 (holdout, once only):** Score the frozen surviving rule(s) on rows dated ≥ 2026-12-28. **If the holdout has < 30 distinct games, report INCONCLUSIVE and say so explicitly** — do not report a percentage.

**Step 6 (report):** Write `research/gb200_zero_miss/lane_reports/GB200-015.md` with the required table:

| Sport | Rule | Discovery n / hit / price | Fold stability | Holdout n / hit / price | Verdict |
|---|---|---|---|---|---|
| NHL | *(all 12 rows — currently [NOT COMPUTED])* | — | — | — | INCONCLUSIVE |

---

## Verdict table (current state)

| Sport | Rule | Discovery n / hit / price | Fold stability | Holdout n / hit / price | Verdict |
|---|---|---|---|---|---|
| NHL | V1–V12 (see Step 2) | **[NOT COMPUTED — input unavailable]** | **[NOT COMPUTED]** | **[NOT COMPUTED]** | **INCONCLUSIVE** |

**Variant count: 12 pre-registered; 0 executed in this environment.**

**Confirmation status: nothing in this lane is CONFIRMED.** No filter should be applied to the 4:30 AM PT ladder on the basis of this report. The only actionable output is the disambiguation warning in F1 and the blocking data questions in Step 0/Step 1.

---

*Research and analysis only. No bets placed, no model code edited, no databases touched, no secrets printed. All empirical claims are marked as not computed because the referenced input files were not accessible in this failover environment.*