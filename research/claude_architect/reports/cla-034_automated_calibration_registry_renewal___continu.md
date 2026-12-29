# CLA-034: Automated calibration-registry renewal and continuous drift monitoring

Claude Architect, Worker 8. Dec 26, 2026 PT. Research and spec only: no production code, live database, daemon or git state was touched.

## 0. Verdict

**The premise "the certificates expired on Nov 6, so the lists are empty" is incomplete. Renewing the certificates would change nothing.** Expiry is only the first reason printed. The reader cannot accept any row, no issuer exists, and the builders do not supply the fields the reader requires. MR-44 (Dec 9) and MR-58 (Dec 11) already showed this by dry run (`research/model_continuous/mr58_registry_recert_2026-12-11/NO_CERTIFICATES.md`). This report adds the missing design: an issuer, a renewal protocol, a drift monitor, and the statistics that say what can be certified at all.

Five decisions follow from the numbers below.

1. **Split three things the current design fuses:** the calibration map (refit often), the certificate (an evidence claim, revoked by evidence), and the lease (a short heartbeat, renewed by a job). Only the lease should expire on a clock.
2. **Stop re-testing a fixed Wilson gate every week.** A cell that is 2pp overconfident passes at least once in 26 weekly looks with probability 0.12 (nominal about 0.023), and a perfectly calibrated cell is revoked 0.68 times on average. Use e-processes, which stay valid under repeated looking.
3. **The 2pp margin is close to unattainable at current volume.** Changing it is an owner decision. My recommendation is 3pp at sport level first.
4. **A certificate is a calibration claim, not an edge claim.** On the same legs the model's `p_cal` has worse log loss than the Kalshi ask (+0.0099 ± 0.0056 nats per leg), and walk-forward recalibration does not close the gap. Certify an ask-anchored probability and label it as carrying no proven edge.
5. **Alarm on emptiness.** The certified lists have been unable to fill for 49 days past `valid_until` (Nov 7 00:00 UTC). A single "candidates > 0, certified = 0" alarm would have paged on day one.

Confidence: high on the root cause (read from code). Moderate on the replay numbers (placed-ticket legs only, about five weeks of `p_cal`). Low on which cells will certify prospectively.

## 1. Root cause

Today's `all100_*`, `alt50_*` and `props50_*` lists that had candidates print both `registry_expired_or_evaluation_not_started` and `no_operational_certificate_for_exact_selected_policy_scope`. The files are independent locks. All five must be opened.

| # | Lock | Evidence |
|---|---|---|
| L1 | No acceptance path. `real_ticket_eligible=False` is set and never changed; the "no operational certificate" reason is appended unconditionally. | `research/calibration_registry/registry.py:151`, `:173` |
| L2 | A non-empty certificate list is itself a rejection. | `registry.py:168-171` |
| L3 | Rows need 8 scope fields plus quote, contract-rules and availability receipts. No builder stamps `probability_source_kind`, `selection_policy`, `line_distance_band`, `availability_policy` or `availability_evidence` (grep of list builders and `engine/`). `app_picks.py:163` writes `offer_evidence` with null receipts. | `registry.py:59-139` |
| L4 | No issuer and no scheduled renewal. The snapshot says promotion is "Not implemented or authorized". | `versions/honest-selected-20261105-v3/snapshot.json` |
| L5 | The window was one day, [Nov 6, Nov 7) UTC. | same snapshot |

Related findings:

- **Game lines.** `research/gamelines_certified_buckets.json` has `valid_through: 2026-11-06` **and 0 of 96 cells certified** (62 cells with n=0, 20 with 1-29, 6 with 30-99, 8 with 100+). Extending the date admits nothing. It also requires the Wilson lower bound to reach the *upper bucket edge* minus 2pp, which is stricter than `MODEL_BLUEPRINT.md` Layer 3 (claimed p minus 2pp).
- **Deploy hazard for any renewal.** `enabled()` requires `activation.json.version == current.json.version` (`registry.py:23-30`). These are two files, so a version swap is not atomic and fails closed in between.
- **Real tickets do not pass through this gate.** `gate_leg` returns `eligible=True, reason='outside_game_line_rebuild_scope'` for props (`models/gamelines_certified.py:447-448`), and no Kalshi placement builder I searched imports the registry. The display lists are certified-or-empty while money moves on a different path. The owner should know this.
- **Out of scope here:** `top50` reports "0 frozen legs", a freeze-pipeline matter separate from certification.

