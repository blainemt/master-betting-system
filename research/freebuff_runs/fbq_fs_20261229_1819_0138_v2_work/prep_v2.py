#!/usr/bin/env python3
"""Copy v1 (0138) pipeline scripts into v2 work dir and patch to NEW stage-5 variants.
v1 report/work are NOT modified. All replacements asserted."""
import pathlib

SRC = pathlib.Path("/workspace/master-betting/research/freebuff_runs/fbq_fs_20261229_1819_0138_work")
DST = pathlib.Path("/workspace/master-betting/research/freebuff_runs/fbq_fs_20261229_1819_0138_v2_work")
OLD_WORK = "fbq_fs_20261229_1819_0138_work"
NEW_WORK = "fbq_fs_20261229_1819_0138_v2_work"

def patch(text, pairs, fname):
    for old, new in pairs:
        n = text.count(old)
        assert n >= 1, f"{fname}: pattern not found: {old[:120]!r}"
        text = text.replace(old, new)
        print(f"{fname}: replaced x{n}: {old[:70]!r}")
    return text

# ---------- build_inputs.py ----------
t = (SRC / "build_inputs.py").read_text()
t = patch(t, [(OLD_WORK, NEW_WORK)], "build_inputs.py")
(DST / "build_inputs.py").write_text(t)

# ---------- bench_wf.py ----------
t = (SRC / "bench_wf.py").read_text()

old_iv = '''IV_COLS = [
    "iv_minvol_b2b", "iv_minvol_blowout", "iv_minvol_close",
    "iv_statvol_slope", "iv_statvol_curv",
    "iv_halfspread_tte", "iv_halfspread_spread",
    "iv_eb_resid_dnp", "iv_eb_resid_injury",
]'''
new_iv = '''IV_COLS = [
    "iv2_eb_slope", "iv2_eb_absdist", "iv2_eb_offset",
    "iv2_track_logit_sq", "iv2_innov_mid_sq", "iv2_innov_ask_asym",
    "iv2_b2b_slope", "iv2_rest_absdist", "iv2_close_slope",
    "iv2_gap_ptsvol", "iv2_gap_minvol", "iv2_absgap_ptsvol",
]'''
assert t.count(old_iv) == 1

old_vf_early = '''VARIANT_FEATS = {
    "MIN_VOL_SCHED": ["iv_minvol_b2b", "iv_minvol_blowout", "iv_minvol_close"],
    "STAT_CURV": ["iv_statvol_slope", "iv_statvol_curv"],
    "PRICE_LIQ": ["iv_halfspread_tte", "iv_halfspread_spread"],
    "EB_AVAIL": ["iv_eb_resid_dnp", "iv_eb_resid_injury"],
}'''
new_vf = '''VARIANT_FEATS = {
    "EB_X_ALT": ["iv2_eb_slope", "iv2_eb_absdist", "iv2_eb_offset"],
    "FORM_X_PRICE": ["iv2_track_logit_sq", "iv2_innov_mid_sq", "iv2_innov_ask_asym"],
    "REST_X_ALT": ["iv2_b2b_slope", "iv2_rest_absdist", "iv2_close_slope"],
    "MODEL_X_VOL": ["iv2_gap_ptsvol", "iv2_gap_minvol", "iv2_absgap_ptsvol"],
}'''
assert t.count(old_vf_early) == 2, t.count(old_vf_early)

old_prods = '''    prod("ss_min_vol", "sr_b2b", "iv_minvol_b2b")
    prod("ss_min_vol", "tc_blowout_rate_prior", "iv_minvol_blowout")
    prod("ss_min_vol", "tc_close_rate_prior", "iv_minvol_close")
    prod("xs_pts_vol", "ac_slope", "iv_statvol_slope")
    prod("xs_pts_vol", "ac_curvature", "iv_statvol_curv")
    prod("pc_half_spread", "ml_tte", "iv_halfspread_tte")
    prod("pc_half_spread", "ml_spread", "iv_halfspread_spread")
    prod("eb_entity_resid", "av_dnp_rate", "iv_eb_resid_dnp")
    prod("eb_entity_resid", "av_injury_flag", "iv_eb_resid_injury")'''
new_prods = '''    # --- v2 stage-5 interactions (all inputs strictly prior/pregame) ---
    prod("eb_entity_resid", "ac_slope", "iv2_eb_slope")
    prod("eb_entity_resid", "ac_abs_line_dist", "iv2_eb_absdist")
    prod("eb_entity_resid", "ac_rung_offset", "iv2_eb_offset")
    prod("ss_stat_track", "pc_logit_sq", "iv2_track_logit_sq")
    prod("ss_stat_innov", "pc_mid_sq", "iv2_innov_mid_sq")
    prod("ss_stat_innov", "pc_ask_asym", "iv2_innov_ask_asym")
    prod("sr_b2b", "ac_slope", "iv2_b2b_slope")
    prod("sr_rest_days", "ac_abs_line_dist", "iv2_rest_absdist")
    prod("tc_close_rate_prior", "ac_slope", "iv2_close_slope")
    prod("ma_gap", "xs_pts_vol", "iv2_gap_ptsvol")
    prod("ma_gap", "ss_min_vol", "iv2_gap_minvol")
    prod("ma_abs_gap", "xs_pts_vol", "iv2_absgap_ptsvol")'''
