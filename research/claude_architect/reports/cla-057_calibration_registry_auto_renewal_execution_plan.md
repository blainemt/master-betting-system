# CLA-057 — Calibration-Registry Auto-Renewal Execution Plan So Certified Daily Lists Stay Live

**Author:** Claude Architect (Worker 5) · **Written:** 2026-12-26 15:37 PT · **Status:** research/spec only — no production code, registry file, daemon or database was touched.

**How this was produced.** Code, JSON and markdown were read directly. All numbers were computed with `jq` over JSON/JSONL files; Python, DuckDB and SQLite were not used (the first two are denied in this runner, the third is forbidden). The exact commands are in `research/claude_architect/reports/CLA-057_scripts/queries.sh`, and the rebuilt contract table is `CLA-057_scripts/dataset_a_dedup.jsonl`.

**CLA-034 status.** No CLA-034 report exists on disk. Its only run (`research/claude_architect/logs/CLA-034_w5_20261226T140017.log`) ended at the session cap before writing anything. This plan is therefore designed from code, as the brief allows.

---

## 0. Bottom line

1. **There are two calibration authorities, and they fail in opposite directions.**
   - The **shared probability registry** (`research/calibration_registry/`) gates every official daily list. It expires hard and has been expired since **2026-11-07 00:00 UTC — 50 days**. The active release (`v3`) was valid for 24 hours.
   - The **Kalshi OOS gate table** (`empirical_oos_gate_table.json`, read by `preplacement_gate.validate_oos_tier_gate`) gates live placements. It **never expires**: the staleness check only runs if the file carries `max_age_days`, and the file does not.
2. **Renewing the shared registry's validity window will not, by itself, bring one certified leg back.** The consumer rejects every row unconditionally (`registry.py:151,173`), the release holds zero certificates, and each rejected row today carries 20 reasons, 18 of which are missing row evidence unrelated to expiry. Certified lists need three things in order: a live window, row evidence from the builders, and an authorised certificate issuance step. Auto-renewal delivers the first and makes the other two visible. I am stating this plainly because the brief's premise ("certified cells expire and block good legs") is only one-third of the actual blocker.
3. **For the Kalshi gate table, staleness costs coverage, measurably.** In a walk-forward replay of 5,036 settled contracts, a table rebuilt weekly instead of daily wrongly blocked 215 of the 2,791 legs a daily table would admit (7.7%). Those blocked legs hit 95.3% (95% CI 91.7–97.5%) at a mean ask of 0.888. A 14-day-old table blocks 37%, a 28-day-old table 72%.
4. **Certification validates the label, not the edge.** Daily-renewed certified cells hit 90.7% forward at a mean ask of 0.907 (85% tier) and 92.5% at 0.927 (90% tier). Both clear their labels with room (Wilson lower bounds 0.896 and 0.911). Neither shows an edge over the ask before fees; after the ~0.6c taker fee both are slightly negative. Renewal keeps honest labels live; it does not create expected value.
5. **Drift alarms work for busy cells only.** Detecting a 5-point drop in hit rate takes an expected 78–190 new contracts. Three of the nine certified cells collect that in under six days; the other six need roughly 10–66 days. Age expiry and a recency floor must carry the slow cells.
6. **Four defects found along the way** (section 3.4): the inert staleness check; a calibration-error statistic that mixes denominators and decides one certified cell; a spec matrix that contradicts the machine table for one NHL cell; and no forward-tracker cross-check for NFL.

Recommended action: ship Track A (gate-table auto-renewal, sections 5 and 7) now, in shadow for seven days. Start Track B1 (registry window renewal) in parallel, and schedule B2/B3 as the real work for certified lists. Five owner decisions are listed in section 9.

---

## 1. Inventory: registry files, consumers and expiry rules

"Cell" below means one stratum of settled contracts, for example `nba|STD|no|0.90-0.95` (sport, protected-or-standard series, side, ask band). "Tier" is the label a leg claims: 85%+ or 90%+.

| # | Artifact | Consumers | Expiry / freshness rule in code | State on 2026-12-26 |
|---|---|---|---|---|
| 1 | `research/calibration_registry/current.json` → `versions/honest-selected-20261105-v3/snapshot.json` (sha256-pinned, six bundled evidence files re-hashed on every read) plus `activation.json` | Ten modules through `adapters.review` / `observe`: `top_lists.py`, `daily_top50.py`, `alt50.py`, `unders_list.py`, `app_picks.py`, `ui_product.py`, `scripts/best20.py`, `scripts/daily_plan.py`, `engine/dabble_less_slips.py`, `research/megaparlay/build.py` (14 registered routes) | `evaluation_start <= now < valid_until` else `registry_expired_or_evaluation_not_started` (`registry.py:164-165`); publication and training cutoff must precede evaluation; quote and availability evidence at most 900 s old (`:117,:130`); activation version must equal pointer version (`:23-30`) | `valid_until` = 2026-11-07T00:00Z. Expired 50 days. `operational_certificates: []`. |
| 2 | `research/calibration_board.json` (the independent authority the registry defers to) | Bundled into the registry snapshot as evidence | None. Sets `minimum_dates: 20`, `minimum_games: 100`, `default_action: exclude` | Generated 2026-11-06. Zero certified segments, zero operational promotions. |
| 3 | `research/model_researcher/cos085c_downside_cal_gate_2026-12-25/empirical_oos_gate_table.json` | `preplacement_gate.validate_oos_tier_gate` (`:1397`), called from the main gate (`:2267`) and `scripts/place_combo.py` (`:1870,:1937`) | Optional: only if the table has **both** `max_age_days` and `generated_at(_utc)` (`:1457-1477`). Cell rules: `n_unique_contracts >= 30`, `n_dates >= 7`, hit rate, Wilson and bootstrap lower bounds, mean ask, calibration error (`:1087-1133`) | Generated 2026-12-25T22:21:50Z. **No `max_age_days` key, so no expiry.** No pointer, no hash pin. Refresh is a manual "re-run weekly" note (`GATE_SPEC.md` §4). |
| 4 | `research/megaparlay/certified_buckets.json` | `research/megaparlay/build.py` | None | Schema 1, zero buckets. |
| 5 | `data/iteration/registry.json` (blend weights, version `v4`) | `picks.py` | None | Fit window ended 2026-11-12; promoted 2026-11-18 (38 days ago). |
| 6 | `data/engine/alt_ladder_v1.json` (alt-ladder blend coefficients) | `engine/alt_ladder.cal_prob`; verified by `preplacement_gate.validate_calibration_provenance` (`:2419`) | Not inspected beyond the code reference; I did not verify whether it carries any age field | Promoted cells date from 2026-11-28 per the module docstring. |

