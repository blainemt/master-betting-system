# Lane 55 — Synthetic fee-adjusted calibration and right-tail recheck of Lane 49

**Verdict: REPRODUCED. Disputed sports: none.** Every metric here is **SYNTHETIC**. This is research only: no real data, no bets, no database/recorder/port 8787 access, and no claim of a real out-of-sample edge. Nothing goes live without Blaine's approval.

## Scope and method

- Independent standard-library implementation under `outputs/lane55/`; no Lane 49 files are read or imported.
- Core 6 sports only, kept separate: **NBA, NFL, NHL, NCAAB, NCAAF, MLB**. Soccer, tennis, and UFC are rejected.
- Deterministic synthetic YES player-prop rows are dated **2026-10-01 through 2026-12-26**; every YES player prop ticker carries `*PROT`. Train rows end **2026-11-30**; rows dated **2026-12-01 through 2026-12-26** are a historical check only and never enter selection or nomination. The holdout after **2026-12-27** is rejected.
- Each synthetic row has predicted probability `P` in dollars, `ask = P`, a `bid` with `spread_width = ask - bid`, and outcome `0/1`.
- Fee per $1-notional contract: `fee = 0.07 * P * (1 - P)` in dollars, never multiplied by 100. YES net profit = `outcome_hit - P - fee`.
- Preregistered variants: `P >= 0.90`, `>= 0.93`, `>= 0.95`, each with any spread and with `spread_width <= $0.02` — **6 variants per sport, 36 total**, all recorded in `variant_ledger.csv`.
- Train-only rule: `NOMINATE_FOR_FORWARD_PAPER_TEST` only when train `n >= 200` and train fee-adjusted net profit `> 0`; otherwise `KILL`. A sport is nominated if any of its six variants is nominated on train.
- Calibration: train Brier score = mean `(P - hit)^2`; train ECE = 10-bin equal-width expected calibration error. Both are also recorded per variant in the ledger.

## Train results (synthetic)

| Sport | Train n | Train ECE | Train Brier | Gross-profit sport verdict | Fee-adjusted net sport verdict | Fee changes verdict vs gross? |
|---|---:|---:|---:|---|---|---|
| NBA | 800 | 0.020000 | 0.039025 | NOMINATE_FOR_FORWARD_PAPER_TEST | **NOMINATE_FOR_FORWARD_PAPER_TEST** | No |
| NFL | 720 | 0.021722 | 0.039390 | NOMINATE_FOR_FORWARD_PAPER_TEST | **NOMINATE_FOR_FORWARD_PAPER_TEST** | No |
| NHL | 900 | 0.002222 | 0.080122 | NOMINATE_FOR_FORWARD_PAPER_TEST | **KILL** | **Yes** |
| NCAAB | 760 | 0.034737 | 0.031013 | NOMINATE_FOR_FORWARD_PAPER_TEST | **NOMINATE_FOR_FORWARD_PAPER_TEST** | No |
| NCAAF | 700 | 0.036000 | 0.030906 | NOMINATE_FOR_FORWARD_PAPER_TEST | **NOMINATE_FOR_FORWARD_PAPER_TEST** | No |
| MLB | 680 | 0.033088 | 0.030010 | NOMINATE_FOR_FORWARD_PAPER_TEST | **NOMINATE_FOR_FORWARD_PAPER_TEST** | No |

## Verdict against Lane 49 sport-level train verdicts

| Sport | Lane 49 claim | Lane 55 synthetic train verdict | Match |
|---|---|---|---|
| NBA | NOMINATE_FOR_FORWARD_PAPER_TEST | NOMINATE_FOR_FORWARD_PAPER_TEST | Yes |
| NFL | NOMINATE_FOR_FORWARD_PAPER_TEST | NOMINATE_FOR_FORWARD_PAPER_TEST | Yes |
| NHL | KILL | KILL | Yes |
| NCAAB | NOMINATE_FOR_FORWARD_PAPER_TEST | NOMINATE_FOR_FORWARD_PAPER_TEST | Yes |
| NCAAF | NOMINATE_FOR_FORWARD_PAPER_TEST | NOMINATE_FOR_FORWARD_PAPER_TEST | Yes |
| MLB | NOMINATE_FOR_FORWARD_PAPER_TEST | NOMINATE_FOR_FORWARD_PAPER_TEST | Yes |

**Overall: REPRODUCED** (6/6 sport-level verdicts match). **No disputed sport.**

## Fee adjustment versus gross profit

Fee adjustment changes **one** sport verdict relative to gross profit: **NHL**. Under gross profit, at least one NHL train variant has `n >= 200` and positive gross profit, so the gross-only sport verdict would be `NOMINATE_FOR_FORWARD_PAPER_TEST`. After the `0.07*P*(1-P)` taker fee, every qualifying NHL variant has nonpositive net profit, so the fee-adjusted verdict is `KILL`. The other five sports are positive on both gross and fee-adjusted net profit, so their sport verdicts do not change.

## Historical check and caveats

December 1–26 synthetic historical metrics (`hist_*` columns in `variant_ledger.csv`) are recorded for transparency but are **never used** for variant eligibility or sport nomination; a test confirms that replacing historical outcomes leaves all train verdicts unchanged. The synthetic generator is deliberately independent of Lane 49, so this audit checks the sport-level verdict pattern and fee/calibration behavior, not Lane 49 row counts or any real-market edge.

`test_calibration_recheck.py` contains **21 deterministic tests**, all passing (`python3 -B -m unittest discover -s outputs/lane55 -p 'test_*.py' -v`, 21 tests OK). Tests cover the exact fee formula without ×100, input/date/sport/`*PROT` validation, holdout rejection, ECE/Brier calculations, the 6-variant grid, threshold/spread filters, train-only nomination rules, train-only historical isolation, ledger shape (36 rows), the Lane 49 verdict pattern, and the NHL gross-vs-net fee flip.
