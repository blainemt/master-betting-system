# Lane 46 — Core-6 pre-bet guard checklist (from reproduced Lane 42 / Lane 43 holes)

**Research only. Synthetic data only. Never place bets.** No network, databases, port
8787, secrets, git switch/checkout/add/commit/push, or PRs. No proposition to go live is
made; this is a research-only checklist. No files under `outputs/lane42/`,
`outputs/lane43/`, `outputs/lane45/`, or any `daex247_*` folder were modified or (for
daex247) read; only `outputs/lane46/` was written.

## 1. Deliverables

- `outputs/lane46/prebet_guard_checklist.py` — combined research-only guard checker,
  same-rung exposure substitution, synthetic worked-example builder.
- `outputs/lane46/test_prebet_guard_checklist.py` — deterministic unit tests.
- `outputs/lane46/checklist_results.json` — machine-readable results, worked examples,
  upstream hashes/context.
- `outputs/lane46/REPORT.md` — this report.

Verification:

```
PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest discover -s outputs/lane46 -p 'test_*.py' -v
```

## 2. Upstream context read (read-only)

Read-only inputs were present: `outputs/lane45/`, `outputs/lane42/`,
`outputs/lane43/`. `checklist_results.json` records their hashes and the Lane 45 audit
summary (`ALL_REPRODUCED`, 15/15 claims reproduced, 0 disputed, sources missing `[]`).
The combined checklist applies those reproduced guards; it does not change any upstream
file or live code.

## 3. Checklist rules implemented together

| Step | Guard | Rule | Reject reason codes |
|---|---|---|---|
| 1 | Sport / date | Core 6 only (`NBA`, `NFL`, `NHL`, `NCAAB`, `NCAAF`, `MLB`); ISO date <= `2026-12-26` | `REJECT_NON_CORE_SPORT`, `REJECT_INVALID_DATE`, `REJECT_DATE_AFTER_SYNTHETIC_LIMIT` |
| 2 | Stake | Slip stake required; any leg-level stake checked too. USD only; finite positive non-bool numeric amount. Rejects `NaN`, `±inf`, zero/negative, string/non-numeric, bool (`True` and `False`) | `REJECT_INVALID_STAKE_AMOUNT`, `REJECT_NOT_DOLLAR_STAKE` |
| 3 | Side / `*PROT` | `side` must be exact `"YES"` or `"NO"`. Lowercase/missing/whitespace/mixed/None side is **invalid side** (not unprotected YES). For valid `"YES"` player props `market_ticker` must end exact `"*PROT"`; NO player props and non-player YES markets need no `*PROT` | `REJECT_INVALID_SIDE`, `REJECT_MISSING_PROT_SUFFIX`, `REJECT_INVALID_MARKET_TYPE` |
| 4 | Fill/fair | Both slip `fill_fair` and every leg `fill_fair` required; numeric finite; floor **0.60 inclusive**. Missing is rejected (does not pass) | `REJECT_MISSING_FILL_FAIR`, `REJECT_FILL_FAIR_BELOW_FLOOR`, `REJECT_INVALID_FILL_FAIR` |
| 5 | Protected Picks | Kalshi protected combo must have `protected_picks_enabled == true` | `REJECT_PROTECTED_PICKS_DISABLED` |
| 6 | 16-leg rules | Dabble slips must have **exactly 16** legs (15 or 17 rejected; >16 also leg cap). A Kalshi route presented as a Dabble 16-leg slip (`slip_format == "dabble_16"`) rejects >16 legs | `REJECT_DABBLE_NOT_16`, `REJECT_DABBLE_LEG_CAP` |
| 7 | Exposure cap / rung | If primary player exposure + stake exceeds cap (default synthetic $25), switch to a different player at the **exact same ladder tier**. Candidates on another tier are ignored; tighter tiers (`1000x` tighter than `250x` by tier order `100x < 250x < 500x < 1000x`) are forbidden, never used as fallback. No same-tier substitute -> reject | `EXPOSURE_CAP_SAME_RUNG_PLAYER_SUBSTITUTION`, `REJECT_EXPOSURE_CAP_NO_SAME_RUNG_SUBSTITUTE`, `REJECT_TIGHTER_RUNG_FORBIDDEN` |

All numeric values (stake $5, exposure cap $25, floor .60, synthetic fill/fair, model
probabilities, tier names, dates, cap, etc.) are **synthetic/hypothesized** policy
assumptions, not real data.

## 4. Worked synthetic examples (all six sports)

`checklist_results.json` contains full inputs and outputs. All examples use date
`2026-12-26`.

| Sport | Valid Kalshi protected combo | Valid Dabble 16-leg slip | Exposure swap at 250x cap |
|---|---|---|---|
| NBA | PASS (2 legs; USD $5; fill .74) | PASS (16 legs; USD $5; fill .71) | SUBSTITUTE to same-250x different player; 1000x ignored |
| NFL | PASS | PASS (16 legs) | SUBSTITUTE same 250x |
| NHL | PASS | PASS (16 legs) | SUBSTITUTE same 250x |
| NCAAB | PASS | PASS (16 legs) | SUBSTITUTE same 250x |
| NCAAF | PASS | PASS (16 legs) | SUBSTITUTE same 250x |
| MLB | PASS | PASS (16 legs) | SUBSTITUTE same 250x |

Summary of deterministic results (`checklist_results.json["summary"]`):

- **6/6** valid Kalshi protected combos PASS (one per sport); each has one YES player
  prop with `*PROT` and one valid NO-side prop without `*PROT`.
