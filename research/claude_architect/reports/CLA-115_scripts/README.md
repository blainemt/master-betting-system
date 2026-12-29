# CLA-115 scripts

Prototype and replay code for `../cla-115_pre_bet_snapshot_immutability_and_receipt_verification.md`. Standard library only. Production files are read, never written; outputs go to `out/`.

| File | What it does |
|---|---|
| `prebet_chain.py` | `prebet_chain_v1`: locked append, head file, `verify_chain` (with outside pins), `build_snapshot` (per-leg model probability, quote, timestamps, rules, Protected Picks status), `verify_fill` (12 checks), `--selftest` (30 cases), `--verify-chain <file>` |
| `run_real.py` | Verifies the production v1 receipt log, measures field coverage on its receipts, audits every `combo_fill` row, counts Dabble slip legs. Writes `out/run_real_summary.json` |
| `run_detail.py` | Stake deviations, non-PROT YES props by series and ticket, other-date legs, live evidence; builds the time-ordered replay chain `out/prebet_chain_2026-12-26_replay.jsonl` |
| `backtest.py` | Walk-forward comparison of ask, mid, production `cal_p`, `min(mid, cal_p)` and two walk-forward variants on `CLA-097_scripts/ft_micro.jsonl` + `research/forward_tracker/results.jsonl`. Writes `out/backtest_summary.json` |
| `explore1.py`, `explore2.py` | First read-only looks at the receipts and the fill ledger |

Notes for a later run:

- Production receipts: `research/preflight/receipts/PREBET_RECEIPTS.jsonl` and `receipts/<slate>/<ticket>_<hash16>.json`, written on live runs of `fast_parlay_placer.py` only. Fill rows (`event == "combo_fill"` in `data/real_kalshi_combos.jsonl`) carry `prebet_receipt_path`, `requested_stake` and `api_check`.
- The receipt log and the fill ledger grow while other agents place tickets. Re-run `run_real.py` and `run_detail.py` right before quoting counts (they went from 22 to 26 receipts and 85 to 86 fill rows during the CLA-115 run).
- `run_real.py` appends replay records in ledger order, so its own chain check reports `TS_NOT_MONOTONIC`; `run_detail.py` rebuilds the same chain in time order and that one verifies. Run `run_detail.py` last.
- A row's `slate_date` can disagree with its ticker dates (`D26LATE_BIG_PROT_5`: 44 of 45 legs on Dec 27 markets). Start-time fields on fill-row legs often do not parse as timestamps.
- The request records in the replay are reconstructed from `BLAINE_STANDING_ORDERS.md` (repo root); no machine-readable request existed on Dec 26.
- The selftest writes its scratch chains to a system temp directory.
