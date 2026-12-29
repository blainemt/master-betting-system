# MR-44 REPORT — why the daily lists are empty, can the registry be recertified, and IDEA-299 (cal_blend_v1)
Wed Dec 9 2026, ~11:30 AM PT. Paper only. No gate code, dates, thresholds, pointer, activation or certificates were changed.
PREREG committed first (5e0ec36e9). The gate probe is outcome-blind and was run just before the prereg commit (disclosed).

## Counterarguments first
- "Certify v3 or a successor" is impossible through any sanctioned path, so this round cannot fill the lists. Anything that does
  fill them requires new gate code (a separately audited release/protocol), which is not mine to write under the no-weakening rule.
- The market-veto score below reuses the MR-42 leg set (already looked at), so it is not prospective. It cannot certify anything.
- The cal_blend_v1 off-switch was a strict every-night gate; the failures are tiny. A reasonable person could call the gate too strict.

## Part 1 — what an "operational certificate" requires
- Designed by Codex mission `research/overnight_nov3/queue/honest_finish_20261105_1115` (`recovery/publish.py`, 56 checks), commit 0b54e9545,
  Nov 5 12:43 PM PT. Authority named: "calibaudit_round_4 independent board; zero operational promotions".
- **There is no issuing script and no metric/threshold.** `snapshot.json`: `promotion: "Not implemented or authorized by this zero-certificate
  integration"`, `operational_certificates: []`, `training_calibration_cells: []`. Expiry policy: rows admitted only if
  `evaluation_start <= now < valid_until` (v3: Nov 6 00:00Z – Nov 7 00:00Z), training/publication strictly before evaluation.
- `registry.py` `annotate()` **unconditionally** appends `no_operational_certificate_for_exact_selected_policy_scope` (line 173) and never sets
  `real_ticket_eligible=True`; a non-empty certificate list adds `unauthorized_certificate_in_zero_certificate_release` (line 168-171).
  So no release, data or score can pass this code. Listed missing evidence: matched prospective builder-selected policy, independent offer receipts,
  model artifact identity, joint ticket validation, execution price/fee receipt, CLV and a paired later-window win.
- Per row it also needs 8 scope fields, native Kalshi ticker + receipt + rules hash, quote ≤15 min old, projection ≤ capture ≤ now < start,
  confirmed availability receipt ≤15 min old. Builders populate none of these.

## Dry run (`probe_gate_dec09.py` → `probe_gate_dec09.json`, master.db mode=ro, no freeze)
Dec 9 NHL all100: 261 considered → 30 reach the gate → **0 accepted** under (A) live v3, (B) v3 clone with a window covering now,
(C) B plus a certificate entry. Each row carries 17-18 reasons (B: 17, expiry gone, 16 row-level + no-certificate). All other list/sport
combos have 0 candidates before the gate (app outage, no Dabble quotes/pregame picks). (D) a synthetic row with every field filled, fresh window:
still rejected (`no_operational_certificate...`). Same finding as the Nov 10 probe (3cfb31a56) and rounds 16/17 (high confidence).
**Nothing certified. Dry-build list counts: 0 rows in every list.**

## (b) Replacement candidate MKT-VETO-1 (spec + in-sample score)
Rate a leg at its side ask; model may only veto (drop if model_p < ask − 0.03; V5: − 0.05). `score_veto.py` → `veto_results.json`,
10,932 graded legs with model_p and ask, 608 games, 2000 game-clustered draws, seed 20261203.
| set | n | hit − ask | fee-adj return | Brier model − ask | V3 vetoed − kept hit−ask | V5 vetoed − kept |
|---|---:|---|---|---|---|---|
| all (primary) | 10,932 | −0.78pp [−1.77, +0.26] | −1.62% [−2.61, −0.58] | +.0053 [+.0027, +.0078] | +0.20pp [−1.90, +2.42], p=.57 | −0.48pp [−2.76, +1.80], p=.36 |
| ask ≥ .80 | 7,761 | −0.84pp [−1.81, +0.06] | −1.45% | +.0023 [−.0007, +.0045] | −0.76pp [−2.88, +1.30] | −1.25pp [−3.58, +1.05], p=.13 |
| ask ≥ .825 | 6,947 | −0.73pp [−1.70, +0.19] | −1.28% | +.0022 [−.0013, +.0047] | −0.96pp | −1.68pp [−4.14, +0.79], p=.09 |
- Ask is better calibrated than model_p (Brier gap CI excludes 0 overall; high confidence). Ask is close to calibrated but fee-adjusted return at
  the ask is negative (CI excludes 0): a list rated by price has no edge by construction.
- The veto fails its prereg (Holm, both CIs cover 0). Direction at ask ≥ .80 favours the veto (low confidence it is real) → forward prereg only.
- It would still be rejected by the registry (no acceptance path, missing row receipts). **Not certified; lists stay empty.**

## Recommendation (needs an owner decision; I changed nothing)
1. Keep the fail-closed gate. Filling lists requires a new audited release + issuance protocol (new code), with row receipts wired into builders.
2. Until then the honest daily deliverable is Issues' labelled UNCERTIFIED diagnostic lists (`build_diag_lists_ro.py`); adopting that as the
   daily deliverable is a product decision for Blaine via Grok Bot.
3. If a successor is built, rate by ask/mid and let the model veto only; prospective test of V5 at ask ≥ .80 first.

## Part 2 — IDEA-299 (cal_blend_v1): measured failure → stop
- `data/iteration/cal_blend_v1.json` `live` went True→False in 93623efe0 (Nov 12 8:43 AM PT daily grading), not Nov 30. pick_log confirms:
  cal_p ≠ model_prob on 1,678 of 9,826 rows Nov 12, 0 rows on every date Nov 13 – Dec 9.
- Gate (prespecified Nov 10, 34448d54b): live only if **every** forward holdout night with ≥30 rows beats raw on Brier AND log loss.
  Nov 11 failed: n=1,561, Brier +0.0004, LL +0.0005 vs raw. Later refits added Nov 19 (+0.0002/+0.0005) and Nov 24 (+0.0025/+0.0063).
  Turned off for a measured gate failure, so no replay was run (per instructions).
- Caveat (not acted on): the current Dec 8 refit's walk-forward beats raw on 37 of 40 evaluable nights, incl. all of Dec 1-7 (Brier −0.0000 to −0.0035),
  and failed_nights is cumulative, so this gate can never re-pass. Its margin over the market is ~+0.001 Brier. A re-gate (pooled CI vs raw and vs market)
  would be a separate prereg; it would not fix the registry gate either.

Confidence: high that no certificate can be issued under the current registry; high that ask beats model_p on Brier here; moderate that the
veto adds nothing; high that cal_blend_v1 was switched off for a recorded gate failure on Nov 12.
