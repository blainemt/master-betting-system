# Lane 110 — Independent Synthetic Audit of the Lane 107 Side-First Role Gate

**Verdict: REPRODUCED.** Independent rebuild confirms every rechecked rule, rejects all insecure-role and against-lean cases, exposes no live placement path, and reproduces **12 PAPER_PASS / 165 PAPER_REJECT across 177 synthetic cases** with **21/21 deterministic tests passing**.

**Scope and integrity:** research/paper only; synthetic cases only; no real market data, bets, orders/RFQs, databases, network, production edits, or secrets. All synthetic dates are ≤ `2026-12-26`; no case enters the Dec 28 2026–Feb 25 2027 holdout window. This audit does not import or depend on Lane 107, Lane 103, Lane 100, Lane 96, Lane 93, Lane 90, Lane 88, Lane 85, Lane 83, or Lane 81 files; the gate and case corpus were rebuilt from the stated rules. All metrics are synthetic; no real out-of-sample edge is claimed.

## Rechecked rules

1. **Core 6 only:** NBA, NFL, NHL, NCAAB, NCAAF, MLB; Soccer, Tennis, UFC, and all other sports reject; ticker prefix must match labeled sport.
2. **Synthetic date cap:** dates after `2026-12-26` reject; holdout avoided.
3. **Player props only:** non-player markets reject.
4. **Role / injury:** projected minutes ≥ 25 **or** starter equivalent with no minutes restriction; missing/non-finite minutes reject; low blowout-bench risk required; `Out`, `Doubtful`, `Questionable`, `GTD`, `DTD` (case/space aliases) and just-traded reject; safe statuses pass.
5. **Side-first direction:** lean OVER requires YES on lower alternate line; lean UNDER requires NO on higher alternate line; wrong side, wrong direction, equality reject.
6. **0.85 model gate:** `model_p` present, numeric, finite, ≥ 0.85, and ≥ ask.
7. **Exact `*PROT`:** required on every YES player prop; near-miss tags reject; NO props exempt.
8. **Dollar stakes:** positive finite numeric only; zero/negative/NaN/±Inf/bool/string/null reject.
9. **Paper-only:** only `PAPER_PASS` / `PAPER_REJECT`; no live route, order, bet, or RFQ function.

## Counts (all synthetic)

| Metric | Result | Lane 107 claim | Match |
|---|---:|---:|---|
| Total cases | 177 | 177 | Yes |
| PAPER_PASS | 12 | 12 | Yes |
| PAPER_REJECT | 165 | 165 | Yes |
| Insecure-role rejected | 54 / 54 | 54 / 54 | Yes |
| Against-lean rejected | 12 / 12 | 12 / 12 | Yes |
| No live placement path | Yes | Yes | Yes |
| Independent tests | 21 / 21 | Lane 107 reported 21 / 21 | Matches |

Categories (sum 177): pass 12; insecure_role 54; against_lean 12; model_p_missing 12; model_p_low 12; model_p_below_ask 12; prot_invalid 12; stake_invalid 12; non_core_sport 3; after_cutoff 6; non_player_market 6; ticker_sport_mismatch 6; side_invalid 6; no_minutes 6; no_lean 6.

Issue counts: `T_AGAINST_LEAN` 12; `T_BLOWOUT_RISK` 6; `T_DATE_AFTER_2026_12_26` 6; `T_INJURY_STATUS` 30; `T_INSECURE_ROLE` 12; `T_INVALID_LEAN` 6; `T_INVALID_SIDE` 6; `T_INVALID_STAKE` 12; `T_JUST_TRADED` 6; `T_MODEL_P_BELOW_ASK` 18; `T_MODEL_P_LOW` 12; `T_MODEL_P_MISSING` 12; `T_NON_CORE_SPORT` 3; `T_NON_PLAYER_MARKET` 6; `T_NO_MINUTES` 6; `T_PROT_INVALID` 12; `T_TICKER_SPORT_MISMATCH` 6.

## Observations and limitations

- Boundaries verified directly: minutes 25.0 passes; 24.99/24.0 with non-starter reject; starter equivalent passes below 25 only without restriction; model 0.849 rejects; 0.85 passes when ≥ ask; any `model_p < ask` rejects; exact `*PROT` accepted only on YES; NO passes without tag; all four side-first quadrants tested.
- All 177 cases are synthetic and constructed as a deterministic rule matrix; the 12/165 split reproduces Lane 107's reported synthetic counts and is not a performance estimate. No real edge, calibration, or profitability is claimed.
- Gate is fail-closed on missing model probability/minutes, invalid stakes, unknown statuses, and out-of-window dates; `model_p >= 0.85` is a floor, not evidence of calibration.
- Deliverables: `audit_lane107.py`, `test_audit_lane107.py`, `role_gate_cases.csv`, `REPORT.md`.
