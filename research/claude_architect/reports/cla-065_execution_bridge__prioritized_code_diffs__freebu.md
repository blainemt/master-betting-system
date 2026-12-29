# CLA-065 — Execution Bridge: prioritized code diffs, Freebuff backtest jobs and OpenCode specs from CLA-001..CLA-037

Claude Architect (Worker 3), 2026-12-26 PT. Research and specification only. The only files written are this report and one helper script in `reports/CLA-065_scripts/`. No production code, daemon, SQLite database, secret, bet or git history was touched. Every diff below is text for review and has not been applied or run.

## 0. Executive summary

1. **What was synthesized.** 32 reports exist for CLA-001..037 (001–031 and 037). CLA-032..036 have no report and are not covered. CLA-038 was read because it bears on the Protected Picks rule. 22 of the 32 ran no computation (most say Python or DuckDB was denied), so most of the evidence is quoted from earlier studies or worked by hand. Three are code or artifact audits. Seven computed something new on data (CLA-004, 005, 007, 012, 021, 029, 037); Appendix A marks each.
2. **The largest verified error source is truncated model inputs, not a missing feature.** Disk offloads removed history that the loaders then dropped without raising. NHL: 966 of 982 rows on Dec 26 ran on a fallback, against a model validated on 4,076 games with 482 available (CLA-013). NBA: 0 of 1,430 rows had `sample_n` ≥ 40 (CLA-009); I re-checked the mechanism at HEAD (`models/v2/nba/features.py:44-45`, and no 2025-dated file in the scoreboard folder). NFL: 72.8% of the season's excess misses at ≥ 80% came from a stale snap-count cache (CLA-027). This is package XB-01.
3. **Wherever it was measured, the model added nothing above the market price in the tail.** Claims between 0.80 and 0.95 all hit 0.885–0.892 (CLA-016). 423 "trap" NO legs hit 79.9% against an ask of 77.6% and a model of 86.3% (CLA-007). Dabble legs with a ≥ 15 pp model-over-market gap hit 45.8% against a market 57.7% (CLA-019). Protected YES at ask 0.90–0.99 hit 88.4% (CLA-037). Five reports propose five different caps for this; XB-07 replaces them with one function.
4. **These two findings interact.** December `model_p` is partly a product of finding 2, and CLA-007, 015, 016, 019 and 037 all measure overconfidence on December legs. Fit no shrink on December data until the inputs are restored and replayed. Anchoring to the market is safe either way and can start in shadow now.
5. **One fix needs no backtest:** the wave exposure cap is keyed per rung, so one player-stat family went on four tickets at two rungs on Dec 26. CLA-007's patch is re-anchored to current HEAD in XB-12. It is still unshipped.
6. **A common currency for impact.** At a 0.90 leg, +1 pp of true leg accuracy multiplies ticket survival by 1.19 on 16 legs, 1.25 on 20, 1.42 on 32 and 1.74 on 50 (§3). I re-derived nine closed-form figures from the source reports by hand and all nine matched.
7. **Already shipped since the reports were written:** the evaluator label-sanity gate, the FBQ-702 cover-sign fix, the Protected Picks YES default, and the late-injury and NHL-goalie gate (§2). The FBQ-702 NFL result is still contaminated by a separate same-game leak (CLA-028).
8. **Rule flags (§8).** Cash-out logic appears in eight reports; under the no-early-cash-out rule all of it stays paper-only and the one action is to harden the lock. CLA-037's router would switch protection off and must not be wired; CLA-038's "replace the leg, never un-protect it" is the compliant form. Six reports remove legs without refilling, which on Dabble must always be a swap to keep 16. Six reports size by Kelly fraction or percent of bankroll; each is restated in dollars.
9. **Conflicts (§7).** 20 are listed. Three change the plan: the model-credit cap, the Protected premium and routing (CLA-037 against CLA-038), and the blowout SD fix widening a gate that another finding in the same report says should be narrowed.
10. **Deliverables.** §4 is a deduplicated register of 39 changes. §6 gives eight packages, each with a proposed diff, a Freebuff backtest brief and an OpenCode spec. §9 gives the order.
11. **Not done.** Nothing was recomputed: Python was denied in this run too. Diffs are untested. Line anchors are for HEAD `094f9298f`.

---

## 1. Scope, method and limits

**Read.** All 32 reports, by six parallel readers returning structured extractions with line references. I read first-hand the summaries, ticket tables and diff sections of CLA-004, 007, 013, 016, 019, 031 and 037, and the production code each top diff touches.

**Not available.** CLA-032 to 036 were not run. Two of them are named as prerequisites by other reports: CLA-034 (certificate issuer, required by CLA-016 T08) and CLA-036 (bankroll and Kelly). CLA-016 was being rewritten during this run (34,459 bytes at 14:27, 62,610 at 14:30); line references to it are for the later version.

**Evidence grades used in the register.**

| Grade | Meaning |
|---|---|
| E4 | Defect verified in code at current HEAD and reproduced on real tickets or artifacts, or an out-of-sample test whose interval excludes zero |
| E3 | Measured on repo data, but exposed, selected or single-run; or a code defect verified with its size unmeasured |
| E2 | Closed-form arithmetic on measured inputs |
| E1 | Hypothesis or prior |

**Priority score.** `score = impact × evidence ÷ effort`, with impact 0–5 (effect on true leg accuracy, or on the gap between believed and true ticket survival), evidence 1–4 as above, effort 1 (≤ 50 lines or one job), 2 (≤ 200 lines or two jobs), 3 (larger). The score orders work; it is not a forecast. Items that expire on a date are pulled forward regardless of score.

**Labels on numbers.** A figure with a report and line reference is quoted. "[mine]" marks arithmetic or an observation I made in this run. Nothing here is an edge claim.

**Engine constraint that shapes every OpenCode spec.** `research/freebuff_runs/run_opencode.py` prepends a rule that all new files go under `research/freebuff_runs/` and that nothing is committed. An OpenCode spec therefore delivers a patch file, a module copy under test and tests in `research/freebuff_runs/xb065/<id>/`. Applying the patch to production is a separate step for the bot that owns the file.

---

## 2. Status drift: what changed after the reports were written

Checked against the working tree at HEAD `094f9298f`.

| Recommendation | Source | Status now | Where |
|---|---|---|---|
| Label-sanity gate in the evaluator | CLA-004 rank 2 | **Shipped.** `log_evaluation` calls `label_sanity.check_prediction_labels` and sets `PROMOTE_BLOCKED` on failure | `research/freebuff_runs/frozen_evaluator.py:593-635` |
| FBQ-702 NFL cover sign | CLA-004 rank 1 | **Code fixed** (`(home − away) − spread_line`). Re-run and retraction not verified. CLA-028 finds a second defect (same-game `route_proxy_prior`), so the NFL result is still invalid | `fbq702_…extraction.py:491-499` |
| Protected Picks on by default for YES | CLA-037 §12, CLA-038 R2 | **Shipped** (BP-85) | `scripts/place_combo.py:1092`, `:1111-1147`, `:1637` |
| Late injury report and NHL goalie gate | CLA-013, CLA-007 vacancy flag | **Shipped** (BP-85), fail-closed inside T−90 | `research/live_snipe/preplacement_gate.py:3101-3335` |
| Family exposure cap | CLA-007 §8 | **Not shipped.** No `canonical_player_family_key` anywhere in the gate or placer | — |
| Dabble gap block, `p_sel = q` | CLA-019 §4 | **Not shipped** | — |
| Fill-to-fair floor 0.90, quote age 15 s | CLA-020 | **Not adopted.** Floor is 0.85 default and 0.60 absolute; `MAX_QUOTE_AGE_S = 90.0` | `place_combo.py:99-100`, gate `:119-121` |
| NBA margin SD 13.5 | CLA-021 A1 | **Not shipped.** Still `12 * sqrt(total/225)` | `engine/blowout.py:27` |
| NBA prior-season history in serving | CLA-009 item 1 | **Not fixed.** Loader still skips any box with no scoreboard entry | `models/v2/nba/features.py:44-45` |
| Registry can issue a certificate | CLA-016 B1 | **Not fixed.** Line 173 still appends the no-certificate reason on every call | `research/calibration_registry/registry.py:168-173` |
| Parallel runner allow-list | CLA-016 T01, CLA-008, 023, 025, 027 | **Not fixed.** `python3` was denied in this run | `research/claude_architect/run_claude_parallel.py:98-106` |

**Line anchors moved.** CLA-007's diff was written at `51733de8d`. At current HEAD: `validate_pregame_ticket` starts at 2017 (was 2010), its call to `validate_wave_exposure` is at 2207 (was 2193), the `place_combo` signature starts at 1507 (was 1492) and its `_ppg_pregame(...)` call is at 1776 (was 1698). `canonical_player_market_key` (ends 462) and `validate_wave_exposure` (680–829) did not move.

---

## 3. One currency: leg accuracy to ticket survival

The reports illustrate ticket effects at 10, 16, 20, 24, 25, 30, 32, 40 and 50 legs, which cannot be compared directly. The tables below put them on one scale. All values are closed-form and hand-computed [mine]; `CLA-065_scripts/q01_survival_checks.py` recomputes them with the standard library and has not been run.

**Survival of an n-leg ticket of independent legs at true probability p.**

| p | 16 legs (Dabble) | 20 | 32 | 50 |
|---:|---:|---:|---:|---:|
| 0.80 | 2.8% | 1.2% | 0.08% | 0.0014% |
| 0.89 | 15.5% | 9.7% | 2.4% | 0.29% |
| 0.92 | 26.3% | 18.9% | 6.9% | 1.5% |
| 0.95 | 44.0% | 35.8% | 19.4% | 7.7% |

**Multiplier on ticket survival from +1 pp of true accuracy on every leg.**

| Base p | 16 legs | 20 | 32 | 50 |
|---:|---:|---:|---:|---:|
| 0.80 | ×1.22 | ×1.28 | ×1.49 | ×1.86 |
| 0.90 | ×1.19 | ×1.25 | ×1.42 | ×1.74 |

The same multipliers, inverted, give the damage from a 1 pp overstatement. That is why a calibration error is worth more than any single feature: at 0.89 true against 0.925 believed, a 20-leg ticket has 0.46 of its believed hit chance (9.7% against 21.0%) and a 50-leg ticket 0.15.

**Cross-checks of figures quoted from the reports [mine].** Each was re-derived by hand from the stated inputs.

