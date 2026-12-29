# Lane 42 — Guard holes: NaN stake and YES-side *PROT casing

**Research only. Synthetic data only. Never place bets.** No databases, no port 8787,
no secrets, no network, no git switch/checkout/add/commit/push, no PRs. No files under
`outputs/lane33/`, `outputs/lane34/`, `outputs/lane37/`, or `outputs/lane38/` were
modified; all were read/hashed and loaded read-only from source. Every metric, quote,
probability, stake and date here is **synthetic**; no real out-of-sample edge is claimed.

## 1. Deliverables

- `outputs/lane42/guard_holes.py` — reproduction probes against Lane 33's router,
  Lane 34 / Lane 38 eligibility comparison, research-only guarded wrapper, result builder.
- `outputs/lane42/test_guard_holes.py` — deterministic unit tests.
- `outputs/lane42/guard_results.json` — machine-readable synthetic audit evidence with
  pinned SHA-256 hashes of the source files read from Lane 33, 34, 37 and 38.
- `outputs/lane42/REPORT.md` — this report.

Verification command:

```
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s outputs/lane42 -p 'test_*.py' -v
```

## 2. Method

1. Loaded Lane 33's `gb145_multiplier_audit.py` directly from source via `exec` (no
   import cache, no `__pycache__`, no writes) and called its actual `route`, `check_leg`,
   `make_pool`, `AuditError`, `CAP_USD` and constants.
2. Reproduced the four guard probes reported by Lane 37 and extended them:
   - NaN stake direct check and exposure-cap bypass across every feasible Lane 33
     sport/ladder cell.
   - Side casing / missing-side probes at both `check_leg` and router (`route`) level.
3. Loaded Lane 34's `combo_eligibility.py` and Lane 38's independent gate implementation
   from source read-only; mapped the lane-33 hole inputs into Lane 34 leg payloads and
   evaluated both prepare-eligibility paths (including a two-leg combo with a NaN stake).
4. Demonstrated a **research-only** guarded wrapper (`strict_stake_amount`, `strict_cap`,
   `strict_ledger`, `strict_validate_leg`, `guarded_route`) that pre-validates inputs and
   then delegates to the untouched Lane 33 `route`. Compared valid-input parity on all 21
   feasible Lane 33 cells for both baseline and normal-cap routes.
5. Pinned SHA-256 hashes of every file in outputs/lane33, lane34, lane37, lane38 before/
   after the audit and verified they were unchanged.

## 3. Reproduced vs disputed guard behavior

### 3.1 Verdict

**All Lane 37 guard findings reproduce (4/4 reported probes). Zero disputed guard
findings in scope.** The source files were not modified.

| Lane 37 guard finding | Reproduction | Result |
|---|---|---|
| `stake=float('nan')` passes Lane 33's stake check | `route(..., stake=nan)` returns a slip | **Reproduced** |
| NaN stake disables exposure cap so capped player lands on slip | Normal finite stake excludes capped top player and records it in `skipped_capped`; NaN stake includes capped top player with `skipped_capped=[]` | **Reproduced** |
| `side="yes"` YES player prop without `*PROT` accepted | `check_leg` accepts; `route` accepts and the malformed leg is in the returned slip | **Reproduced** |
| Missing `side` YES player prop without `*PROT` accepted | `check_leg` accepts; `route` accepts and the malformed leg is in the returned slip | **Reproduced** |
| Uppercase `side="YES"` without `*PROT` rejected by `check_leg` | Raises `AuditError` ("YES player prop without *PROT") | **Reproduced** |

The four booleans in `guard_results.json` exactly match
`outputs/lane37/audit_results.json["guard_probes"]`
(`nan_stake_puts_capped_player_on_slip=True`,
`lowercase_yes_without_PROT_accepted=True`,
`missing_side_without_PROT_accepted=True`,
`uppercase_yes_without_PROT_accepted=False`).

### 3.2 Quantitative NaN-stake bypass (synthetic)