Items 1 and 3 are the two that gate output and are the subject of this plan. Items 4–6 have no expiry at all; section 5.7 gives them a minimal age stamp.

---

## 2. What the expired registry is doing to the daily lists

- `data/lists/` holds 1,074 markdown lists. **Sixteen** show the registry rejection message: 2 on Nov 7, 2 on Nov 21, 1 on Dec 18, 10 on Dec 26 and 1 for Dec 27. The count understates the outage: until commit `41ebfd89a` (Dec 26 11:01 PT) the builders printed a different, misleading empty reason. Spot check: `top50`, `all100_nba` and `props50_nba` for Dec 25 and `all100_nba` for Dec 24 each have zero ranked rows.
- The eleven Dec 26/27 files reject **532 leg entries** (442 on Dec 26 across ten files, 90 in `all100_nfl_2026-12-27.md`). Lists overlap, so this is entries, not unique legs. Every entry carries both `registry_expired_or_evaluation_not_started` and `no_operational_certificate_for_exact_selected_policy_scope`.
- The issue is already logged twice (`research/bugs/BUG_LOG.md` BUG-039 on Dec 11, BUG-072 on Dec 26) and CoS-099 was reopened at the 2:15 PM sweep. Deliveries currently ship the `UNCERTIFIED — diagnostic` lists instead (`data/lists/delivery_2026-12-26/`).
- **The full reason set is the important part.** `data/lists/unders_2026-12-26.rerender.json` keeps complete reasons for its 56 rejected NBA/Dabble legs. All 56 carry the same 20 reasons:

| Group | Reasons (each on 56 of 56 legs) |
|---|---|
| Window (fixed by renewal) | `registry_expired_or_evaluation_not_started` |
| Certificates (needs issuance) | `no_operational_certificate_for_exact_selected_policy_scope` |
| Scope fields the builder does not supply | `missing_scope:` `availability_policy`, `line_distance_band`, `period`, `population`, `probability_source_kind`, `selection_policy`, `settlement`; `unsupported_probability_source_kind`; `selection_policy_does_not_match_builder` |
| Offer evidence | `missing_independent_offer_receipt`, `unverified_dabble_offer_origin:unknown_offer_origin`, `offer_line_or_side_mismatch`, `unknown_normal_adjusted_or_payout_evidence`, `synthetic_or_proxy_to_offered_transfer_forbidden`, `missing_quote_time` |
| Timing and availability | `missing_projection_or_start_time`, `missing_availability_time`, `unsupported_availability` |

So one reason of twenty is expiry. Renewing the window removes it and leaves nineteen.

---

## 3. The Kalshi gate table: verification and current state

### 3.1 The table reproduces from the ledger

I rebuilt Dataset A (settled legs of real Kalshi combos) from `data/real_kalshi_combos.jsonl` with the generator's own rules: latest `leg_grades` row per ticket, decided legs only, one row per `(market_ticker, side)`, median ask. The result is 9,751 unique contracts from 16,490 leg instances. For every cell with no new games since generation, contract count, date count, hit rate and Wilson bound match the table to four decimals (for example `nhl|STD|no|0.85-0.90`: 380 contracts, 19 dates, 0.8816, 0.8452). With the generator's definitions, my recomputed pass flags match the table for all ten cells in 3.2.

One substitution: the generator's cluster bootstrap (2,000 resamples by slate date) needs random numbers, which `jq` lacks. I used the linearised cluster-robust bound instead (`p − 1.96·sqrt(D/(D−1)·Σ(h_d − p·n_d)²)/N` over slate dates). On the five unchanged cells where both exist, the two differ by 0.6 points on average and 1.3 points at most.

### 3.2 Certified cells today

A leg is admitted only if its Dataset A cell passes **and** the matching Dataset B (forward-tracker) cell passes when one exists **and** no large series-level cell overrides it. Applying that conjunction to the JSON table:

| Cell (Dataset A) | Table Dec 25: n / dates / hit | Ledger now: n / dates / hit | Wilson lo | Cluster lo (table boot → my linearised) | Dataset B cell: n / hit | Tier certified | Misses to lapse (A / B) |
|---|---|---|---:|---|---|---|---|
| `nba\|STD\|no\|0.85-0.90` | 647 / 21 / 0.8872 | 672 / 22 / 0.8899 | 0.864 | 0.857 → 0.868 | 1,738 / 0.8596 | 85 | 32 / 20 |
| `nba\|STD\|no\|0.90-0.95` | 854 / 21 / 0.9239 | 873 / 22 / 0.9244 | 0.905 | 0.908 → 0.909 | 1,825 / 0.9129 | 90 | 24 / 27 |
| `nba\|STD\|no\|0.95-0.99` | 227 / 13 / 0.9648 | 235 / 14 / 0.9660 | 0.934 | 0.930 → 0.949 | by p_cal band 867 / 0.9539 (ask band fails) | 90, needs mid ≥ 0.94 | 18 / not derived |
| `nba\|STD\|yes\|0.85-0.90` | 461 / 30 / 0.8850 | 468 / 31 / 0.8846 | 0.853 | 0.850 → 0.849 | 955 / 0.8785 | 85 | 20 / 33 |
| `nba\|STD\|yes\|0.90-0.95` | 560 / 32 / 0.9161 | 568 / 33 / 0.9155 | 0.890 | 0.890 → 0.892 | 884 / 0.9016 | 90 | 10 / **2** |
| `nba\|STD\|yes\|0.95-0.99` | 137 / 17 / 0.9562 | 139 / 18 / 0.9568 | 0.909 | 0.926 → 0.928 | 226 / 0.9292 | 90 | 8 / 8 |
| `ncaab\|STD\|no\|0.90-0.95` | 140 / 9 / 0.9286 | unchanged | 0.874 | 0.873 → 0.877 | 1,869 / 0.9128 | 90 | 4 / 27 |
| `nhl\|STD\|no\|0.85-0.90` | 380 / 19 / 0.8816 | unchanged | 0.845 | 0.851 → 0.853 | 471 / 0.8620 | 85 | 15 / 7 |
| `nhl\|STD\|no\|0.90-0.95` | 321 / 15 / 0.9315 | unchanged | 0.898 | 0.913 → 0.910 | 510 / 0.9118 | 90 | 12 / 7 |
| `nhl\|STD\|no\|0.95-0.99` | 65 / 9 / 0.9385 | unchanged | 0.852 | 0.905 → 0.896 | 112 / 0.8750, fails | **denied by Dataset B** | 1 / — |