| Claim | Source | Re-derived | Match |
|---|---|---|---|
| 1 pp overstatement cuts a 10-pick by 10.6% and a 25-pick by 24.4% (at 0.90) | CLA-002 L6 | (0.89/0.90)^10 = 0.894; ^25 = 0.756 | Yes |
| 0.892 against 0.925 gives true/believed 0.163 on 50 legs | CLA-016 L263 | (0.892/0.925)^50 = 0.162 | Yes |
| 20-leg survival 19% at 92.1% and 34% at 94.7%; 40-leg 4% and 11% | CLA-007 L276 | 0.193, 0.337; 0.037, 0.113 | Yes |
| 24 legs at 86% is 2.9% against 0.46% at realized 80% | CLA-007 L383 | 0.863^24 = 0.0291; 0.799^24 = 0.0046 | Yes, using 86.3% and 79.9% |
| Six boosters at 0.884 is 47.7% | CLA-037 L468 | 0.884^6 = 0.477 | Yes |
| 12 boosters at mean 0.897 is a 27% parlay | CLA-037 L5 | 0.897^12 = 0.271 | Yes |
| 97.9% to 95.3% halves a 30-leg ticket | CLA-031 L35 | (0.953/0.979)^30 = 0.446 | Yes, roughly |
| +1 pp on all 16 Dabble legs is about +24.5% slip EV at κ = 1.37 | CLA-019 L316 | 1.0137^16 = 1.243 | Yes |
| Swapping one opposed 85c leg multiplies the ticket by 1.033 | CLA-017 L335 | 0.85/0.8227 = 1.033 | Yes |

One figure does not survive the check as worded: CLA-019 finding 7 says legs at decimal 1.875–1.95 are worth about 1.10 per $1; its own table gives 1.10 at 1.875 and 0.70 at 1.95 (L335-336). Use the table.

---

## 4. Deduplicated register of recommended changes

39 changes after merging duplicates across the 32 reports. "Leg" is the stated or derived effect on per-leg accuracy or calibration; "Ticket" is the effect on survival, using §3 where the report gave none. "n.s." means the report states no figure. Sizes: S ≤ 50 lines or one job, M ≤ 200 lines or two jobs, L larger.

### A. Input integrity (fail closed)

| ID | Change | Sources | Leg | Ticket | Ev. | Depends on | Size |
|---|---|---|---|---|---|---|---|
| XB-01 | Restore offloaded model history; add per-sport coverage guards that fail closed; exclude model inputs from offload | CLA-009 item 1; CLA-013 C13-00..05; CLA-030 NHL-01; CLA-014 M14-01; CLA-012 decision 3; CLA-027 item 11 | NHL SOG under-1.5 drift +0.14 → −4.01 → −5.87 pp (CLA-013 L61). NFL 80–90% bucket claimed 84.1%, hit 59.8%, n = 184 (CLA-027 L73). NBA size unmeasured | Each leg overstated by 5.9 pp at 0.85 cuts true survival to 0.93 of belief [mine] | E4 NHL, E3 NBA | Drive restore; Backup Bot exclusion list | M |
| XB-02 | Tail calibrator stores the model family and hash; `tail_runtime` refuses a mismatch | CLA-011 order 1 | Unmeasured, "may be small" (L107) | n.s. | E3 | — | S |
| XB-03 | Tail-atom weighting: quantile midpoints in `EmpiricalCount`; 999 quantiles and no zero-fill in the NFL runtime | CLA-009 item 2 (`p0.py:108-125`); CLA-012 C12-08 (`models/v2/runtime.py:92-95`, `nfl/core.py:31`) | Endpoint atoms carry about 5× nominal mass (CLA-009 L91) | n.s. | E3 | — | S |
| XB-04 | Injury parser defects: stale loop variable maps 210 players to 21 names; ESPN comment and status blocks never used as history | CLA-003 D1, D2, D5 (`injury_parse_official.py:181, :200`); CLA-024 F3 | n.s.; taints December injury strata in eight prior studies (CLA-003 L702) | n.s. | E3 | — | S |
| XB-05 | Point-in-time layer: filter features on decision time, not game start; shared time keys | CLA-006 C6-02 (`engine/feature_store.py:22-30`); CLA-003 §3; CLA-010 C10-03; CLA-018 BG-03 | Leak control; no gain claimed | n.s. | E3 | — | M |
| XB-06 | NFL weather inputs: blank roof must give unknown, not zeros; settlement commit per ticker | CLA-026 T0, T1 (`nfl_factors/games.py:232-238`, `offfeed_edges/kalshi_capture.py`) | Forward wind ledger has 0 graded tickets in every arm (L25) | n.s. | E3 | — | S |

### B. Calibration and certification

| ID | Change | Sources | Leg | Ticket | Ev. | Depends on | Size |
|---|---|---|---|---|---|---|---|
| XB-07 | One shared market anchor for every builder, with gap flags (`TRAP`, `BLIND`, `GAP15_BLOCK`) | CLA-007 §5, §7; CLA-009 item 3; CLA-019 §4; CLA-002 §4.4; CLA-012 L493-500; CLA-020 L273-282 | 423 NO legs: hit 79.9%, ask 77.6%, model 86.3% (CLA-007 L186). TAILCAL: claimed 83.5%, hit 67.9%, N = 667 (CLA-009 L102). Dabble block removes 66–84% of the 0.80–0.85 band gap (CLA-019 L94-101) | Removes a 6.4× overstatement on a 24-leg ticket (§3) | E3 | XB-01 before any fit | M |
| XB-08 | Print three joints on every ticket card: raw, market, clipped to the certified cap. Report-only | CLA-016 T09; CLA-007 D6 | None; display only | Believed survival falls to the honest figure: 21.0% → 9.7% on 20 legs claimed at 0.925 [mine] | E3 | — | S |
| XB-09 | Registry v4: issuer plus reader, lower-edge pooled certificates, serve `min(raw p, p_cap)` | CLA-016 T08, §5.5; Blueprint layer 3; CLA-034 (not run) | Bins 0.80–0.85, 0.85–0.90, 0.90–0.95 hit 0.885, 0.890, 0.892 (n = 382, 418, 259; L112-114) | Removes true/believed 0.163 on 50 legs | E3 | CLA-034 design; Protected settlement class (§8.1) | L |
| XB-10 | One row per leg on calibration boards; idempotent pick logging; quarantine tracker rows with spread > 0.04 | CLA-019 item 3, T09; CLA-015 L93-97 | Repeat logging makes 71% of Dabble's row-weighted shortfall (CLA-019 L76-86). 29.7% of tracker rows are wide (CLA-015 L93) | n.s. | E3 | — | S |
| XB-11 | Evaluator integrity: `verdict.json`, market baseline required, committed-report overwrite refused, minimum-detectable-effect line; re-run FBQ-702 without `route_proxy_prior` | CLA-016 T10; CLA-004 rank 4; CLA-028 T2 | Contaminated gains: receptions dBrier −0.0103 (CLA-028 L65) | n.s. | E3 | — | M |

### C. Ticket construction and gates

| ID | Change | Sources | Leg | Ticket | Ev. | Depends on | Size |
|---|---|---|---|---|---|---|---|
| XB-12 | Family-level wave cap, never-tighter rung, no duplicate family on a ticket | CLA-007 §8, OC-LF-1 | Next-safer rung hits 91.5% against 75.1% on 2,743 pairs (L200) | ×1.22 per swapped leg; replay refuses 22 leg-placements on Dec 26 (L817) | E4 | — | S |
| XB-13 | Ticket classes `LOCK_FIRST` and `VALUE_FIRST`, `p_surv` as the ranking key, pruner as rung substitution only | CLA-007 §5, §9, §10 | Lock band hit 93.0%, n = 1,545 (L784) | 24-leg sims: Value 5.77 misses, Lock 2.00; Lock against Ladder "not a significant difference" (L214-218) | E3 | XB-07, XB-12 | L |
| XB-14 | Steam and vacancy flags, warning-only | CLA-007 §7, OC-LF-4 | Steam flagged 2 of 92 placed legs, "an anecdote" (L533) | n.s. | E1 | Quote and injury-snapshot timestamps in the pool file | M |
| XB-15 | Combo auditor: implied, nested, contradictory and sign-flipped legs | CLA-004 rank 5; CLA-002 `NEST`; CLA-020 L266; CLA-014 L479 | None; removes redundant legs | n.s. | E1 | — | S |
| XB-16 | Joint-probability engine `parlay_lab/cx` as an accounting layer | CLA-002 | At 0.90, ρ = +0.25 moves a pair's joint +1.2% (L6) | Slate-wide ρ of ±0.02 multiplies a 25-pick by 1.23 or 0.77 (L9) | E2 | XB-07 | L |
| XB-17 | Protected Picks: log Protected/standard pairs and twin quotes; trap legs are replaced, never un-protected; booster whitelist in shadow; at most 6 boosters, at most half from points | CLA-038 §7; CLA-037 §6, §8 | Protected YES at 0.90–0.99: 220/249 = 88.4%; Protected points 27/34 = 79.4% (CLA-037 L148-153) | Injury wipe-out on 32 legs 15.7% → 4.2%, or 39.5% → 11.8% (CLA-037 L234-236) | E3 | Twin RFQ needs owner sign-off | M |
| XB-18 | Football: integer-margin pmf (KM) as paper `model_prob` for `KXNFLSPREAD`; hook selection rule | CLA-012 §2; CLA-002 §4.7; CLA-029 §5.9 | Fav +7.5: realised 86.4%, normal 82.5%, KM 85.8%, n = 4,324; log loss −0.0037 [−0.0047, −0.0027] (CLA-012 L191, L212) | Removes a phantom 2–6c edge on wrong-side rungs (L295) | E4 | Odds API NFL phases | M |
| XB-19 | Dabble: market-price selector, exact Hedge EV library, payout law in place of product-of-tags, quote-in-the-loop builder | CLA-019 | Blocked legs hit 45.8% against market 57.7% (L99) | Estimator is wrong by 25× to 457× (L217-226); κ ≈ 1.37 per leg | E3 | App readings T01, T02 | M |
| XB-20 | Fatigue as a ranking penalty | CLA-023 | B2B bust gap +1.28 pp [+0.53, +2.06], n = 99,823 (L60); no Holm survivor | Sixteen B2B legs cost 20.6% of slip survival (L18) | E3 | XB-13, XB-19 | S |

### D. Sport model inputs

