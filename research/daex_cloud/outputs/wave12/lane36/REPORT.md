# Lane 36 — Marginal effect of adding one leg across six core sports (CLA-581)

**ALL NUMBERS IN THIS REPORT AND IN `sport_comparison.csv` ARE SYNTHETIC.** They come from deterministic illustrative books and are **not** a real out-of-sample edge, not real sportsbook quotes, and not a claim about live betting. Research only; no bets placed.

## 1. Scope and guardrails

- Core six sports only: **NBA, NFL, NHL, NCAAB, NCAAF, MLB**. Soccer, tennis, UFC and every other sport are rejected with `NonCoreSportError`.
- Deterministic synthetic data only; no databases (`master.db`, `pm.db`, snapshots, odds history, WAL/SHM, ports) and no network or secrets.
- Synthetic-date validator accepts dates `2025-11-01..2026-12-26` and rejects `2026-12-27` onward, including the holdout window `2026-12-28..2027-02-25`, with `HoldoutError`.
- Standalone Python 3 stdlib under `outputs/lane36/`; no changes to `outputs/lane32/`; local commit only, never push.
- Kalshi guard: every synthetic Kalshi combo validates `protected_picks_enabled=True`, requires `*PROT` on every YES player prop, and accepts dollar-only stakes (`STAKE_DOLLARS = 10.0`).
- Dabble guard: every synthetic Dabble slip validates **exactly 16 legs**, distinct `event_id`s, and explicit `independence_flag=True` on all 16 legs.
- Protected Picks payout insurance (forgiven-miss payout) is **not** part of the primary marginal-leg calculation. Primary metrics isolate the multiplicative all-legs-must-hit combo math; the required Protected Picks flag and `*PROT` markers are enforced structurally. A protected-miss helper exists and is unit-tested for future robustness work, but is not used in the primary numbers.

## 2. Method

### 2.1 Synthetic sport books

Each sport has an illustrative calibrated single-leg probability band `p_band` and an illustrative quote-shade band `quote_band`. Quote shade is defined as:

`quote_shade = book_implied_probability / calibrated_model_probability`

Shade `< 1` means the book pays more than the calibrated fair multiplier (better for bettor); shade `> 1` means book shading/unfavorable; shade `= 1` is fair on the add leg alone.

| Sport | p band (synthetic) | Quote-shade band (synthetic) | Kalshi base→combo legs |
|---|---|---|---:|
| NBA | 0.58–0.72 | 0.90–0.98 | 4 → 5 |
| NFL | 0.54–0.68 | 0.96–1.06 | 4 → 5 |
| NHL | 0.50–0.66 | 0.94–1.12 | 4 → 5 |
| NCAAB | 0.56–0.70 | 0.98–1.08 | 4 → 5 |
| NCAAF | 0.52–0.67 | 1.00–1.10 | 4 → 5 |
| MLB | 0.55–0.69 | 1.04–1.16 | 4 → 5 |

- **Deterministic generation:** `N_BOOKS_DEFAULT = 1000` books per sport for the delivered CSV; seed `MASTER_SEED = 360581`; sport-specific RNG seeds derived from sport index. Base legs and add leg draw `p` uniformly from `p_band` and `quote_shade` uniformly from `quote_band`.
- **Kalshi primary:** base 4 legs + 1 add leg = 5-leg synthetic combo. Each book is materialized as YES player props with `*PROT` tickers, then validated through `validate_kalshi_combo(..., protected_picks_enabled=True, stake=10.0)`.
- **Dabble sensitivity:** exact-16 rule requires 15 base legs + 1 add leg = exactly 16 legs; each book is materialized as 16 synthetic legs with distinct event IDs and explicit independence flags, then validated through `validate_dabble_slip`.
- **Band stress:** for the same base legs and add-leg probability, evaluate the add leg at `low = quote_band[0]` (best payout), `mid = mean(band)`, and `high = quote_band[1]` (worst payout). `decision_changes_with_quote_band` is true when the add decision at low differs from high.
- **Decision rule (predeclared):** `ADD` iff marginal `delta EV per dollar > 1e-12`; otherwise `STOP`. The calibrated hit probability vs break-even is reported separately (combo calibrated hit probability `P_combo` versus `1 / M_combo`).

