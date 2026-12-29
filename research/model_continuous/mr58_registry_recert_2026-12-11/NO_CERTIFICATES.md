# MR-58 — NO_CERTIFICATES (BUG-039 follow-up), Fri Dec 11 2026 ~2:45 PM PT, Model Researcher
Decision: **no segment qualifies; nothing published; gate left fail-closed; certified Props 50 / All 100 stay empty.**
Prereg a1e55a1fd (committed before scoring). Scripts: score.py (results_fresh3p0h.json primary, results_fresh1p0h.json sensitivity), reader_dryrun.py.

## Counterarguments first
- 8-10 nights of forward data is thin; a real small edge (~1-2pp) cannot reach CI-lower > 0 at n≈100. "No qualifying segment" ≠ "no edge exists".
- The criteria are the fallback set from Grok Bot; no documented certificate metric exists in the repo, so a stricter/looser board could differ.
- Even a qualifying segment could NOT be published: the reader has no acceptance path (below). That is a design fact, not a data result.

## How certification works (actual code)
- `research/calibration_registry/current.json` -> `versions/honest-selected-20261105-v3/snapshot.json` (sha256-pinned, schema selected_probability_registry_v2), `activation.json` enabled.
- `registry.annotate()` (registry.py, unchanged since 0b54e9545 Nov 5): rejects if `now` not in [evaluation_start, valid_until) (v3: Nov 6-7 UTC);
  rejects if `operational_certificates` is non-empty (`unauthorized_certificate_in_zero_certificate_release`); per-row needs 8 scope fields,
  Kalshi ticker + receipt + rules hash, quote ≤15 min, availability receipt ≤15 min, projection ≤ capture ≤ now < start; and it **always** appends
  `no_operational_certificate_for_exact_selected_policy_scope`. `real_ticket_eligible` is never set True anywhere. No issuer/tool/metric exists
  (snapshot: promotion "Not implemented or authorized"). Built by Codex mission honest_finish_20261105_1115 as a deliberate zero-certificate release.
- Dry run (reader_dryrun.json), fully scoped synthetic row: A live v3 -> rejected (expired + no-cert); B in-memory fresh 7-day window -> rejected
  (no-cert); C fresh window + a certificate entry -> rejected (unauthorized certificate + no-cert). So extending valid_until would change nothing:
  expiry is just the first-listed reason. Same as MR-44 (Dec 9).

## Scores (selected legs = floor min(cal,ask)≥.80, ask≥.825, cal ≥ ask+fee; quote ≤3h pre-tip, spread ≤.10; games Dec 1-10; r = y − ask − 0.07·ask·(1−ask); 2000-draw bootstrap)
| segment (eligible: n≥100, ≥30 games, ≥5 dates) | n | games | dates | hit | ask | mean cal | r | r CI game | r CI date | hit−cal CI | Holm p |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---|---:|
| ncaab total YES .85-.90 | 142 | 131 | 9 | .768 | .867 | .907 | −.108 | [−.188, −.036] | [−.183, −.032] | [−.213, −.064] | 1.0 |
| ncaab spread NO .95+ | 139 | 129 | 8 | .950 | .962 | .973 | −.015 | [−.055, +.020] | [−.046, +.027] | [−.061, +.012] | 1.0 |
| ncaab total YES .90-.95 | 117 | 83 | 9 | .872 | .917 | .956 | −.051 | [−.124, +.015] | [−.104, +.004] | [−.155, −.020] | 1.0 |
All three fail every criterion (point returns negative). Below minimum n (cannot certify): nhl points NO .85-.90 99/46 r −.051; ncaab spread NO .90-.95 94/90
r +.029 [−.015, +.063]; ncaab spread NO .85-.90 78 r +.018; ncaab total NO .85-.90 51 r +.025, .90-.95 48 r +.025.
Pooled selected 1,127 legs / 359 games: hit .886 vs ask .899, r −.019 [−.044, +.005] (date [−.046, +.022]); served cal .929 overconfident, hit−cal [−.067, −.020].
By sport: ncaab 856 r −.022 [−.052, +.004]; nhl 207 r −.026 [−.095, +.029]; nba only 64 legs (alt-ladder cal is ask-anchored w=.13, so few clear ask+fee): r +.055 [−.015, +.118].
All floor legs, no selection (5,823 / 432 games): hit .908 vs ask .912, r −.0093 [−.0189, −.0004]; Brier cal − ask +.0009 [+.0002, +.0016] (ask better).
1h freshness: same 3 eligible, none certify; ncaab spread NO .90-.95 (75 legs, below min n) r +.045 [+.004, +.073] game / [+.001, +.074] date — post-hoc lead only.

## Cheapest path to a qualifying segment (low confidence any of these is real)
1. **CBB alt-spread NO .90-.95 (and .85-.90)** forward: positive in both cuts; needs n≥100/30 games, ~3-5 more CBB nights at current volume. Prereg it now as a single-segment test (no Holm dilution), scored Dec 12+ only.
2. NBA rebounds YES .85-.90 (all floor legs, not edge-selected): 112 legs/38 games, r +.047 game CI [+.005, +.088], date CI [−.014, +.090]; one of ~25 secondary looks, so likely noise; forward-only.
3. Fix the obvious loser before anything: ncaab total YES (overs) .85-.95 served cal is 4-14pp overconfident; exclude CBB overs from any list now.
4. Even with a qualifying segment, filling the lists needs a NEW audited reader release with an issuance path and builders that emit receipts/scope fields
   (owner/Grok Bot decision; I did not write it). Do not edit valid_until or the certificate list of v3 — the reader would still reject.
Confidence: high that nothing can be certified under the current reader; high that no segment meets the prereg on Dec 1-10 data; moderate that served
CBB cal_p is overconfident on selected legs; low on any positive segment.