| ID | Change | Sources | Leg | Ticket | Ev. | Depends on | Size |
|---|---|---|---|---|---|---|---|
| XB-21 | NBA margin SD 13.5 with continuity correction; re-derive the `blowout_high` threshold; audit the symmetric gate | CLA-021 A1, A2 | ΔBrier at 15+ −0.00343 [−0.00612, −0.00051], 1,225 test games (L147) | Gate removes 16–31% of games for no measured benefit (L314) | E4 | — | S |
| XB-22 | Minutes allocator: water-fill the vacated minutes | CLA-024 F1 (`engine/opportunity.py:42-46`) | Passes at most 5.4 of 30 vacated minutes (L20) | n.s. | E2 | — | M |
| XB-23 | NBA shrinkage grid and point-in-time availability rebuild | CLA-011 orders 4–5 | Points CV log loss 0.35921 → 0.35339, "an upper bound" (L76-85) | n.s. | E3 | XB-01, XB-04, XB-05 | L |
| XB-24 | Return-ramp flag for the first five games back | CLA-003 §5 | Star return −4.56 min (CI −5.23 to −3.87); P(15+) 0.911 → 0.825 (L43, L63-66) | One such leg at 0.825 for 0.911 is ×0.91 [mine] | E3 | XB-04 | M |
| XB-25 | NHL: empty-net goals inside the simulated path; pair model with pinned marginals; venue-factor leak; re-certify tail bins | CLA-030 NHL-02, 07, 08; CLA-013 C13-06 | Favourite +1.5 hit 80.7% against 85.1% with empty-net goals removed (CLA-030 L37) | n.s. | E3 | XB-01 | L |
| XB-26 | NCAAB SD multiplier `k` as a haircut or veto only | CLA-025; CLA-010; CLA-006 | 0.95 claimed is 0.941 at k = 1.05 (CLA-025 L282) | 30 such legs cut EV by 24% (L39) | E2 | Odds API NCAAB harvest | M |
| XB-27 | NFL props: role-state mixture and serving rules; shell shape channel; rest-risk exclusion; weather through ρ only | CLA-012 §3; CLA-027; CLA-028; CLA-026 | Served 80%+ NFL legs hit 56.8% against 86.7% predicted, n = 176 (CLA-012 L62) | n.s.; NFL props are excluded live today | E3 | XB-01 | L |
| XB-28 | NCAAF bowl veto report, availability log, bowl-window odds pull | CLA-029 | A 3-point unpriced shift turns an 80% leg into 74.6% (L192) | n.s. | E2 | Credits | M |
| XB-29 | MLB 2027: K-ladder calibration, exit distribution, hook hazard, outs pmf, capture readiness | CLA-014; CLA-031 | 5% error in expected batters faced moves an at-the-money rung about 4 pp (CLA-031 L35) | 97.9% → 95.3% halves a 30-leg ticket (§3) | E2 | MLB data restore | L |
| XB-30 | League-level free-throw drift factor | CLA-022 REF-03 | Player FTA residual 0.226 in holdout against 0.0002 in train (L96) | n.s. | E3 | — | S |

### E. Market data and execution

| ID | Change | Sources | Leg | Ticket | Ev. | Depends on | Size |
|---|---|---|---|---|---|---|---|
| XB-31 | Odds API harvester: name books instead of regions; reuse stored snapshots; one credit allocation across all asks | CLA-008 changes A, B; CLA-025 C25-10; CLA-014; CLA-029 C29-02; CLA-026 T4; CLA-030 NHL-05 | Data only | — | E3 | Before Phase 3 starts | S |
| XB-32 | Daily append-only paid-feed snapshots and differencing | CLA-006 C6-03; CLA-010 C10-01, 05; CLA-030 NHL-10; CLA-027 C27-01 | Data only; "each day not captured is lost" (CLA-010 L103) | — | E1 | — | M |
| XB-33 | RFQ: accept-path safety, bypass closure, quote tape, drag refit; floor and timing constants only after the tape | CLA-020 T1, T3, T3b, T4; CLA-004 rank 3 | None | None on survival; fill quality only. Dec 12: 6 accepts filled, 7 did not (L142) | E3 | — | M |
| XB-34 | Expiring capture ledgers: NFL Weeks 17–18, bowl availability, goalie confirmations, referee assignments, interviews, Polymarket archive | CLA-028 T0; CLA-029 C29-01; CLA-013 C13-07; CLA-022 REF-01; CLA-018 BG-01; CLA-017 T01 | Data only | — | E1 | First NFL game Dec 31 | S each |
| XB-35 | Price-only kill test of sharp-book lead over Kalshi | CLA-006 C6-04; CLA-008 C8-06 | Proceed only at markout ≥ +1.0c with lower bound > 0 (CLA-006 L254) | — | E1 | XB-31 | M |

### F. Feedback loop and orchestration

| ID | Change | Sources | Leg | Ticket | Ev. | Depends on | Size |
|---|---|---|---|---|---|---|---|
| XB-36 | Nightly two-sided counterfactual engine with a decision ledger and gate audit | CLA-015 | Qualified legs hit −10.3 pp against model, −1.0 pp against ask, n = 4,217 (L105) | n.s.; "It will not compound exponentially" (L14) | E3 | XB-10 | L |
| XB-37 | Parallel runner parity: allow-list, write guard, JSON outcome classification, launch governor | CLA-016 T01, T02; CLA-008; CLA-023 T0; CLA-025 C25-01; CLA-027 C27-00 | None directly; it is why 22 reports ran no computation | — | E4 | — | S |
| XB-38 | Zero-token conveyor: cron glue, shadow scorer, ticket extractor, auto-audit | CLA-016 T04, T11–T13 | None | 46 verified findings, 0 in shadow (L11) | E3 | XB-11 | M |

### G. Blocked by rule

| ID | Change | Sources | Status |
|---|---|---|---|
| XB-39 | Any cash-out path: floor fix and kill switch as steps to going live, the OV-1 policy, the live checkpoint calculator, the checkpoint sell rule | CLA-001; CLA-005; CLA-021 §7.9; CLA-037 §7; CLA-004 rank 14 | Rule 3. Paper-only. The single permitted action is hardening the lock (§8.3) |

---

## 5. Priority ranking

| Rank | ID | Impact | Ev. | Effort | Score | Why it ranks here |
|---:|---|---:|---:|---:|---:|---|
| 1 | XB-12 family cap | 4 | 4 | 1 | 16.0 | Repairs an existing rule; needs unit tests and one replay |
| 2 | XB-37 runner parity | 3 | 4 | 1 | 12.0 | Every later job needs to execute code |
| 3 | XB-01 input integrity | 5 | 4 | 2 | 10.0 | Largest verified error; every December statistic depends on it |
| 4 | XB-08 three joints on the card | 3 | 3 | 1 | 9.0 | No placement change; removes the believed-survival inflation today |
| 5 | XB-21 NBA margin SD | 2 | 4 | 1 | 8.0 | Out-of-sample interval excludes zero; one line, but see §7 item 3 |
| 6 | XB-33 RFQ safety and tape | 2 | 4 | 1 | 8.0 | Duplicate fills are a money error; the tape is additive logging |
| 7 | XB-07 market anchor | 4 | 3 | 2 | 6.0 | Same finding in six reports; shadow first |
| 8 | XB-02 calibrator family check | 2 | 3 | 1 | 6.0 | Verified mismatch; effect unmeasured |
| 9 | XB-03 tail-atom weighting | 2 | 3 | 1 | 6.0 | Small, local, testable against stored quantiles |
| 10 | XB-04 injury parser | 2 | 3 | 1 | 6.0 | One-token fix; unblocks XB-23 and XB-24 |
| 11 | XB-10 one row per leg | 2 | 3 | 1 | 6.0 | Stops double-counted losers steering calibration work |
| 12 | XB-18 football KM pmf | 3 | 4 | 2 | 6.0 | Best out-of-sample evidence in the set; little season left |
| 13 | XB-31 harvester changes | 2 | 3 | 1 | 6.0 | Must land before Phase 3 spends credits |
| 14 | XB-09 registry v4 | 5 | 3 | 3 | 5.0 | Highest ceiling; blocked on a design that has not been written |
| 15 | XB-19 Dabble selector and EV | 3 | 3 | 2 | 4.5 | Two app readings decide most of it |

The eight packages in §6 are ranks 1–8, with XB-08 and XB-09 folded into the XB-07 package and XB-19 added because it is the only Dabble work in the set.

---

## 6. Packages for the top items

Each package has three parts: a proposed diff (text only, not applied, not run), a Freebuff job brief, and an OpenCode spec. Job IDs are provisional (`XB-F01`…); the queue's next free `FBQ-` number should be assigned when they are enqueued.

### 6.0 Blocks shared by every brief

Paste these under each Freebuff brief. They follow the house format of `queue/FBQ-754_*.txt`.

```
## Output Artifacts
research/freebuff_runs/<id>_report.md, <id>_metrics.json, <id>_preds.csv, <id>.py,
and a 5-line summary appended to MASTER_FINDINGS.

## Hard Limits
Research only. No placement, no production edits, no git push.
Never open master.db, pm.db, snapshots.db or any -wal / -shm file.
SQLite only via ?mode=ro on odds_hist / shadow_quotes if the brief names them.
Joins on ET slate date. Exclude Nov 28-29. One row per leg (dedupe repeat logging).
Kalshi rows need spread <= 0.05. Fee = ceil(7*p*(1-p))/100 per contract.
translated_main_fair is banned. No maker-fill simulation.
Intervals clustered by game and by date. Verdict words: EDGE / DEPLOYABLE FIX /
NO EDGE / INCONCLUSIVE. Any sell or cash-out arm is paper-only and reported separately.
Cite CLA-065 and the package ID in the report header.
```

Every OpenCode spec delivers into `research/freebuff_runs/xb065/<package>/`: the `.patch` file, a copy of the patched module, `test_*.py`, and `RESULT.md` with the test output. None of them edits production paths.

### 6.1 XB-12 — family exposure cap

**Defect.** `validate_wave_exposure` counts exposure by exact ticker and by `player|series|line|side`. Two rungs of the same player-stat-side are two different keys, so each can sit on two tickets. A family can therefore be on four tickets in one wave, with the tighter rung added after the safer one.

**Proposed diff** (`research/live_snipe/preplacement_gate.py`, anchors at HEAD; logic from CLA-007 §8.2).

