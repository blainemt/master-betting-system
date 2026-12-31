# Lane 85 — Independent Synthetic Audit of the Lane 83 Side-First Role Gate

**Verdict: REPRODUCED.** An independent rebuild of the side-first role gate holds every rechecked rule, rejects all insecure-role and against-lean cases, exposes no live placement path, and reproduces **12 PAPER_PASS / 165 PAPER_REJECT across 177 synthetic cases** with **20/20 deterministic tests passing**.

**Scope and integrity:** research/paper only; synthetic cases only; no real market data, no bets, no orders/RFQs, no databases, no network, no production edits, no secrets. All synthetic dates are on or before `2026-12-26`; no case enters the Dec 28 2026–Feb 25 2027 holdout window. This audit does not import or depend on Lane 83 or Lane 81 files; the gate and case corpus were rebuilt independently from the stated rules. All metrics are synthetic and no real out-of-sample edge is claimed.

## What was rechecked

Each case is a side-first player prop carrying sport, date, ticker, lean, side, `*PROT` tag, role fields, model probability, ask, baseline/alt line, and dollar stake. The independent gate enforces:

1. **Core 6 only:** NBA, NFL, NHL, NCAAB, NCAAF, MLB; all other sports rejected (Soccer, Tennis, UFC included). Ticker prefix must match the labeled sport; sports are processed separately.
2. **Synthetic date cap:** dates after `2026-12-26` rejected; holdout cleared.
3. **Player props only:** non-player markets rejected.
4. **Role / injury:** projected minutes ≥ 25, **or** starter equivalent with no minutes restriction. Missing/NaN minutes reject; restricted starter with sub-25 minutes rejects. Low blowout-bench risk required (`False`/`"low"`). `Out`, `Doubtful`, `Questionable`, `GTD`, `DTD` (including case/space aliases) and just-traded players reject; safe statuses (`Available`, `Probable`, `Healthy`, none) pass.
5. **Side-first direction:** lean OVER requires YES on a **lower** alternate line (`alt < baseline`); lean UNDER requires NO on a **higher** alternate line (`alt > baseline`). Wrong side, wrong alt direction, and equality reject (`R_AGAINST_LEAN`).
6. **0.85 model gate:** `model_p` must be present, numeric, finite, ≥ 0.85, and ≥ side ask; missing/NaN/Inf/bool/string reject.
7. **Exact `*PROT`:** every YES player prop needs exact case-sensitive `*PROT`; missing, lowercase, partial, spaced, or extended tags reject. NO props do not require a tag (harmless extra tag allowed).
8. **Stake dollars:** positive finite numeric dollars only; zero, negative, NaN, ±Inf, booleans, strings, and null reject.
9. **Paper-only:** only `PAPER_PASS` / `PAPER_REJECT` statuses exist; no live placement/order/RFQ function or network module.

## Counts (all synthetic)

| Metric | Result | Lane 83 claim | Match |
|---|---:|---:|---|
| Total cases | 177 | 177 | Yes |
| PAPER_PASS | 12 | 12 | Yes |
| PAPER_REJECT | 165 | 165 | Yes |
| Insecure-role cases rejected | 54 / 54 | 54 / 54 | Yes |
| Against-lean cases rejected | 12 / 12 | 12 / 12 | Yes |
| No live placement path | Yes | Yes | Yes |
| Independent deterministic tests | 20 / 20 | Lane 83 reported 21 / 21 (its own suite) | Audit passes |

Categories (sum 177): pass 12; insecure_role 54; against_lean 12; model_p_missing 12; model_p_low 12; model_p_below_ask 12; prot_invalid 12; stake_invalid 12; non_core_sport 3; after_cutoff 6; non_player_market 6; ticker_sport_mismatch 6; side_invalid 6; no_minutes 6; no_lean 6.

Reason counts: `R_AGAINST_LEAN` 12; `R_BLOWOUT_RISK` 6; `R_DATE_AFTER_2026_12_26` 6; `R_INJURY_STATUS` 30; `R_INSECURE_ROLE` 12; `R_INVALID_LEAN` 6; `R_INVALID_SIDE` 6; `R_INVALID_STAKE` 12; `R_JUST_TRADED` 6; `R_MODEL_P_BELOW_ASK` 18; `R_MODEL_P_LOW` 12; `R_MODEL_P_MISSING` 12; `R_NON_CORE_SPORT` 3; `R_NON_PLAYER_MARKET` 6; `R_NO_MINUTES` 6; `R_PROT_INVALID` 12; `R_TICKER_SPORT_MISMATCH` 6.

## Audit observations

- **Projected minutes:** 25.0 passes, 24.99 and 24.0 with non-starter reject; starter equivalent passes below 25 only when `minutes_restriction = False`; missing/non-finite minutes reject.
- **Injury/trade/risk:** 30 injury-status cases and 6 just-traded cases reject; 6 blowout-risk cases reject; safe statuses pass.
- **Side-first:** all four direction combinations tested directly; only OVER+YES lower alt and UNDER+NO higher alt pass. All 12 against-lean generated cases reject.
- **Model gate:** `0.849` rejects as low; `0.85` passes when ≥ ask; `model_p < ask` rejects (and can co-trigger `R_MODEL_P_LOW` when below both).
- **`*PROT`:** exact `*PROT` accepted on YES; near-miss variants reject; NO accepted without tag.
- **No live path:** `LIVE_TRADING_ENABLED = False`, `LIVE_PATH_NAMES = ()`, no placement/RFQ functions, only paper statuses returned, no network modules in source.

## Risks and limitations

- All 177 cases and results are synthetic; no real OOS hit rate, calibration, or profitability is claimed. Lane 85 verifies rule-gate behavior and count reproduction, not live trading or venue fills.
- Test cases are a designed deterministic matrix (12 pass, 54 role, 12 direction, 99 other reject), so the 12/165 split is a reproduction check of Lane 83's reported synthetic counts, not an outcome estimate.
- The gate is fail-closed on missing model probability, missing minutes, invalid stakes, unknown statuses, and out-of-window dates; no edge or calibration claim is attached to `model_p >= 0.85`.
- Deliverables: `audit_lane83.py`, `test_audit_lane83.py`, `role_gate_cases.csv`, `REPORT.md`.