### 2.2 Exact formulas

- Leg gross decimal multiplier: `m = 1 / (p * quote_shade)`.
- Combo multiplier: `M_base = product(base m_j)`; `M_combo = M_base * m_add`; `delta multiplier = M_combo - M_base = M_base * (m_add - 1)`.
- Independent joint hit probability: `P_base = product(base p_j)`; `P_combo = P_base * p_add`; `delta joint hit probability = P_combo - P_base = P_base * (p_add - 1)` (negative).
- EV per $1 net of stake: `EV = P_hit * M - 1`; `delta EV = EV_combo - EV_base`. Dollar figures scale by the $10 synthetic stake.
- Break-even probability: `1 / M`; calibration edge: `P - 1/M`. For the add leg alone, break-even is `p_add * quote_shade`, so add-leg calibration edge is `p_add - p_add * quote_shade`.
- **Verified algebra (synthetic model):** because `M` scales as `1/p` and `P` scales as `p`, the marginal EV sign under independent multiplicative quotes depends only on `quote_shade_add`: `delta EV = product(1 / base_shade_j) * (1 / quote_shade_add - 1)`. It is independent of all `p` values. Therefore quote bands alone can flip ADD/STOP, while `p` differences move delta multiplier and delta joint hit probability.

## 3. Per-sport results — Kalshi-style 4→5 legs (all synthetic)

### 3.1 Multiplier, joint hit probability and EV ($1 unless noted)

| Sport | Base hit P | Combo hit P | Δ joint hit P | Base M | Add-leg m | Combo M | **Δ multiplier** | Base EV/$1 | Combo EV/$1 | Δ EV/$1 | **Δ EV on $10** |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA | 0.178804 | 0.116421 | -0.062383 | 7.287802 | 1.639813 | 11.951939 | **+4.664137** | +0.284725 | +0.365970 | +0.081245 | **+$0.812448** |
| NFL | 0.137703 | 0.084090 | -0.053612 | 7.140878 | 1.629046 | 11.627748 | **+4.486869** | -0.034253 | -0.043454 | -0.009201 | **-$0.092014** |
| NHL | 0.114195 | 0.066425 | -0.047770 | 8.032250 | 1.682467 | 13.511979 | **+5.479729** | -0.105933 | -0.130364 | -0.024431 | **-$0.244312** |
| NCAAB | 0.156693 | 0.099170 | -0.057523 | 5.785667 | 1.539715 | 8.902729 | **+3.117062** | -0.108143 | -0.133953 | -0.025810 | **-$0.258099** |
| NCAAF | 0.125168 | 0.074827 | -0.050341 | 6.733736 | 1.602927 | 10.784287 | **+4.050551** | -0.174779 | -0.212893 | -0.038114 | **-$0.381136** |
| MLB | 0.147267 | 0.091271 | -0.055995 | 4.729106 | 1.476601 | 6.981216 | **+2.252110** | -0.315684 | -0.376434 | -0.060750 | **-$0.607504** |

- The marginal effect of one leg is **not the same** across sports in synthetic books: Δ multiplier ranges from **+2.252** (MLB) to **+5.480** (NHL); Δ joint hit probability ranges from **-0.0478** (NHL) to **-0.0624** (NBA); Δ EV on $10 ranges from **+$0.812** (NBA) to **-$0.608** (MLB).
- Adding a leg is never probability-neutral: joint hit probability always falls by 4.8–6.2 percentage points on these synthetic base combos.

### 3.2 Calibrated hit probability vs break-even and add/stop decision under quote bands