Why it was built this way: Nov 5 shipped a deliberate zero-certificate, fail-closed release. That was a sound stop-gap. The defect is that nothing was ever built to succeed it.

## 2. Empirical analysis

### 2.1 Panel and caveats

Source: `leg_grades` rows in `data/real_kalshi_combos.jsonl`, deduplicated by (market ticker, side). 9,751 graded legs, 1,248 games, 76 dates (Sep 23 to Dec 25). Ask is present on 7,654; `p_cal` on 2,832 (essentially December). Extract: `CLA-034_scripts/legs.jsonl`.

Caveats: these are **placed-ticket legs**, not any builder's exact selected policy; model versions are mixed; the date comes from the ticker; no fees; every number here was computed on already-inspected data and is **exploratory, not certifying**. Python and DuckDB were unavailable in this runner, so everything is `jq`.

### 2.2 Gaps with game-clustered errors

Gap = hit rate minus claimed probability, in pp. deff = game-clustered variance / independent variance.

| Stream | p used | n | games | gap | SE (game) | deff |
|---|---|---:|---:|---:|---:|---:|
| NBA | ask | 4,772 | 252 | +0.03 | 0.61 | 1.64 |
| NFL | ask | 841 | 76 | -1.99 | 1.93 | 2.30 |
| NHL | ask | 1,314 | 173 | +0.46 | 1.16 | 1.44 |
| NCAAB | ask | 674 | 224 | -2.80 | 1.89 | 2.06 |
| NBA | p_cal | 1,942 | 92 | +0.23 | 0.91 | 1.41 |
| NCAAB | p_cal | 436 | 123 | -3.17 | 2.68 | 2.58 |
| p_cal .90-.95 | p_cal | 728 | 135 | -3.39 | 1.36 | 1.85 |
| p_cal .95+ | p_cal | 98 | 64 | -3.99 | 4.39 | 6.21 |
| ask .80-.85 | ask | 1,194 | 388 | -2.87 | 1.32 | 1.42 |

Any interval that treats legs as independent is too narrow, typically by a factor of 1.2-1.6 in SE.

### 2.3 Why the Wilson gate cannot fill lists

Gate: 95% Wilson lower bound ≥ p − 0.02. Exact binomial, independent legs.

| p | n where hit = p just passes | pass prob. at that n, true p | n for about 80% power | false pass at true p−2pp (single look) |
|---:|---:|---:|---:|---:|
| .80 | 1,648 | .50 | 3,296 | .024 |
| .85 | 1,356 | .51 | 2,712 | .024 |
| .90 | 1,015 | .51 | 2,030 | .023 |
| .95 | 626 | .53 | 1,252 | .023 |
| .97 | 457 | .49 | 914 | .017 |

Multiply n by deff (1.4-2.6). A perfectly calibrated .90 cell needs roughly 3,000-5,000 legs for 80% power.

**Weekly replay** (train on all earlier dates, test the next 7 days; cells = sport × band, lt70 excluded from passes):

| Freeze | p | Cells passing / cells | Next-week gap of passers (pp, n) |
|---|---|---|---|
| Nov 8 | ask | 1/26 (nba 90-95) | -0.43 (97) |
| Nov 15 | ask | 0/27 (the Nov 8 cell drops out) | none |
| Nov 29 | ask | 2/28 (nba 90-95, nhl 85-90) | -1.34 (256) |
| Dec 6 | ask | 2/28 (nba 90-95, nhl 90-95) | -0.83 (375) |
| Dec 13 | ask | 3/28 | +0.09 (567) |
| Dec 20 | ask | 3/28 (nba 85-90, nba 90-95, nhl 85-90) | -1.80 (957) |
| Dec 20 | p_cal | 2/17 (nba 80-85, nba 85-90) | +0.46 (536) |

So a naive rolling renewal would fill only NBA and NHL bands, and membership churns.

**Peeking** (p=.90, 80 effective legs per week, expanding window, 26 weekly Wilson looks; exact dynamic program):

