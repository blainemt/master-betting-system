# Local bug hunt, 2026-12-25 (bug_hunt scheduled job)

Scope: `research/freebuff_runs/logs/` (last 24h). Logs are opencode JSON/tmux transcripts, so most "Error" hits are echoed tool text. Real tracebacks were found by searching for `Traceback (most recent call last)` and the final `XError:` lines.

Read-only throughout. No bets, no trading APIs, no git operations, no DB access, no protected/live code touched, no secrets read.

Counts seen (distinct frames, not the job's "14/2/1"): fbq449 log has 4 tracebacks, cron_bug_hunt log has 16, FBQ-478 log has 1 (truncated).

## Top 5

| # | Source (file:line) | Error | Status |
|---|---|---|---|
| 1 | `research/freebuff_runs/fbq449_heteroscedastic_cqr_venn_abers_beta_calibration_shootout.py:827,929,1234,1269,1319` | `ValueError: operands could not be broadcast together with shapes (7483,) (18971,)` (and 5 other size pairs) | Root cause NOT confirmed |
| 2 | `research/freebuff_runs/fbq478_eq_skellam_ot_mixture_alt_spread_pricing.py:2873` | traceback during F3 quote-panel load; error line truncated in log | Root cause NOT determinable from log |
| 3 | `models/v2/cfb/data.py:280` and `:373` | `TypeError: unhashable type: 'list'` / `open() missing required argument 'file'` (in cron log) | Root cause NOT confirmed; live-adjacent, report only |
| 4 | `app.py:1492`, `app.py:1529` | traceback frames in HTTP handler | Not reproduced; live app, report only |
| 5 | `research/freebuff_runs/slq058_hybrid_intraday_rfq_fee_cliff_router.py:367,1123,1137,1151,1165` | `KeyError: 'n_days'` (8 hits in cron log) | Producer of the dict not located |

Other log errors, not in the top 5:
- `OSError: [Errno 28] No space left on device` (5 hits): disk now has 43G free (`/dev/vdb`, 65% used), so this looks transient. Not a code bug.
- `KeyError: 'dnp'` (6 hits): already guarded in `fbq401_nba_..._out_shocks.py:508` and `fbq401_fast.py:145` (see 20261224 report). Not re-verified in this run.
- `BrokenPipeError` (6 hits) and `ValueError: setting an array element with a sequence` (4): not investigated.

## Bug 1: broadcast shape mismatch in CQR/Venn-Abers shootout

Frames: `run_interval_cell` line 827 (`e1 = np.abs(yc - f50c)`); `run_prob_fold` line 929 (`r_hom = yc - p0_c`); caller lines 1234, 1269, 1319.

What I checked:
- `build_features` (`mat`) returns one row per input row, so `Xc` and `cal` have equal length. `chronological_split` returns plain frames.
- `yc` and the predictions are both derived from `cal`, so on paper the shapes match.

So the mismatch is NOT explained by the code paths I read. Either the log came from an earlier version of the file, or `cal` changed between the feature build and the residual step. I did not run the script (it is a long research job).

Proposed guard (not applied: it does not fix a confirmed cause). Diff for `run_interval_cell`:

```diff
--- a/research/freebuff_runs/fbq449_heteroscedastic_cqr_venn_abers_beta_calibration_shootout.py
+++ b/research/freebuff_runs/fbq449_heteroscedastic_cqr_venn_abers_beta_calibration_shootout.py
@@ -808,3 +808,5 @@
     yf = train_fit[target_col].to_numpy(float)
     yc = cal[target_col].to_numpy(float)
     yt = test[target_col].to_numpy(float)
+    if len(yc) != len(Xc):
+        raise ValueError(f"cal length mismatch {len(yc)} vs {len(Xc)} tag={tag}")
```

Test: `python3 -m py_compile research/freebuff_runs/fbq449_heteroscedastic_cqr_venn_abers_beta_calibration_shootout.py`

Next step: rerun the failing cell with the guard to get the actual sizes and the call site.

## Bug 2: FBQ-478 traceback, error line truncated

Log shows the traceback at `fbq478_..._alt_spread_pricing.py:2873`, the `main()` call. The exception message is cut off ("Show 21 more lines"), so the true error is not in the log.

Root cause: not determinable from the log. The line 2873 frame is only the entry point, so the failing call is deeper.

Test: `python3 -m py_compile research/freebuff_runs/fbq478_eq_skellam_ot_mixture_alt_spread_pricing.py`

Next step: rerun with full stderr captured to a file (not piped through the tmux view).

## Bug 3: cfb data acquisition errors (report only)

`models/v2/cfb/data.py:280` is `boards = list(pool.map(lambda x: fetch(*x), jobs))`. `:373` is `acquire_window(...)` in the CLI branch.

Root cause: not confirmed. The `unhashable type: 'list'` and `open()` missing-argument errors probably come from `fetch` returning a non-dict or a `path` being passed as `None`. This is a `models/v2` file, which I was told to treat as live, so no patch.

Test: `python3 -m py_compile models/v2/cfb/data.py`

## Bug 4: app.py handler traceback (report only)

`app.py:1492` (`self.send(...)` in the `do_GET` branch) and `app.py:1529` (`ui_paper_bankroll` route). The exception text is not in the captured log, so root cause is unknown.

This is the live web app. No patch, no port or process action.

Test: `python3 -m py_compile app.py`

## Bug 5: `KeyError: 'n_days'` in slq058 router

`slq058_hybrid_intraday_rfq_fee_cliff_router.py:367,1123,1137,1151,1165` read `r['n_days']` / `b['n_days']` / `c['n_days']` directly. The dict is built elsewhere, so a branch that builds a row without `n_days` would raise this.

Root cause: the producer that builds the dict without that key was not located in this run. A safe fix would be `r.get('n_days', 0)` at each read, but that changes reported output, so it needs an owner decision. Not applied.

Test: `python3 -m py_compile research/freebuff_runs/slq058_hybrid_intraday_rfq_fee_cliff_router.py`

## Changed files

None. This report is the only file written: `research/bugs/local_bug_hunt_20261225.md`.
