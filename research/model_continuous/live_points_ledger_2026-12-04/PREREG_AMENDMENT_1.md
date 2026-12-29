# PREREG AMENDMENT 1: main-line arms <10 / 10–15 / ≥15; primary test is main<10 (IDEA-238)

Written Friday, December 4, 2026, 1:19 AM America/Los_Angeles, while official eligible n is still 0 and **no official-sample outcomes have been opened or scored**. Paper only. This amendment supersedes the conflicting parts of `PREREG.md` sections 3 and 5 (main-line arms, the two registered variants, and the act/kill rule). Inclusion, the official sample, the n≥500 one-look trigger, fee formula, bootstrap (2000 draws, seed 20261203, game-clustered), and the logging-gap findings are unchanged.

Trigger: Strategy Lab Exp 183 (commit `93d34308e`, `research/strategy_lab/exp183_SUMMARY.txt`), Part A on the Model Researcher live-path replica, 2025-26 alt holdout. LIVE p≥.90 points overconfidence is entirely in main line <10: +2.66pp [1.57, 3.74] (n 8,878, 426 games). Main 10–15 is underconfident −3.17pp [−4.54, −1.79]; main 15–20 is underconfident −6.11pp [−8.20, −3.86]. A blanket p≥.90 or main<15 haircut would cut cells that were underconfident on that holdout. That holdout is not re-opened here; this amendment only changes the pre-declared forward arms and act rule.

## 1. Main-line arms (replaces PREREG §3 main-line list)

On the eligible official universe (`model_p ≥ .80`, unique `(ticker, side)`, first graded after the original cutoff), when `main_line` is present:

- `main_lt10`: `main_line < 10`
- `main_10_15`: `10 <= main_line < 15`
- `main_ge15`: `main_line >= 15`
- `missing_main`: `main_line` absent

The old arm `main_lt15` (`main_line < 15`) is **dropped from the registered family** and is at most a descriptive split (the union of `main_lt10` and `main_10_15`). It will not be registered. Distance arms are unchanged and remain descriptive.

## 2. Main-line logging (cannot fill until then)

`main_line` is still not logged on live legs (see PREREG §1). **Until `main_line` is logged at place/build time, the main-line arms cannot fill**; every official eligible leg stays in `missing_main`, and `main_lt10_hit_minus_plive` is unavailable (`effect=null`) if that is still true at the look.

If `main_line` logging starts later, **only legs whose `main_line` was logged after that start** count for the main-line arms. Official legs placed before logging starts remain in `missing_main` and are not backfilled. The n≥500 look trigger still applies to the **total** official eligible sample (`model_p ≥ .80` unique legs), not to the subset with `main_line` and not to any one arm. The look is not delayed for main-line n, and a thin or empty `main_lt10` cell at unseal is reported as unavailable rather than opened as a later look.

The proposed logging addition in PREREG §1 is still not implemented in this amendment.

## 3. Registered variants (replaces PREREG §5 list)

At unseal, immediately before opening settlements, register **exactly two** comparisons with `research/model_continuous/look_ledger.py` `register_look`, `round='fwd_n500_look1'`, `sample_id='live_kalshi_nba_points_fwd_20261204'`:

1. **Primary:** `variant='main_lt10_hit_minus_plive'` — hit minus live `model_p`, in percentage points, on `main_lt10` (unavailable / `effect=null` if that arm is empty or still `missing_main`).
2. **Secondary:** `variant='p90_hit_minus_plive'` — the same metric on `p_90plus`. Registered so it is in this look's Holm family; it does **not** carry an act rule for a blanket p≥.90 haircut (section 4).

`main_lt15_hit_minus_plive` is **not** registered. One look only, at official n≥500 in total. Maximum three scored looks on this sample; this unseal remains look 1 and the only planned look. Complementary cells (`p_80_90`, `main_10_15`, `main_ge15`, the old `main_lt15` union, distance buckets, hit−cal_cap, hit−ask, fee-adjusted return, `cal_use≥.80`) stay pre-declared descriptive supplements: report them, do not register them, do not open a second look on them.

## 4. Act / kill (replaces PREREG §5 act/kill)

Gap = hit minus live p, in pp. Overconfidence is a negative gap. Equivalently, the Exp 183 / instruction phrase "gap > 1.5pp" means the overconfidence magnitude: `mean(model_p) - mean(y) > 1.5pp`.

- **Act** only on `main_lt10_hit_minus_plive`, and only if that arm's overconfidence is greater than 1.5pp (point gap < −1.5pp) **and** the game-clustered 95% CI excludes 0 (Holm-adjusted p < .05 governs the act decision if it disagrees with the unadjusted CI; both are reported). Then recommend about a **−2.5pp** haircut on live p, **only for main<10 NBA points legs**, as a *subsequent* paper forward test (not applied live in this look).
- A **blanket p≥.90 haircut is descriptive only**. `p90_hit_minus_plive` is scored and registered but does not, by itself, recommend a p≥.90 haircut, including if that secondary CI excludes 0.
- **Kill** the main<10 haircut if the `main_lt10` CI includes 0, the overconfidence is not greater than 1.5pp, the gap has the underconfident sign, or the arm is unavailable. Remaining look capacity is not used for a substitute test (including a revived `main_lt15` or a blanket p≥.90 act rule).

## 5. Ledger bookkeeping

`research/model_continuous/look_ledger/2026-12-04_live_points_ledger.json` is updated in the same commit as this amendment: `planned_look1_variants` is now `["main_lt10_hit_minus_plive", "p90_hit_minus_plive"]`. Status remains frozen; look index remains 0; official sample_id is unchanged. `research/model_continuous/LOOK_LEDGER.jsonl` is still not appended in place (other-lane uncommitted rows). `count_arms.py` reports the amended main-line arms; a counter rerun with the original `cutoff_pt` is allowed because it prints n only and does not open settlements.
