# CM-20: floor labels and CBB haircut

**Recommend option B.** HEAD already contains B's NBA/NHL `p_adj_ge_floor` and CBB `cal_use_ge_floor` labels, per-leg assertion, and mixed ticket label (commit cc68512f9, which landed during this work). B's patch corrects the spread/total formula and adds the control. The NBA/NHL floor remains p_adj, which is not a validated calibration; the label says so. Historical labels are not rewritten. The patch has not been applied.

The earlier working snapshot at a68b3a3d had the false `cal_ge_floor` label. The targeted Dec 3 receipt extraction confirms 82/420 slots below their ticket's recorded cal_use floor and 0/420 below p_adj; 15 tickets, paper=false, non-corrections. The compact fixture contains only fields needed for reproduction. Receipts are historical: these findings do not change any ticket.

**A is a research alternative, not recommended for apply.** We fit settled rows in `research/mass_search/data/k_legs.parquet` through Nov 29; Dec 1–2 are absent. Ask bins are [0,.05), ... [.95,1], with the builder's eligible ask range .50–.94. At each level a cell's hits are combined with 200 prior pseudo-observations: side × bin shrinks to policy_p; league × side × bin shrinks to that; family × league × side × bin shrinks to the league value. This is continuous shrinkage, not a hard eligibility cutoff; n=200 gives equal cell and prior weight. Family mappings are explicit in `nba_nhl_ask_cal.py`. The exported table is trained on all eligible dates, after a date holdout evaluation.

Train Nov 6–22: 17,976 rows; holdout Nov 23–29: 9,882 rows over **six distinct dates**. Fit Brier 0.192192 versus policy 0.191913; neither the short holdout nor row count establishes prospective family/side reliability, and rows can be correlated across rungs and games. `oos.json` reports n, fitted prediction, observed hit rate and policy by league/side/ask bin; the underlying table supplies family cell counts. No forward calibration or clustered uncertainty is established. NHL NO .80–.85 has n=157, predicted .800, observed .866; NBA NO .80–.85 has n=730, predicted .810, observed .814. These are descriptive, not independent-leg confidence intervals. Pool selection can differ from the training sample. A does set both EV's cal_use and floor to the fitted lookup and asserts after guards, but needs longer independent date-held-out validation before live use.

## Haircut and interpretation

`CBB_SPREAD_TOTAL_HAIRCUT` defaults to `0.02`; set it to `0` to restore min(ask,p_cal). Spread and total use `min(ask - haircut, p_cal)`; ML remains `min(ask,p_cal)`. Values outside 0–0.02 are rejected. This does not alter ask, bid, fees or the posted multiple formula, although selected legs and hence ticket-level products can change. Current HEAD subtracts 0.02 *after* min; B fixes the excess haircut when p_cal is the smaller value. Exp 166's prospective frozen look starts Dec 4 and decides whether the provisional haircut stays. No running chalk result was examined.

## Apply or revert, only after checking the target tree

Patches are alternatives, against HEAD build5 at cc68512f9 (same content at the time of checking). From repository root, check `git diff -- research/live_snipe/dec03_hp/build5.py` and run:

```
patch -p1 --dry-run < research/codex_manager/build5_floor_haircut/build5_option_b.patch
patch -p1 < research/codex_manager/build5_floor_haircut/build5_option_b.patch
```

To revert only that patch: `patch -R -p1 --dry-run < research/codex_manager/build5_floor_haircut/build5_option_b.patch`, then repeat without `--dry-run`. A can be checked/applied/reverted by substituting `build5_option_a.patch`; it additionally creates `nba_nhl_ask_cal.py` and `nba_nhl_ask_cal_table.json` in the builder directory. Do not apply both. Recheck the patch against the then-current tree; concurrent changes can invalidate it.

Both `patch -p1 --dry-run` checks passed against the actual current working tree, and pytest passes offline. No live placement code was changed by this work. The original snapshot and current HEAD copy differ because another change landed while this task ran.

## Reproduction

`IMPACT.md` and `dry_comparison.json` give all grid results, including failed-to-reach-target runs; `dry_*.log` gives builder output. To repeat, copy `pool.json`, `cbbpool.json`, `bad_teams.txt`, `guards.py`, `inj_base_pull.json`, `rfqs.json` and `placed_*.json` from the live folder into a newly created local `sandbox/`, then run `python3 research/codex_manager/build5_floor_haircut/run_comparison.py`. The runner instruments copies with a frozen 3 PM PT clock and writes candidate and selected snapshots locally, uses `--dry`, and removes FORCE_HIGH_YES. Guard dry mode does not pull current injuries, so this is not placement clearance. The input copies are intentionally excluded from the deliverable. `fit_calibration.py` recreates the table and receipt fixture from the two explicitly named source files; `impact.py` renders the impact table. Tests: `PYTHONDONTWRITEBYTECODE=1 python3 -m pytest -q -p no:cacheprovider research/codex_manager/build5_floor_haircut/test_build5_floor_haircut.py`.

## Independent check (Codex Manager, 3:33 PM PT)

Re-ran the 5 tests (all passed) and `patch -p1 --dry-run` for both patches on the then-current HEAD (clean; live `build5.py` left untouched). Recomputed the receipt finding (15 tickets, 420 legs, 82 cal_use-below, 0 p_adj-below), the option A recorded-floor impact (37 slots removed, 4 added, 9/15 tickets), and the holdout Brier figures (fit 0.192192 vs policy 0.191913) from the same sources; all match IMPACT.md / oos.json.

## Option C: provisional side-aware copy

**Do not apply live. Nothing is recommended for live application.** The Fri Dec 18 2026 7:00 AM PT Exp 177 IDEA-226 look decides whether a dog/fav split belongs in the builder. `build5_option_c.py` and `cbb_haircut.py` implement the provisional split; `build5_option_b_on_head.py` is the flat-policy comparator on the same snapshot. The default `CBB_HAIRCUT_MODE=sideaware`; `flat` uses `CBB_SPREAD_TOTAL_HAIRCUT` (default .02). Side-aware dog-NO and fav-NO rates are `CBB_DOG_NO_HAIRCUT` (.035) and `CBB_FAV_NO_HAIRCUT` (0); YES, totals and unclassified use the flat rate, ML zero. The helper uses only the input pool.

To inspect the patch on a disposable copy, copy the target repository tree to an isolated directory, then from that copy's root run `patch -p1 --dry-run < research/codex_manager/build5_floor_haircut/build5_option_c_sideaware.patch`; to apply only to that disposable copy repeat without `--dry-run`. The patch adds the helper alongside the builder. Do not apply it to the live tree. `IMPACT_C.md`, `holdout_c.json` and `dry_bc_comparison.json` document results. `run_bc.py` creates ignored `sandbox_c/` copies and runs the offline grid; it must not be used to write to the live directory. `holdout_c.py` reads only the specified retrospective replay window.