| Sport | Base break-even | Combo break-even | Calibrated combo hit | Combo calibration edge | Add rate actual | Add rate low/mid/high band | Within-band flip rate | Decision changes with band? |
|---|---:|---:|---:|---:|---:|---|---:|---|
| NBA | 0.139559 | 0.085507 | 0.116421 | **+0.030914** | 1.000 | 1.000 / 1.000 / 1.000 | 0.000 | false |
| NFL | 0.143087 | 0.088253 | 0.084090 | **-0.004163** | 0.412 | 1.000 / 0.000 / 0.000 | 1.000 | true |
| NHL | 0.128941 | 0.077289 | 0.066425 | **-0.010864** | 0.327 | 1.000 / 0.000 / 0.000 | 1.000 | true |
| NCAAB | 0.176288 | 0.114952 | 0.099170 | **-0.015782** | 0.177 | 1.000 / 0.000 / 0.000 | 1.000 | true |
| NCAAF | 0.152111 | 0.095387 | 0.074827 | **-0.020560** | 0.000 | 0.000 / 0.000 / 0.000 | 0.000 | false |
| MLB | 0.216059 | 0.147089 | 0.091271 | **-0.055818** | 0.000 | 0.000 / 0.000 / 0.000 | 0.000 | false |

- **Calibrated hit vs break-even:** only the synthetic NBA band produces a positive combo calibration edge (+0.0309); NFL through MLB are negative (-0.0042 to -0.0558). This is a direct consequence of the deliberately favorable NBA synthetic quote band and is not evidence of a real market edge.
- **Does the add/stop decision change with sport-specific quote bands? Yes.** The same 4→5-leg marginal decision flips across sport bands: NBA's synthetic band is entirely below shade 1.0 (always ADD, actual add rate 1.000), NCAAF and MLB bands are at/above 1.0 (always STOP, add rate 0.000), and NFL/NHL/NCAAB straddle 1.0 (actual add rates 0.412 / 0.327 / 0.177; 100% of their books flip between ADD at band-low and STOP at band-high). No single cross-sport marginal-leg rule applies without conditioning on the sport's quote band.
- Kalshi guard validation passed on **1000/1000** synthetic books per sport (`kalshi_guard_valid_rate = 1.0` for all six).

## 4. Dabble exact-16 sensitivity: 15→16 legs (all synthetic)

| Sport | Base hit P | Combo hit P | Δ joint hit P | Base M | Add-leg m | Combo M | **Δ multiplier** | Base EV/$1 | Combo EV/$1 | Δ EV/$1 | **Δ EV on $10** | Combo hit − break-even | Add rate | Decision changes with band? |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| NBA | 0.001559 | 0.001013 | -0.000546 | 1744.5675 | 1.641747 | 2861.3273 | +1116.7598 | +1.563477 | +1.728649 | +0.165172 | +$1.651721 | +0.000638 | 1.000 | false |
| NFL | 0.000589 | 0.000358 | -0.000231 | 1585.1028 | 1.635630 | 2590.7966 | +1005.6938 | -0.129131 | -0.137805 | -0.008674 | -$0.086741 | -0.000062 | 0.377 | true |
| NHL | 0.000274 | 0.000158 | -0.000116 | 2634.9136 | 1.690472 | 4452.0638 | +1817.1502 | -0.337418 | -0.356599 | -0.019181 | -$0.191810 | -0.000097 | 0.314 | true |
| NCAAB | 0.000981 | 0.000619 | -0.000362 | 703.1808 | 1.544743 | 1086.3144 | +383.1336 | -0.351559 | -0.370465 | -0.018906 | -$0.189055 | -0.000377 | 0.193 | true |
| NCAAF | 0.000413 | 0.000246 | -0.000166 | 1272.6609 | 1.607863 | 2048.0164 | +775.3555 | -0.514676 | -0.537101 | -0.022425 | -$0.224248 | -0.000293 | 0.000 | false |
| MLB | 0.000770 | 0.000478 | -0.000292 | 334.5992 | 1.473401 | 493.1880 | +158.5888 | -0.757891 | -0.779473 | -0.021582 | -$0.215821 | -0.001725 | 0.000 | false |