- **6/6** valid Dabble slips PASS with exactly 16 legs (one per sport).
- **6/6** exposure-swap examples SUBSTITUTE to a different player at the **same 250x
  tier**; all ignore a 1000x tighter candidate; `tighter_rung_used=false`,
  `rung_changed=false`.
- **4/4** positive controls behave as expected: fill/fair exactly `.60` passes; valid
  NO player prop without `*PROT` passes; valid YES game market without `*PROT` passes;
  player under exposure cap needs no swap.
- **27/27** guard-rejection examples reject with the expected reason: 8 malformed stakes
  (NaN, +inf, zero, negative, non-numeric, bool True/False, leg-level NaN), non-USD
  `units`; lowercase/missing/mixed/whitespace side without `*PROT` -> invalid side (not
  missing-*PROT); uppercase YES missing `*PROT` and lowercase `*prot` suffix -> missing
  suffix; missing slip/leg fill_fair; slip/leg fill_fair .599 below floor; NaN/string
  fill_fair invalid; Dabble 15 and 17 legs; Kalshi 17-leg route in Dabble-16 context;
  Protected Picks off; soccer non-core; invalid tier `2000x`.
- **2/2** exposure-swap rejection examples: only tighter candidate available -> reject
  with both no-same-rung and tighter-forbidden reasons; all same-tier candidates also
  capped -> reject with no same-rung reason. Neither selects a leg or uses a tighter rung.

Examples illustrating reported Lane 42 / Lane 43 holes closed here:

- `nan_stake` / `inf_stake` / bool / non-positive / non-numeric -> `REJECT_INVALID_STAKE_AMOUNT`.
- `lowercase_side_yes_without_prot` and `missing_side_without_prot` -> `REJECT_INVALID_SIDE`
  only (not accepted as unprotected YES).
- `missing_slip_fill_fair` / `missing_leg_fill_fair` -> `REJECT_MISSING_FILL_FAIR`;
  `.599` -> `REJECT_FILL_FAIR_BELOW_FLOOR`; `.600` control -> PASS.
- `dabble_15_legs` -> `REJECT_DABBLE_NOT_16`; `kalshi_route_17_legs_in_dabble_16_context`
  -> `REJECT_DABBLE_LEG_CAP`.
- `exposure_only_tighter_available_reject` -> rejected, 1000x ignored, no tighter
  fallback.

## 5. Verified vs hypothesized

**Verified (deterministic, unit-tested, synthetic only):**

- All stake malformed forms are rejected; valid USD $5 passes.
- Lowercase/missing/mixed/whitespace side is rejected as invalid side; valid YES player
  props require exact `*PROT`; NO props and YES game markets pass without `*PROT`.
- Missing/below-.60/invalid fill/fair rejected at slip and leg level; exact `.60` passes.
- Dabble slips require exactly 16 legs; Kalshi routes in Dabble-16 context >16 rejected.
- Exposure-cap substitution picks a different player at the same tier and rejects rather
  than dropping to a tighter rung; under-cap player requires no swap.
- Core-6 sports only; protected picks required on Kalshi; invalid tier/date rejected; all
  six sports have valid Kalshi, Dabble-16 and swap examples.

**Hypothesized / not validated:**

- All numeric guard values (fill/fair floor .60, $5 stake, $25 cap, tier risk ordering,
  dates, synthetic fills/probabilities) are synthetic policy assumptions.
- No real venue behavior, liquidity, fill quality, live placement safety, profitability,
  or real out-of-sample edge is claimed. Do not propose going live; test in shadow only.

## 6. Preregistered OOS scoring plan (not executed; research only)

1. **Freeze first:** pin SHA-256 of this checklist, its rule constants, and the upstream
   reproduced Lane 42/43/45 files before collecting any future evaluation data. Any rule
   change is a new version scored only on subsequent untouched data.
2. **Window:** keep the `2026-12-28..2027-02-25` holdout untouched. Any future evaluation
   begins no earlier than `2027-02-26` (or the next approved window), in fixed
   chronological blocks (weekly), separated by Core 6 sport; no network/prohibited DB
   access unless separately approved; no bets placed.
3. **Corpora:** synthetic/approved adversarial slips covering all malformed stakes,
   side casing/missing/null, `*PROT` suffix casing, missing/edge fill/fair, exact-16
   violations, Kalshi-route-in-Dabble-context, core-6/sport/date, Protected Picks,
   exposure-cap same-rung substitution and tighter-rung-only cases; plus valid Kalshi
   and 16-leg Dabble control slips for each sport.
4. **Primary endpoints (all labeled synthetic/shadow until real data approval):**
   malformed-guard rejection rate (target 100%), missing-fill/fair pass count (target 0),
   fill/fair below .60 accepted count (target 0), invalid-side/unprotected-YES accepted
   count (target 0), Dabble not-exact-16 accepted count (target 0), Kalshi >16 in
   Dabble-16 context accepted count (target 0), tighter-rung substitution count (target
   0), false-rejection rate on valid control slips/sports (report with Wilson 95% CIs).
5. **Sample sizes and inference:** at least 25 probes per guard category and at least 200
   valid legs/slips per sport block for inferential claims (smaller `n` exploratory
   only); report raw `n`, counts/rates, and bootstrap cluster intervals by slate date;
   no post-hoc threshold tuning.
6. **Decision rules:** synthetic results do not authorize live changes or bets. Any
   future live proposal would require separate review, 100% adversarial rejection, 0
   leaks, 100% valid control parity, and a filled preregistered approved window. Never
   access prohibited databases/port 8787/secrets, never place bets, never claim real edge.