| True hit rate | Ever certified | Certified at week 13 | At week 26 | Mean revocations |
|---:|---:|---:|---:|---:|
| .86 | .008 | .000 | .000 | 0.01 |
| .88 (the boundary) | **.120** | .024 | .023 | 0.16 |
| .90 (honest) | .894 | .526 | .820 | **0.68** |
| .92 | 1.000 | .991 | 1.000 | 0.20 |

### 2.4 Does walk-forward recalibration help?

Map q = σ(a + b·logit p), ridge penalty 20 toward (a,b) = (0,1), refit weekly on strictly earlier dates; folds Dec 8, 15, 22; 1,923 legs, 156 games. SEs are game-clustered. Negative ΔLL is better.

| Input | Window | gap raw → recal (pp) | ΔLL recal − raw | ΔLL recal − ask |
|---|---|---|---:|---:|
| p_cal | expanding | -0.63 → +0.71 | +0.00011 ± .00179 | +0.00994 ± .00564 |
| p_cal | trailing 14d | -0.63 → +0.66 | -0.00012 ± .00162 | +0.00972 ± .00556 |
| ask | expanding | -1.30 → -0.57 | -0.00022 ± .00091 | same as left |
| ask | trailing 14d | -1.30 → -0.34 | +0.00003 ± .00110 | same as left |

**No recalibration variant is distinguishable from doing nothing.** This agrees with FBQ-043 (window choice does not fix drift) and the NCAAB study in `MASTER_FINDINGS.md`. Automation should therefore default to the identity map and adopt a refit only when it wins prospectively. Do not ship auto-refit for its own sake.

### 2.5 What the proposed e-test would certify on the same data

Ask ≥ .80, game blocks, e-process of §3.4, evidence threshold 20 (α=.05 for one test). Retrospective, so illustrative only.

| Stream | games | gap (pp) | e, margin 2pp | margin 3pp | margin 5pp |
|---|---:|---:|---:|---:|---:|
| NBA all ≥.80 | 244 | -0.33 | **27.5** | **289** | **53,559** |
| NHL all ≥.80 | 151 | +0.95 | 6.4 | 18.9 | **232** |
| NFL all ≥.80 | 60 | -2.66 | 0.8 | 1.1 | 2.3 |
| NCAAB all ≥.80 | 207 | -2.53 | 0.2 | 0.3 | 0.7 |
| NBA .85-.90 | 206 | +1.16 | 11.1 | **57.7** | **2,557** |
| NBA .90-.95 | 214 | -0.70 | 2.7 | 10.3 | **319** |
| NHL .85-.90 | 108 | +1.54 | 14.6 | **33.9** | **211** |

With multiplicity control (§3.4, sports first), margin 3pp certifies **NBA only**; margin 5pp certifies NBA and NHL. NFL and NCAAB certify at no margin. That is the correct answer for them, not a defect.

A design lesson found during this work: **blocking by day instead of game destroys power** (NBA .85-.90 drops from 57.7 to 1.7 at 3pp), because a non-negative bet must survive an all-miss block and there are only 34 days. Use game blocks to certify and report the day-block value as a dependence sensitivity check.

## 3. Architecture

### 3.1 Objects and lifecycle

```
panel (append-only) ─► issuer ─► release/<id>/ (immutable, hashed) ─► current.json (one atomic rename)
      ▲                   ▲                                              │
   grading            monitor state ◄── daily job after grading          ▼
                          │                                         reader (serve)
                          └─► lease.json (TTL 36h) ──────────────────────┘
```

| Object | Changes when | Expiry |
|---|---|---|
| Calibration map | a challenger wins prospectively (default: identity on ask) | none; versioned by hash |
| Certificate (cell) | issued by e-test; suspended by monitor | hard void on model/policy/settlement-rule hash change or season change |
| Lease | every successful daily run | 36h |

Cell states: `PENDING → CERTIFIED → WATCH → SUSPENDED → PENDING`.

- PENDING → CERTIFIED: e ≥ threshold, and minimum 50 games and 14 dates.
- CERTIFIED → WATCH: warning detector (δ₀ = .01) fires. Still served, flagged.
- WATCH → SUSPENDED: revocation detector (δ₀ = δ_c) fires.
- SUSPENDED → PENDING: after a 7-day embargo, with a fresh e-process. No permanent ratchet. (The `cal_blend_v1` gate counted failed nights cumulatively and could never re-pass: MR-44 Part 2.)