- Exact-16 constraint magnifies delta multiplier (tens to thousands) while delta joint hit probability is a fraction of a percentage point because both base and combo joint probability are tiny; delta EV per $10 stays in the same small-dollar range as the 4→5 sensitivity ($-0.0867 per $10 NFL to +$1.6517 NBA).
- Dabble guard validation passed on **1000/1000** synthetic exact-16 slips per sport (`dabble_guard_valid_rate = 1.0` for all six).
- Dabble actual add rates match the quote-band fractions (NBA 1.0, NFL 0.377, NHL 0.314, NCAAB 0.193, NCAAF/MLB 0.0); the small difference from Kalshi rates is seeded sampling noise, not a venue rule difference.

## 5. Verified vs. hypothesized

| Claim | Status | Evidence |
|---|---|---|
| Core-six allowlist; soccer/tennis/UFC rejected | **Verified (synthetic/unit)** | `test_core_six_accept_and_non_core_reject` |
| Synthetic dates only through 2026-12-26; holdout `2026-12-28..2027-02-25` rejected | **Verified (unit)** | `test_synthetic_date_window_and_holdout_rejection` |
| Sport configs have distinct quote bands and valid p bands | **Verified (unit)** | `test_sport_configs_differ_and_are_defensive_copies` |
| Leg multiplier `1/(p*shade)` and combo multiplier product | **Verified (unit)** | `test_leg_multiplier_and_combo_multiplier_product` |
| Joint hit product and delta joint hit `P_base*(p_add-1)` | **Verified (unit)** | `test_joint_hit_probability_independent_product_and_delta` |
| Delta EV sign/magnitude independent of probabilities; threshold at shade 1.0 | **Verified (unit)** | `test_delta_ev_sign_and_invariance_from_probabilities`, boundary tolerance test |
| Add decision flips across quote bands and at band edges | **Verified (unit + synthetic aggregation)** | `test_quote_band_decisions_flip_and_boundaries`, `test_evaluate_sport_deterministic_decisions_and_guards` |
| Kalshi Protected Picks / `*PROT` / dollar-only guards | **Verified (unit + 6000 synthetic combos)** | Kalshi tests; `kalshi_guard_valid_rate=1.0` all sports |
| Dabble exact-16 / independence flags | **Verified (unit + 6000 synthetic slips)** | Dabble tests; `dabble_guard_valid_rate=1.0` all sports |
| Deterministic synthetic books and CSV LF output | **Verified (unit + delivered CSV)** | `test_generate_sport_books_deterministic_and_in_bounds`, `test_csv_writer_lf_only_and_expected_header_rows` |
| Marginal effect of adding one leg is the same across six sports | **Falsified in synthetic model** | Δ multiplier, Δ hit, Δ EV and add rates differ by sport; numbers above |
| Sport quote bands, p bands and regimes match real sportsbook markets | **Hypothesized only** | Illustrative synthetic values; no real quotes or data accessed |
| Real-world legs are independent and model probabilities are calibrated | **Hypothesized only** | Independence and calibration are synthetic assumptions; real correlation/overround would change thresholds |
| Protected Picks insurance payout value changes the marginal leg decision | **Hypothesized only / out of primary scope** | Primary isolates all-legs-must-hit math; protected-miss DP helper exists but not applied to primary results |
| Any statement about a real out-of-sample edge | **Not claimed** | All metrics are synthetic; preregistered real-data scoring is required |

## 6. Interpretation — kills vs candidates (synthetic)