assert t.count(old_prods) == 1

t = t.replace(old_iv, new_iv)
t = t.replace(old_vf_early, new_vf)
t = t.replace(old_prods, new_prods)

t = patch(t, [
    ('"""Stage-4 interaction features (products of strictly prior-only inputs)."""',
     '"""Stage-5 (v2 refill) interaction features (products of strictly prior-only inputs)."""'),
    ("stage-4 interaction features use strictly prior-only inputs (prior box/contract sequences, schedule flags, alt-rung slopes/curvatures, price half-spread, availability)",
     "stage-5 (v2) interaction features use strictly prior-only inputs, namely: EB entity residual x alt-rung geometry (ac_slope/ac_abs_line_dist/ac_rung_offset, pregame mid only); prior stat track/innovation x price curvature (pc_logit_sq/pc_mid_sq/pc_ask_asym, pregame quotes only); prior schedule (sr_b2b/sr_rest_days/tc_close_rate_prior) x alt-rung geometry; served model gap (ma_gap/ma_abs_gap, pregame) x prior cross-stat/minutes volatility (xs_pts_vol/ss_min_vol)"),
    ("/workspace/master-betting/research/freebuff_runs/fbq_fs_20261229_1819_0138_work/input",
     "/workspace/master-betting/research/freebuff_runs/fbq_fs_20261229_1819_0138_v2_work/input"),
    ('"""FBQ-FS-20261229-1819-0138 bench stage (run on Agent37 Tier 2).\nTests stage-4 interaction features (minutes-uncertainty x schedule regimes, cross-stat\nvol x alt-rung slope/curvature, half-spread x tte/spread, EB residual x availability)',
     '"""FBQ-FS-20261229-1819-0138 v2 refill bench stage (run on Agent37 Tier 2).\nTests NEW stage-5 interaction features (EB residual x alt geometry, prior form x price\ncurvature, schedule x alt geometry, served-model gap x volatility)'),
    ("# NEW variant feature builders (FBQ-FS-20261229-1819-0138)",
     "# variant feature builders (inherited from 0138 v1; v2 adds stage-5 products in add_interaction_features)"),
], "bench_wf.py")
# tag the run as v2 in result notes without changing study id
t = patch(t, [('"variants": list(VARIANT_FEATS.keys()),',
               '"variants": list(VARIANT_FEATS.keys()), "run": "v2_refill_stage5",')],
          "bench_wf.py")
(DST / "bench_wf.py").write_text(t)

# ---------- finalize.py ----------
t = (SRC / "finalize.py").read_text()
t = patch(t, [
    ('"""Finalize FBQ-FS-20261229-1819-0138 ml_feature_models study.',
     '"""Finalize FBQ-FS-20261229-1819-0138 ml_feature_models v2 refill study.'),
    ('REPORT_MD = os.path.join(RUNS, f"{STUDY}_ml_feature_models.md")',
     'REPORT_MD = os.path.join(RUNS, f"{STUDY}_ml_feature_models_v2.md")'),
    ('REPORT_JSON = os.path.join(RUNS, f"{STUDY}_ml_feature_models.json")',
     'REPORT_JSON = os.path.join(RUNS, f"{STUDY}_ml_feature_models_v2.json")'),
    ('    bv = "MIN_VOL_SCHED"\n    for cand in ["MIN_VOL_SCHED", "STAT_CURV", "PRICE_LIQ", "EB_AVAIL"]:',
     '    bv = "EB_X_ALT"\n    for cand in ["EB_X_ALT", "FORM_X_PRICE", "REST_X_ALT", "MODEL_X_VOL"]:'),
    ('A(f"# {STUDY} - ml_feature_models (ALL)")',
     'A(f"# {STUDY} - ml_feature_models (ALL) - v2 refill")'),
], "finalize.py")