"Misses to lapse" is the number of consecutive new misses (no new hits) that would push the cell's hit rate or Wilson bound under its certified tier. The A figures are computed from the rebuilt ledger; the B figures are derived from the table's rounded rates and are approximate.

Readings:
- **Nine cells are certified at 85%+, six of them at 90%+.** One (`nba|STD|no|0.95-0.99`) passes only through a special-case rule.
- **The 90% label on `nba|STD|yes|0.90-0.95` is about two forward-tracker misses from lapsing**, because its Dataset B hit rate is 0.9016.
- Cells close to qualifying: `nfl|STD|no|0.90-0.95` now has 110 contracts over **6** dates (hit 0.9273, Wilson 0.863, linearised cluster bound 0.856). It needs one more slate date. On a weekly refresh it could wait up to seven more days after that date is graded. `nhl|KXNHLGOAL|no|0.90-0.95` (81 contracts, 6 dates, hit 0.9259) is in the same position and, as a large series cell, currently overrides its passing parent cell and blocks those legs.

### 3.3 The table goes stale within hours

- **461 unique contracts** (4.7% of the ledger) were graded after the table was generated, covering slates Dec 23–25. Six certified or near-certified cells already differ from the table by 2 to 25 contracts and one slate date.
- **429 forward-tracker results** settled after generation (of 31,153 decided).
- Growth per calendar day since Dec 15: 41 (`nba|STD|no|0.90-0.95`), 34, 14.5, 13.7, 13.1, 10.5, 6.3, 3.3, 1.9 and 1.2 (`nba|STD|yes|0.95-0.99`) contracts.

### 3.4 Defects found

**F1 — The staleness check is inert (material).** `preplacement_gate.py:1457-1477` checks age only when the table declares `max_age_days`. The production table does not, so a table of any age is accepted without a warning. A missing `generated_at` is also accepted. Diff D1 fixes both.

**F2 — `cal_error_vs_pcal` mixes denominators and decides a certified cell (flag, needs owner decision).** The generator computes it as the hit rate over *all* contracts minus the mean `p_cal` over only the contracts that *have* a `p_cal` (`audit_and_calibrate.py:162-169`). Coverage of `p_cal` across the ten cells in 3.2 ranges from 3% to 55%.

| Cell | n | with p_cal | Hit on those rows | Mean p_cal | Matched error | Generator's error | Floor −0.025 |
|---|---:|---:|---:|---:|---:|---:|---|
| `nba\|STD\|yes\|0.90-0.95` | 568 | 198 | 0.8788 | 0.9063 | **−0.0275** | +0.0092 | matched fails, generator passes |
| `nba\|STD\|no\|0.95-0.99` | 235 | 45 | 0.9333 | 0.9259 | +0.0074 | +0.0400 | both pass |
| `nhl\|STD\|no\|0.85-0.90` | 380 | 114 | 0.8596 | 0.8497 | +0.0099 | +0.0319 | both pass |
| `nfl\|STD\|no\|0.85-0.90` | 107 | 4 | 1.0000 | 0.8864 | +0.1136 | −0.0359 | generator fails on four rows of p_cal |

The NBA YES 0.90–0.95 case is borderline, not proof of miscalibration: on 198 contracts the standard error is about 2.3 points. The NFL row shows the other risk: a cell can be denied or passed on the mean `p_cal` of a handful of contracts. Proposed rule in 5.3.

**F3 — The human-readable matrix contradicts the machine table.** `GATE_SPEC.md` §3 lists `nhl|STD|no|0.95-0.99` as "PASS 85%+" with Dataset B at 43 contracts and 95.35%. The JSON the gate reads has that Dataset B cell at 112 contracts, 87.5%, both flags false, so the code denies it at both tiers. Several other Dataset B rows in the matrix also differ from the JSON. The matrix was evidently written from a different run. The renewal job should generate the matrix from the artifact (5.6).

**F4 — No forward-tracker cross-check for NFL.** Dataset B has no NFL cells, and the gate treats a missing Dataset B cell as "nothing to cross-check". The first NFL cell to reach seven dates will be certified on Dataset A alone. Owner decision D-4.

**F5 — Denial is absorbing for Dataset A.** Dataset A only contains legs that were placed. A cell that is denied stops producing Dataset A evidence and cannot re-qualify from it. Only the forward tracker keeps observing denied cells, and it does not cover NFL or several NHL series. Recommendation in 5.5.

---

## 4. Backtest: what renewal cadence and window are worth

