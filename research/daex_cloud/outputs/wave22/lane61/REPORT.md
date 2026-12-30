# Lane 61 — Synthetic right-tail breakout stability across core-6 sports

**Verdict: PARTIAL. Changed sport: NCAAF. Tests: 22 deterministic tests passed.** All metrics are **SYNTHETIC** research output. No real data was used, no bets were placed, no database/recorder/port 8787 access occurred, and no real out-of-sample edge is claimed. Nothing goes live without Blaine's approval.

## Scope and rule

- Standalone Python standard-library implementation in `outputs/lane61/`; no earlier lane files imported.
- Core 6 sports only and separately generated: **NBA, NFL, NHL, NCAAB, NCAAF, MLB**. Soccer, tennis, and UFC are rejected.
- Deterministic synthetic YES player props have `P` in dollars (`ask = P`), `bid`, `spread_width = ask - bid`, and a `0/1` outcome. Every YES player prop ticker ends in `*PROT`.
- Train selection uses dates through **2026-11-30** only, split into two train halves at **2026-10-31**: `first_half <= 2026-10-31` and `2026-11-01..2026-11-30` = `second_half`. Dates **2026-12-01..2026-12-26** are historical check only. Any date on or after **2026-12-27** (including the Dec 28 2026–Feb 25 2027 holdout) is rejected.
- Fee per $1-notional contract: `0.07 * P * (1 - P)` in dollars, never multiplied by 100. YES profit = `outcome_hit - P - fee`.
- Preregistered per sport: `P >= 0.90`, `>= 0.93`, `>= 0.95`, each with any spread and with `spread_width <= $0.02` — **6 variants per sport, 36 total**, all in `variant_ledger.csv`.
- Stability rule: `NOMINATE_FOR_FORWARD_PAPER_TEST` for a variant only when full train `n >= 200` and fee-adjusted net profit `> 0`, **and** both train halves have `n >= 80` and fee-adjusted net profit `> 0`; otherwise `KILL`. A sport is nominated if at least one variant is stable.

## Sport-level results (synthetic)

| Sport | Train n | Train ECE | Train Brier | Earlier calibration pattern | Stability verdict | Changed? |
|---|---:|---:|---:|---|---|---|
| NBA | 720 | 0.029444 | 0.030800 | NOMINATE_FOR_FORWARD_PAPER_TEST | **NOMINATE_FOR_FORWARD_PAPER_TEST** | No |
| NFL | 680 | 0.029647 | 0.032316 | NOMINATE_FOR_FORWARD_PAPER_TEST | **NOMINATE_FOR_FORWARD_PAPER_TEST** | No |
| NHL | 800 | 0.002525 | 0.079871 | KILL | **KILL** | No |
| NCAAB | 720 | 0.034444 | 0.031194 | NOMINATE_FOR_FORWARD_PAPER_TEST | **NOMINATE_FOR_FORWARD_PAPER_TEST** | No |
| NCAAF | 700 | 0.011714 | 0.051934 | NOMINATE_FOR_FORWARD_PAPER_TEST | **KILL** | **Yes** |
| MLB | 680 | 0.030147 | 0.032628 | NOMINATE_FOR_FORWARD_PAPER_TEST | **NOMINATE_FOR_FORWARD_PAPER_TEST** | No |

**The stricter two-half stability rule changes one sport: NCAAF.** Its full-train `P >= 0.90` variant has `n = 700` and positive fee-adjusted net profit (`+5.2022`), and its first half is positive (`n = 400`, `+16.6870`), but its second half has `n = 300` and fee-adjusted net profit `-11.4848`. Because the second half is not positive, the stability rule kills the variant and therefore kills NCAAF, whereas the earlier full-train calibration pattern nominated it. All other five sport-level verdicts are unchanged; NHL remains killed. Because some but not all sport verdicts change, the pattern comparison verdict is **PARTIAL**, not a reversal.

Train calibration metrics are reported by sport above and also per variant in `variant_ledger.csv`; train ECE uses 10 equal-width bins and train Brier is mean `(P - hit)^2`.

## Historical check and tests

Historical December 1–26 metrics are recorded in the `hist_*` ledger columns and are never used for selection; a test shows changing historical outcomes leaves all train and stability verdicts unchanged.

`test_right_tail_stability.py` contains **22 deterministic tests**, all passing (`python3 -B -m unittest discover -s outputs/lane61 -p 'test_*.py' -v`, 22 tests OK). Coverage includes the exact fee/profit formula without ×100, invalid-price/sport/date/`*PROT` validation, holdout rejection, train-half and historical partitioning, ECE/Brier known values, the 36-variant grid, threshold/spread/window selection, stability-rule boundary conditions, the NCAAF full-positive/second-half-negative failure, NHL stability kill, nominated-sport qualifying variants, ledger shape, and deterministic rebuild.
