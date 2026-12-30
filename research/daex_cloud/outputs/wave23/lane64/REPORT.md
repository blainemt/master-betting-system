# Lane 64 — Independent synthetic audit of Lane 61 right-tail breakout stability

**Verdict: REPRODUCED. Disputed sports: none. Tests: 21 deterministic tests passed.** Every metric is **SYNTHETIC** research output. No real data was used, no bets were placed, no databases/recorder/port 8787 were accessed, and no real out-of-sample edge is claimed. Nothing goes live without Blaine's approval.

## Independent method

- Standalone Python standard-library implementation in `outputs/lane64/`; it does not import or read Lane 61 files.
- Core 6 sports only, modeled separately: **NBA, NFL, NHL, NCAAB, NCAAF, MLB**. Soccer, tennis, and UFC are rejected.
- Deterministic synthetic YES player-prop rows have predicted probability `P` in dollars (`ask = P`), `bid`, `spread_width = ask - bid`, and `0/1` outcome. Every YES player prop ticker ends in `*PROT`.
- Selection uses train rows through **2026-11-30** only, split at **2026-10-31**: `first_half <= 2026-10-31` and `second_half = 2026-11-01..2026-11-30`. Dates **2026-12-01..2026-12-26** are historical check only. Dates on or after **2026-12-27** (including the Dec 28 2026–Feb 25 2027 holdout) are rejected.
- Fee per $1-notional contract: `0.07 * P * (1 - P)` in dollars, never multiplied by 100. YES profit = `outcome_hit - P - fee`.
- Six variants per sport, 36 total: `P >= 0.90`, `>= 0.93`, `>= 0.95`, each with any spread and with `spread_width <= $0.02`; each evaluated on full train and on both train halves.
- Stability rule: `NOMINATE_FOR_FORWARD_PAPER_TEST` only if full train `n >= 200` and fee-adjusted net profit `> 0`, plus both halves `n >= 80` and fee-adjusted net profit `> 0`; otherwise `KILL`. A sport is nominated iff at least one of its six variants is stable.

## Verdict against Lane 61 sport-level stability verdicts

| Sport | Train n | Train ECE | Train Brier | Lane 61 verdict | Lane 64 synthetic verdict | Match |
|---|---:|---:|---:|---|---|---|
| NBA | 600 | 0.027500 | 0.029925 | NOMINATE_FOR_FORWARD_PAPER_TEST | **NOMINATE_FOR_FORWARD_PAPER_TEST** | Yes |
| NFL | 600 | 0.032500 | 0.030608 | NOMINATE_FOR_FORWARD_PAPER_TEST | **NOMINATE_FOR_FORWARD_PAPER_TEST** | Yes |
| NHL | 700 | 0.001457 | 0.080686 | KILL | **KILL** | Yes |
| NCAAB | 620 | 0.036097 | 0.030251 | NOMINATE_FOR_FORWARD_PAPER_TEST | **NOMINATE_FOR_FORWARD_PAPER_TEST** | Yes |
| NCAAF | 560 | 0.012429 | 0.051177 | KILL | **KILL** | Yes |
| MLB | 600 | 0.032500 | 0.030608 | NOMINATE_FOR_FORWARD_PAPER_TEST | **NOMINATE_FOR_FORWARD_PAPER_TEST** | Yes |

**Overall: REPRODUCED (6/6 sport-level matches); no disputed sport.**

## NCAAF claim recheck

Lane 61's NCAAF explanation is independently reproduced. For NCAAF's `P >= 0.90` any-spread variant:
- Full train: `n = 560`, fee-adjusted net profit `+4.5617` (positive),
- First half: `n = 320`, fee-adjusted net profit `+13.7496` (positive),
- Second half: `n = 240`, fee-adjusted net profit `-9.1878` (negative).

Both halves meet `n >= 80` and full train meets `n >= 200`, but the second-half fee-adjusted net profit is not positive, so the variant is `KILL` and NCAAF is killed. This confirms Lane 61's claim that the stricter two-half stability rule removed NCAAF from the earlier calibration nomination pattern.

## Calibration, historical check, and tests

Train ECE (10 equal-width bins) and train Brier are reported by sport above and per variant in `variant_ledger.csv`. December 1–26 historical metrics are recorded in `hist_*` columns and never used for selection; a test shows altering historical outcomes does not change any train or stability verdict.

`test_audit_lane61.py` contains **21 deterministic tests**, all passing (`python3 -B -m unittest discover -s outputs/lane64 -p 'test_*.py' -v`, 21 tests OK). Coverage includes the exact fee/profit formula without ×100, invalid-price/sport/date/`*PROT` validation, holdout rejection, phase partitioning, ECE/Brier calculations, 36-variant coverage, threshold/spread selection, stability-rule boundaries, the NCAAF full-positive/second-half-negative claim, NHL kill, stable variants for nominated sports, historical isolation, and deterministic rebuild.