- **21/21 feasible Lane 33 sport/ladder cells** (`NBA`: 2, `NFL`: 4, `NHL`: 3,
  `NCAAB`: 4, `NCAAF`: 4, `MLB`: 4) reproduced the bypass:
  - normal finite $5 stake with `{capped_top_player: $25}`: capped top player skipped in
    **21/21** cells;
  - `stake=float('nan')` with the same ledger: capped top player appears on the slip in
    **21/21** cells;
  - **NaN-stake cap-bypass rate = 1.0 (100%)** across feasible cells; `skipped_capped=[]`
    in every bypassed cell.
- Why: Lane 33 checks `stake <= 0` (NaN comparison is False) and
  `ledger.get(player, 0) + stake > cap` (NaN comparison is False), so neither stake
  validation nor cap enforcement rejects NaN.
- Direct probe also reproduces `route(..., stake=nan)` returning a slip with the capped
  player and empty skipped list while the finite-stake control excludes that player.

### 3.3 Side-casing and missing-side probes (synthetic)

`check_leg` acceptance observations on a synthetic Lane 33 leg:

| Case | `side` | `market` ends `*PROT` | `check_leg` result |
|---|---|---|---|
| uppercase YES + *PROT | `"YES"` | yes | accepted |
| uppercase YES no *PROT | `"YES"` | no | rejected (`AuditError`) |
| lowercase yes + *PROT | `"yes"` | yes | accepted |
| lowercase yes no *PROT | `"yes"` | no | **accepted (hole)** |
| mixed case no *PROT | `"Yes"` | no | **accepted (hole)** |
| whitespace side no *PROT | `"YES "` | no | **accepted (hole)** |
| missing side + *PROT | absent | yes | accepted |
| missing side no *PROT | absent | no | **accepted (hole)** |
| None side no *PROT | `None` | no | **accepted (hole)** |

Router-level probes (`route` returns a slip containing the highest-p modified leg):
- `lowercase_yes_without_prot`: `route_accepts=True`, malformed leg in slip.
- `missing_side_without_prot`: `route_accepts=True`, malformed leg in slip.
- `uppercase_yes_without_prot`: `route_accepts=False`, `AuditError` mentions `*PROT`.
- `uppercase_yes_with_prot`: `route_accepts=True`.

Cause: Lane 33's `check_leg` gates `*PROT` only when `leg.get("side") == "YES"` exactly;
any other value or absent side silently bypasses the check.

**Disputed guard findings:** none. (This lane only audits the guard behavior; Lane 37's
multiplier / fill-fair / routing claims are outside this lane's scope and were not
re-adjudicated.)

## 4. Do Lane 34 / Lane 38 eligibility gates already reject the same cases?

**Yes — all three reported Lane 37 hole cases are already rejected by both Lane 34's
`evaluate_leg` and Lane 38's independent gate implementation (3/3 each; 5/5 additional
variants also rejected by both).** They reject at eligibility time before any router or
exposure-cap logic exists.

| Case (Lane 34 schema, synthetic date 2026-12-26) | Lane 34 result | Lane 38 independent result | Both reject? |
|---|---|---|---|
| Baseline valid YES player prop with `*PROT` | ELIGIBLE, `[]` | ELIGIBLE, `[]` | no (control) |
| **NaN stake** (`amount=nan`, currency USD) | INELIGIBLE, `[REJECT_INVALID_STAKE_AMOUNT]` | INELIGIBLE, `[REJECT_INVALID_STAKE_AMOUNT]` | **yes** |
| +inf stake (extra) | INELIGIBLE, `[REJECT_INVALID_STAKE_AMOUNT]` | INELIGIBLE, `[REJECT_INVALID_STAKE_AMOUNT]` | yes |
| **`side="yes"` without `*PROT`** | INELIGIBLE, `[REJECT_INVALID_SIDE]` | INELIGIBLE, `[REJECT_INVALID_SIDE]` | **yes** |
| `side="yes"` with `*PROT` (extra) | INELIGIBLE, `[REJECT_INVALID_SIDE]` | INELIGIBLE, `[REJECT_INVALID_SIDE]` | yes |
| **Missing `side`, no `*PROT`** | INELIGIBLE, `[REJECT_MISSING_FIELD]` | INELIGIBLE, `[REJECT_MISSING_FIELD]` | **yes** |
| `side=None`, no `*PROT` (extra) | INELIGIBLE, `[REJECT_MISSING_FIELD]` | INELIGIBLE, `[REJECT_MISSING_FIELD]` | yes |
| `side="Yes"`, no `*PROT` (extra) | INELIGIBLE, `[REJECT_INVALID_SIDE]` | INELIGIBLE, `[REJECT_INVALID_SIDE]` | yes |
| `side="YES "`, no `*PROT` (extra) | INELIGIBLE, `[REJECT_INVALID_SIDE]` | INELIGIBLE, `[REJECT_INVALID_SIDE]` | yes |
| `side="YES"`, no `*PROT` (control) | INELIGIBLE, `[REJECT_MISSING_PROT_SUFFIX]` | INELIGIBLE, `[REJECT_MISSING_PROT_SUFFIX]` | yes |
| `side="NO"`, no `*PROT` (control) | ELIGIBLE, `[]` | ELIGIBLE, `[]` | no (allowed NO prop) |

