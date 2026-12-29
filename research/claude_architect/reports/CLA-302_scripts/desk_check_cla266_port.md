# Desk check of the CLA-266 Python port against its jq reference

Written 2026-12-27 for CLA-302. Files checked, all in `../CLA-266_scripts/`: `cla266_marginal_leg.py` (410 lines), `test_cla266_marginal_leg.py` (204 lines), against `core_vectors.jq`, `stage_a_rfq_marginal.jq`, `stage_b_leg_feed.jq`, `stage_c_loo.jq` and `tests/vectors.json`.

**Method.** Python is refused in this runner, so nothing here was executed as Python. Each function was read beside the jq expression it ports. Where a number or an input property mattered, it was evaluated with inline `jq` on the files on disk. Nothing under `CLA-266_scripts/` was changed.

**Result.** The port follows the jq closely. On the inputs the CLA-266 tests use (the 15 + 8 + 6 + 3 + 5 vectors, the 34 Stage A rows, the 787 feed rows) I found no place where it would crash or return a different value. I found seven defects that show on other inputs, three gaps in the test file, and three behaviours the port shares with the jq that a caller needs to know. The corrected copy is `cla302_marginal_leg.py`; its tests are `test_cla302_marginal_leg.py`. Neither has been executed.

## Defects in `cla266_marginal_leg.py`

| # | Line | The jq | The port | Severity | Fix in `cla302_marginal_leg.py` |
|---|---|---|---|---|---|
| D1 | 121–128 (`leg_features`), 369 (`build_feed`) | `core` compares `.sport` with lower-case names only | Same test. The prewarm pool and the placer receipts write `NBA`, `NFL`, `NHL`, `NCAAF`, so every leg from them gets `kalshi_block = OUT_OF_SCOPE`, and `build_feed` drops it | Wrong value on pool and receipt input. Equal to the jq, so a jq caller needs `ascii_downcase` too | `norm_sport()` lower-cases the label before the scope test. The output keeps the caller's spelling |
| D2 | 121–124 | `core` accepts `ncaab` | Same. The ledger tables write college basketball as `cbb` (1,239 priced rows in `CLA-175_scripts/tl.jsonl`), which comes out `OUT_OF_SCOPE` instead of `NCAAB_EXCLUDED` | Wrong label. Both values block the leg, so nothing leaks onto a ticket | `norm_sport()` maps `cbb` to `ncaab` |
| D3 | 212–216 (`loo_leg`) | Stage C filters asks to [0.80, 0.995) before dividing by `−ln(ask)` | No filter. An ask of 1.00 gives `du = 0` and `g / du` raises `ZeroDivisionError` | Crash on an input Stage C never passes | Returns null fields when the ask is outside (0, 1); `g / du` computed once |
| D4 | 303 (`rfq_marginal`) | `min_by` of an empty quote list is null | `min()` of an empty list raises `ValueError` | Crash, latent: the 40 rows on disk have at least 2 quotes each | A row with no quotes is skipped; no base rows returns an empty list |
| D5 | 355 (`build_feed`) | `group_by(.leg)` sorts a null key first | `sorted(latest)` with a `None` key among strings raises `TypeError` | Crash, latent: no feed row lacks `leg` | Rows with no `leg` are skipped |
| D6 | 49 (`_r`) | C `round()` | `floor(abs(x) * k + 0.5)`, which returns 1 for 0.49999999999999994 where `round()` returns 0. No other value differs | Cosmetic | `jq_round()` adds 1 only when the fractional part is at least 0.5 |
| D7 | 223–228 (`ticket_summary`, not in the jq) | | `exp_survival` multiplies only the legs that have a `p_hat` and says so only through a count. A ticket of protected floors without twins reads as a high survival | Misleading value | Adds `exp_survival_is_partial` |

## Gaps in `test_cla266_marginal_leg.py`

| # | Line | Finding | Severity | Fix in `test_cla302_marginal_leg.py` |
|---|---|---|---|---|
| T1 | 19 | `TOL = 1e-4` is meant to allow a one-unit difference in the fourth decimal. In binary such a difference can be a hair over 1e-4, so the tolerance does not do what its comment says. It can cause a false failure, never a false pass | Cosmetic | `TOL = 1.5e-4` |
| T2 | 190–200 | The feed parity test calls `leg_features` and `ladder` only. `build_feed` itself (latest row per leg, `prot_ticker`, `twin_mid_lt90`, the `dln_*` fields, the sort) has no test | Coverage | `test_build_feed_round_trip` rebuilds tracker-shaped rows from the saved feed and compares all 37 fields, with a stale duplicate and a row without `leg` added |
| T3 | 186–188 | The Stage A parity test compares 11 of the 27 stored fields. `added[]`, `rho_base`, `rho_v`, `base_px_interp`, `base_posted` are not compared | Coverage | 25 fields compared (all but `schema`, `name`, `raw_best_yes_price`) |

No test in the CLA-266 file would crash on import or under `python3 -I`: line 16 puts the folder on `sys.path` before the import, and `_repo_root()` finds the repository by walking up.

## Shared with the jq, left unchanged