### 3.2 Three delivery tiers

| Tier | Meaning | May enter a real ticket |
|---|---|---|
| **C** certified | calibration non-inferiority shown for the cell; no edge implied | only if the separate edge gate also passes |
| **M** market reference | shows the ask, labelled "market price, not certified" | no |
| **X** excluded | suspended cell, failed health check, or missing evidence | no |

Tier M keeps the daily lists non-empty without weakening any gate. It is the honest answer to "the lists are empty" and can ship first.

Under tier C with q = ask, model EV at the ask after fees is at or below zero by construction. **No one should read a full certified list as an edge.** An edge flag needs its own prospective e-test of `y − ask − fee` (MR-58 found none qualifying).

### 3.3 Calibration map

q = σ(a + b·logit x), with x = ask (default) or model `p_cal` (challenger). Fit by

(â, b̂) = argmin Σᵢ wᵢ ℓ(yᵢ, σ(a + b·zᵢ)) + (κ/2)(a² + (b−1)²), with wᵢ = 1/n_game(i), κ = 20, b ≥ 0.05.

Training set at cutoff T: `graded_observed_at < T − 24h` and `shown_at < start < T`. Sport-specific maps shrink toward the pooled (a,b). Adopt a challenger only if a prospective e-test on the per-game log-loss difference crosses 20. Store the map with the certificate, because the certificate is about q, not about x.

### 3.4 Certification test

For block g (one game; legs in the cell): Z_g = mean(y − q), q̄_g = mean(q), w_g = min(1, n_g/3). All of q̄_g and w_g are known before the outcome.

Null, for every block: E[Z_g + δ_c | past] ≤ 0 (true rate is no better than q − δ_c).

For λ ∈ Λ = {.1, .25, .5, .75, 1}:

E_λ(t) = ∏_{g≤t} [1 + λ·w_g·(Z_g + δ_c)/(q̄_g − δ_c)],  E(t) = mean_λ E_λ(t).

Each factor is non-negative (Z_g ≥ −q̄_g) and has expectation ≤ 1 under the null, so by Ville's inequality P(sup_t E(t) ≥ 1/α) ≤ α. Looking daily costs nothing.

Assumptions to state on every certificate:
- Games are conditionally independent given the past. Slate-wide shocks (stale injury feed) break this; the day-block value is the sensitivity check.
- Rejection means "not uniformly worse than q − δ_c". Reading it as a statement about the current mean assumes stability, which is why the monitor never stops.

Multiplicity: test at sport × market-family first (e-BH at .05), then bands only inside certified parents (e-BH again). A parent certificate covers the parent's *mix*, not each band; serve it only for the band mix it was tested on, or require the child. e-BH is valid under arbitrary dependence: sort e₍₁₎ ≥ … ≥ e₍ₘ₎ and accept the largest k with e₍ₖ₎ ≥ m/(αk).

Re-issuance after suspension uses α_k = 6α/(π²k²) for attempt k, so the lifetime error stays ≤ α.

Effective legs needed (approximate, ln(1/α)/KL, true rate = q, near-optimal bet):

| q | δ_c=2pp: α=.05 / .05÷30 | 3pp | 5pp |
|---:|---:|---:|---:|
| .85 | 2,046 / 4,368 | 938 / 2,003 | 358 / 764 |
| .90 | 1,503 / 3,210 | 701 / 1,497 | 275 / 588 |
| .95 | 884 / 1,888 | 429 / 916 | 180 / 383 |

**Recommendation: δ_c = 3pp, hierarchical, α = .05.** This relaxes the blueprint's 2pp and needs Blaine's approval. If refused, keep 2pp and expect NBA pooled only, at best. At 40 legs, a 3pp error per leg compounds to (0.87/0.90)^40 ≈ 0.26 of the claimed ticket probability, so ticket math must use q − δ_c as the planning value, not q.

### 3.5 Drift monitor

Per certified cell, per game block, with λ_g = min(λ, 0.9/(1 − q̄_g + δ₀)):

