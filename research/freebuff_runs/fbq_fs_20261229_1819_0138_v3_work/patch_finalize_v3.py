#!/usr/bin/env python3
import pathlib
p = pathlib.Path(__file__).resolve().parent / "finalize.py"
t = p.read_text()

def rep(old, new, count=1):
    global t
    n = t.count(old)
    assert n == count, f"count={n} for {old[:90]!r}"
    t = t.replace(old, new)

rep('"""Finalize FBQ-FS-20261229-1819-0138 ml_feature_models v2 refill study.',
    '"""Finalize FBQ-FS-20261229-1819-0138 ml_feature_models v3 refill study.')
rep('REPORT_MD = os.path.join(RUNS, f"{STUDY}_ml_feature_models_v2.md")',
    'REPORT_MD = os.path.join(RUNS, f"{STUDY}_ml_feature_models_v3.md")')
rep('REPORT_JSON = os.path.join(RUNS, f"{STUDY}_ml_feature_models_v2.json")',
    'REPORT_JSON = os.path.join(RUNS, f"{STUDY}_ml_feature_models_v3.json")')
rep('''    bv = "EB_X_ALT"
    for cand in ["EB_X_ALT", "FORM_X_PRICE", "REST_X_ALT", "MODEL_X_VOL"]:''',
    '''    bv = "KALMAN_STATE"
    for cand in ["KALMAN_STATE", "MIN_ACCEL", "ALT_ASYM", "EB_HIERARCH"]:''')

rep('A(f"# {STUDY} - ml_feature_models (ALL) - v2 refill")',
    'A(f"# {STUDY} - ml_feature_models (ALL) - v3 refill")')
rep('A("This is a **v2 refill** of study FBQ-FS-20261229-1819-0138: the v1 run (untracked report `FBQ-FS-20261229-1819-0138_ml_feature_models.md`, variants MIN_VOL_SCHED/STAT_CURV/PRICE_LIQ/EB_AVAIL) is left untouched per the no-overwrite guard, and this refill tests four NEW stage-5 interaction variants not tested in 0018 (SS_FORM/EB_BIAS/MIN_DRIFT/SS_COMBO), 0045 (CROSS_STAT/ALT_CURVE/MODEL_ASK_SHRINK/DNP_VOID), 0066 (SCHEDULE_REST/PRICE_CURVATURE/LIQUIDITY_STRUCTURE/TEAM_CONTEXT), or 0138-v1. All are market-anchored causal logistic recalibrations (IRLS, L2=2) on contract over/yes rows, using the identical walk-forward protocol, datasets and gates as v1 for comparability.")',
    'A("This is a **v3 refill** of study FBQ-FS-20261229-1819-0138: the untracked v1 (variants MIN_VOL_SCHED/STAT_CURV/PRICE_LIQ/EB_AVAIL) and v2 (variants EB_X_ALT/FORM_X_PRICE/REST_X_ALT/MODEL_X_VOL) reports are left untouched per the no-overwrite guard, and this refill tests four NEW stage-6 variants (Kalman state, minutes acceleration, alt-curve asymmetry, hierarchical empirical-Bayes) not tested in 0018 (SS_FORM/EB_BIAS/MIN_DRIFT/SS_COMBO), 0045 (CROSS_STAT/ALT_CURVE/MODEL_ASK_SHRINK/DNP_VOID), 0066 (SCHEDULE_REST/PRICE_CURVATURE/LIQUIDITY_STRUCTURE/TEAM_CONTEXT), 0138-v1, or 0138-v2. All are market-anchored causal logistic recalibrations (IRLS, L2=2) on contract over/yes rows, using the identical walk-forward protocol, datasets and gates as v1/v2 for comparability.")')
rep('A("| EB_X_ALT | EB bias (0018) x alt-rung geometry (0045), crossed at stage-5 | EB entity residual (strictly prior main-line outcomes only) x alt-rung slope / abs line distance / rung offset (pregame mid geometry only) |")',
    'A("| KALMAN_STATE | FBQ-368 / FBQ-42; time-series state-space smoothing of prior player form | Causal local-linear-trend Kalman filter on prior player primary-stat sequence: level relative to line, trend z, prior standardized innovation, state sd (all strictly prior rows) |")')
