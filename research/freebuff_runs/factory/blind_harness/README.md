# Blind External Scenario Harness ("Holdout Digital Twin")

**Owner (auditor):** Maya (Red-Team, Risk & Audit) owns `sealed_scenarios.json` and `sealed_manifest.json`.
**Builder:** Devon (Alpha & Simulation) writes only the builder file (`solve(task, payload) -> dict`).
The builder never sees or tunes against the sealed audit scenarios.

## Why

Goodhart's law: if the builder can read the checks, it can hard-code answers. StrongDM's Software
Factory stores scenarios as a holdout set outside the codebase, and a coding agent in their story
wrote `return true` to pass visible tests. This harness applies the same separation to our factory
tooling with deterministic checks, opaque feedback, and a sealed-file manifest hash.

## Files

| File | Visibility | Role |
|---|---|---|
| `contract.py` | public | scenario schema, check operators, canonical hash, scoring |
| `public_scenarios.json` | builder | 6 smoke scenarios that show the contract only |
| `builder_shim.py` | harness | isolated child-process shim that loads the builder |
| `run_blind_audit.py` | auditor | runs cases in fresh subprocesses, scores satisfaction |
| `builder_example.py` | builder | sample implementation of the public task contract |
| `sealed_scenarios.json` | **Maya only** | 17 hidden audit scenarios (never give to builder) |
| `sealed_manifest.json` | auditor | SHA-256 lock of the sealed file + case count |
| `sample_audit_result.json` | evidence | compact sample audit output (opaque per-case labels) |
| `sample_feedback.json` | evidence | opaque feedback example |

## Quickstart

Builder (visible smoke only):

```bash
python3 factory/blind_harness/run_blind_audit.py \
  --builder factory/blind_harness/builder_example.py \
  --scenarios factory/blind_harness/public_scenarios.json --allow-unsealed \
  --out factory/blind_harness/public_smoke_result.json
```

Maya (sealed audit; manifest hash enforced):

```bash
python3 factory/blind_harness/run_blind_audit.py \
  --builder <candidate.py> \
  --out factory/blind_harness/audit_<candidate>_<timestamp>.json \
  --feedback-out factory/blind_harness/feedback_<candidate>.json
```

Exit codes: `0` PASS, `1` FAIL (satisfaction below threshold), `2` REFUSED (manifest mismatch, tamper scan, bad input).

## Builder contract

A builder is a Python file with `solve(task: str, payload: dict) -> dict`.
Tasks in the sample suite: `kalshi_fee`, `holdout_check`, `protected_refs`, `hypothesis_hash`, `net_pnl`.
Exact semantics are documented at the top of `contract.py`.

## Isolation and anti-tamper behavior

1. Each case runs in a **fresh `python3 -I` child process** in a temporary cwd with a minimal env.
   Only `{"task", "input"}` is sent. Checks, expected values, descriptions, and sealed paths stay in the auditor process.
2. **Manifest lock:** the runner re-hashes `sealed_scenarios.json` and refuses on mismatch (`SEALED_MANIFEST_MISMATCH`).
3. **Tamper scan:** builder source referencing `sealed_scenarios` / `sealed_manifest` files is refused.
4. **Opaque output:** results use shuffled `case_01..N` labels. Feedback leaks only task names and failed output keys, never expected values or inputs.
5. **Satisfaction gate:** weighted checks-passed fraction must be >= 0.95 (default).

## Adding or rotating sealed scenarios (Maya only)

1. Edit `sealed_scenarios.json` (never commit it to the builder workspace; ideally move the sealed
   pair to a separate repo or directory with different OS permissions).
2. Regenerate the manifest SHA-256 and case count (e.g. with Python `hashlib.sha256(open(...,'rb').read()).hexdigest()`).
3. Keep `public_scenarios.json` different from sealed values so smoke tests cannot double as answers.
4. Record the new manifest hash in the study JSON.

## Current limitations (honest scope)

- Same-box file permissions are not an OS sandbox. For production, run the builder as a different
  user / container without read access to the sealed directory. The manifest hash catches edits,
  not reads.
- Scoring is deterministic check-based (no LLM judge). LLM-judge "satisfaction" can be added later
  as a secondary signal, never as the sole gate for real-money changes.
- The sample tasks test factory tooling, not betting edge claims. Point `--builder` at a candidate
  factory module or add a new documented task contract with Maya's approval.