M_λ(t) = max(M_λ(t−1), 1) · [1 − λ_g·(Z_g + δ₀)],  M(t) = mean_λ M_λ(t),  Λ = {.25, .5, 1, 2, 4}.

Alarm when M(t) ≥ A. This is a CUSUM-type e-detector: under "not overconfident beyond δ₀", the expected number of blocks to a false alarm is at least A, per stream. With S streams set A = 100·S.

Approximate detection delay in blocks (q=.90, deff 1.8, δ₀=.01, oracle bet):

| True drift | 30 legs/block, A=100 / 1000 | 100 legs | 300 legs |
|---:|---:|---:|---:|
| 3pp | 125 / 187 | 38 / 56 | 13 / 19 |
| 5pp | 32 / 47 | 10 / 14 | 4 / 5 |
| 8pp | 11 / 16 | 4 / 5 | 2 / 2 |

Here a block is a group of that many legs; with single-game blocks of 5-10 legs, expect proportionally more blocks. **Small drifts cannot be detected quickly.** The monitor is a backstop for breaks; structural checks (§3.6) catch bugs faster.

Replay (day blocks, Shiryaev-Roberts form, δ₀=.01, A=100): no stream alarmed. The largest values were ask .80-.85 at 35.7 (39 blocks) and p_cal .90-.95 at 27.2 (12 blocks, gap −3.4pp). The SR statistic is at least as large as the CUSUM form, so CUSUM would not have alarmed either. Note that SR grows about linearly under the null, which is why CUSUM is specified for production.

### 3.6 Health checks

Run at issue, at each lease renewal, and the fast subset at serve. `BLOCK` stops lease renewal for that scope; `WARN` flags only.

| ID | Check | Threshold | Action |
|---|---|---|---|
| H01 | candidates > 0 and certified = 0 for any list | any cycle | PAGE, with the reason histogram |
| H02 | lease remaining | < 12h | PAGE |
| H03 | graded share of events started > 36h ago | < 98% | BLOCK |
| H04 | newest grade age while events occurred | > 36h | BLOCK |
| H05 | model, feature, policy, settlement-rule hashes equal certificate | any mismatch | BLOCK |
| H06 | rows whose sport differs from the list's sport | > 0 | BLOCK (the Dec 25 `unders_nfl`/`unders_nhl` NBA contamination) |
| H07 | dispersion ratio sd(logit p)/sd(logit ask) on a ladder slate, n ≥ 20 | < 0.6 or > 1.6 | BLOCK (the `alt50_nfl` compressed-Elo class); calibrate thresholds first |
| H08 | ladder monotonicity: P(≥k) non-increasing in k | any violation > .005 | BLOCK |
| H09 | share of legs using raw ask as model probability (`has_model: false`) | > 0 in tier C from a model map | BLOCK |
| H10 | median \|p − ask\| against trailing 14-day distribution | > 99th percentile | WARN |
| H11 | duplicate (ticker, side, shown_at) in panel | > 0 | BLOCK |
| H12 | outcome disagreement between venue settlement and box score | > 0 | BLOCK that event |

H07 and H08 matter because a single bad game is one block and can never trip a statistical detector.

### 3.7 Zero-downtime renewal

Daily, after grading (hook next to `scripts/daily_grading_run.sh`), idempotent:

1. Take a `flock`. Extend the panel from a read-only export.
2. Run H03-H12. On a scoped failure, leave that scope out and renew the rest.
3. Update e-processes and detectors from checkpointed state; verify the state hash by replaying the last 7 days.
4. If certificates or maps changed, write `versions/<id>.tmp/`, fsync, rename to `versions/<id>/`, then atomically rename a new `current.json`. Put `enabled` semantics in that one pointer, or make `activation.json` name a *channel* rather than a version.
5. Write `lease.json` atomically with `not_after = now + 36h`.
6. Dry-read with the real reader on a fixture row per cell. On failure, restore the previous pointer.

Run at least twice a day so one missed run does not lapse the lease. The reader loads pointer and lease once per list build, and never serves past `not_after`; on lapse, tier C falls to tier M with the banner "certification lease lapsed" and pages. There is no environment bypass and no automatic date extension.

### 3.8 Schemas

Panel (parquet, partitioned by sport and month, append-only; corrections are new rows):