t = patch(t, [
    ('A("New variants build on remaining untested audit rows for the ml_feature_models family (not the SS_FORM/EB_BIAS/MIN_DRIFT/SS_COMBO variants tested in study 0018, CROSS_STAT/ALT_CURVE/MODEL_ASK_SHRINK/DNP_VOID tested in study 0045, or SCHEDULE_REST/PRICE_CURVATURE/LIQUIDITY_STRUCTURE/TEAM_CONTEXT tested in study 0066). All are market-anchored causal logistic recalibrations (IRLS, L2=2) on contract over/yes rows.")',
     'A("This is a **v2 refill** of study FBQ-FS-20261229-1819-0138: the v1 run (untracked report `FBQ-FS-20261229-1819-0138_ml_feature_models.md`, variants MIN_VOL_SCHED/STAT_CURV/PRICE_LIQ/EB_AVAIL) is left untouched per the no-overwrite guard, and this refill tests four NEW stage-5 interaction variants not tested in 0018 (SS_FORM/EB_BIAS/MIN_DRIFT/SS_COMBO), 0045 (CROSS_STAT/ALT_CURVE/MODEL_ASK_SHRINK/DNP_VOID), 0066 (SCHEDULE_REST/PRICE_CURVATURE/LIQUIDITY_STRUCTURE/TEAM_CONTEXT), or 0138-v1. All are market-anchored causal logistic recalibrations (IRLS, L2=2) on contract over/yes rows, using the identical walk-forward protocol, datasets and gates as v1 for comparability.")'),
    ('A("| MIN_VOL_SCHED | FBQ-121 second-order; minutes-uncertainty x schedule regimes | Prior minutes vol x b2b / team blowout / team close flags (strictly prior inputs) |")',
     'A("| EB_X_ALT | EB bias (0018) x alt-rung geometry (0045), crossed at stage-5 | EB entity residual (strictly prior main-line outcomes only) x alt-rung slope / abs line distance / rung offset (pregame mid geometry only) |")'),
    ('A("| STAT_CURV | FBQ-504 / FBQ-419 second-order; cross-stat vol x alt-rung slope/curvature | Cross-stat sequence vol x alt-rung slope and curvature (pregame mid only) |")',
     'A("| FORM_X_PRICE | Prior same-stat form (0018) x price curvature (0066), crossed | Prior stat track and innovation (strictly prior box/contract sequence) x logit(mid)^2, mid^2, ask-mid asymmetry (pregame quotes only) |")'),
    ('A("| PRICE_LIQ | FBQ-419 microstructure second-order; half-spread x tte / spread | Half-spread x minutes-to-tip and half-spread x spread (pregame quotes only) |")',
     'A("| REST_X_ALT | Schedule/rest (0066) x alt-rung geometry (0045), crossed | Prior player b2b / rest days / team close rate x alt-rung slope or abs line distance (all strictly prior dates or pregame geometry) |")'),
    ('A("| EB_AVAIL | FBQ-713 / FBQ-145 second-order; EB residual x availability | Empirical-Bayes residual x DNP / injury flag (strictly prior outcomes only) |")',
     'A("| MODEL_X_VOL | Served-model gap (0045) x volatility (0045/0138-v1), crossed | Signed/abs served-model-vs-mid gap (pregame served model_p only) x prior points-stat vol and minutes vol (strictly prior sequences) |")'),
    ('A("Base model: `logit_mid` (historical), `logit_mid + logit_model + has_model` (F3). Candidate = fitted base + variant features with feature-missing indicators and median-0 imputation in train folds. Every variant, dataset, group, subset, metric and baseline is counted in the ledgers below.")',
     'A("Base model: `logit_mid` (historical), `logit_mid + logit_model + has_model` (F3). Candidate = fitted base + variant features; per fold, features are train-median imputed and standardized using train-fold statistics only (`prep_fit_apply`), with a >=5% any-feature coverage gate and >=2% per-feature filter. Every variant, dataset, group, subset, metric and baseline is counted in the ledgers below.")'),
    ('A("1. The market-anchored base already captures most signal; added stage-4 interaction features (minutes-uncertainty x schedule regimes, cross-stat vol x alt-rung slope/curvature, half-spread x tte/spread, EB residual x availability) do not beat fitted base or raw market calibration after multiple-testing correction.")',
     'A("1. The market-anchored base already captures most signal; added stage-5 interaction features (EB residual x alt geometry, prior form x price curvature, schedule x alt geometry, served-model gap x volatility) do not beat fitted base or raw market calibration after multiple-testing correction. The v1 stage-4 variants (MIN_VOL_SCHED/STAT_CURV/PRICE_LIQ/EB_AVAIL) likewise produced no edge, so neither interaction stage rescues the family.")'),
], "finalize.py (report text)")

t = patch(t, [
    ('A(f"| `{STUDY}_ml_feature_models.md` | This report |")',
     'A(f"| `{STUDY}_ml_feature_models_v2.md` | This v2 refill report (v1 report left untouched) |")'),
    ('A(f"| `{STUDY}_ml_feature_models.json` | Compact final metrics JSON (sanitized, no non-finite values) |")',
     'A(f"| `{STUDY}_ml_feature_models_v2.json` | Compact final metrics JSON (sanitized, no non-finite values) |")'),
    (OLD_WORK, NEW_WORK),
    ('A(f"1. Verdict: {verdict}; EDGE=False; no live model change and no bet.")',
     'A(f"1. Verdict: {verdict}; EDGE={verdict_edge}; no live model change and no bet.")'),
    ('"report_md": f"{STUDY}_ml_feature_models.md",',
     '"report_md": f"{STUDY}_ml_feature_models_v2.md", "run": "v2_refill_stage5", "v1_report_preserved": f"{STUDY}_ml_feature_models.md",'),
], "finalize.py (paths)")

(DST / "finalize.py").write_text(t)
print("prep done ->", DST)
for f in ["build_inputs.py", "bench_wf.py", "finalize.py"]:
    print(f, (DST / f).stat().st_size)