rep('A("| FORM_X_PRICE | Prior same-stat form (0018) x price curvature (0066), crossed | Prior stat track and innovation (strictly prior box/contract sequence) x logit(mid)^2, mid^2, ask-mid asymmetry (pregame quotes only) |")',
    'A("| MIN_ACCEL | FBQ-42 / FBQ-368; second-order minutes regime acceleration | Prior minutes acceleration (m3-m10 drift change), m3/m10 ratio, shocked deviation from m3, and short/long minutes vol ratio (strictly prior rows) |")')
rep('A("| REST_X_ALT | Schedule/rest (0066) x alt-rung geometry (0045), crossed | Prior player b2b / rest days / team close rate x alt-rung slope or abs line distance (all strictly prior dates or pregame geometry) |")',
    'A("| ALT_ASYM | IDEA-375 / FBQ-504; alt-rung curve asymmetry/skew | Pregame mid-only up-slope minus down-slope, normalized skew ratio, and side-specific second-difference curvature across adjacent/gapped rungs |")')
rep('A("| MODEL_X_VOL | Served-model gap (0045) x volatility (0045/0138-v1), crossed | Signed/abs served-model-vs-mid gap (pregame served model_p only) x prior points-stat vol and minutes vol (strictly prior sequences) |")',
    'A("| EB_HIERARCH | FBQ-145; hierarchical player identity across markets | Player-level empirical-Bayes prior residual across markets/rungs (parent), entity-minus-player and series-minus-player gaps, plus recent-5 prior-date player residual (strictly prior dates) |")')
rep('A(f"- **Feature causality:** {lk.get(\'feature_construction\')}; new variants use strictly prior-only inputs (prior box/contract sequences, schedule flags, alt-rung slopes/curvatures, price half-spread, availability); no same-game/current outcome used")',
    'A(f"- **Feature causality:** {lk.get(\'feature_construction\')}; new variants use strictly prior-only inputs (prior box/contract sequences shifted to exclude current game, prior-date EB hierarchy, pregame mid-only alt geometry); no same-game/current outcome used")')
rep('A("1. The market-anchored base already captures most signal; added stage-5 interaction features (EB residual x alt geometry, prior form x price curvature, schedule x alt geometry, served-model gap x volatility) do not beat fitted base or raw market calibration after multiple-testing correction. The v1 stage-4 variants (MIN_VOL_SCHED/STAT_CURV/PRICE_LIQ/EB_AVAIL) likewise produced no edge, so neither interaction stage rescues the family.")',
    'A("1. The market-anchored base already captures most signal; added stage-6 variants (Kalman state, minutes acceleration, alt-curve asymmetry, hierarchical empirical-Bayes) do not beat fitted base or raw market calibration after multiple-testing correction. The v1 stage-4 variants (MIN_VOL_SCHED/STAT_CURV/PRICE_LIQ/EB_AVAIL) and v2 stage-5 interaction variants (EB_X_ALT/FORM_X_PRICE/REST_X_ALT/MODEL_X_VOL) likewise produced no edge, so no tested refill stage rescues the family.")')
rep('A(f"| `{STUDY}_ml_feature_models_v2.md` | This v2 refill report (v1 report left untouched) |")',
    'A(f"| `{STUDY}_ml_feature_models_v3.md` | This v3 refill report (v1 and v2 reports left untouched) |")')
rep('A(f"| `{STUDY}_ml_feature_models_v2.json` | Compact final metrics JSON (sanitized, no non-finite values) |")',
    'A(f"| `{STUDY}_ml_feature_models_v3.json` | Compact final metrics JSON (sanitized, no non-finite values) |")')
rep('fbq_fs_20261229_1819_0138_v2_work', 'fbq_fs_20261229_1819_0138_v3_work', count=t.count('fbq_fs_20261229_1819_0138_v2_work'))
rep('''"report_md": f"{STUDY}_ml_feature_models_v2.md", "run": "v2_refill_stage5", "v1_report_preserved": f"{STUDY}_ml_feature_models.md",''',
    '''"report_md": f"{STUDY}_ml_feature_models_v3.md", "run": "v3_refill_stage6", "v1_report_preserved": f"{STUDY}_ml_feature_models.md", "v2_report_preserved": f"{STUDY}_ml_feature_models_v2.md",''')
p.write_text(t)
print("finalize.py patched")
