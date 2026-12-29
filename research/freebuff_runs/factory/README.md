# Factory Tooling (Kaizen + Poka-Yoke + Holdout Digital Twin)

All files are inside `research/freebuff_runs/factory/` per the session hard rule (new files only
under `research/freebuff_runs/`). The study brief's `research/factory/...` paths map here 1:1:

| Brief path | This path |
|---|---|
| `research/factory/blind_harness/` | `research/freebuff_runs/factory/blind_harness/` |
| `research/factory/preflight_gates.py` | `research/freebuff_runs/factory/preflight_gates.py` |
| `research/factory/FACTORY_TELEMETRY.md` | `research/freebuff_runs/factory/FACTORY_TELEMETRY.md` |
| `research/factory/SOFTWARE_FACTORY_BLUEPRINT.md` | `research/freebuff_runs/factory/SOFTWARE_FACTORY_BLUEPRINT.md` |

## Contents

- `SOFTWARE_FACTORY_BLUEPRINT.md` - deep-dive research, adopt/reject matrix, 6-team rollout plan.
- `FACTORY_TELEMETRY.md` + `factory_telemetry_snapshot.json` - generated stage telemetry (Morning Brief feed).
- `factory_telemetry.py` - read-only telemetry collector; re-run to refresh the snapshot.
- `factory_spec_schema.json` - typed assembly-line spec (`factory-spec/1.0`, JSON Schema 2020-12).
- `example_spec.json`, `example_job.py` - sample spec + launch script.
- `preflight_gates.py` - millisecond deterministic pre-flight gates (stdlib only, fail closed).
- `preflight_sample_result.json` - saved PASS sample result.
- `blind_harness/` - Maya's sealed holdout scenarios, blind runner, contract, runbook (see its README).

## Pre-flight gates (run before every Agent37 / DAEX / Runpod launch)

```bash
python3 factory/preflight_gates.py \
  --spec <study_spec.json> \
  --script <launch_script.py> \
  --input <uploaded_export.parquet> \
  --json --out factory/preflight_log/<study>.json
```

Gates (all deterministic, pure stdlib, ~1-3 ms):

1. **fee_formula** - 16 fixed fee vectors (incl. maker standard/fee/combo and anti-100x bounds),
   static scan for `fee * 100` without `/ 100`, and spec rate/formula equality.
2. **holdout_date** - data/split dates and script code must be `<= 2026-12-26`; Dec 27+ and the
   Dec 28..Feb 25 sealed window fail; spec must declare a valid max/eval date.
3. **protected_db_seal** - zero references to `master.db`, `pm.db`, `snapshots.db`, `odds_hist.db`,
   `:8787`; declared/uploaded inputs must not be `.db`/`.sqlite` files.
4. **hypothesis_dedup** - canonical SHA-256 hash + Jaccard near-duplicate check against
   `../hypothesis_families.jsonl` and local `hypothesis_registry.jsonl`; optional `--record` appends
   a passing hypothesis to the local registry.

Exit `0` = PASS, `1` = gate FAIL, `2` = input error. Read-only on shared state.

## Suggested launch wrapper (do not edit live daemons without owner approval)

```bash
python3 factory/preflight_gates.py --spec "$SPEC" --script "$SCRIPT" --quiet || exit 1
python3 research/agent37_fleet/agent37_runner.py run-batch --script "$SCRIPT" ... || exit 1
```

## Refresh telemetry

```bash
python3 factory/factory_telemetry.py
# optional full Agent37 ledger (outside project root, pass explicitly):
python3 factory/factory_telemetry.py --agent37-ledger ~/.local/state/agent37_fleet/ledger.json
```