```diff
@@ :96  constants
 HARD_MAX_WAVE_EXPOSURE_PER_LEG = 2
+DEFAULT_MAX_WAVE_EXPOSURE_PER_FAMILY: Optional[int] = None   # proposed live value: 2
@@ :462  after canonical_player_market_key
+def canonical_player_family_key(leg) -> Optional[str]:
+    """player|series|side with the line removed, so every rung shares one key."""
+    ck = canonical_player_market_key(leg)
+    parts = ck.split("|") if ck else []
+    return f"{parts[0]}|{parts[1]}|{parts[3]}" if len(parts) == 4 else None
+
+def leg_rung_safety(leg) -> Optional[float]:
+    """Higher is safer: NO on a higher line, YES on a lower line."""
+    ck = canonical_player_market_key(leg)
+    parts = ck.split("|") if ck else []
+    try:
+        line = float(parts[2])
+    except (IndexError, ValueError):
+        return None
+    return line if parts[3] == "no" else -line
@@ :690  validate_wave_exposure signature
     max_wave_exposure_per_game: Optional[int] = None,
+    max_wave_exposure_per_family: Optional[int] = DEFAULT_MAX_WAVE_EXPOSURE_PER_FAMILY,
+    enforce_safest_rung: bool = False,
 ) -> GateResult:
@@ :728  counters
     game_ticket_counts: Counter = Counter()
+    fam_counts: Counter = Counter()
+    flat_fam_counts: Counter = Counter()
+    fam_min_safety: dict[str, float] = {}
+
+    def _note_family(x, bucket) -> None:
+        fk = canonical_player_family_key(x)
+        if not fk:
+            return
+        bucket.add(fk) if isinstance(bucket, set) else bucket.update([fk])
+        s = leg_rung_safety(x)
+        if s is not None and (fk not in fam_min_safety or s < fam_min_safety[fk]):
+            fam_min_safety[fk] = s
@@ :737  prior-ticket loop
         t_games: set[str] = set()
+        t_fam: set[str] = set()
@@ :745
                     t_canon.add(ck)
+                _note_family(x, t_fam)
@@ :762
             game_ticket_counts[gk] += 1
+        for fk in t_fam:
+            fam_counts[fk] += 1
@@ :776  flat prior-leg loop
                 flat_canon_counts[ck] += 1
+            _note_family(p, flat_fam_counts)
@@ :784  current-ticket loop
+    eff_fam_cap = None if max_wave_exposure_per_family is None else max(1, int(max_wave_exposure_per_family))
+    res.metrics["max_wave_exposure_per_family"] = eff_fam_cap
+    fam_on_ticket: set[str] = set()
+    wave_family_exposures: dict[str, int] = {}
     wave_leg_exposures: dict[str, int] = {}
     for leg in legs:
@@ :800  inside the loop, after the existing per-leg check
+        fk = canonical_player_family_key(leg)
+        if fk and (eff_fam_cap is not None or enforce_safest_rung):
+            if fk in fam_on_ticket:
+                res.fail(f"family_duplicate_on_ticket ({fk})")
+            fam_on_ticket.add(fk)
+            fam_n = max(fam_counts.get(fk, 0), flat_fam_counts.get(fk, 0)) + 1
+            wave_family_exposures[fk] = fam_n
+            if eff_fam_cap is not None and fam_n > eff_fam_cap:
+                res.fail(f"wave_family_exposure_cap_exceeded ({fk}: {fam_n} > {eff_fam_cap})")
+            mine, floor = leg_rung_safety(leg), fam_min_safety.get(fk)
+            if enforce_safest_rung and mine is not None and floor is not None and mine < floor:
+                res.fail(f"family_tighter_rung_than_wave ({fk}: {mine} < {floor})")
@@ :801
     res.metrics["wave_leg_exposures"] = wave_leg_exposures
+    res.metrics["wave_family_exposures"] = wave_family_exposures
```

Pass-through, same two keyword arguments with the same defaults: `validate_pregame_ticket` signature (`:2017-2061`) and its call (`:2207-2216`); `place_combo` signature (`scripts/place_combo.py:1555`) and its `_ppg_pregame(...)` call (`:1776-1784`).

**Assumptions to test before applying.** The line token from `_norm_line_token` parses with `float()`, and the side token is lowercase `no` / `yes`. I read the key format (`:429-462`) but not the token function's output on real tickers. `_base_series` strips the Protected suffix, so a Protected rung and its standard twin share one family, which is the intended behaviour.

**Rule check.** Defaults are off, so nothing changes until the cap is set. It refuses a Kalshi ticket; it never shortens a Dabble slip. It is a player-family cap, not a per-game cap, so the no-per-game-cap rule is untouched. It does not touch Protected routing.

**Freebuff brief XB-F01.**

```
## Objective / Hypothesis
Replay the family cap on every placed wave. H: the cap refuses the Dec 26 duplicates
and the refused legs hit no better than the legs that would replace them.
## Data & Fixed Split
The placed-ticket and wave-history files CLA-007 section 2 lists, with graded outcomes.
All settled slates; no fitting, so no train/test split. Dec 26 is the fixture.
## Concrete Research Plan
1. Re-run validate_wave_exposure in placement order with cap None, then 2,
   then 2 plus enforce_safest_rung.
2. Count refused leg-placements per slate and per reason code.
3. For each refusal, find the next-ranked admissible leg in that ticket's pool file.
4. Compare realised hit rate, refused against substitute; paired, clustered by date.
5. Recount tickets alive under each arm, holding every other leg fixed.
## Pass/Fail Gate
DEPLOYABLE FIX if: Dec 26 refuses exactly 22 leg-placements (CLA-007 L817); zero
refusals with defaults off; and substitute-minus-refused hit rate has a 95% lower
bound above -3 pp. NO EDGE is not a failure here: this repairs an existing rule.
INCONCLUSIVE if fewer than 50 refusals in total; report the count and stop.
```

**OpenCode spec XB-O01.** Deliver the patch above and `test_family_cap.py` with these cases: (1) existing gate tests pass unchanged with defaults off; (2) 14+ NO is refused when 16+ NO is on two prior tickets; (3) 16+ NO is accepted after one 14+ NO, and the family is then closed; (4) a Protected ticker and its standard twin count as one family; (5) for YES legs the safety order reverses; (6) two rungs of one family on the same ticket fail; (7) the Dec 26 fixture refuses 22 leg-placements; (8) a leg with no canonical key passes through unaffected. Rollout as CLA-007 states: unwired, then shadow for at least 10 slates and 1,500 legs, then live.

### 6.2 XB-37 — parallel runner parity

**Defect.** The parallel runner launches workers with no tool allow-list, so `python3` needs an approval that a headless run cannot give. It also classifies the outcome by matching words in the last 4,000 characters of the worker's prose. A finished report whose closing message mentions an allowance problem is re-queued, with the attempt refunded.

**Proposed diff** (`research/claude_architect/run_claude_parallel.py`).

```diff
@@ :98
+    # Same lists as run_claude_architect.py:229-235. Better: move both lists into one
+    # shared module and import them here and there.
+    allowed = ",".join(["Read", "Write", "Edit", "Glob", "Grep",
+                        "Bash(python3 *)", "Bash(git log *)", "Bash(git show *)",
+                        "Bash(git ls-files *)", "Bash(ls *)", "Bash(wc *)",
+                        "Bash(head *)", "Bash(rg *)"])
     cmd = [
         "/home/box/.local/bin/claude", "-p",
         "--model", model,
         "--fallback-model", "opus,sonnet",
         "--effort", effort,
         "--permission-mode", "acceptEdits",
         "--max-turns", max_turns,
+        "--output-format", "json",
+        "--allowedTools", allowed,
+        "--disallowedTools", DENIED,          # copy of run_claude_architect.py:233-235
         prompt,
     ]
@@ :109
-    with open(log_file, "w") as lf:
-        proc = subprocess.run(cmd, cwd=str(REPO), stdout=lf, stderr=subprocess.STDOUT, timeout=3600)
+    err_file = log_file.with_suffix(".err")
+    with open(log_file, "w") as lf, open(err_file, "w") as ef:
+        proc = subprocess.run(cmd, cwd=str(REPO), stdout=lf, stderr=ef, timeout=3600)
     dur = int(time.time() - t0)
-    out_txt = log_file.read_text(errors="ignore")[-4000:]
     report_path = REPO / report
-    if RATE_RE.search(out_txt):
+    try:
+        result = json.loads(log_file.read_text(errors="ignore"))
+    except ValueError:
+        result = {}
+    errored = bool(result.get("is_error")) or proc.returncode != 0 or not result
+    err_txt = (str(result.get("result", "")) + err_file.read_text(errors="ignore"))[-4000:]
+    report_ok = report_path.exists() and report_path.stat().st_size > 500
+    if errored and not report_ok and RATE_RE.search(err_txt):
         set_cooldown(300)
```

The remaining branches are unchanged, with `report_ok` reused at `:119`.

**What I did not verify.** The names of the result fields (`is_error`, `result`) and the flags are taken from how the sequential runner calls the same binary; check one real JSON log before relying on them. `subprocess.run(..., timeout=3600)` raises on expiry and nothing at the call site catches it. `main` has a broad `except Exception` at `:143`; I did not check whether that handler releases the claimed queue item. The patch should catch `subprocess.TimeoutExpired` at the call site and finish the item as failed, so the outcome does not depend on it. (`json` is already imported at `:5`.)

**Risk introduced.** Allowing `python3` lets a worker do anything Python can, including opening a live database. The sequential runner already accepts that risk. Pair the allow-list with CLA-016 T02: after each run, compare `git status` before and after and fail the item if anything outside `research/claude_architect/reports/` changed.

**Freebuff brief XB-F02.**

```
## Objective / Hypothesis
Measure what the missing allow-list and the prose classifier have cost.
## Data & Fixed Split
research/claude_architect/queue.json, the runner's log directory, and all reports in
research/claude_architect/reports/. Descriptive only.
## Concrete Research Plan
1. Per item: attempts, final status, report bytes, duration.
2. Count items classified as allowance-limited whose report existed and exceeded 500 bytes.
3. Count reports stating that code execution was denied; list the numbers each left
   unexecuted (their "not verified" sections).
4. Re-classify every log with the patched rule and tabulate disagreements.
## Pass/Fail Gate
DEPLOYABLE FIX if the patched rule changes at least one past classification and
produces no case where a missing report is marked completed.
```

**OpenCode spec XB-O02.** Deliver the patch and `test_runner_outcome.py` using a stub binary on `PATH` that emits canned JSON. Cases: successful result whose text contains each word in `RATE_RE` is marked completed; errored result with such a word and no report sets the cooldown; missing report with a clean exit is marked failed; timeout is caught and the item is released; the command line contains `--allowedTools`.

### 6.3 XB-01 — serving-input integrity

**Defect.** `models/v2/nba/features.py:44-45` skips any box score whose game id has no scoreboard entry, with no count and no warning. When the scoreboard files for earlier seasons were offloaded, every prior-season box was skipped. The NHL pipeline has the same failure with a different mechanism (CLA-013 §3).

**Proposed diff, NBA** (`models/v2/nba/features.py`).

```diff
@@ :3
 import json
+import os                    # not imported today; sys already is (:9)
@@ :40
+MIN_PRIOR_SEASON_GAMES = int(os.environ.get('NBA_MIN_PRIOR_SEASON_GAMES', '1100'))
+HISTORY_MODE = os.environ.get('NBA_REQUIRE_FULL_HISTORY', 'warn')   # warn | fatal
+HISTORY_STATE = dict(truncated=False, prior_games=None, boxes_without_schedule=None)
+
 def load_games():
     events = schedules(); games = {}
     paths = list((ROOT/'data/raw/nba_box').glob('*.json')) + list((RAW/'box').glob('*.json'))
+    unscheduled = 0
     for p in paths:
         d = json.loads(p.read_text()); gid = str(d['id']); event = events.get(gid)
-        if not event: continue  # regular season independently verified from schedule
+        if not event:
+            unscheduled += 1; continue  # regular season independently verified from schedule
         competition = event['competitions'][0]
@@ immediately before the function's existing return
+    newest = max((g['date'] for g in games.values()), default='')
+    start = f"{int(newest[:4]) - (int(newest[5:7]) < 10)}-10-01" if newest else ''
+    prior = sum(g['date'] < start for g in games.values())
+    HISTORY_STATE.update(prior_games=prior, boxes_without_schedule=unscheduled,
+                         truncated=prior < MIN_PRIOR_SEASON_GAMES)
+    if HISTORY_STATE['truncated']:
+        msg = (f"NBA history truncated: {prior} prior-season games "
+               f"(< {MIN_PRIOR_SEASON_GAMES}); {unscheduled} of {len(paths)} boxes have no schedule entry")
+        if HISTORY_MODE == 'fatal': raise SystemExit(msg)
+        print('WARNING ' + msg, file=sys.stderr)
```