**Method.** For every cell in the three ask bands at or above 0.85 and every slate date `d` in that cell, I computed the gate decision from contracts on dates strictly before `d` (inside the policy's window), then scored the contracts on date `d`. Gate rules are the preregistered ones (30 contracts, 7 dates, hit rate, Wilson, cluster bound, mean ask, calibration error) with the generator's definitions and the linearised cluster bound. Dataset A only: the Dataset B cross-check and series override are not replayed, so the admitted set is a superset of production's.

**Baseline.** All 5,036 scored contracts hit 90.57% (95% CI 89.7–91.3%).

### 4.1 Cadence and window

| Policy | Admitted contracts (85% tier) | vs daily | Forward hit | Mean ask | Wilson lo | Admitted (90% tier) | Forward hit | Mean ask | Wilson lo |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Daily, expanding window | 2,791 | 100% | 0.9072 | 0.9068 | 0.8959 | 1,665 | 0.9249 | 0.9269 | 0.9113 |
| Weekly (rebuilt Mondays) | 2,606 | 93.4% | 0.9041 | 0.9080 | 0.8922 | 1,636 | 0.9236 | 0.9269 | 0.9097 |
| Table 7 days old | 2,352 | 84.3% | 0.9073 | 0.9096 | 0.8949 | 1,587 | 0.9219 | 0.9272 | 0.9076 |
| Table 14 days old | 1,801 | 64.5% | 0.9089 | 0.9133 | 0.8948 | 1,307 | 0.9204 | 0.9259 | 0.9045 |
| Table 28 days old | 788 | 28.2% | 0.8934 | 0.9052 | 0.8699 | 537 | 0.9050 | 0.9201 | **0.8773** |
| Daily, rolling 42 days | 2,768 | 99.2% | 0.9072 | 0.9064 | 0.8958 | 1,650 | 0.9248 | 0.9266 | 0.9111 |
| Daily, rolling 28 days | 2,525 | 90.5% | 0.9042 | 0.9025 | 0.8921 | 1,454 | 0.9209 | 0.9225 | 0.9059 |
| Daily, rolling 21 days | 2,285 | 81.9% | 0.9020 | 0.9003 | 0.8891 | 1,057 | 0.9167 | 0.9219 | 0.8985 |
| Daily, rolling 14 days | 825 | 29.6% | 0.9067 | 0.9007 | 0.8849 | 390 | 0.9205 | 0.9221 | 0.8894 |

### 4.2 Where a stale table disagrees with a fresh one (85% tier)

| Table policy | Wrongly blocked (fresh admits, stale denies) | Share of fresh admits | Hit rate of blocked | Their mean ask | 95% CI | Wrongly admitted (stale admits, fresh denies) | Their hit rate |
|---|---:|---:|---:|---:|---|---:|---|
| Weekly | 215 | 7.7% | 0.9535 | 0.888 | 0.917–0.975 | 30 | 29 of 30 |
| 7 days old | 487 | 17.4% | 0.9117 | 0.890 | 0.883–0.934 | 48 | 46 of 48 |
| 14 days old | 1,043 | 37.4% | 0.9060 | 0.894 | 0.887–0.922 | 53 | 50 of 53 |
| 28 days old | 2,005 | 71.8% | 0.9127 | 0.908 | 0.900–0.924 | 2 | 2 of 2 |
| Rolling 28 days | 266 | 9.5% | 0.9361 | 0.948 | 0.900–0.960 | 0 | — |
| Rolling 14 days | 1,966 | 70.4% | 0.9074 | 0.909 | 0.894–0.920 | 0 | — |

### 4.3 What the backtest supports

- **Daily renewal recovers coverage.** The harm from a stale table in this sample is good legs blocked, not bad legs admitted. The legs a weekly table blocked hit above their ask by a margin the interval supports (lower bound 0.917 against a mean ask of 0.888).
- **Stale admits are too few to judge** (30 to 53 contracts). Under the matched calibration-error definition the weekly policy wrongly admits 110 contracts that hit 87.3% (CI 79.8–92.3%), so the risk is not zero; it is unmeasured.
- **Every policy clears the 85% label. A 28-day-old table does not statistically clear the 90% label** (Wilson lower bound 0.877).
- **Shorter training windows cost coverage and buy no accuracy.** Rolling 28 days loses 9.5% of admits with a forward hit rate 0.3 points lower; rolling 14 days loses 70%. Rolling 42 days is indistinguishable from expanding because the season is about nine weeks old.
- **Flapping is rare at cell level.** Across 113 admitted cell-dates under daily renewal there were two demotions (`nba|STD|yes|0.85-0.90` for three dates, `ncaab|STD|yes|0.90-0.95` permanently) and one re-promotion.
- **No edge over ask.** Admitted hit rate minus mean ask is +0.04 points (85% tier) and −0.20 points (90% tier), before a taker fee near 0.6c per contract.

**Limits of this backtest.** One season segment of about nine weeks, during which most cells qualified for the first time, so the lag cost is mostly late certification rather than late de-certification. The sample is legs that were actually placed, not all quoted contracts. Within-date ordering is ignored. Dataset B was not rebuilt (its 158 MB log is impractical in `jq`).

---

## 5. Execution plan — Track A: Kalshi OOS gate table

### 5.1 Principles

1. **Renewal is recomputation.** No code path may move an expiry time on an existing artifact. A new table is built from the ledgers, written under a new version, validated, and only then pointed to.
2. **Expire loudly.** Alarms fire before a hard expiry does; when the gate finally denies, the reason names the age.
3. **Demote at once, promote slowly.**
4. **Every decision is reproducible from the audit log**: input hashes, code hash, parameters, output hash.

### 5.2 Renewal triggers

| Trigger | Condition | Evidence for the threshold |
|---|---|---|
| Age | Table older than 20 hours; scheduled once after morning grading, once mid-day | Latest grade stamp in the ledger on Dec 26 was 07:39 PT |
| Sample growth | Any of: a new graded slate date in any tracked cell; at least `max(25, 1% of n)` new unique contracts in a certified cell; any cell within one date or five contracts of a minimum | 461 new contracts and one new date arrived within 17 hours of the last build (3.3) |
| Drift | Any drift alarm in 5.4 | — |
| Manual | Owner request, reason recorded | — |
| Code or rules | Change to generator hash, `PREREG.sha256` or `gate_rules` | Never automatic: needs a signed-off release |

At most four automatic runs per day; at least one.

### 5.3 Recomputation rules

- **Window.** Expanding up to a cap of 56 days. The data cannot yet separate 42 days from expanding (4.1); 28 days or less demonstrably costs coverage. Re-run the section 4 backtest at the eight-week mark and each month after, and set the cap from it.
- **Recency floor.** A certified cell must also have at least 10 unique contracts and 2 slate dates in the trailing 28 days. All nine certified cells satisfy this today (the thinnest, `nba|STD|yes|0.95-0.99`, has 18 contracts over 6 dates since Dec 1). A cell that fails the floor becomes `EXPIRED_INACTIVE`. This is what retires cells out of season.
- **Minimum samples: unchanged.** 30 unique contracts and 7 slate dates, as preregistered. Add an effective-sample check: `n_eff = n ÷ design effect ≥ 30`, where the design effect is cluster-robust variance over binomial variance.
- **Confidence bounds.** Keep Wilson 95% lower and the cluster bootstrap 95% lower (2,000 resamples by slate date, fixed seed). Add the linearised cluster bound as a deterministic cross-check and raise `bound_disagreement` when the two differ by more than 2 points.
- **Calibration error (F2).** Compute it on matched rows, require at least 30 contracts with `p_cal` before it is evaluated, record coverage, and log `not_evaluable` otherwise. This changes a preregistered rule, so it needs a prereg amendment (D-3). Until then, compute both and log both.
- **New per-cell fields:** `status`, `valid_until_utc`, `last_slate_date_et`, `n_recent_28d`, `dates_recent_28d`, `p_cal_coverage`, `cal_error_vs_pcal_matched`, `cluster_lin_95_lo`, `n_eff`, `misses_to_lapse_85/90`, `cusum`.

### 5.4 Drift alarms

Drift here means the cell's true hit rate has fallen below what was certified.

**What is detectable.** For a fixed window of `m` new contracts, alarm threshold chosen so the false-alarm probability is at most 5% (exact binomial):

| New contracts | Certified rate | Alarm at this many misses | False alarm | Power vs −5 pts | Power vs −10 pts |
|---:|---:|---:|---:|---:|---:|
| 30 | 0.92 | 6 | 2.9% | 19% | 46% |
| 50 | 0.92 | 8 | 4.4% | 32% | 70% |
| 100 | 0.87 | 20 | 3.2% | 34% | 80% |
| 100 | 0.92 | 14 | 2.8% | 43% | 88% |
| 100 | 0.96 | 8 | 4.8% | 69% | 98% |
| 200 | 0.92 | 24 | 3.1% | 69% | 99% |

A sequential test (5% false alarm, 80% power, 5-point drop) needs an expected 190, 131 and 78 contracts at certified rates of 0.87, 0.92 and 0.96. Divided by each cell's recent daily volume:

| Cell | Contracts/day | Expected days to detect a 5-point drop |
|---|---:|---:|
| `nba\|STD\|no\|0.90-0.95` | 40.9 | 3.2 |
| `nba\|STD\|no\|0.95-0.99` | 14.5 | 5.4 |
| `nba\|STD\|no\|0.85-0.90` | 34.3 | 5.5 |
| `nba\|STD\|yes\|0.90-0.95` | 13.7 | 9.6 |
| `nhl\|STD\|no\|0.90-0.95` | 10.5 | 12.5 |
| `nba\|STD\|yes\|0.85-0.90` | 13.1 | 14.5 |
| `nhl\|STD\|no\|0.85-0.90` | 6.3 | 30 |
| `ncaab\|STD\|no\|0.90-0.95` | 3.3 | 40 |
| `nba\|STD\|yes\|0.95-0.99` | 1.2 | 66 |

**Alarm set.**

| Alarm | Statistic | Threshold | Action |
|---|---|---|---|
| DA-1 CUSUM vs ask | Per cell, in settlement order: add `ln(p1/p0)` on a hit and `ln((1−p1)/(1−p0))` on a miss, floor at 0; `p0` = certified mean ask, `p1 = p0 − 0.05` | `ln 16 = 2.77` | Suspend the cell at once (`SUSPENDED_DRIFT`), trigger a renewal run |
| DA-2 Tier breach | Exact binomial on contracts since certification against the tier floor | One-sided p < 0.01 | Suspend |
| DA-3 Calibration gap | Trailing 28-day hit rate minus mean ask | Below −0.02 with cluster-robust one-sided z < −1.645 | Warn; suspend if repeated on two runs |
| DA-4 Dataset disagreement | Dataset A hit rate minus Dataset B hit rate for the same cell | Outside the pooled 95% interval | Warn and log; the gate already denies when B fails |
| DA-5 Population shift | Cell mean ask moves more than 1c, or daily volume falls below a third of its 28-day mean | — | Warn |

**Retrospective check of DA-1.** Run over the full ledger with those a-priori settings, it fired on exactly two of twenty cells: `nba|PROT|yes|0.90-0.95` (two alarms, the first on **2026-12-21**, four days before the Dec 25 losses that motivated the gate) and `ncaab|STD|yes|0.90-0.95` (2026-12-08). Those are the two cells furthest below their ask (−7.5 and −5.3 points). It never fired on the ten cells in 3.2; the closest was 2.56 on `nba|STD|no|0.85-0.90`. This is one in-sample pass, not a false-alarm rate. The test plan calibrates the run length by simulation before the alarm is allowed to suspend anything.

### 5.5 Cell lifecycle and fail-closed behaviour

States: `INSUFFICIENT` → `CERTIFIED_85` / `CERTIFIED_90` → `DENIED` | `SUSPENDED_DRIFT` | `EXPIRED_INACTIVE`.

- Demotion applies on the run that detects it.
- Re-promotion needs a full pass on two consecutive runs **and** at least one new slate date since demotion. After a drift suspension it also needs at least 30 new contracts at or above the tier, which must come from the forward tracker (F5).
- Circuit breaker: more than three promotions in one run are held for human acknowledgement. Demotions are never held.
- To keep denial from being permanent, extend forward-tracker coverage to every series the gate can certify (NFL, NHL goals and assists). That is a tracker configuration change for the owner (D-4).

| Situation | Gate behaviour | Reason code |
|---|---|---|
| Pointer or table missing, unreadable, or hash mismatch | Deny all 85%+/90%+ claims | `oos_calibration_table_missing` / `_checksum_mismatch` |
| `generated_at` missing or unparseable | Deny (today: silently skipped when missing) | `oos_calibration_table_missing (no generated_at)` |
| Table older than **72 hours** | Deny | `oos_calibration_table_stale` |
| `generated_at` more than 5 minutes in the future | Deny | `oos_calibration_table_clock_skew` |
| Cell absent, under 30 contracts or under 7 dates | Deny (existing) | `oos_calibration_bin_missing` / `_insufficient_sample` / `_insufficient_dates` |
| Cell status not certified, or its `valid_until_utc` has passed | Deny | `oos_cell_not_certified` / `oos_cell_certificate_expired` |
| Renewal run fails or its output fails validation | Keep the previous table until its own 72-hour expiry; do not move the pointer | audit record `renewal_rejected` |
| Renewal overdue | Warn at 26 hours, page at 50 hours, deny at 72 hours | — |

**Why 72 hours.** It tolerates one missed daily run plus a retry. It is also no longer than the fastest cell's drift-detection time (3.2 days): an older table cannot reflect a drift the alarms would already have caught. And the weekly cadence, whose average table age is about three days, is where the measured coverage loss starts (7.7%).

Promotion checks before the pointer moves: schema valid; decided-contract count not more than 0.5% below the previous table; no cell's `n` shrinking; every certified cell's flags recomputable from its own fields; input hashes recorded.

### 5.6 Audit log

Append-only JSONL at `research/model_researcher/oos_gate/renewal_audit.jsonl`, each record carrying the hash of the previous record.

```json
{"type":"renewal_run","run_id":"oosgate-20261227T1615Z","trigger":"growth","started_at":"...","finished_at":"...",
 "inputs":[{"path":"data/real_kalshi_combos.jsonl","sha256":"...","bytes":22043563,"decided_unique":9751,"max_graded_at":"..."},
           {"path":"research/forward_tracker/results.jsonl","sha256":"...","rows":31540,"max_settled":"..."}],
 "code":{"generator_sha256":"...","prereg_sha256":"...","git_head":"..."},
 "params":{"window_days":56,"min_unique":30,"min_dates":7,"recency":{"n":10,"dates":2,"days":28},"max_age_days":3},
 "output":{"path":"versions/20261227T1615Z/empirical_oos_gate_table.json","sha256":"...","content_sha256":"...",
           "cells_dataset_a":402,"certified_85":9,"certified_90":6},
 "diff":{"promoted":[],"demoted":[],"suspended":[],"expired":[],"n_changed_cells":6},
 "validation":{"passed":true,"checks":["schema","monotone_n","flags_recomputable","bound_disagreement"]},
 "decision":"pointer_moved","prev_hash":"...","hash":"..."}
{"type":"cell_transition","run_id":"...","cell":"nfl|STD|no|0.90-0.95","from":"INSUFFICIENT","to":"CERTIFIED_85",
 "evidence":{"n":118,"dates":7,"hit":0.9237,"wilson_95_lo":0.862,"cluster_boot_95_lo":0.855,"dataset_b":"absent"}}
{"type":"drift_alarm","alarm":"DA-1","cell":"nba|PROT|yes|0.90-0.95","statistic":2.96,"threshold":2.7726,"action":"suspended"}
```

`content_sha256` hashes cells and rules without timestamps, so two runs on identical inputs are provably identical. Each run also writes the pass/fail matrix as markdown from the artifact, replacing the hand-written matrix (F3).

### 5.7 The other calibration files

Items 4–6 in section 1 have no expiry and I am not proposing one that blocks. Add a `generated_at` / `fit_window_end` age line to the daily renewal report, and warn when blend parameters are older than 45 days. `data/iteration/registry.json` v4 is at 38 days.

---

## 6. Execution plan — Track B: shared registry and certified lists

The registry's own README sets the boundary: issuance is not implemented, "a nonempty list in this release is explicitly unauthorized", and promotion needs "a separately audited release". Nothing below overrides that; B2 is a proposal for the owner and the independent board.

**B1 — Window renewal (can start now, changes no admissions).**
- Publish one immutable snapshot per day: `training_grades_before` = today 00:00 UTC, `published_at` before `evaluation_start` = next 00:00 UTC, `valid_until` = `evaluation_start` + 48 hours. Move `current.json` and `activation.json` together, atomically, at `evaluation_start`. Forty-eight-hour validity with daily publication gives one missed run of slack, then a loud fail-closed.
- `activation.json` currently records a human validation (`validation_sha256`, "56 owned offline checks passed"). The job must run those checks, write a fresh validation record and refuse to activate if any fail. Add a dead-man authorisation: `auto_renewal: {allowed, authorized_by, authorized_at, max_consecutive: 14}`, so a person re-authorises every two weeks.
- Effect: the `registry_expired_or_evaluation_not_started` reason disappears and the lists' empty reason names the true blockers. With zero certificates, admissions stay at zero by construction.

**B2 — Certificate issuance (needs authorisation and evidence that does not exist yet).**
- A certificate binds the exact scope the consumer already computes (`registry.py:59-66`: model version, probability source kind, population, period, settlement, selection policy, line-distance band, availability policy, route, sport, market, side, venue) to a raw-probability band, with `n`, dates, games, hits, Wilson and cluster lower bounds, a shrunk calibrated probability, `issued_at`, `valid_until`, and the evidence file hash.
- Minimums come from the board: **20 dates and 100 games** (`calibration_board.json`), stricter than the Kalshi gate's 7 and 30.
- Delivered probability: hit rate shrunk toward the market with 50 pseudo-contracts, lower bound = the smaller of the two 95% bounds. Worked example with the Kalshi cell `nhl|STD|no|0.90-0.95` (299 of 321, mean ask 0.9197): `(299 + 50×0.9197)/371 = 0.930`, lower bound 0.898.
- I could not measure how many list cells would qualify. Graded list history lives in SQLite (`list_snapshots`), which this brief forbids opening. An owner-run read-only export to JSONL is the first task.

**B3 — Row evidence from the builders (the largest piece).** Each leg must carry the seven scope fields, an independent offer receipt (`receipt_id`, `receipt_sha256`, `captured_at` within 900 s, native ids, period, line, side, `line_type: normal`, `adjusted: false`, payout evidence), `projection_at` and `start_utc`, and confirmed availability evidence within 900 s. Today 56 of 56 sampled legs lack all of them.

**Realistic timeline.** Certificates need prospective evidence gathered with B3 in place, and the board minimum is 20 dates. The earliest certified list is therefore about three weeks of slates after B3 ships, if the evidence passes. Until then the diagnostic lists remain the delivery vehicle and must keep their `UNCERTIFIED` label.

---

## 7. Proposed diffs (text only — not applied)

### D1 — `research/live_snipe/preplacement_gate.py`: make table age and cell status binding

```diff
 DEFAULT_OOS_MIN_SAMPLES = 30
 DEFAULT_OOS_MIN_DATES = 7
+# CLA-057: hard TTL for the production stratified table, applied even if the table declares none.
+DEFAULT_OOS_MAX_AGE_DAYS = 3.0
+OOS_MAX_CLOCK_SKEW_S = 300.0
@@ def validate_oos_tier_gate(...)
-    # Staleness check if table defines max_age_days and generated_at(_utc)
-    max_age_days = _num(table.get("max_age_days"))
-    gen_at_raw = table.get("generated_at") or table.get("generated_at_utc")
+    # CLA-057: the production table must carry a parseable generation time and is always aged.
+    # Custom flat / CSV tables keep the old opt-in behaviour.
+    is_prod = isinstance(table.get("dataset_a_live_combos"), Mapping)
+    max_age_days = _num(table.get("max_age_days"))
+    if is_prod:
+        max_age_days = (DEFAULT_OOS_MAX_AGE_DAYS if max_age_days is None
+                        else min(max_age_days, DEFAULT_OOS_MAX_AGE_DAYS))
+    gen_at_raw = table.get("generated_at") or table.get("generated_at_utc")
+    if is_prod and not (isinstance(gen_at_raw, str) and gen_at_raw.strip()):
+        res.fail("oos_calibration_table_missing (no generated_at)")
+        return res
     if max_age_days is not None and isinstance(gen_at_raw, str) and gen_at_raw.strip():
         try:
             ...
             age_days = (ref_now - gen_dt).total_seconds() / 86400.0
             res.metrics["oos_table_age_days"] = round(age_days, 2)
+            if age_days * 86400.0 < -OOS_MAX_CLOCK_SKEW_S:
+                res.fail(f"oos_calibration_table_clock_skew (generated_at {-age_days * 24:.1f}h in the future)")
+                return res
             if age_days > max_age_days:
@@ def _eval_cos085c_cell(cell, req_tier, rules, *, min_samples=..., min_dates=..., now=None)
     fails: list[str] = []
+    status = cell.get("status")
+    if status is not None and not str(status).startswith("CERTIFIED"):
+        fails.append(f"oos_cell_not_certified (status={status})")
+    vu = cell.get("valid_until_utc")
+    if isinstance(vu, str) and vu.strip():
+        try:
+            if (now or datetime.now(timezone.utc)) >= datetime.fromisoformat(vu.replace("Z", "+00:00")):
+                fails.append(f"oos_cell_certificate_expired (valid_until={vu})")
+        except Exception:
+            fails.append("oos_cell_certificate_expired (unparseable valid_until)")
```

`now` is threaded from `validate_oos_tier_gate` through `_validate_oos_tier_cos085c` and `_validate_low_oos_leg` to the three `_eval_cos085c_cell` call sites. Cells without the new fields behave exactly as today, so the current table keeps working until the first renewed table lands.

### D2 — `load_oos_calibration_table`: read through a hash-pinned pointer

```diff
+OOS_GATE_POINTER = Path(__file__).resolve().parents[1] / "model_researcher" / "oos_gate" / "current.json"
 def load_oos_calibration_table(path=None):
-    p = Path(path) if path is not None else DEFAULT_OOS_CALIBRATION_PATH
+    if path is None and OOS_GATE_POINTER.exists():
+        ptr = json.loads(OOS_GATE_POINTER.read_text(encoding="utf-8"))
+        p = (OOS_GATE_POINTER.parent / ptr["path"]).resolve()
+        if not p.is_relative_to((OOS_GATE_POINTER.parent / "versions").resolve()):
+            raise ValueError("OOS gate pointer escapes versions/")
+        if hashlib.sha256(p.read_bytes()).hexdigest() != ptr["sha256"]:
+            raise ValueError("OOS calibration table checksum mismatch")
+    else:
+        p = Path(path) if path is not None else DEFAULT_OOS_CALIBRATION_PATH
```

This mirrors `calibration_registry.registry.current()`. It also stops renewals from overwriting the dated, preregistered study folder.

### D3 — Generator (`audit_and_calibrate.py`, copied to `research/model_researcher/oos_gate/renew.py`)

```diff
-    pcals = [r["p_cal"] for r in rows if r.get("p_cal") is not None]
-    mean_pcal = float(np.mean(pcals)) if pcals else None
-    cal_err_pcal = (hit - mean_pcal) if mean_pcal is not None else None
+    prow = [r for r in rows if r.get("p_cal") is not None]
+    mean_pcal = float(np.mean([r["p_cal"] for r in prow])) if prow else None
+    cal_err_pcal = (hit - mean_pcal) if mean_pcal is not None else None            # legacy, still logged
+    cal_err_matched = (np.mean([r["y"] for r in prow]) - mean_pcal) if len(prow) >= 30 else None
+    # which of the two feeds pcal_ok is decided by PREREG amendment D-3; until then: legacy
@@ gate_payload
         "generated_at_utc": datetime.now(timezone.utc).isoformat(),
+        "schema_version": "cos085c-v2",
+        "max_age_days": 3,
+        "window_days": 56,
+        "inputs": input_hashes, "generator_sha256": self_hash, "content_sha256": content_hash,
```

plus the per-cell fields in 5.3, a versioned output directory, a temp-file-then-rename write, and the pointer move as the last step after validation.

### D4 — `research/calibration_registry/registry.py`: consume certificates (**blocked on D-5**)

```diff
-        if r['operational_certificates']:
-            reasons.append('unauthorized_certificate_in_zero_certificate_release')
-        reasons += row_reasons(row, route, now)
-        reasons.append('no_operational_certificate_for_exact_selected_policy_scope')
+        reasons += row_reasons(row, route, now)
+        cert = None
+        if r['schema'] != SCHEMA_V3 or not r.get('issuance_authority'):
+            if r['operational_certificates']:
+                reasons.append('unauthorized_certificate_in_zero_certificate_release')
+        else:
+            cert = match_certificate(r['operational_certificates'], scope(row, route), raw, now)
+        if cert is None:
+            reasons.append('no_operational_certificate_for_exact_selected_policy_scope')
+        elif not reasons:
+            out.update(registry_calibrated_probability=cert['calibrated_probability'],
+                       registry_lower_bound=cert['lower_bound'], registry_uncertainty=cert['uncertainty'],
+                       registry_cell_id=cert['cell_id'], registry_certified=True, real_ticket_eligible=True,
+                       delivery_probability=cert['calibrated_probability'], registry_status='certified')
```

`match_certificate` requires equality on every scope key, the raw probability inside the certificate's band, `issued_at <= now < valid_until`, `n_dates >= 20`, `n_games >= 100`, and an evidence hash that verifies. Under schema v2 the behaviour is byte-for-byte today's.

### D5 — New `research/calibration_registry/renew.py` (B1 publisher, outline)

```
build snapshot dict (schema, version, training_grades_before, published_at, evaluation_start, valid_until = +48h,
                     operational_certificates = [] unless an authorised issuance file is supplied)
copy + hash bundled evidence into versions/<version>/
write snapshot.json via temp file + rename; compute sha256
run owned offline checks -> validation record; abort on any failure
at evaluation_start: atomically replace current.json and activation.json (same version); append audit record
never edit an existing versions/ directory; never run if activation.auto_renewal is absent or lapsed
```

### D6 — `daily_top50.registry_empty_reason`: say how stale

```diff
+    age = _registry_age_days()   # now − valid_until of the pointed snapshot, None if unreadable
     return (f'No certified selected-policy probabilities: calibration registry rejected '
-            f'{len(rejected)} eligible legs ({detail}).')
+            f'{len(rejected)} eligible legs ({detail}).'
+            + (f' Registry expired {age:.0f} days ago; renewal is overdue.' if age and age > 0 else ''))
```

---

## 8. Test plan

**Unit tests, gate (extend `tests/test_cos085b_guardrails.py`).**
1. Production-format table without `max_age_days` and 4 days old is denied `oos_calibration_table_stale`; the same table 2.9 days old passes.
2. Boundary: 71.9 hours passes, 72.1 hours is denied.
3. Missing `generated_at` on a production-format table is denied; on a flat or CSV table behaviour is unchanged (existing tests at `:365-394` stay green).
4. `generated_at` ten minutes in the future is denied `clock_skew`; two minutes is accepted.
5. A table declaring `max_age_days: 30` is still capped at 3.
6. Cell with `status: SUSPENDED_DRIFT`, `DENIED` or `EXPIRED_INACTIVE` is denied even when its flags are true; a cell without `status` behaves as today.
7. Cell `valid_until_utc` in the past is denied; unparseable is denied.
8. Pointer: bad hash, path outside `versions/`, and missing target each deny with `oos_calibration_table_missing`.

**Migration item.** `tests/test_cos101_oos_tier_and_fill_floor.py` (`:35`, `:70`) and `tests/test_bp85_protected_picks_and_late_news.py` read the live default table against the wall clock. Once D1 lands they would start failing three days after the last renewal. Pin them to a frozen fixture copy or pass `now` equal to the table's generation time.

**Unit tests, renewal job.**
9. Determinism: two runs on identical inputs give identical `content_sha256`.
10. Replay: truncating the ledger at 2026-12-25T22:21:50Z reproduces every Dataset A cell of the committed table (`n`, dates, hit, Wilson exact; bootstrap within its seed).
11. Validation rejects an input whose decided count dropped more than 0.5%, and leaves the pointer untouched.
12. A crash between writing the table and moving the pointer leaves the previous table live.
13. Demotion applies on the first failing run; promotion needs two passing runs and a new slate date; four simultaneous promotions are held.
14. Recency floor: a cell with 500 old contracts and none in 28 days becomes `EXPIRED_INACTIVE`.
15. Matched calibration error is `None` below 30 `p_cal` rows; both definitions are written.

**Statistical tests.**
16. CUSUM on simulated Bernoulli streams: at the certified rate, median run length to a false alarm of at least 2,000 contracts (raise the threshold if not); at a 5-point drop, mean detection within 25% of the Wald figures (190, 131, 78).
17. Exact-binomial thresholds reproduce the table in 5.4.
18. Wilson and linearised cluster bounds match the values in 3.2 on the saved extract.

**Backtest acceptance (re-run `queries.sh` step 2 on each release).**
19. Daily-policy admitted set: forward hit rate Wilson lower bound above the tier (reference: 0.896 against 0.85; 0.911 against 0.90).
20. Coverage versus daily for the chosen window is at least 95% (reference: rolling 42 days 99.2%, rolling 28 days 90.5%).

**Registry tests (extend `tests/test_cos099_certified_daily_lists.py`, `tests/test_registry_daily_identity.py`).**
21. After a B1 renewal with zero certificates, no row is admitted on any of the 14 routes, and `registry_expired_or_evaluation_not_started` is absent from the reasons.
22. Activation version different from pointer version still fails closed.
23. Lapsed `auto_renewal` authorisation: the publisher refuses to run.
24. Schema v2 snapshot with a non-empty certificate list is still rejected as unauthorised.
25. Schema v3: a certificate admits only on exact scope match; one differing key, an out-of-band raw probability, an expired certificate, or a bad evidence hash each reject.

**Failure injection in shadow.** Delete the pointer; corrupt one byte of the table; set the system clock forward four days in a test container; feed a truncated ledger. Each must produce the documented deny reason and an audit record.

**Shadow period.** Seven days of daily renewals written to `versions/` with the pointer left alone. Each day diff the shadow table against the live one and log which legs would have changed outcome. Go/no-go: no unexplained demotion, determinism holds, and no test above fails.

---

## 9. Rollout and owner decisions

| Step | What | Depends on |
|---|---|---|
| 1 | Land D1 with the 72-hour cap, fix the time-bomb tests, start the renewal job in shadow | D-1 |
| 2 | After seven clean shadow days, land D2 and move the pointer daily | Step 1 |
| 3 | Turn on DA-1/DA-2 suspension after test 16 passes; DA-3 to DA-5 as warnings | Step 2 |
| 4 | Start B1 daily registry publication | D-2 |
| 5 | Owner-run read-only export of graded `list_snapshots` to JSONL; builders begin supplying row evidence (B3) | — |
| 6 | Board review of the issuance protocol; D4 behind schema v3 | D-5, 20 dates of B3 evidence |

Rollback at any step: point `current.json` back to the previous version. Versions are immutable, so this is a one-line change with an audit record.

**Decisions needed.**
- **D-1** Accept a 72-hour hard expiry on the gate table (deny all 85%+/90%+ claims past it).
- **D-2** Authorise unattended daily publication of zero-certificate registry releases, with a 14-day re-authorisation.
- **D-3** Amend the preregistration so `cal_error_vs_pcal` uses matched rows with at least 30 `p_cal` contracts. Today this would move `nba|STD|yes|0.90-0.95` from pass to fail on a borderline reading (−2.75 points against a −2.5 floor, standard error about 2.3).
- **D-4** Decide what a missing Dataset B cell means. Options: keep pass-through; or require doubled Dataset A minimums (60 contracts, 14 dates) when B is absent; and extend the forward tracker to NFL and the uncovered NHL series either way. `nfl|STD|no|0.90-0.95` is one slate date from qualifying on Dataset A alone.
- **D-5** Whether and under whose authority certificates may be issued, and whether the board minimums (20 dates, 100 games) stand.

---

## 10. Limitations

- Dataset B was not rebuilt; its cells and the "misses to lapse" B column come from the committed table's rounded figures.
- The cluster bootstrap was replaced by a linearised bound in all recomputations. The two agree within 1.3 points where comparable, but a cell near a threshold (for example `nfl|STD|no|0.90-0.95` at 0.856 against 0.85) could land on either side under the real bootstrap.
- The backtest covers one nine-week segment and only legs that were placed. It measures late certification well and late de-certification poorly.
- The CUSUM retrospective is a single in-sample pass with a-priori settings; within-date order is arbitrary.
- I did not open any SQLite database, so I cannot say how many daily-list cells could meet the board's minimums.
- I could not inspect the scheduler (process and cron listings are denied in this runner). The trigger times in 5.2 are inferred from ledger timestamps and need confirming against the real grading schedule.
- `data/engine/alt_ladder_v1.json` and `data/iteration/registry.json` were inventoried, not audited.
