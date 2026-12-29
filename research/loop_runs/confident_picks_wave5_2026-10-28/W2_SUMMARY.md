# W2 — HC starter evidence and honest empty states

## Result (2026-10-28)

No thresholds changed, no orders or pushes. Admitted **0 before / 0 after**, with no paper combos. Existing immutable snapshots were not rewritten.

The supplied baseline was 300 considered / 0 admitted: starter 256, ask 211, model 240, blowout 49. The concurrently updated local database at this run contained 290 supported latest-version rows. Its reproducible baseline and an in-memory replay through the new lineup stamper both returned:

| Failure (overlapping) | Before | After |
| --- | ---: | ---: |
| Confirmed starter required | 246 | 246 |
| Ask invalid or above 90 cents | 201 | 201 |
| Model outside 89–100% | 230 | 230 |
| Blowout | 42 | 42 |
| Bench/back-to-back | 10 | 10 |
| Admitted | 0 | 0 |

No frozen row met Model >=89% AND ask <=90 cents. Recorder lineup observations on October 28 are projected only (680 at inspection); its confirmed observations are from October 21/22. Consequently zero rows gained confirmed flags under their original saved cutoffs. This is a legitimate unknown, not evidence that everyone is a bench player.

Also ran W1's newly available `engine.placeable.build` against local master/snapshot caches for October 28 with `now=2026-10-28T17:57:21.572558+00:00`, without persisting a new list: 2,558 ladder candidates; 2,288 scored; 26 Model >=89%; 2,134 asks <=90 cents; **0 meeting both**, 0 accepted; HC over accepted rows considered/admitted 0/0 and produced no combos. 18 model exclusions were Out players and 252 lacked a cached model. These are historical cached-price results, not executable quotes. A separate placeable snapshot fixture proves two genuinely admitted confirmed-starter rows produce a paper combo.

## Root cause and changes

- Daily and top-list display row builders explicitly reconstruct row dictionaries. History metadata is copied, but the daily/top-list reconstruction does not consistently carry starter evidence. Alt50 does call `core_status`; that function may mark historical starters core while leaving both actual confirmed-lineup fields null. `core=True` or starter rate cannot establish a confirmed starter.
- The shared `daily_top50.freeze` writer now stamps NBA player rows through `engine.blowout.freeze_lineup`. It reads the recorder read-only, identifies the player's observed team, and delegates to the existing `parlay_rules.confirmed_lineup_role` complete confirmed-five validator. It uses the saved shown_at/frozen_at cutoff and start time, accepts neither projected nor incomplete nor future observations, and preserves unknown when unavailable. No history-based starter inference was added. Explicit confirmed bench evidence stamps False.
- The content hash now includes both lineup fields and their source, so changed lineup evidence can produce an append-only new version even if prices are unchanged. Shared writer coverage avoids editing W1's ranking/selection logic in top_lists.
- HC reads `list:placeable` and namespaced placeable snapshots in addition to its existing tags. Its paper adapter and shared thresholds remain unchanged.
- HC UI prominently lists overlapping failure counts when no combo exists, links to an inline rules explanation, says no ticket was created, and hides the empty dollar-return table. Existing valid paper combo rendering remains available.

## Verification

`python3 -m pytest tests/test_hc_scanner.py tests/test_daily_top50.py tests/test_top_lists.py tests/test_parlay_rules.py -q` — **90 passed**.

Tests cover freeze-to-adapt-to-scan with confirmed five, projected/incomplete/future lineups, confirmed bench, missing recorder schema, changed evidence hashing, placeable snapshot loading, empty UI diagnostics and rules link. Existing tests cover conflicting flags, invalid values, model/ask/gap gates, blowouts, b2b, correlation, EV, escaping and offline behavior. Scoped `git diff --check` passed.

## Local commit limitation

Attempted `git add` on the six scoped files followed by `git commit -m "Harden HC freeze lineup evidence and empty diagnostics"`. Both failed: `Unable to create '/workspace/master-betting/.git/index.lock': Read-only file system`. This session explicitly grants read-only access to `.git` and permits no escalation, so a local commit could not be created. The changes remain in the working tree; no unrelated files were staged.