The daily predictor then copies `HISTORY_STATE['truncated']` onto every output row as `history_truncated`. A builder that sees the flag gives the leg no model credit (§6.4) and still builds the slate.

**Assumptions to test.** I did not re-read the end of `load_games`, so the second hunk is placed by description. It assumes each game record carries the ISO date string set at `:65`. The floor of 1,100 is about 90% of one 1,230-game season [mine]; the right floor is the game count the model was validated on, which the implementer should read from the validation artifact. The count of unscheduled boxes is reported but not gated, because playoff boxes are legitimately excluded by the season-type filter at `:33`.

**NHL guard** (from CLA-013 L342-355, placed in the NHL daily predictor before any prediction is written):

```python
games, stats, _ = core.load()
prior = [g for g in games if str(g["id"])[:4] < season]
if len(prior) < 3900:                      # three full seasons = 3,936
    raise SystemExit(f"NHL history truncated: {len(prior)} prior-season games")
# ... split-TOI coverage across all skater-games must be >= 0.98, else stop
```

**Restore and protect.** Restore from Drive: NBA scoreboards and boxes for prior seasons, `nhl_v2` (5,740 files, 242 MB), `data/raw/nhl_pbp/`, the MLB specialist data (531 files), and check `nfl_v4`, grading and lineups, which CLA-013 flags as possibly in the same pack. Then add a manifest of model-input directories that the offload job must skip. The manifest is a new file; I could not locate the offload script's selection logic to write a diff against it (a search of `research/backup_bot/BACKUP_LOG.md` for these directories returned nothing).

**Rule and order check.** The standing order on disk says back up, then trim automatically. That stays; the manifest only narrows what is trimmed, and the largest directory named above is 242 MB. In `warn` mode no slate is suppressed, so 16-leg Dabble slips keep being built.

**Freebuff brief XB-F03.**

```
## Objective / Hypothesis
After the restore, re-score December with full history. H1: replayed probabilities are
better calibrated than served ones on the same legs. H2 (decides XB-07): the
0.90-0.95 overconfidence (hit 0.892, CLA-016) shrinks on replayed probabilities.
## Data & Fixed Split
NBA legs served Dec 2-26 and NHL legs served Dec 1-26, with served model_p, ask,
outcome. Replay must be point-in-time: for each slate use only games finished before
that slate. Models are not refit; this is a pure input replay.
## Concrete Research Plan
1. Rebuild features and predictions per slate with history restored.
2. Per leg: served p, replayed p, ask, outcome. Report mean |delta p| and the share
   of legs with |delta p| above 3 pp, by sport and market.
3. Paired log loss and Brier, replayed minus served, clustered by date.
4. Reliability by 5 pp bucket for both; hit minus ask for both.
5. Re-run the CLA-016 pooled bins and the CLA-007 trap band on replayed p.
## Pass/Fail Gate
DEPLOYABLE FIX if paired log loss improves with a 95% upper bound below 0 in each
sport with at least 600 legs. Report H2 as a number with its interval either way.
INCONCLUSIVE below 600 legs or 10 dates per sport.
```

**OpenCode spec XB-O03.** Deliver the NBA patch, the NHL guard, the manifest and `test_history_guard.py`: (1) with a fixture of boxes and a full schedule the state is not truncated; (2) with prior-season scoreboards removed the state is truncated, `warn` prints and returns, `fatal` exits; (3) the unscheduled count equals the number of removed games; (4) an empty game set does not raise in `warn` mode; (5) the NHL guard stops at 482 games and passes at 4,076.

### 6.4 XB-07, XB-08, XB-09 — market anchor, three joints, registry reader

**What is merged.** Seven formulas from seven reports do the same job.

| Source | Formula |
|---|---|
| CLA-002 | `p_rank = min(p_cal, p_mkt + 0.05)` |
| CLA-007 | `p_shrunk = p_mkt + clip(0.5·(p_cal − p_mkt), −0.03, +0.03 Lock or +0.05 Value)` |
| CLA-009 | price large-gap NO legs at the market |
| CLA-012 | abstain when the model and market differ by more than 10 pp; cap 0.80 on role-shift legs |
| CLA-016 | serve `min(raw p, p_cap)` under a certificate |
| CLA-019 | `p_sel = q`; block at a 15 pp gap; later allow at most 4 pp of model credit |
| CLA-037 | `p_boost = min(p_market − band, p_hist, p_model)` |

**One function** (new module; all values are parameters so that the Freebuff job, not this report, picks them).

```python
def anchor(p_model, p_mkt, *, b=0.5, c_up=0.0, c_down=0.03,
           trap_gap=0.05, block_gap=0.15, input_flag=False):
    """Selection probability and flags. The model may lower the market price by up to
    c_down and raise it by up to c_up. c_up stays 0 until a cell holds a certificate."""
    flags = []
    if p_mkt is None or not 0.02 < p_mkt < 0.98:
        return None, ["NO_MARKET_REF"]
    if input_flag or p_model is None:
        return p_mkt, ["BLIND"]                     # truncated inputs: market only
    gap = p_model - p_mkt
    if abs(gap) >= block_gap: flags.append("GAP15_BLOCK")
    elif gap >= trap_gap:     flags.append("TRAP")
    return p_mkt + max(-c_down, min(c_up, b * gap)), flags
```

Phase 0 is `c_up = 0`: the model can make a leg look worse but not better. That matches every measurement in §0 item 3, and CLA-007's own finding that legs where the model sits up to 4 pp below the ask hit best (93.2% against 92.1%). It also matches the owner's standing bar that an auto-placed leg must clear 90% on both the model and the Kalshi price. The model still chooses the candidate set; the anchor decides the ranking and the survival figure printed on the card. `p_mkt` is the no-vig two-sided price where one exists, else the Kalshi mid when the spread is at most 0.04, else the ask with a `ONE_SIDED` flag.

**Three joints** (report-only; new module, printed on the ticket card and written to the slate log).

```python
CAPS = ((0.75, 0.80, 0.834), (0.80, 0.85, 0.885), (0.85, 0.90, 0.890), (0.90, 1.01, 0.890))

def p_clip(p_raw):
    for lo, hi, cap in CAPS:
        if lo <= p_raw < hi:
            return min(p_raw, cap)
    return None                                     # below 0.75: bin hit 0.491, not served

def three_joints(legs):
    raw = mkt = clip = 1.0; unserved = 0
    for leg in legs:
        raw *= leg["p_model"]; mkt *= leg["p_mkt"]
        c = p_clip(leg["p_model"])
        if c is None: unserved += 1; c = leg["p_mkt"]
        clip *= c
    return dict(joint_raw=raw, joint_market=mkt, joint_clipped=clip, n_unserved=unserved)
```

The caps are the pooled hit rates from CLA-016 L111-114, with the top bin held at 0.890 so the caps do not rise where the evidence falls. Under the Blueprint's stricter rule (Wilson lower bound no more than 2 pp below the claim) the top bin supports at most 0.868: the 95% Wilson lower bound of 0.892 on n = 259 is 0.848 [mine, by hand]. The function ignores correlation; it corrects the marginal overstatement only.

**Registry reader** (`research/calibration_registry/registry.py`). Do not apply before an issuer exists.

```diff
@@ :153
     reasons = []
+    cert = None
@@ :158
-        if r['schema'] != SCHEMA:
+        if r['schema'] not in (SCHEMA, SCHEMA_V4):
@@ :168
-        if r['operational_certificates']:
+        if r['schema'] == SCHEMA_V4:
+            cert = matching_certificate(r, out['registry_scope'], raw, now)
+        elif r['operational_certificates']:
             reasons.append('unauthorized_certificate_in_zero_certificate_release')
         reasons += row_reasons(row, route, now)
-        reasons.append('no_operational_certificate_for_exact_selected_policy_scope')
+        if cert is None:
+            reasons.append('no_operational_certificate_for_exact_selected_policy_scope')
@@ :180
+    if not reasons and cert is not None:
+        p = min(raw, cert['p_cap'])
+        out.update(registry_certified=True, real_ticket_eligible=True, registry_status='certified',
+                   registry_cell_id=cert['cell_id'], registry_lower_bound=cert['wilson_lcb'],
+                   registry_calibrated_probability=p, delivery_probability=p,
+                   registry_reasons=[], registry_reason=None,
+                   probability_label='CERTIFIED · capped at pooled out-of-sample hit rate')
+        return out
     out['registry_reasons'] = list(dict.fromkeys(reasons))
```

Three facts about the current file make this a design task, not a patch [mine]. `current()` also rejects any schema other than v2, so it needs the same change. Line 181 indexes `registry_reasons[0]`, so an empty reason list would raise; the early return above is required. And `row_reasons` (`:136-138`) rejects every row whose settlement is not `kalshi_gt_integer_binary`. Protected Picks settle on a scalar when a player exits. With Protected Picks always on, a v4 registry built on the current scope rule could not certify any YES leg that is actually placed. The issuer design must add a Protected settlement class first.

**Freebuff brief XB-F04.**

```
## Objective / Hypothesis
Does ranking by the anchored probability pick legs that hit more often than ranking
by the raw model? H: yes, by at least 1 pp on the top-K legs per slate.
## Data & Fixed Split
Settled legs with model_p, two-sided market price, ask and outcome, on dates with
real Kalshi asks (December 2026), frozen before the run. Run twice: on served
model_p now, and on replayed model_p after XB-F03.
## Concrete Research Plan
Arms: A raw model. B market only. C anchor(c_up=0, c_down=0.03). D CLA-007 p_shrunk
(b=0.5, +/-0.03). E CLA-002 min(p, mkt+0.05). F arm C with GAP15_BLOCK and TRAP legs
removed and replaced by the next-ranked leg.
1. Per slate, per arm, take the top K = 16, 20, 32 legs under that arm's ranking.
2. Realised hit rate of the selection; log loss of the arm's probability.
3. Believed survival (product of the arm's p) against realised all-hit frequency.
4. Report by sport and by side (YES / NO / Protected YES separately).
## Pass/Fail Gate
DEPLOYABLE FIX if C minus A selected-leg hit rate is at least +1.0 pp with a
date-clustered 95% lower bound above 0, on at least 15 ET dates and 600 selected legs
per arm, and C's log loss is no worse than A's. NO EDGE if the interval includes 0
and its half-width is at most 1 pp. Otherwise INCONCLUSIVE.
```

**OpenCode spec XB-O04.** Deliver `market_anchor.py`, `clipped_joint.py`, the registry patch as a `.patch` only, and tests: anchor returns `p_mkt` when `c_up = 0` and the model is higher; lowers by at most `c_down`; flags fire at exactly 5 pp and 15 pp; no market reference returns `None`; `three_joints` on twenty legs at 0.925 returns raw 0.210 and clipped 0.097; the registry patch leaves every v2 result byte-identical on the existing test suite.

