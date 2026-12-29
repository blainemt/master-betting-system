# Offline receipt screening

`receipt_gate.py` is an internal-consistency library and stdin JSON interface. It never loads a roster, contacts the network, or verifies an economic or protocol decision. Construct `expected` from the exact already-frozen study roster and applicable endpoint list, and pass the original study's receipt array and frame limit. Each expected identity is `[ticker, endpoint]`, where market metadata uses `market` and books use `/orderbook` as in the original observers. Its result contains `pass_internal_checks`, failures and a frame span. Exit 0 means only those internal checks passed; exit 1 indicates a failing frame. Malformed top-level inputs can raise an error, which also must be treated as failure. Run after the original observation window, never before a sealed cohort's permitted access.

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s research/codex_buckwild_2026-11-17/lanes/nba_cashout/round_148 -p 'test_receipt_gate.py' -v
```

The caller must independently check actual original roster and run-start times, valid source and clock, selected-side depth, market status, result/finality, settlement/void terms, fees and outcome. This tool supplies no end-to-end scorer, scheduler, external witness, calibrated forecast or cash-out decision.
