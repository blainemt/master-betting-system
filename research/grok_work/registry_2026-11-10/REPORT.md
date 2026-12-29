# Probability registry renewal — Nov 10, 2026 (Grok Bot, no Codex)

**Decision: NOT PUBLISHED.** `research/calibration_registry/current.json` and `activation.json` are untouched; the active pointer is still `honest-selected-20261105-v3` (valid_until 2026-11-07T00:00Z = Nov 6 4:00 PM PT). Paper only; no bets, no frozen-list / data/real_bets / sealed-forecast changes, no app or recorder restart.

## How the registry works (found)
- Package: `research/calibration_registry/` (`registry.py`, `adapters.py`). Every list builder (top_lists All100/Props50, unders_list, alt50, daily_top50, best20, daily_plan, Dabble Less slips, Kalshi selectors, megaparlay) calls `adapters.review()` as a final gate. A row is listed only if `real_ticket_eligible` is True.
- v3 was published by Codex mission `research/overnight_nov3/queue/honest_finish_20261105_1115` (`recovery/publish.py`, 56 checks in `recovery/test_integration.py`), commit 0b54e954 (Nov 5 12:43 PM PT).
- By design v3 is a **zero-certificate release**: `operational_certificates=[]`, and `annotate()` unconditionally appends `no_operational_certificate_for_exact_selected_policy_scope`, so it can never admit a row. Its own report says: "It admits zero legs and issues zero certificates… the honest alternative today is abstention." Promotion/issuance is "not implemented or authorized"; any non-empty certificate list is itself rejected as unauthorized.

## Probe (read-only, `probe_gate.py` → `probe_gate.json`)
Built Nov 10 NBA All100 in memory from master.db (read-only connection, no freeze) at ~8:38 AM PT:
- 60 candidate rows reached the gate; 0 accepted. Every row carries 17 rejection reasons. Expiry is only the *first* one.
- Re-reviewed the same 60 rows against an in-memory v3 clone whose window covers now: **still 0 accepted**. The other 16 reasons remain on all 60 rows: missing scope fields (probability_source_kind, population, period, settlement, selection_policy, line_distance_band, availability_policy), no native Kalshi contract receipt/rules hash, no quote/availability capture times, unconfirmed availability, and no operational certificate.

So renewing the window with the same gates gives the same empty lists. The only way to fill them would be issuing certificates or relaxing row requirements, which v3's protocol forbids without a separately audited release that has matched selected-policy, offered-line, execution and CLV evidence. None exists: CLV is negative on every cohort (−0.80pp, N=22,022), and the calibrated blend is offline. That would loosen the gates, so nothing was published.

## Why All100 had rows on Nov 6/7 (inference)
The frozen v1 rows for Nov 6 and 7 have no `registry_*` fields. The gated `build()` always adds those fields, so those lists were most likely frozen by an app process that loaded `top_lists` before the Nov 5 12:43 PM gate commit. The v3 report itself flagged that it didn't know which code the served process had loaded. After the app restarted (Nov 9 7:07 PM PT, PID 2353385), the gate took effect. So "expired Nov 6" is the visible symptom, not the cause. Those Nov 6/7 lists were never admitted under v3.

## Other lists
- Props50 NBA Nov 10: 0 candidates *before* the gate (`missing_candidate_pool`). No scheduled-pregame Dabble pick_log pool, even though Dabble quotes are being captured (latest 7:01 AM PT). This is an upstream pipeline gap, not a registry issue.
- Unders Nov 10: "Zero pregame candidates from pick_log and frozen lists" (also upstream).
- Alt50 Nov 10: 0 candidates/verified (eligibility gates).

## Options for Blaine (need his decision; none taken)
1. Keep abstaining (current honest state). 11 AM routines will see empty All100/Props50/Unders/Alt50.
2. Publish a renewed **zero-certificate** v4 (evaluation window starting after publication, e.g. Nov 11 00:00Z). This only changes the first rejection reason from "expired" to "no certificate". Lists stay empty. It's low value, so I didn't do it.
3. Build an audited certificate protocol, with a prospective selected-policy test on rows that carry the scope and receipt fields, before any list can populate under the gate. This is multi-day work.
4. Explicitly label diagnostic (uncertified) lists as diagnostic for display. This is a product/policy change and would need his yes.