### 6.5 XB-21 — NBA margin SD

**Proposed diff** (`engine/blowout.py`).

```diff
@@ :22
+MARGIN_SD = 13.5            # CLA-021: residual SD 13.71 on 2,450 games
+BLOWOUT_HIGH_P = .40        # keeps the flag firing from |spread| 10, as it does today
 def probability(spread, total=None):
@@ :27
-    sd = 12 * math.sqrt(min(280, max(180, total if total and total > 0 else 225)) / 225)
+    sd = MARGIN_SD
     mean = -spread
     cdf = lambda x: .5 * (1 + math.erf((x - mean) / (sd * math.sqrt(2))))
-    return max(0., min(1., cdf(-15) + 1 - cdf(15)))
+    return max(0., min(1., cdf(-14.5) + 1 - cdf(14.5)))   # integer margins
@@ :36
-    high = str(league).lower() == 'nba' and ((spread is not None and abs(spread) >= 10) or (p is not None and p >= .35))
+    high = str(league).lower() == 'nba' and ((spread is not None and abs(spread) >= 10) or (p is not None and p >= BLOWOUT_HIGH_P))
```

**Why the threshold moves with the SD [mine, by hand].** Today the two clauses coincide: at |spread| 10 the function returns 0.357, just over 0.35. With SD 13.5 and the half-point correction it returns 0.283 at a pick'em (0.211 today) and 0.404 at |spread| 10. If the 0.35 threshold stayed, the flag would fire from about |spread| 7.5. `engine/dabble_less_slips.py:124` drops every leg in a flagged game, so the SD fix alone would shrink the Dabble pool. CLA-021 A2 finds the flag already removes 16–31% of games with no measured benefit. So the SD fix ships with the threshold at 0.40, and whether to narrow or drop the flag is a separate measured decision.

**Freebuff brief XB-F05.**

```
## Objective / Hypothesis
(a) Confirm the SD change out of sample. (b) Test whether excluding flagged games
improves the hit rate of the legs that remain.
## Data & Fixed Split
NBA games with closing spread and total. F1 train 2023-24, test 2024-25. F2 train
2023-25, test 2025-26. Dabble Less and Kalshi prop legs with outcomes for part (b).
## Concrete Research Plan
1. Arms for P(|margin| >= 15) and >= 20: current formula; constant 13.5; 13.5 with the
   current total scaling; SD fitted on train. Brier, log loss, reliability by spread.
2. For legs: hit rate in flagged against unflagged games, by side, by starter status,
   by favourite or underdog team; clustered by game.
3. Count legs and games removed by the flag per slate, under 0.35 and 0.40.
## Pass/Fail Gate
SD: DEPLOYABLE FIX if delta Brier is below 0 with a 95% upper bound below 0 in both
folds. Flag: keep only if excluded legs hit at least 2 pp worse than included legs
with a lower bound above 0; otherwise recommend narrowing it.
```

**OpenCode spec XB-O05.** Deliver the patch and `test_blowout.py`: `probability(0)` is 0.283 ± 0.001; `probability(-10)` is 0.404 ± 0.001; `risk('nba', -9.5)['blowout_high']` is false and at −10 is true; non-NBA leagues return `blowout_prob None`; the result is symmetric in the sign of the spread.

### 6.6 XB-02 — tail calibrator family check

**Defect.** `calibrate_over` applies whatever coefficients are in `data/engine/tail_calibrator.json`. CLA-011 found they were fitted for the availability model families while the served families are `v3_glm_empirical` and `v3_glm`. The function has no way to notice.

**Proposed diff** (`engine/tail_runtime.py`).

```diff
@@ :37
-def calibrate_over(league, market, p_over, p_market_over=None):
-    allc = (_load('tail_calibrator.json') or {}).get('markets', {})
+def calibrate_over(league, market, p_over, p_market_over=None, model_family=None):
+    doc = _load('tail_calibrator.json') or {}
+    allc = doc.get('markets', {})
     cal = allc.get(f'{league}|{market.removeprefix("PROP:")}')
+    fitted = (cal or {}).get('model_family') or (doc.get('model_family') or {}).get(league)
+    tag = '' if model_family is None or fitted == model_family else (
+        ':family-unrecorded' if fitted is None else f':family-mismatch:{fitted}')
@@ :49-50
-        return _expit(a * _logit(p_over) + b * _logit(p_market_over) + c), 'market_blend'
-    if cal.get('book_strike'): return _bs(cal['book_strike']['coef'], p_over), 'book_strike'
+        return _expit(a * _logit(p_over) + b * _logit(p_market_over) + c), 'market_blend' + tag
+    if cal.get('book_strike'): return _bs(cal['book_strike']['coef'], p_over), 'book_strike' + tag
```

The returned number does not change, on purpose. Which of the four options calibrates best for the served family (the mismatched fit, the raw value, the conservative proxy at `:41-46`, or a refit) is not known; XB-F06 measures it. The patch only makes the mismatch visible. Callers (`alt50.py`, `top_lists.py`) pass `model_family` and treat a tagged label as uncertified, which under §6.4 means no model credit. The fitter must also write `model_family` and the model artifact hash into the JSON.

**Freebuff brief XB-F06.**

```
## Objective / Hypothesis
Which tail calibration is right for the served NBA model family?
## Data & Fixed Split
Stored predictions from the served families with outcomes. F1 and F2 as in XB-F05.
Any refit uses train folds only.
## Concrete Research Plan
Arms: served (mismatched) calibrator; raw; conservative proxy; refit on the served
family. Per market: reliability in the 0.80-0.90, 0.90-0.95 and 0.95-1.00 claimed
bins, log loss, and hit minus market.
## Pass/Fail Gate
CLA-011 gate G3: an arm is acceptable if the claimed-minus-realised gap is at most
2 pp in every bin with n >= 500. DEPLOYABLE FIX for the best acceptable arm.
If none is acceptable, the tail stays uncertified and priced at the market.
```

**OpenCode spec XB-O06.** Deliver the patch and tests: with `model_family=None` every existing call returns the identical tuple; a matching family returns the plain label; a different family returns the same number with the mismatch tag; an unrecorded family is tagged as such.

### 6.7 XB-33 — RFQ accept-path safety and quote tape

I did not read the accept path in `scripts/place_combo.py` first-hand, so this package is a spec with invariants, not a line diff. The constants I did verify: `MAX_QUOTE_AGE_S = 90.0` (`:99`), absolute fill-to-fair floor 0.60 (`:100`), default floor 0.85 (gate `:119`).

**Invariants the accept path must hold** (from CLA-020 T3 and T3b; the dollar cap is mine).

1. One accept per ticket. A second accept is impossible while the first is in an unknown state.
2. After any accept, including one that timed out or returned an error, read fills before doing anything else.
3. Filled cost for a ticket never exceeds its dollar stake. On Dec 10 a duplicate fill cost $9.94 against a $5.00 stake (CLA-020).
4. No identical re-RFQ. At most two re-RFQs, each with a changed leg set.
5. Every placement goes through `scripts/place_combo.py`; the close-placement bypass CLA-020 names is closed.

**Tape `rfq_tape.v1`** (append-only JSONL, one row per RFQ event). Fields: timestamps for request, quote, decision and fill; ticket and RFQ ids; per-leg ticker, side, ask, bid and snapshot age; posted multiple from the leg asks; quoted multiple; `phi = M_fill / M_posted`; quote age at decision; decision; fill result; cost in dollars; minutes to the first game start.

**Not changed by this package.** CLA-020 proposes a floor of 0.90, a 15-second quote age and an 8-second accept deadline. On its own figures a 0.90 floor passes 4 of 10 ladders on Dec 26 and 25 of 123 earlier fills. That would stop most placement, so it is an owner decision, taken after the tape exists.

**Freebuff brief XB-F07.**

```
## Objective / Hypothesis
What determines phi, and can tickets be built to clear a higher floor without
dropping legs after the fact?
## Data & Fixed Split
rfq_tape.v1 once it holds at least 300 RFQs over at least 10 dates. Until then the
existing fill records CLA-020 used (123 fills Dec 1-16, 10 ladders Dec 26).
## Concrete Research Plan
1. Distribution of phi by leg count, sport mix, share of Protected legs, minutes to start.
2. Regression of log phi on leg-level terms; refit the drag coefficients CLA-020 says
   are off by about 2.7x.
3. Decay of phi with quote age, in 5-second bins.
4. Counterfactual: share of tickets passing at floors 0.85, 0.875, 0.90.
## Pass/Fail Gate
DEPLOYABLE FIX for the drag refit if out-of-sample error in predicted phi falls by
at least 25% on held-out dates. Floor and timing changes are reported as a table for
the owner, not gated here.
```

**OpenCode spec XB-O07.** Deliver a tape writer module, a state machine for the accept path as a standalone class with a fake exchange client, and tests for invariants 1–4 including: accept times out then the fill appears; accept errors and no fill appears; two quotes arrive for one RFQ; the process restarts between accept and fill read.

### 6.8 XB-19 — Dabble selector, EV and payout law

**Proposed diff** (`engine/dabble_less_slips.py`, shadow columns only).

```diff
@@ :132
         m=r.get('market_nv') if r.get('market_nv') is not None else r.get('fair_prob')
+        # CLA-019 gates, shadow: tags are recorded, nothing is excluded yet
+        gap_pp=None if m is None else round(100*(p-m),1)
+        tags=[]
+        if m is None or not .02<m<.98: tags.append('NO_MARKET_REF')
+        elif abs(gap_pp)>=15: tags.append('GAP15_BLOCK')
+        elif abs(gap_pp)>=10: tags.append('GAP10_WATCH')
+        p_sel=None if 'NO_MARKET_REF' in tags else m
@@ :138
-        out.append(dict(r,player=r['player'],...,calibrated=cal,model_raw=p,
+        out.append(dict(r,player=r['player'],...,calibrated=cal,p_sel=p_sel,gap_pp=gap_pp,gate_tags=tags,model_raw=p,
```

In `slips()` (`:166-167`) the loop builds a slip for every size in the payout table. Add `DABBLE_LEGS = 16`, tag each slip `deliverable = (n == DABBLE_LEGS)`, and have the publisher show only deliverable slips. If fewer than 16 legs are eligible, emit a `POOL_SHORT` alert; do not emit a shorter slip.

**Assumption to confirm.** That `market_nv` / `fair_prob` is the probability of the selected side (the under). The call at `:133-134` passes it with `side='under'`, which suggests so. I did not trace it to its source.

**Exact EV for a Hedge slip** (new module; replaces the product-of-tags estimator that CLA-019 found wrong by 25× to 457×).