| # | Where | Behaviour | What a caller must do |
|---|---|---|---|
| R1 | `marg` and line 176 | The same-game test is `.game == $c.game` with no null guard (the player test has one). Two legs that both lack a game count as the same game: 0.057 is deducted and the action reads `SAME_GAME_REQUOTE` | Give every leg a game key. Tracker legs carry an ESPN `game_id` and pool or receipt legs a Kalshi `game_key`, so legs from the two sources never match each other either; use one key for a whole ticket. `test_missing_game_counts_as_same_game` records the behaviour |
| R2 | `stage_a_rfq_marginal.jq`, label line | `elif $k < 0.6` has no null guard. For an added leg with an ask at or below zero the jq says `ADD_INEFFICIENT`; the port and `legf` say `ADD_OK` | Nothing today: no added leg in the 40 RFQ rows has such an ask |
| R3 | `dswap` and line 235 | The jq returns `{"error": …}` for a slip that is not 16 legs; the port raises `ValueError` | By design; tested |

## Checked and found equal

- **Class rule.** `KXMLB` reduced to `KX` before the token test; token lists and branch order; `*PROT` NO is a player NO.
- **Leg features.** Mid, width, the 0.0505 width test, twin usable only with bid above 0 and width at most 0.0505, clip to [0.005, 0.995], `p_src`, `near_certain`.
- **Label order.** `WIDE_QUOTE`, `MAKER_CHECK`, `PROT_TWIN_MISSING`, `PROT_TWIN_LT90`, `ADD_INEFFICIENT`, `ADD_OK`. The port cannot reach a `None < 0.9` comparison: for a protected YES leg `p` is null exactly when the twin mid is null, and that branch comes first.
- **Rounded against unrounded `p_hat`.** `kappa_mid` uses the unrounded value; `eff`, `margin_pp`, `dln_surv` and the ladder use the four-decimal `p_hat`. Same in both.
- **Marginal record.** Product order, the 0.057 term applied once to the log gain, null handling for `eff`, `margin_pp`, `dln_surv`, `credit_hat` null when the ask is 1, action order, all 21 keys.
- **Floor.** Even-count median is the mean of the two middle values; shrink formula.
- **Dabble swap.** 16-leg check first; weakest leg is the first minimum (jq `min_by` also keeps the first); the duplicate-player test leaves out the weakest leg; `KEEP` on a tie; all 12 keys.
- **Stage A.** Seconds parse, best quote is the first minimum, base rows are names without `+`, interpolation at both ends, `rho` interpolated in log, `credit_ref` null without the reference maker, all 14 `added[]` keys.
- **Stage B.** Latest row per leg with ties going to the later row (as `max_by`), ask filter, sort by leg, `prot_ticker`, `twin_mid_lt90` on the rounded mid, four-decimal `dln_posted` and `dln_surv`.
- **Test expectations against `tests/vectors.json`.** Counts 15 / 8 / 6 / 3 / 5 and all case names; the eight actions (`ADD_OK`, `SAME_GAME_REQUOTE`, `SIZE_INEFFICIENT`, `ADD_OK`, `SAME_PLAYER`, `ADD_INEFFICIENT`, `PROT_TWIN_MISSING`, `ADD_OK`); constants; floor values 0.000906, 0.001525, 0.001042.

## Values evaluated with jq

| Check | Result |
|---|---|
| Golden leave-one-out row (ask 0.93, base posted 965.26, floor 0.001603) | credit 0.38396, gain 2.8256%, break-even 0.97252, naive 7.5269%. The stored 0.3839 / 2.8255 / 0.9725 came from the unrounded base, so the test's 0.002 tolerance is needed and sufficient |
| Break-even for a 92¢ leg at 20x to 3,000x, computed as the ratio and as `exp(−ln(…))` | Same four decimals on all six rows (0.9224, 0.9306, 0.9421, 0.9546, 0.9683, 0.9857) |
| Raw RFQ files | Arrays of 21 and 19 rows; fewest quotes 2 and 4; all six base rows have the reference maker; every ask and bid is a number; `no_bid_dollars` is a string; no added leg with an ask at or below zero; no raw key collides with `t`, `qs`, `best`, `base`, `round`, `posted_prod` |
| Saved feed, 787 rows | Sports `nba` and `nhl` only; no row without `leg`, `game` or `player`; no bid at zero, no ask at 1; no mid or `kappa_mid` on a rounding half |
| Rounding examples used in the new tests | `0.91505 × 10000 = 9150.5` exactly and rounds to 0.9151; 0.125 to two decimals is 0.13; 0.49999999999999994 rounds to 0; `1 − 0.3` is 0.7; `0.75 / 0.70 × 0.92` rounds to 0.9857 |

## Not verified

- Nothing was run as Python: syntax, imports and every test outcome in both the CLA-266 files and the CLA-302 files are unconfirmed until `python3 -I test_cla302_marginal_leg.py -v` is run on a machine that allows it.
- The README invocation lines in `CLA-266_scripts/` were not re-run.
- `rfq_marginal` was checked by reading and by the input properties above, not by recomputing the 34 stored rows.