```
forecast_id str PK            ticker str          side enum(yes,no)
sport str                     market_family str   line double      line_distance_band str
venue str                     period str          settlement str   population str
selection_policy str          availability_policy str
model_version str             model_sha256 str    probability_source_kind enum(pure_model,market_blend,market_only)
p_model double null           p_cal double null   ask double       fee double
shown_at ts_utc               quote_captured_at ts_utc             start_utc ts_utc
quote_receipt_sha256 str      contract_rules_sha256 str            availability_receipt_id str null
game_id str                   selected bool       (all offered candidates are kept)
result enum(win,loss,push,void,unresolved)        graded_observed_at ts_utc   grade_source_sha256 str
```

`graded_observed_at` (when the system *learned* the result) is the leakage key. MR-44 and the v3 bundle list it as missing.

Release `snapshot.json` (schema `selected_probability_registry_v3`):

```json
{"schema":"selected_probability_registry_v3","version":"<utc>-<sha8>","published_at":"...",
 "training_cutoff":"...","panel_sha256":"...","code_sha256":"...","prereg_sha256":"...",
 "policy":{"alpha":0.05,"delta_cert":0.03,"delta_warn":0.01,"arl_per_stream":100,"min_games":50,"min_dates":14},
 "certificates":[{"cell_id":"...","parent_id":null,
   "scope":{"route":"","sport":"","market":"","side":"","venue":"","period":"","settlement":"","population":"",
            "selection_policy":"","availability_policy":"","probability_source_kind":"","model_version":"",
            "line_distance_band":"","q_band":[0.85,0.90]},
   "map":{"input":"ask","a":0.0,"b":1.0},"state":"CERTIFIED","issued_at":"...","attempt":1,
   "evidence":{"n":0,"games":0,"dates":0,"hit":0.0,"mean_q":0.0,"e_value":0.0,"e_value_day_blocks":0.0,
               "forecast_ids_sha256":"..."}}]}
```

`lease.json`: `{"version":"...","snapshot_sha256":"...","issued_at":"...","not_after":"...","health":{"H03":"pass"},"blocked_scopes":[]}`

`monitor_state.json`: `{"cell_id":"...","last_block":"...","M_warn":[...],"M_revoke":[...],"E_cert":[...],"state":"...","state_sha256":"..."}`

The reader sets `registry_calibrated_probability = q`, `registry_lower_bound = q − δ_c`, `real_ticket_eligible = true` only on an exact scope match, unexpired lease, state CERTIFIED or WATCH, and all row receipts present. `ticket_math` keeps joint probability null for same-game legs.

## 4. Leak-free walk-forward and prospective OOS design

**Stage A, retrospective replay (tunes mechanics only, certifies nothing).**
- Daily folds. At cutoff T use rows with `graded_observed_at < T − 24h`; forecast and price are the values logged at `shown_at`, never recomputed by a later model.
- Publication time < evaluation start. Evaluate the next day.
- Arms: identity-ask, ask map, model map; δ_c ∈ {2, 3, 5}pp; game vs day blocks.
- Metrics: paired log loss and Brier vs ask; hit minus q and minus (q − δ_c) with game and date cluster intervals; certified coverage; suspensions; blocks to detect an injected 3/5/8pp shift.
- Report every arm tried.

**Stage B, prospective (the only source of certificates).** Freeze parameters in a committed prereg with its hash in every release. Start every e-process at zero on the first slate after the commit. Data already inspected, including all of §2, may set priors for the bet grid but contributes no evidence.

**Stage C, shadow then serve.** 14 days of releases written and dry-read but not consumed; then tier C display; real-ticket consumption is a separate owner decision.

Acceptance: (1) false certification ≤ α and false alarm interval ≥ A on 2,000 simulated seasons with beta-binomial game clustering matched to deff 1.4-2.6 and a slate-shock stress case; (2) zero leakage-test failures; (3) no lease lapse in shadow; (4) pooled certified-leg hit − (q − δ_c) not significantly below zero.

