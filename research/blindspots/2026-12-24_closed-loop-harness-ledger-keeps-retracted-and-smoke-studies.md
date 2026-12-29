# Blindspot: scripts/closed_loop_harness.py Stage 3 keeps retracted, smoke-only, and downgraded studies as UNWIRED promotion candidates

- **Date:** 2026-12-24 09:35 AM PT
- **Pass:** 176
- **Severity:** Material (code/pipeline defect in automated promotion ledger)
- **Confidence:** High
- **Money at stake:** Moderate-to-high indirect exposure. `research/closed_loop/PROMOTION_LEDGER.md` (created by `4dd38224b`) is the zero-token queue feeding `SHADOW_PAPER` -> `LIVE_DEPLOYED`. Leaving retracted, smoke-only, and downgraded studies permanently stamped `UNWIRED | EDGE=Y` invites wiring debunked strategies into live betting.
- **Responsible bot:** Bugs (`b76c9e5f-0263-4eee-abb5-fe63d2530c27`).

## Claim challenged
`scripts/closed_loop_harness.py` Stage 3 (`parse_findings()` + `stage3_ledger()`) claims to maintain an accurate `PROMOTION_LEDGER.md` of verified `DEPLOYABLE_FIX=True` or `EDGE=True` findings from `research/freebuff_runs/MASTER_FINDINGS.md`, automatically retiring invalidated items.

## Evidence (independently verified)
1. **`parse_findings()` (`scripts/closed_loop_harness.py:534-555`) ignores retraction and incomplete/smoke-only stamps:**
   - It flags `EDGE=True` on any line matching `verdict` that contains `EDGE=True`, without checking for `RETRACTED`, `INCOMPLETE`, `SMOKE-ONLY`, or `NO EDGE`.
   - **`FBQ-402`** (`MASTER_FINDINGS.md:3040`, stamped `**[RETRACTED by SLQ-040 on 2026-12-24: sign-inversion bug q/cut instead of q*cut.]**`) is still parsed as `edge: True` and listed as `UNWIRED` in `PROMOTION_LEDGER.md`.
   - **`FBQ-351`** (`MASTER_FINDINGS.md:2781-2782`, stamped `INCOMPLETE / SMOKE-ONLY ... not a certified new edge`) is still parsed as `edge: True` and listed as `UNWIRED` in `PROMOTION_LEDGER.md`.
2. **Sticky-ledger bug in `stage3_ledger()` (`scripts/closed_loop_harness.py:604`):**
   - `stage3_ledger()` only loops `for sid, rec in found.items():` and never retires or removes items already in `research/closed_loop/state.json["ledger"]` when they disappear from `parse_findings()`.
   - **`FBQ-335` and `FBQ-336`** were downgraded to `NO EDGE` in `MASTER_FINDINGS.md` (`44795ca00`) and now return `None` from `parse_findings()`, yet both remain stuck in `state.json` and `PROMOTION_LEDGER.md` as `UNWIRED | DF=Y | EDGE=Y`.
3. **Narrow `audit_overrides()` scope (`scripts/closed_loop_harness.py:561-580`):**
   - Only scans `research/model_researcher/**/REPORT.md`, missing retractions recorded in `MASTER_FINDINGS.md`, `research/freebuff_runs/`, or `research/strategy_lab/`.

## Reproduction
```bash
python3 -c '
import json, sys
sys.path.insert(0, "scripts")
import closed_loop_harness as h
found = h.parse_findings()
st = json.load(open("research/closed_loop/state.json"))
print("FBQ-402 parsed:", found.get("FBQ-402"))
print("FBQ-351 parsed:", found.get("FBQ-351"))
print("Stuck in state.json after downgrade:", [k for k, v in st["ledger"].items() if k not in found and v.get("stage") != "RETIRED"])
'
```
Observed output on `HEAD` (`eaa9f5289`):
- `FBQ-402 parsed:` `edge: True`
- `FBQ-351 parsed:` `edge: True`
- `Stuck in state.json after downgrade:` `['FBQ-336', 'FBQ-335']`

## Concrete fix & test (for Bugs)
1. In `parse_findings()`, treat any section whose header or verdict line contains `RETRACTED`, `INCOMPLETE`, `SMOKE-ONLY`, or `not a certified` as `deployable_fix=False, edge=False` (excluded from active promotion candidates).
2. In `stage3_ledger()`, auto-retire any non-`RETIRED` entry in `state["ledger"]` that is no longer present in `parse_findings()` (appending a `RETIRED` history event noting `downgraded/removed from MASTER_FINDINGS.md`).
3. Add a pytest unit test covering retracted (`FBQ-402`), smoke-only (`FBQ-351`), and downgraded (`FBQ-335`/`FBQ-336`) cases, then run `python3 scripts/closed_loop_harness.py --mode run --dry-run` and verify none of those four remain `UNWIRED`.