Additional combo check: a two-leg combo containing one valid leg and one NaN-stake leg
is **INELIGIBLE in both** Lane 34 `check_combo` and Lane 38 `independent_check_combo`:
combo reason `REJECT_LEG_INELIGIBLE`; in Lane 34 the NaN leg's own reason is
`REJECT_INVALID_STAKE_AMOUNT` while the valid leg stays `ELIGIBLE`.

Important nuance: Lane 34/38 reject lowercase/missing side via strict side validation
(`REJECT_INVALID_SIDE` / `REJECT_MISSING_FIELD`), not via the literal `*PROT` suffix
check. The rejected cases still cannot pass eligibility; uppercase `YES` without `*PROT`
is rejected specifically with `REJECT_MISSING_PROT_SUFFIX`. NO-side player props are
allowed without `*PROT` under the documented rule ("`*PROT` mandatory on every YES player
prop").

Summary counts from `guard_results.json`:

- Reported Lane 37 hole cases: **3** (`nan_stake`, `lowercase_yes_without_prot`,
  `missing_side_without_prot`).
- Rejected by Lane 34: **3/3**; rejected by Lane 38: **3/3**; both: **3/3**.
- Extra variants: **5/5** rejected by both.
- Combo with NaN stake: rejected by both.
- Controls: baseline and NO-side prop eligible in both; uppercase YES without `*PROT`
  rejected by both with `REJECT_MISSING_PROT_SUFFIX`.

## 5. Research-only fix (no live code changed)

Implemented in `guard_holes.py` only as a research wrapper; **no live placement code or
existing lane outputs were modified**.

| Function | Rule |
|---|---|
| `strict_stake_amount(stake)` | Reject bool, non-numeric, NaN, +/-inf, zero, negative; require finite positive dollar amount |
| `strict_cap(cap)` | Reject bool/non-numeric/non-finite/non-positive exposure cap |
| `strict_ledger(ledger)` | Require mapping of non-empty player string to finite non-negative numeric exposure; reject NaN/inf/negative/bool |
| `strict_validate_leg(leg, platform)` | Core-6 sport; ISO date <= `2026-12-26`; finite `p` and `quote` in (0,1); `side` must be explicitly present and exactly `"YES"` or `"NO"` (case/whitespace sensitive); for Kalshi `side=="YES"` the market must end with exact `"*PROT"` |
| `guarded_route(subject, pool, ...)` | Run all strict validators on stake, cap, ledger and every pool leg, then delegate to original Lane 33 `route` with validated inputs |

Fix validation results (synthetic):

- **13/13 fix probes pass.**
  - Rejected with `GuardError`: `stake=nan` (with capped ledger), `+inf`, `-inf`, zero,
    negative, bool, string; `ledger` NaN or negative exposure; `side="yes"` without
    `*PROT`; missing side without `*PROT`; uppercase YES without `*PROT`; mixed-case
    `Yes` without `*PROT`.
- **Valid-behavior parity:** across all **21** feasible Lane 33 sport/ladder cells,
  `guarded_route` returns **21/21 identical** baseline routes to Lane 33 `route`, and
  **21/21 identical** normal finite-stake capped routes; normal capped routes still skip
  the capped top player. Thus the fix closes the holes without changing valid outputs.
- `guard_results.json` confirms audited source file hashes were unchanged before/after
  and no `__pycache__`/`.pyc` was created in Lane 33/34/37/38 directories.

## 6. Verified vs hypothesized

**Verified on synthetic inputs (deterministic, unit-tested):**

- Lane 37's four guard probe observations reproduce exactly, including NaN-stake cap
  bypass in 21/21 feasible sport/ladder cells and lowercase/missing-side `*PROT` bypass
  at both `check_leg` and `route` levels.
- Lane 34 and Lane 38 both reject NaN stake (`REJECT_INVALID_STAKE_AMOUNT`), lowercase
  side (`REJECT_INVALID_SIDE`), and missing side (`REJECT_MISSING_FIELD`), and reject a
  combo containing NaN stake (`REJECT_LEG_INELIGIBLE`); uppercase YES without `*PROT` is
  rejected with `REJECT_MISSING_PROT_SUFFIX`.
- Research-only guarded wrapper rejects all tested malformed inputs (13/13 probes) and
  preserves valid Lane 33 route outputs on 21/21 baseline and 21/21 normal-cap cells.
- Source files under Lane 33/34/37/38 were not modified.

**Hypothesized / not validated:**

- All Lane 33 / Lane 34 / Lane 38 numeric thresholds, probabilities, quotes, profiles,
  penalties, depths, volumes, open interest, dates and cap/stake amounts are synthetic
  policy assumptions.
- No claim is made about real venue behavior, live placement safety, profitability, or
  any real out-of-sample edge. This is a research-only guard checker.

## 7. Preregistered OOS scoring plan (future approved data only; not executed)

1. **Freeze first:** record SHA-256 hashes of this lane's checker, the audited source
   files, and the strict guard rules before collecting any future evaluation sample. Any
   rule change creates a new version and is scored only on subsequent untouched data.
2. **Window:** keep the `2026-12-28..2027-02-25` holdout untouched. Proposed future
   out-of-sample evaluation begins no earlier than **2027-02-26** (or the next approved
   window), in fixed chronological blocks (e.g., weekly), each core-6 sport separately.
3. **Adversarial replay corpus (synthetic/approved-only, no prohibited DBs):** per block
   run deterministic probes covering non-finite stakes (`nan`, `+inf`, `-inf`), non-numeric
   / bool / non-positive stakes, NaN/inf/negative/non-mapping ledgers, side casing/missing/
   null/whitespace variants with and without `*PROT`, `*PROT` suffix casing/whitespace,
   and out-of-range dates (`>= 2026-12-28` rejected). Also run a valid-leg control corpus
   through both the frozen original guard and the research-only guarded wrapper.
4. **Primary endpoints and scoring (all labeled synthetic/shadow unless real data is
   separately approved):**
   - **Malformed-input rejection rate:** fraction of adversarial probes rejected; target
     **100%** for the fixed wrapper (no NaN/exposure-cap leak, no `*PROT` bypass).
   - **Capped-player leak count:** number of slips where a ledger-capped player appears;
     target **0**.
   - **Valid-route parity rate:** exact equality of chosen legs/quotes/caps between the
     fixed wrapper and frozen valid-route baseline on valid inputs; target **100%**.
   - **False-rejection rate:** fraction of valid legs/slips rejected by the fix; report
     with Wilson 95% intervals; target no material increase over frozen control.
   - **Per-category probe counts:** at least 25 probes per category per evaluation block
     and at least 200 valid legs per sport block for inferential claims; smaller samples
     are exploratory only.
   - **Destination audit (if settled outcomes/live logs later approved):** any rejected
     malformed leg that reaches a slip, any cap breach, any `*PROT` bypass, and any
     eligibility-gate disagreement between Lane 34 and Lane 38; report raw counts and
     exact event logs, no post-hoc threshold tuning.
5. **Decision rules:** adopt a guard fix into live code only through a separate reviewed
   change after 100% adversarial rejection, 0 leaked capped players, and 100% valid-route
   parity across the frozen OOS blocks; never place bets, never access prohibited
   databases/port 8787/secrets, and never claim real edge from synthetic results.
