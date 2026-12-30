# Lane 58 — Independent synthetic audit of Lane 55 calibration and right-tail recheck

**Verdict: REPRODUCED. Disputed sports: none. Tests: 21 deterministic tests passed.** All metrics are **SYNTHETIC** research output. No real data was used, no bets were placed, no databases/recorder/port 8787 were accessed, and no real out-of-sample edge is claimed. Nothing goes live without Blaine's approval.

## Scope and method

- Standalone Python standard-library implementation in `outputs/lane58/`; it does not import or read Lane 55 files.
- Core 6 sports only, separately modeled: **NBA, NFL, NHL, NCAAB, NCAAF, MLB**. Soccer, tennis, and UFC are rejected.
- Deterministic synthetic YES player-prop rows are dated within synthetic windows only; each row has predicted probability `P` in dollars (`ask = P`), a `bid` and `spread_width = ask - bid`, and a `0/1` outcome. Every YES player prop ticker ends in `*PROT`.
- Train rows end **2026-11-30** and are the only rows used for variant selection/nomination. Rows dated **2026-12-01 through 2026-12-26** are recorded as a historical check only. Any date on or after **2026-12-27**, including the Dec 28 2026–Feb 25 2027 holdout window, is rejected.
- Fee per $1-notional contract: `fee = 0.07 * P * (1 - P)` with `P` in dollars, never multiplied by 100. YES profit = `outcome_hit - P - fee`.
- Preregistered variants: `P >= 0.90`, `>= 0.93`, `>= 0.95`, each with any spread and with `spread_width <= $0.02`: **6 per sport, 36 total**, all in `variant_ledger.csv`.
- Train-only nomination rule: `NOMINATE_FOR_FORWARD_PAPER_TEST` iff train `n >= 200` and train fee-adjusted net profit `> 0`; otherwise `KILL`. A sport is nominated if at least one of its six variants is nominated on train.
- Calibration metrics: train Brier = mean `(P - hit)^2`; train ECE = 10-bin equal-width expected calibration error. Both are recorded per variant and overall by sport in the ledger/report.

## Verdict against Lane 55 sport-level train verdicts

| Sport | Lane 55 verdict under audit | Lane 58 synthetic train verdict | Match | Train ECE | Train Brier |
|---|---|---|---|---:|---:|
| NBA | NOMINATE_FOR_FORWARD_PAPER_TEST | **NOMINATE_FOR_FORWARD_PAPER_TEST** | Yes | 0.016875 | 0.039494 |
| NFL | NOMINATE_FOR_FORWARD_PAPER_TEST | **NOMINATE_FOR_FORWARD_PAPER_TEST** | Yes | 0.022500 | 0.039275 |
| NHL | KILL | **KILL** | Yes | 0.002609 | 0.079852 |
| NCAAB | NOMINATE_FOR_FORWARD_PAPER_TEST | **NOMINATE_FOR_FORWARD_PAPER_TEST** | Yes | 0.032742 | 0.032815 |
| NCAAF | NOMINATE_FOR_FORWARD_PAPER_TEST | **NOMINATE_FOR_FORWARD_PAPER_TEST** | Yes | 0.034966 | 0.031648 |
| MLB | NOMINATE_FOR_FORWARD_PAPER_TEST | **NOMINATE_FOR_FORWARD_PAPER_TEST** | Yes | 0.032143 | 0.030739 |

**Overall: REPRODUCED (6/6 matches). No disputed sport.**

## Fee adjustment versus gross profit

**Yes — fee adjustment changes the NHL verdict relative to gross profit.** Under gross profit, NHL has a qualifying train variant with `n >= 200` and positive gross profit, which would nominate it. After subtracting the `0.07 * P * (1 - P)` taker fee, all NHL variants have nonpositive net profit, so the fee-adjusted verdict is `KILL`. The other five sports remain nominated under both gross and fee-adjusted profit, so only NHL changes.

## Historical check, tests, and caveats

December 1–26 metrics are recorded as `hist_*` columns in `variant_ledger.csv` and are never used for selection; a test shows changing historical outcomes leaves all train verdicts unchanged. This independent synthetic generator checks the sport-level verdict pattern, fee-treatment effect, and calibration outputs, not Lane 55 row counts.

`test_audit_lane55.py` contains **21 deterministic tests**, all passing (`python3 -B -m unittest discover -s outputs/lane58 -p 'test_*.py' -v`, 21 tests OK). Coverage includes exact fee/profit arithmetic without ×100, sport/date/holdout/`*PROT` validation, ECE/Brier checks, the 36-variant grid, threshold/spread filters, train-only nomination rules and historical isolation, ledger shape, the Lane 55 verdict pattern, and the NHL gross-vs-net fee flip.