- **Candidate pattern to test on real data:** quote-band conditional add rules. In synthetic books, NBA [0.90,0.98] supports ADD at all quotes; NCAAF [1.00,1.10] and MLB [1.04,1.16] support STOP at all quotes; NFL/NHL/NCAAB straddle the boundary and require quote-specific decisions.
- **Kill pattern in synthetic books:** a blanket "always add one leg" or "always stop" rule is dominated by a quote-band conditional rule when the band straddles shade 1.0; and any marginal decision that ignores quote shade is misspecified. For NFL/NHL/NCAAB, 100% of synthetic books have different add/stop decisions at the low versus high end of their own band.
- **Do not over-read:** NBA's positive Δ EV and positive calibration edge are manufactured by the illustrative favorable quote band; no real edge is claimed. Real quote bands, calibration error, leg correlation, limits and insurance fees are unknown and must be measured out of sample.

## 7. Preregistered real-data out-of-sample scoring plan (future authorized lane)

1. **Freeze first:** lock this module's formulas, decision rule (`ADD` iff marginal ΔEV > 0), $10 stake sizing, six sport configs, quote-band rules, guard functions and any model calibration code before touching real data. No post-hoc sport-specific threshold tuning.
2. **Data boundaries:** real training/dev data must be strictly before `2026-12-28`; the window `2026-12-28..2027-02-25` stays completely untouched and cannot be used for feature lookback or calibration. A separate locked scorer may evaluate that holdout only after preregistration is committed; prospective out-of-sample evaluation after `2027-02-25` must also be frozen before the first scored game. No database access from this lane; no secrets or credentials.
3. **Calibrated p:** for each real leg, produce a pregame calibrated probability `p` from a model fit only on prior training rows, verify calibration by Brier/log-loss and reliability curve on a validation block, then compute `quote_shade = book_implied_prob / p` using only pregame quotes. Reject same-game lookahead; enforce event cutoff timestamps.
4. **Primary endpoint:** mean paired out-of-sample **delta EV per $1** (and per $10) from adding the predeclared next leg across synthetic-free real slips, reported per sport with paired bootstrap 95% CIs and Benjamini-Hochberg FDR at q=0.10 across the six sports (and any predeclared variants). Secondary endpoints: delta multiplier, delta joint hit probability, calibration edge `P_combo - 1/M_combo`, combo Brier/log-loss, tail calibration at 90th/95th predicted probability, and add/stop decision flip rate at quote-band edges.
5. **Scoring the decision rule:** on held-out slips, evaluate both counterfactual policies (ADD vs STOP) with a fixed $1/$10 stake, compare realized net return to model expected EV, and score calibration of `P_combo` against observed combo hit frequency. Report all six sports and all quote-band strata; no cherry-picking favorable sports.
6. **Success/kill gates:** a sport-level add policy is promoted only if it has positive delta EV out of sample with bootstrap CI excluding 0 and BH q <= 0.10, non-degraded calibration (ECE/tail calibration within predeclared margin), stable sign across at least two independent chronological blocks, and guard-valid slips. A single negative or calibration-failing result kills that sport's add rule until re-preregistered. Synthetic conclusions above are hypotheses only.
7. **Guard gate:** every Kalshi slip must keep Protected Picks enabled, carry `*PROT` on every YES player prop, and stake dollars only; every Dabble slip must be exactly 16 legs with explicit independence flags and distinct events. Guard failure blocks slip construction.

## 8. Files and reproduction

- `outputs/lane36/marginal_leg_transfer.py` — standalone stdlib module: validators/guards, exact marginal-leg math, deterministic synthetic book generator, per-sport evaluator, Dabble exact-16 sensitivity, CSV writer.
- `outputs/lane36/test_marginal_leg_transfer.py` — 18 deterministic unit tests.
- `outputs/lane36/sport_comparison.csv` — six synthetic sport rows, 57 columns, LF-only.
- `outputs/lane36/REPORT.md` — this report.

Reproduce:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s outputs/lane36 -p 'test_*.py' -v
PYTHONDONTWRITEBYTECODE=1 python3 outputs/lane36/marginal_leg_transfer.py --output outputs/lane36/sport_comparison.csv
```