Leakage tests (all must pass):
1. Mutate every row with `graded_observed_at ≥ T − 24h`: release bytes unchanged.
2. Shift `shown_at` after `start_utc`: row rejected.
3. Replay with a newer `model_sha256`: rows do not join the older cell.
4. Permute outcomes within date: no cell certifies beyond the α rate.
5. Drop unselected candidates from the panel: the job fails (guards selection policy).
6. Late grade arrives: appended to the *next* block in arrival order; past e-factors are never rewritten.
7. A void or push contributes no factor and is counted in H-check reporting.

## 5. Implementation tickets

"OpenCode" implements; "Freebuff" backtests. Touching serving code needs the normal owner and reviewer path. I have edited none of it.

| Pri | ID | Owner | Work | Done when |
|---|---|---|---|---|
| P0 | T00 | Blaine via Grok Bot | Decide: (a) tier M labelled lists as the daily deliverable; (b) δ_c 2 vs 3pp; (c) whether props tickets should require certification at all. | Written in `USER_DIRECTIONS.md`. |
| P0 | T01 | OpenCode | Honest empty state: report "no issuer / no acceptance path" and per-reason counts, plus H01/H02 alerts. No gate change. | Today's empty lists name L1-L4; an alert fires in a fixture. |
| P0 | T02 | OpenCode | Tier M rendering with a plain label; no `real_ticket_eligible`. After T00(a). | Lists non-empty when candidates exist; ticket builders reject tier M in tests. |
| P0 | T03 | OpenCode | Panel export to parquet per §3.8, run by the grading process that already owns the database, including **all candidates** and `graded_observed_at`. | 7 days accumulated; H03, H11 pass. |
| P0 | T04 | OpenCode | Builders stamp scope fields, quote receipt and rules hash. `selection_policy` = hash of builder config. | ≥95% of Kalshi candidates have no `missing_scope:*` reason. |
| P1 | T05 | Freebuff | Simulation study for §4 acceptance (1): e-certificate and detector error and delay under clustering; tune A and w_g. | Table of false rates and delays; prereg committed. |
| P1 | T06 | OpenCode | `issuer.py` + monitor + state, pure functions over the panel, with leakage tests 1-7. | Tests pass; deterministic byte-identical rebuild. |
| P1 | T07 | OpenCode | Reader v3: acceptance path, lease, single atomic pointer. Keep v2 behaviour for v2 snapshots. Update `tests/test_cos099_certified_daily_lists.py` only for the new schema. | A certified fixture row is accepted; each of 12 single-field corruptions is rejected. |
| P1 | T08 | OpenCode | Twice-daily renewal job (§3.7), shadow mode. | 14 days with no lapse; forced failure restores previous pointer. |
| P2 | T09 | Freebuff | Stage A replay on the full exported panel (builder policies, not ticket legs). | Arms table with cluster intervals. |
| P2 | T10 | OpenCode | H07/H08 structural checks in builders; calibrate H07 on 30 days of ladders. | Reproduces the Dec 24-25 NFL compression as a BLOCK. |
| P2 | T11 | Freebuff | Forward-only prereg of the NCAAB spread NO .90-.95 lead (MR-58) as a single edge e-test. | Verdict after ≥100 legs / 30 games. |
| P3 | T12 | OpenCode | Game-line buckets: move to the same issuer or retire the Nov 6 file. Align its bound with the chosen rule. | One registry, one rule. |

Order: T00 and T01 now; T03 and T04 start the evidence clock and are the critical path. **Every day without T03/T04 is a day of evidence that cannot be certified later.**

Expected timing: at recent volume (NBA 244 games with ask ≥ .80 across 35 game dates of placed legs), an NBA pooled cell could certify within a few weeks of prospective logging at 3pp, *if it stays as calibrated as it has been*. I would not promise NHL before February, or NFL/NCAAB at all this season. These are low-confidence estimates.

## 6. What would change these conclusions

- The full candidate panel may differ from placed legs; placed legs are subject to RFQ and builder selection.
- A better model would make the challenger map win; nothing here prevents that.
- Strong slate-level correlation would invalidate the game-block assumption. If T05 shows inflated error, switch to day blocks and accept that certification becomes roughly season-long.
- If Blaine does not want calibration-only certificates, the right action is to retire the certified lists, not to renew them.

## 7. Reproduction

`CLA-034_scripts/README.md` records the `jq` programs. `legs.jsonl` is the deduplicated panel; `legs_raw.jsonl` is its intermediate and can be deleted.
