# Lane 83 — Independent Synthetic Audit of the Lane 81 Side-First Role Gate

**Verdict: REPRODUCED.** The independently rebuilt side-first role gate enforces every rechecked rule, rejects all insecure-role and against-lean cases, exposes no live placement path, and reproduces Lane 81's reported **12 PAPER_PASS / 165 PAPER_REJECT across 177 synthetic cases** with **21/21 tests passing**.

**Scope and integrity:** research/paper only, synthetic cases only, no real market data, no bets, no orders/RFQs, no databases, no network, no production edits, no secrets. All dates are synthetic and on or before `2026-12-26`; no case enters the Dec 28 2026–Feb 25 2027 holdout window. This audit does not import or depend on any Lane 81 file; the gate and test corpus were rebuilt from the stated rules.

## What was audited

Each synthetic case is a player prop with sport, date, ticker, lean, side, `*PROT` tag, role fields, model probability, ask, baseline/alt line, and dollar stake. The rebuilt gate applies:

1. **Core 6 only:** NBA, NFL, NHL, NCAAB, NCAAF, MLB; all other sports rejected (`REJECT_NON_CORE_SPORT`). Sport is processed independently; ticker prefix must match the labeled sport.
2. **Synthetic date cap:** dates after `2026-12-26` rejected; holdout window avoided.
3. **Player props only:** non-player markets rejected.
4. **Role threshold:** projected minutes ≥ 25 **or** starter equivalent with no minutes restriction. Missing projected minutes rejected; restricted starter with sub-25 minutes rejected; low blowout-bench risk required; `Out`, `Doubtful`, `Questionable`, `GTD`, `DTD` (including case/space aliases), and just-traded players rejected.
5. **Side-first direction:** lean OVER requires **YES on a lower alternate line** (`alt < baseline`); lean UNDER requires **NO on a higher alternate line** (`alt > baseline`). Wrong side, wrong line direction, or equality is `REJECT_AGAINST_LEAN`.
6. **Model probability:** `model_p` must be present, numeric, finite, ≥ 0.85, and ≥ side ask.
7. **Protected tag:** every YES player prop requires the exact case-sensitive string `*PROT`; missing, lowercase, partial, spaced, or extended tags reject. NO player props do not require the tag (an extra tag does not break NO).
8. **Stakes:** positive finite numeric dollars only; zero, negative, NaN, ±Inf, booleans, strings, and null reject.
9. **Paper-only status:** only `PAPER_PASS` / `PAPER_REJECT` are emitted. No live placement function, no order/RFQ path, no network module, and no safe/live status exists.

## Counts (all synthetic)

| Metric | Result | Lane 81 claim | Match |
|---|---:|---:|---|
| Total cases | 177 | 177 | Yes |
| PAPER_PASS | 12 | 12 | Yes |
| PAPER_REJECT | 165 | 165 | Yes |
| Insecure-role cases rejected | 54 / 54 | 54 / 54 | Yes |
| Against-lean cases rejected | 12 / 12 | 12 / 12 | Yes |
| Live placement path exists | No | No | Yes |
| Deterministic tests passing | 21 / 21 | 26 / 26 (Lane 81's own suite; not required to match) | Audit passes |

Case categories (sum = 177): pass 12; insecure_role 54; against_lean 12; model_p_missing 12; model_p_low 12; model_p_below_ask 12; prot_invalid 12; stake_invalid 12; non_core_sport 3; after_cutoff 6; non_player_market 6; ticker_sport_mismatch 6; side_invalid 6; no_minutes 6; no_lean 6.

## Rule-by-rule audit result

- **Minutes / starter equivalent:** verified boundary at 25.0 (passes), 24.999 and 24.0 with non-starter (reject). Starter equivalent with `minutes_restriction = False` passes even below 25; with a restriction it rejects. Missing/NaN minutes reject.
- **Blowout risk:** `False`/`"low"` passes; `True`/`"high"`/`"medium"`/missing reject.
- **Injury / trade statuses:** all 30 status cases (Out/Doubtful/Questionable/GTD/DTD across 6 sports) and all 6 just-traded cases reject; safe statuses (`Available`, `Probable`, `Healthy`, none) pass.
- **Side-first:** all four direction combinations were tested directly. OVER+YES with lower alt and UNDER+NO with higher alt pass; wrong side, wrong alt direction, and equality reject. All 12 against-lean generated cases reject.
- **Model p:** missing/NaN/Inf/bool/string reject; 0.849 rejects as low; 0.85 passes when ≥ ask; model `p < ask` rejects. Note: the synthetic low `model_p` cases can trigger both `REJECT_MODEL_P_LOW` and `REJECT_MODEL_P_BELOW_ASK` when below both thresholds; expected reject outcome holds.
- **Protected tag:** exact `*PROT` accepted on YES; near-misses rejected; NO works without a tag.
- **Stakes:** all 12 invalid stake variants reject; positive finite dollars pass.
- **Core/date/ticker/market/side:** all non-core sports, after-cutoff dates, ticker mismatches, non-player markets, invalid sides, and missing leans reject.
- **No live path:** `PLACEMENT_ALLOWED = False`, `LIVE_PLACEMENT_METHODS = ()`, `live_placement_paths() == []`, no placement/RFQ/network functions, and every evaluated case returns only a paper status.

## Notes and limitations

- All 177 cases and outcomes are synthetic; no real OOS edge, hit rate, or profitability is claimed. The 12/165 split is a reproduction check of Lane 81's reported synthetic audit counts, not a performance claim.
- The named reference handoff/baseball data and other sports are not used; the audit is a deterministic rule-gate audit only. `no_minutes` and invalid-directions cases are counted as other rejects (not part of the 54 insecure-role category).
- A missing `model_p` is fail-closed; the gate never admits on quote EV. `model_p >= 0.85` is a minimum floor, not evidence of calibration.
- Deliverables: `audit_lane81.py`, `test_audit_lane81.py`, `role_gate_cases.csv`, `REPORT.md`.