```python
TIERS = {0: 10000, 1: 250, 2: 20, 3: 8, 4: 3, 5: 1, 6: 0.5}    # CLA-019, per 10,000x top prize

def miss_pmf(ps):
    pmf = [1.0]
    for p in ps:
        nxt = [0.0] * (len(pmf) + 1)
        for k, v in enumerate(pmf):
            nxt[k] += v * p; nxt[k + 1] += v * (1 - p)
        pmf = nxt
    return pmf

def hedge_ev(ps, m_app, tiers=TIERS):
    """Expected return per $1 staked. m_app is the top multiple the app shows."""
    pmf = miss_pmf(ps)
    return sum(pmf[k] * mult * m_app / 10000.0 for k, mult in tiers.items() if k < len(pmf))
```

The tier table and its linear scaling with the app multiple are CLA-019's reading and need the two app readings it asks for (tickets T01 and T02) before the number is trusted. Its fitted payout law, `μ(d) = (d/1.875)^1.113`, rests on four points and belongs in a shadow column only.

**Rule handling.** CLA-019's entry test returns "no slip" when EV is below 1.00. The owner has said the 16-leg Dabble slips continue. So the EV figure is printed on the slip as information, and a blocked leg is always swapped for the next candidate. The stake is in dollars: 0.06% of a $557.99 balance is <redacted>, below the $1.00 minimum, so the stake is $1.00 [mine].

**Freebuff brief XB-F08** (CLA-019 Test A, prospective).

```
## Objective / Hypothesis
With p_sel = market price, do selected Dabble legs hit at the market rate?
## Data & Fixed Split
Prospective from Dec 27: every leg on a published 16-leg slip, one row per leg,
with q (no-vig market probability of the selected side) frozen at publication.
## Concrete Research Plan
1. Shortfall S = mean(q - win) over selected legs; clustered by event and date.
2. Same for legs tagged GAP15_BLOCK and GAP10_WATCH, kept apart.
3. hedge_ev at publication against realised return per $1, by slip.
## Pass/Fail Gate
PASS (keep p_sel = q) if the one-sided 95% upper bound on S is below 5 pp, with at
least 600 legs, 100 events and 10 dates. Block GAP15 legs (swap, never shorten) if
their shortfall exceeds that of untagged legs with a lower bound above 0.
INCONCLUSIVE below those counts.
```

The sign convention for S is my reading of CLA-019 Test A; check it against that report's §5 before the job is queued.

**OpenCode spec XB-O08.** Deliver the patch, `hedge_ev.py` and tests: tags fire at exactly 10 and 15 pp in both directions; a row with no market reference gets `p_sel None` and is still emitted in shadow; `miss_pmf` sums to 1 and equals the binomial for equal probabilities; `hedge_ev` at sixteen legs of 0.631 and the app multiple from T01 matches a hand value recorded in the test; `slips()` marks only 16-leg slips deliverable.

---

## 7. Conflicts between reports

| # | Conflict | Positions | Resolution used here |
|---:|---|---|---|
| 1 | How much the model may move a leg above the market | CLA-002 +5 pp; CLA-007 half the gap, at most 3 or 5 pp; CLA-019 zero now, 4 pp later; CLA-016 a certified cap; CLA-037 the minimum of three numbers | One function (§6.4) with zero upward credit until a cell is certified. XB-F04 picks the values |
| 2 | Protected Picks premium, exit rate and routing | CLA-037: +1.70c at the ask on 506 pairs over 4 dates; exit rate 1.173% measured on 60,000 markets; routes some legs to standard. CLA-038: +3.19c on 214 NBA pairs from one snapshot; says no exit rate has been measured; always Protected | Routing follows CLA-038, because it is the owner's rule. Premium and exit rate follow CLA-037, which has more pairs and dates. CLA-038 was written without CLA-037. Pair logging (XB-17) settles it |
| 3 | NBA blowout | CLA-021 A1 raises the SD, which raises every blowout probability. CLA-021 A2 finds the flag built on that probability has no benefit | Ship the SD with the threshold moved to 0.40 so the flagged set does not grow (§6.5). Audit the flag in XB-F05 |
| 4 | The `model ≥ ask` gate | CLA-007: legs with the model up to 4 pp below the ask hit best. CLA-015: the gate's measured effect is about −1.1 pp. The gate's own directive allows no exceptions | Neither figure is an out-of-sample test. Keep the gate; it matches the owner's 90%-on-both bar. Log its effect nightly (XB-36) |
| 5 | Value of goalie information | CLA-013: a goalie swap moves a prop about 0.5–1 pp; de-prioritise. CLA-010: goalie skill needs about 1,500 shots to resolve | Different markets, same direction: low priority as a feature. The shipped late-news goalie gate stays |
| 6 | NCAAB variance effect | CLA-006 quotes about 6%; CLA-010 and CLA-025 show that is per shot, about half at game level | Use CLA-025 |
| 7 | Feed-feature baseline | CLA-006 baseline A1; CLA-010 replaces it with A1′ | Use A1′ |
| 8 | Football hook band against the Lock band | CLA-002 and CLA-012: hook value sits at p 0.78–0.86, never above 0.88. CLA-007: Lock legs need an ask of 0.90–0.96. CLA-029: use hooks at 3 and 7 as a tie-break only | Hook-rule spread legs are Value-class legs. They do not enter Lock tickets |
| 9 | NBA foul model | CLA-021 measured a 1.38% starter foul-out rate and under-dispersed fouls. CLA-022 assumed 3.0% and a negative binomial | Use CLA-021 |
| 10 | Fill-to-fair level | CLA-017 uses 0.640 from Dec 1–16. CLA-020 measures a median of 0.877 | Read it from the tape (§6.7). Until then use 0.877 with its date range stated |
| 11 | Who promotes a change | CLA-016: enable automatically after 24 hours with no veto. CLA-015, 017, 029: owner approval. Standing order 1: never ask the owner to approve | Pre-registered numeric gates decide and the Chief of Staff signs. The owner is told, not asked. Nothing touching the four rules in §8 is ever enabled automatically |
| 12 | Legs per game | CLA-002 at most 2; CLA-014 one per MLB game; `alt_ladder.py` `PER_GAME = 2`. The owner's rule sets no per-game cap | Price same-game dependence in the joint (XB-16). Caps are warnings. The `alt_ladder` limit exists because its `joint` raises above two legs; that is a modelling limit to lift, not a policy |
| 13 | Slate date | The NBA loader slices a UTC date (`features.py:65`). The research guardrails join on ET slate date | ET in every evaluation. Check late West-coast games in XB-F03 |
| 14 | How a did-not-play leg settles | CLA-002 counts it as a loss. CLA-003 leaves loss, void or scalar open. CLA-037 and 038 describe the Protected scalar | Settlement class per ticker. Protected YES settles on the scalar; simulate it that way |
| 15 | Odds API credits | Requests across CLA-006, 008, 014, 025, 026, 029, 030 total about 3.94M, or 4.66M with one month of the 60-second pilot, against about 4.6–4.8M remaining [mine] | One allocation table before Phase 3. Harvester changes A and B first (they save 19–26%). No report gets its full request |
| 16 | Fatigue | CLA-023: a ranking penalty of 0.9857 per leg and no trading rule. The Dabble pool hard-excludes every back-to-back leg (`dabble_less_slips.py:124`) | A 1.28 pp effect does not justify a hard exclusion unless the excluded leg is worse than the 16th-best alternative. Test the swap from exclusion to penalty in XB-F05 |
| 17 | What to research next | CLA-016: hold sport-research briefs until the conveyor exists. The queue keeps issuing them | Expiring captures (XB-34) proceed. Other sport briefs wait for XB-37 and XB-11 |
| 18 | December as evidence | CLA-009: NBA `model_p` since about Dec 2 is suspect. CLA-007, 015, 016, 019, 037 fit or measure on December | No fit before XB-F03. Market anchoring does not depend on the fit |
| 19 | When NHL broke | CLA-013: the Dec 1 offload. The daily audit: Dec 9 | CLA-013 names the offload batch. XB-F03 will show the date in the size of the replay difference |
| 20 | Cash-out value | CLA-005 would sell 75% at a $362 offer. CLA-001 finds the floor at $30.63 against a $375.71 quote and says no-go | Moot under the no-cash-out rule. Paper only |

Supersessions, not conflicts: CLA-024 replaces CLA-011 §5.3 Module C; CLA-027 replaces the κ fit in CLA-010. A dependency gap: CLA-007 and CLA-037 both call a joint-probability engine (`parlay_lab/cx`) that CLA-002 specified and nobody has built. A stale claim: CLA-004 treats the FBQ-702 sign fix as sufficient; CLA-028 shows it is not.

---

## 8. Check against Blaine's four rules

### 8.1 Protected Picks always on

Source of the rule: `scripts/place_combo.py:1092` (`PROTECTED_PICKS_YES_DEFAULT = True`), `BLAINE_STANDING_ORDERS.md:467` and `:515`.

| Report | What it proposes | Verdict | Compliant form |
|---|---|---|---|
| CLA-037 Module D | "Else route to standard"; "Always standard when PROT spread > 5c or twin snapshot > 15 min old" | **Violates the rule if wired.** The report itself keeps the default on and the router in shadow | Keep the router as a shadow column. A leg that fails its test is replaced by another Protected leg |
| CLA-038 R2, S3 | Always the Protected ticker; a trap leg is replaced, never un-protected | Compliant. This is the reference design | — |
| Registry scope (`registry.py:136-138`) | Only `kalshi_gt_integer_binary` settlement is supported | Not a violation, but it makes Protected legs uncertifiable [mine] | Add a Protected settlement class before any certificate is issued |
| CLA-002 | Did-not-play counted as a loss in the simulator | Understates Protected legs | Scalar settlement for Protected YES |
| CLA-015 H-001 | Tests NBA prop YES, Protected reported apart (regular YES +1.1 pp, Protected YES −1.2 pp against ask) | Research only; it does not recommend a ban | If YES legs are ever reduced, the remaining YES legs stay Protected |
| CLA-017, CLA-027 | Crosswalk excludes Protected series; scores them separately | Coverage gaps, not violations | Include the Protected series in the crosswalk |
| CLA-020 | No analysis of Protected legs in RFQ pricing | Gap | Tape records the share of Protected legs (§6.7) |

NO legs and series with no Protected twin (NHL, game lines) keep the standard ticker in the shipped code. That is how the rule is implemented today, not an exception introduced here.

### 8.2 Dabble slips always 16 legs

Source: `BLAINE_STANDING_ORDERS.md:333` ("I'll still do 16 leg dabbles though"), `:62`, `:96`.

| Report | What it proposes | Verdict | Compliant form |
|---|---|---|---|
| CLA-019 | Enter only if EV ≥ 1.00, else no slip | **Conflicts if it suppresses a slip** | EV printed as information; the slip is still built (§6.8) |
| CLA-007 | Variable ticket length; pruner may drop a leg; "No ticket is valid output" | Kalshi only as written. **Conflicts if ported to Dabble** | On Dabble the pruner swaps; it never drops |
| CLA-009 | 2–3 leg combos | Kalshi only. Not for Dabble | — |
| CLA-002 | 10, 15 and 20-pick ladders; per-game and per-family caps | Kalshi ladders. The only 16-leg evidence is one line (top-p hit 0.594 at 16 legs) | Caps become swap rules on Dabble |
| CLA-014, 025, 027, 028, 029 | Vetoes and bans that remove legs with no refill | **Conflict if applied to a Dabble pool that then falls below 16** | Veto means replace. Emit `POOL_SHORT` if the pool cannot fill 16 |
| Code (`dabble_less_slips.py:166-167`) | Builds slips for every table size | Not a violation, but other sizes can be published [mine] | `deliverable` tag on 16 only (§6.8) |
| CLA-021 A1 | SD fix that widens the blowout exclusion | Shrinks the pool as a side effect [mine] | Threshold to 0.40 (§6.5) |

### 8.3 No early cash-out

Source: `BLAINE_STANDING_ORDERS.md:512` ("never cash out big-upside tickets early"); the live switch is locked off. The history is mixed: on Dec 25 the owner cashed three tickets by hand for +$530.79 on $18.92, and an earlier directive (`:491-496`) asked for an automated engine. The brief for this report states the rule without qualification, so the strict reading is applied.

| Report | What it proposes | Verdict |
|---|---|---|
| CLA-001 | Fixes C1, C2, C3, H1–H7 as the path to enabling the engine; partial Kelly sale | Blocked. Use C3 (kill switch read once at startup) and C1 only to make the lock harder to defeat |
| CLA-005 | OV-1 policy selling up to 100%; one-tap confirmation | Blocked. It treats the owner's requirement as a preference |
| CLA-037 §7 | Sell when the offer exceeds Π(p_true/p_market); checkpoint rule V6 | Blocked |
| CLA-021 §7.9 | Live checkpoint calculator as its flagship, feeding the sell decision | Blocked as a sell input. The pregame SD fix is unaffected |
| CLA-004 rank 14 | Stoppage flag for the cash-out engine | Shadow only, as it says |
| CLA-002, CLA-006 | Name the cash-out engine as a consumer; fee fixtures | Remove that consumer |
| CLA-013 L369 | "Any hold or exit decision is the owner's" | Consistent with the rule |

Two consequences. Any Freebuff job with a sell arm is paper-only and reported apart from the hold result (§6.0). And designs whose value depends on selling have none under the rule: staggering legs in time to create sell points, for example, adds no expected value if the ticket is always held.

### 8.4 Dollar stakes

Source: `BLAINE_STANDING_ORDERS.md:260` ("Plain dollars, never units"), `:32` ($1 minimum), `:489` ($5.00 per ticket).

| Report | What it says | Verdict | In dollars |
|---|---|---|---|
| CLA-009 L212 | Quarter-Kelly `f = 0.25·(p_lo − c)/(1 − c)`, capped at $5 per slip | **Violates the form** | State the stake directly: $1.00 to $5.00 |
| CLA-037 | "≤ quarter-Kelly"; "0.217% of bankroll, $1.26 on $581.87" | Mixed: gives dollars, derives them from a fraction | $1.00 or $5.00 |
| CLA-019 | 0.06% of bankroll | **Violates the form.** It is $0.33, under the minimum | $1.00 |
| CLA-025 G6 | "paper → minimum stake → fractional Kelly" | Last step violates | Stop at a stated dollar stake |
| CLA-001, CLA-005 | Kelly-sized partial sale | Blocked by 8.3 as well | — |
| CLA-002 | `size_portfolio` joint Kelly "if sizing is ever opened" | Conditional; do not build | — |
| Blueprint layer 6 | Fractional Kelly wording | Design document, not an order | Layer 6 output is a dollar amount |

Every stake in this report is in dollars: $5.00 per Kalshi ticket and $1.00 per Dabble slip, as the standing orders set them. This report proposes no stake change.

---

## 9. Order of work

**Now (no dependency, each under a day).**
1. XB-37 runner parity. Until it lands, architect reports keep arriving unexecuted.
2. XB-12 family cap, defaults off, then shadow.
3. XB-08 three joints on the ticket card.
4. XB-01 guards in `warn` mode, and start the Drive restore.
5. XB-34 captures with a date: NFL Weeks 17–18 before the first game on Dec 31; bowl availability log; daily paid-feed snapshots (XB-32), which cannot be back-filled.
6. XB-31 harvester changes A and B before Phase 3 spends credits.

**Within 7 days.** XB-F03 replay once the restore finishes. XB-02, XB-03, XB-04, XB-10 (small, independent). XB-21 with XB-F05. XB-33 tape and accept-path tests. XB-19 shadow columns and the two app readings.

**Within 14 days.** XB-F04 on replayed probabilities; then the anchor moves from shadow to default. XB-11 evaluator integrity and the FBQ-702 re-run. XB-18 football pmf on paper. XB-17 pair logging.

**Within 30 days.** XB-09 issuer design (needs the CLA-034 work that has not run). XB-13 ticket classes. XB-36 counterfactual engine. XB-16 joint engine. XB-29 MLB capture readiness ahead of the 2027 season.

**The one ordering constraint that matters:** XB-01 → XB-F03 → any fitted shrink or certificate. Reversing it fits a correction to broken inputs and then loses it when the inputs are repaired.

---

## 10. What was not verified

- **Nothing was computed by machine.** Python, DuckDB and `jq` were denied in this run. Every figure marked [mine] is hand arithmetic. `CLA-065_scripts/q01_survival_checks.py` recomputes them and has not been run.
- **No diff was applied or tested.** Each is anchored to lines I read at HEAD `094f9298f`. Where I did not read the surrounding code (end of `load_games`, the RFQ accept path, the offload script, the calibrator fitter) the package says so.
- **Most source numbers are second-hand.** I read seven reports' key sections myself. The other 25 reached me as extractions with line references, spot-checked only through the nine cross-checks in §3. A wrong figure in an extraction would pass into §4 unnoticed.
- **Evidence grades are my judgement.** In particular the E4 for XB-01 rests on CLA-013's file-level account for NHL and on my own check of the NBA loader and scoreboard folder; the size of the NBA effect is unmeasured.
- **Impact scores are ordinal.** No change in §4 has a measured effect on ticket survival from a placed-ticket experiment. The ticket column is arithmetic on leg-level figures and assumes independence.
- **CLA-032 to 036 are absent,** including the certificate-issuer and bankroll briefs that other reports depend on. CLA-016 changed during the run. A report numbered 040 appeared during the run and was not read.
- **Whether the two fixes listed as shipped in §2 were followed through** (FBQ-702 re-run, retraction) was not checked.

---

## Appendix A. Per-report ledger

"Run" says whether the report computed anything new on data: yes, part, audit (read code or artifacts), or no.

| ID | Subject | Run | Headline | Register |
|---|---|---|---|---|
| 001 | Cash-out engine audit | audit | No-go; floor $30.63 against a $375.71 quote | XB-39 |
| 002 | Correlation and copula spec | no | Calibration first; 1 pp overstatement costs a 25-pick 24.4% | XB-16, 07 |
| 003 | Injury, ramp and regime spec | no | Star return −4.56 min; parser maps 210 players to 21 names | XB-04, 05, 24 |
| 004 | Research-queue audit | part | No new edge; label gate and sign fix (both since shipped) | XB-11, 15 |
| 005 | Cash-out redesign | part | Dec 25 replay: by hand $549.71, policy $271.70–$340.17, hold $0 | XB-39 |
| 006 | Dispersion and paid feeds | no | Price-only kill test; hit minus ask −0.8 to −1.0 pp on 31,249 legs | XB-05, 32, 35 |
| 007 | Lock-first ticket design | part | Trap band 79.9% against model 86.3%; family cap; safer rung 91.5% | XB-07, 12, 13, 14 |
| 008 | Odds API harvest | no | Name books, reuse snapshots; 4.79M credits left | XB-31 |
| 009 | NBA NO-leg failure | no | Do not flip to YES; history truncated, 0 of 1,430 rows with n ≥ 40 | XB-01, 03, 07 |
| 010 | Feed features | no | No feed feature reaches 5% of SD; capture daily | XB-32 |
| 011 | NBA tail and availability | no | Calibrator fitted for a different model family | XB-02, 23 |
| 012 | Football margins and roles | part | Integer-margin pmf beats normal in 15 of 16 seasons | XB-18, 03, 27 |
| 013 | NHL serving | audit | 966 of 982 rows on fallback after the Dec 1 offload | XB-01, 25 |
| 014 | MLB blueprint | no | Restore data; hook hazard first; 48.3% of starts end at 12, 15 or 18 outs | XB-29 |
| 015 | Counterfactual loop | no | Qualified legs −10.3 pp against model, n = 4,217 | XB-36, 10 |
| 016 | Four-engine orchestration | audit | Claims 0.80–0.95 all hit about 0.89; registry cannot certify | XB-08, 09, 37, 38 |
| 017 | Sharp wallets | no | Do not wire; 5 wallets hold 54.3% of positions | XB-34 |
| 018 | Interview text | no | No edge; needs 3,140 affected player-games | XB-34 |
| 019 | Dabble | no | Gap ≥ 15 pp legs hit 45.8%; estimator wrong 25×–457× | XB-19, 10 |
| 020 | RFQ execution | no | Median fill-to-fair 0.877; duplicate fill on Dec 10 | XB-33 |
| 021 | NBA blowout and fouls | yes | SD 13.71; ΔBrier −0.00343 [−0.00612, −0.00051] | XB-21 |
| 022 | Referees | no | No crew alpha; fix league free-throw drift | XB-30 |
| 023 | Fatigue | no | Bust gap +1.28 pp; ranking penalty only | XB-20 |
| 024 | Minutes allocator | no | Passes at most 5.4 of 30 vacated minutes | XB-22 |
| 025 | NCAAB variance | no | Haircut or veto only; 0.95 claimed is 0.941 | XB-26 |
| 026 | NFL weather | no | Wire nothing; fix inputs; 0 graded tickets | XB-06, 27 |
| 027 | NFL coverage shells | no | 72.8% of excess misses from a stale cache | XB-01, 27 |
| 028 | NFL rest and incentives | no | Wire nothing; FBQ-702 still leaks | XB-11, 27, 34 |
| 029 | NCAAF bowls | part | Veto report only; k = 10 margin over-priced | XB-28 |
| 030 | NHL game model | no | Restore play-by-play; empty-net goals in 33.3% of games | XB-01, 25 |
| 031 | MLB pitcher hook | no | FBQ-529 is not a valid negative; hook model first | XB-29 |
| 037 | Protected Picks boosters | part | Protected YES at 0.90–0.99 hit 88.4% | XB-17 |

## Appendix B. Helper script

`research/claude_architect/reports/CLA-065_scripts/q01_survival_checks.py` — standard library only, reads no files. It prints the §3 tables, the nine cross-checks, the Wilson bound in §6.4, the blowout values in §6.5 and the `three_joints` test value. **It has not been executed.** Run with `python3 -I q01_survival_checks.py`; any line ending `MISMATCH` contradicts this report.

