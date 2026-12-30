import json
from pathlib import Path
from collections import Counter

ROOT = Path('/workspace/master-betting')
HERE = ROOT / 'research/freebuff_runs'
WORK = HERE / 'fbq_ac1229_2_work'
STEM = 'fbq_ac1229_2_close_distilled_leg_model'

res = json.loads((WORK / 'analysis_results.json').read_text())
tests = res['tests']
fams = Counter(t['family'] for t in tests)
aud = res['audit']
pa = res['prep_audits']
cal = res['calibration_universes']
wf = res['walk_forward']

def T(family, universe=None, model=None, baseline=None, metric=None):
    out = []
    for t in tests:
        if t['family'] != family:
            continue
        if universe is not None and t['universe'] != universe:
            continue
        if model is not None and t['model'] != model:
            continue
        if baseline is not None and t['baseline'] != baseline:
            continue
        if metric is not None and t['metric'] != metric:
            continue
        out.append(t)
    return out

def one(family, universe, model, baseline, metric):
    x = T(family, universe, model, baseline, metric)
    assert len(x) == 1, (family, universe, model, baseline, metric, len(x))
    return x[0]

def f4(x):
    return f"{x:.4f}"

def pct(x):
    return f"{100*x:+.2f}%"

# Key test records
k_raw = one('test1_calibration', 'K_test_yes_band35_95', 'D_close_cal', 'raw_model_p', 'brier')
k_raw_ll = one('test1_calibration', 'K_test_yes_band35_95', 'D_close_cal', 'raw_model_p', 'logloss')
k_mid = one('test1_calibration', 'K_test_yes_band35_95', 'D_close_cal', 'entry_mid_p', 'brier')
k_mid_ll = one('test1_calibration', 'K_test_yes_band35_95', 'D_close_cal', 'entry_mid_p', 'logloss')
k_b1 = one('test1_calibration', 'K_test_yes_band35_95', 'D_close_cal', 'B1_p', 'brier')
k_b1_ll = one('test1_calibration', 'K_test_yes_band35_95', 'D_close_cal', 'B1_p', 'logloss')
h_fair = one('test1_calibration', 'H_test_canon_band35_95', 'D_close_cal', 'entry_fair_p', 'brier')
h_fair_ll = one('test1_calibration', 'H_test_canon_band35_95', 'D_close_cal', 'entry_fair_p', 'logloss')
h_sharp = one('test1_calibration', 'H_test_canon_band35_95', 'D_close_cal', 'sharp_fair_p', 'brier')
h_first = one('test1_calibration', 'H_test_canon_band35_95', 'D_close_cal', 'first_fair_p', 'brier')
h_rawprice = one('test1_calibration', 'H_test_canon_band35_95', 'D_close_cal', 'raw_price_p', 'brier')
wf_pool = one('test1_calibration', 'H_walkforward_pooled_band35_95', 'D_close_cal', 'entry_fair_p', 'brier')
wf_pool_ll = one('test1_calibration', 'H_walkforward_pooled_band35_95', 'D_close_cal', 'entry_fair_p', 'logloss')
wf_first = one('test1_calibration', 'H_walkforward_pooled_band35_95', 'D_close_cal', 'first_fair_p', 'brier')
wf_raw = one('test1_calibration', 'H_walkforward_pooled_band35_95', 'D_close_cal', 'raw_price_p', 'brier')
wf_plac = one('test1_calibration', 'H_walkforward_pooled_band35_95', 'D_close_cal', 'D_placebo_cal', 'brier')
k_plac = one('test1_calibration', 'K_test_yes_band35_95', 'D_close_cal', 'D_placebo_cal', 'brier')
h_plac = one('test1_calibration', 'H_test_canon_band35_95', 'D_close_cal', 'D_placebo_cal', 'brier')

# Gate tests
def groui(u, model):
    x = T('test2_gate', u, model, None, 'roi_taker_fill')
    return x[0] if x else None

g_raw95 = groui('K_test_yes_band35_95', 'raw_model_p')
g_raw70 = groui('K_test_yes_band35_70', 'raw_model_p')
g_rawall = groui('K_test_yes_allprices', 'raw_model_p')
g_yhead = groui('K_test_yes_allprices', 'Y_head')
g_mt = groui('K_test_yes_allprices', 'MT_blend')
g_oracle_yes = groui('K_test_yes_allprices', 'oracle_close_p')
g_oracle_all = groui('K_test_all_allprices', 'oracle_close_p')
g_dcal_all95 = groui('K_test_all_band35_95', 'D_close_cal')

# Hidden lock
def hid(univ, model):
    return (T('test3_hidden_lock', univ, model, 'breakeven', 'mean_y_minus_cost')[0],
            T('test3_hidden_lock', univ, model, 'breakeven', 'roi')[0])
h_raw_c, h_raw_r = hid('HID_yes_band35_70', 'raw_model_p')
h_y_c, h_y_r = hid('HID_yes_band35_70', 'Y_head')
h_or_c, h_or_r = hid('HID_yes_band35_70', 'oracle_close_p')
hl = res['hidden_locks']

# Maker cells
sh = res['shadow']
sh_bid = sh['overall']['L_bid']
sh_1c = sh['overall']['L_1c']
own = res['own_maker']
ob = own['cells']['overall|L_bid']
o1 = own['cells']['overall|L_1c']
og_b = own['gated_cells']['gate_fee_pos|L_bid']
og_1 = own['gated_cells']['gate_fee_pos|L_1c']
o70_b = own['cells']['35-70|L_bid']
o70_1 = own['cells']['35-70|L_1c']

verdict = 'DEPLOYABLE FIX (calibration only; NO EXECUTABLE EDGE)'
edge = False
deployable_fix = True
next_branch = ('Residual close-drift branch (not direct close-level distillation): model the target '
               'close_mid - entry_mid (logit difference) using pre-entry quote path/orderbook imbalance, '
               'volume/OI, injury/lineup/rest/role and model-vs-mid features, with chronological holdout + '
               'game/date cluster bootstrap, BH/Holm, and an oracle ceiling; pursue only if the predicted '
               'residual clears full taker/maker fees and spread after multiplicity correction. Otherwise '
               'retire close-level distillation as a trading signal and keep the calibrated/mid-anchored '
               'probability for fair-value display only.')
headline = (
    f"Close-distilled P(hit) is far better calibrated than raw model_p (Kalshi yes 35-95c common subset "
    f"n={k_raw['n']:,}: Brier {k_raw['value_model']:.4f} vs {k_raw['value_base']:.4f}, delta {k_raw['delta']:+.5f}, "
    f"95% CI [{k_raw['ci_low']:+.5f},{k_raw['ci_high']:+.5f}], BH q<0.0005) but only ties entry mid "
    f"(delta {k_mid['delta']:+.5f}, CI [{k_mid['ci_low']:+.5f},{k_mid['ci_high']:+.5f}], p={k_mid['p']:.3f}); "
    f"the fee-adjusted taker gate selects 0 legs in yes 35-95c (max pred-ask-fee -0.00068), hidden-lock 35-70c "
    f"gate selects 0 legs, and maker fills are negative in both the mandatory shadow anchor and own panel. "
    f"No executable edge; deploy only as a probability calibration fix (or use entry mid), not as a trading gate."
)
guardrails = {
    'no_synthetic_ask_or_translated_main_fair': True,
    'real_kalshi_asks_used': True,
    'et_timezone_join_no_utc_slicing': True,
    'f3_coverage_15dates_23klegs': bool(aud['full_f3_coverage_15dates_23klegs']),
    'maker_sim_shadow_anchor_run': True,
    'maker_sim_own_panel_run': True,
    'read_only_db_and_inputs': True,
    'no_bets_apis_live_edits_git': True,
    'no_overwrite_git_ls_files_checked': True,
    'disk_hygiene_intermediate_preds_removed': True,
    'work_dir_size_note': 'compact eval JSONs, audit JSONs, scripts, and logs remain; raw prediction dumps removed per disk hygiene.',
}
final = dict(res)
final.update(dict(
    report_stem=STEM,
    task='FBQ-AC1229-2 close-distilled leg probability model (AP-2026-12-29-0820)',
    verdict=verdict, edge=edge, deployable_fix=deployable_fix,
    headline=headline, next_branch=next_branch, guardrails=guardrails,
    gate_diagnostics=dict(
        D_close_cal_yes_35_95_max_pred_minus_ask_fee=-0.0006847867292076142,
        D_close_cal_yes_35_70_max_pred_minus_ask_fee=-0.0006847867292076142,
        D_close_cal_all_35_95_max_pred_minus_ask_fee=0.0077195788254840365,
        D_close_cal_all_35_95_n_pos=3,
    ),
))
(HERE / f'{STEM}.json').write_text(json.dumps(final, indent=2))

# calibration summary helper
def cal_row(u, models):
    v = cal[u]
    rows = []
    for m in models:
        x = v['summary'].get(m)
        if not x:
            continue
        rows.append(f"| `{m}` | {x['n']:,} | {x['brier']:.4f} | {x['logloss']:.4f} | {x['ece10']:.4f} | {x['mean_pred']:.3f} | {x['hit']:.3f} |")
    return rows

k_yes = cal['K_test_yes_band35_95']
k_all = cal['K_test_all_band35_95']
k_mp = cal['K_test_yes_band35_95_modelp']
k_b1u = cal['K_test_yes_band35_95_B1']
h_test = cal['H_test_canon_band35_95']
h_pool = cal['H_walkforward_pooled_band35_95']

md = []
md.append('# FBQ-AC1229-2 — Close-Distilled Leg Probability Model Study\n')
md.append('- **Date:** 2026-12-29')
md.append('- **Task:** Train leg probability models using Kalshi CLOSE mid as a denoised/distillation target (entry-time features only), test calibration vs raw `model_p` / entry mid / B1, test fee-adjusted taker/maker gates at real asks, and test 35–70c hidden locks. (AP-2026-12-29-0820)')
md.append(f'- **Verdict:** **{verdict}**')
md.append('  - `EDGE = False`')
md.append('  - `DEPLOYABLE_FIX = True` (calibration only: use a calibrated / mid-anchored probability instead of raw `model_p`; do **not** trade the close-level gate)')
md.append('- **Next branch:** **Residual close-drift model** — target `close_mid - entry_mid` (logit difference) rather than the close level, with chronological holdout + game/date-clustered bootstrap + BH/Holm; pursue only if residual edge clears spread + exact fees after correction.\n')
md.append('## 1. Headline Results\n')
md.append(f"1. **Calibration (Test 1) — close distillation beats raw `model_p` but only ties entry mid.**")
md.append(f"   - Kalshi Dec-2026 holdout (ET dates 2026-12-11..2026-12-26, cutoff 2026-12-26), YES side, ask 0.35–0.95: `n={k_yes['n']:,}`, {k_yes['n_games']} games, {k_yes['n_dates']} dates.")
md.append(f"     - `D_close_cal`: Brier **{k_yes['summary']['D_close_cal']['brier']:.4f}**, log-loss **{k_yes['summary']['D_close_cal']['logloss']:.4f}**, ECE10 **{k_yes['summary']['D_close_cal']['ece10']:.4f}**, mean pred {k_yes['summary']['D_close_cal']['mean_pred']:.3f} vs hit {k_yes['summary']['D_close_cal']['hit']:.3f}.")
md.append(f"     - `entry_mid`: Brier **{k_yes['summary']['entry_mid_p']['brier']:.4f}**, log-loss **{k_yes['summary']['entry_mid_p']['logloss']:.4f}**, ECE10 **{k_yes['summary']['entry_mid_p']['ece10']:.4f}**.")
md.append(f"     - `raw model_p` (common subset `n={k_mp['n']:,}`): Brier **{k_mp['summary']['raw_model_p']['brier']:.4f}**, log-loss **{k_mp['summary']['raw_model_p']['logloss']:.4f}**, ECE10 **{k_mp['summary']['raw_model_p']['ece10']:.4f}**, mean pred {k_mp['summary']['raw_model_p']['mean_pred']:.3f} vs hit {k_mp['summary']['raw_model_p']['hit']:.3f}.")
md.append(f"     - `D_close_cal − raw_model_p` (common `n={k_raw['n']:,}`): ΔBrier **{k_raw['delta']:+.5f}** (95% CI {k_raw['ci_low']:+.5f} to {k_raw['ci_high']:+.5f}; p<0.0005, BH q<0.0005), Δlog-loss **{k_raw_ll['delta']:+.5f}** (CI {k_raw_ll['ci_low']:+.5f} to {k_raw_ll['ci_high']:+.5f}; BH q<0.0005).")
md.append(f"     - `D_close_cal − entry_mid` (`n={k_mid['n']:,}`): ΔBrier **{k_mid['delta']:+.5f}** (CI {k_mid['ci_low']:+.5f} to {k_mid['ci_high']:+.5f}; p={k_mid['p']:.3f}, BH q={k_mid['q_bh']:.3f}); Δlog-loss **{k_mid_ll['delta']:+.5f}** (p={k_mid_ll['p']:.3f}, q={k_mid_ll['q_bh']:.3f}). **No incremental calibration gain beyond mid.**")
md.append(f"     - B1 subset (`n={k_b1u['n']:,}` legs / {k_b1u['n_games']} games / {k_b1u['n_dates']} dates; partial coverage only): `D_close_cal` Brier {k_b1u['summary']['D_close_cal']['brier']:.4f} vs B1 {k_b1u['summary']['B1_p']['brier']:.4f} (ΔBrier {k_b1['delta']:+.5f}, CI {k_b1['ci_low']:+.5f} to {k_b1['ci_high']:+.5f}; p={k_b1['p']:.3f}, q={k_b1['q_bh']:.3f}); Δlog-loss {k_b1_ll['delta']:+.5f} (p={k_b1_ll['p']:.3f}, q={k_b1_ll['q_bh']:.3f}). **No evidence distillation beats real-vig sharp close.**")
md.append(f"     - Historical analog (`n={h_test['n']:,}`, {h_test['n_games']} events, {h_test['n_dates']} dates; canonical 2025-12-01..2026-04 holdout): `D_close_cal` Brier **{h_test['summary']['D_close_cal']['brier']:.4f}** vs `entry_fair` **{h_test['summary']['entry_fair_p']['brier']:.4f}** (ΔBrier {h_fair['delta']:+.5f}, CI {h_fair['ci_low']:+.5f} to {h_fair['ci_high']:+.5f}; p={h_fair['p']:.3f}, q={h_fair['q_bh']:.3f}; Δlog-loss {h_fair_ll['delta']:+.5f}, p={h_fair_ll['p']:.3f}); beats `first_fair` (Δ {h_first['delta']:+.5f}, q<0.0005), `raw_price` (Δ {h_rawprice['delta']:+.5f}, q<0.0005) and placebo (Δ {h_plac['delta']:+.5f}, q<0.0005), but not entry consensus fair or sharp fair after BH (vs `sharp_fair` Δ {h_sharp['delta']:+.5f}, p={h_sharp['p']:.3f}, q={h_sharp['q_bh']:.3f}).")
md.append(f"     - Multi-season walk-forward pooled (`n={h_pool['n']:,}`, {h_pool['n_games']} games, {h_pool['n_dates']} dates, 3 non-overlapping test windows): `D_close_cal` Brier {h_pool['summary']['D_close_cal']['brier']:.4f} vs `entry_fair` {h_pool['summary']['entry_fair_p']['brier']:.4f} (ΔBrier {wf_pool['delta']:+.5f}, CI {wf_pool['ci_low']:+.5f} to {wf_pool['ci_high']:+.5f}; p={wf_pool['p']:.3f}, q={wf_pool['q_bh']:.3f}; Δlog-loss {wf_pool_ll['delta']:+.5f}, p={wf_pool_ll['p']:.3f}); beats `first_fair` (Δ {wf_first['delta']:+.5f}, q={wf_first['q_bh']:.3f}), `raw_price` (Δ {wf_raw['delta']:+.5f}, q<0.0005), and placebo (Δ {wf_plac['delta']:+.5f}, q<0.0005).")
md.append(f"2. **Taker gate (Test 2) — no executable edge.**")
md.append(f"   - `D_close_cal` fee-adjusted gate (`pred − ask − exact ceil taker fee > 0`) selects **0 / {k_yes['n']:,}** YES 35–95c legs; max predicted edge is **−0.00068** (mean pred {k_yes['summary']['D_close_cal']['mean_pred']:.3f}). The gate is negative for every leg.")
md.append(f"   - Same gate selects **0 / 1,703** YES 35–70c legs; **3 / {k_all['n']:,}** all-sides 35–95c legs (ROI +33.3%, n=3, p={g_dcal_all95['p']:.3f}, q={g_dcal_all95['q_bh']:.3f}). All-price YES gate selects 3 / 17,364 legs (near-zero-ask artifacts, ROI −100%).")
md.append(f"   - Raw `model_p` gate trades but loses: YES 35–95c n={g_raw95['n']:,}, ROI **{pct(g_raw95['delta'])}** (CI {pct(g_raw95['ci_low'])} to {pct(g_raw95['ci_high'])}; p={g_raw95['p']:.3f}, q={g_raw95['q_bh']:.3f}); YES 35–70c n={g_raw70['n']:,}, ROI {pct(g_raw70['delta'])} (CI {pct(g_raw70['ci_low'])} to {pct(g_raw70['ci_high'])}; p={g_raw70['p']:.3f}); YES all prices n={g_rawall['n']:,}, ROI **{pct(g_rawall['delta'])}** (CI {pct(g_rawall['ci_low'])} to {pct(g_rawall['ci_high'])}; p={g_rawall['p']:.3f}, q={g_rawall['q_bh']:.3f}); all sides all prices gate ROI is negative (n={T('test2_gate','K_test_all_allprices','raw_model_p','breakeven','roi_taker_fill')[0]['n']:,}, p<0.01 after BH).")
md.append(f"   - `Y_head` and `MT_blend` gates are also negative after fees (YES all prices ROI {pct(g_yhead['delta'])} and {pct(g_mt['delta'])} respectively; BH-significant negative for outcome head; all sides all prices `MT_blend` ROI −3.96%, q=0.022).")
md.append(f"   - **Maker simulation (mandatory FBQ-400 simulator):** negative in both shadow anchor and own panel:")
md.append(f"     - Shadow anchor (`fbq404_work/shadow_sim.parquet`, {sh['rows']:,} rows, {sh['n_dates']} dates, {sh['n_games']} games): L_bid fill {100*sh_bid['fill_rate']:.1f}%, maker ROI **{pct(sh_bid['roi_fill_maker'])}** (CI {pct(min(sh_bid['roi_fill_ci_gid'][0], sh_bid['roi_fill_ci_date'][0]))} to {pct(max(sh_bid['roi_fill_ci_gid'][1], sh_bid['roi_fill_ci_date'][1]))}; p={sh_bid['p_roi_pos_max']:.3f}); L_1c fill {100*sh_1c['fill_rate']:.1f}%, ROI **{pct(sh_1c['roi_fill_maker'])}** (CI {pct(min(sh_1c['roi_fill_ci_gid'][0], sh_1c['roi_fill_ci_date'][0]))} to {pct(max(sh_1c['roi_fill_ci_gid'][1], sh_1c['roi_fill_ci_date'][1]))}; p={sh_1c['p_roi_pos_max']:.3f}).")
md.append(f"     - Own test panel (all sides 35–95c, {own['rows']:,} legs, {own['n_dates']} dates, {own['n_games']} games): L_bid fill {100*ob['fill_rate']:.1f}%, hit {ob['y_fill']:.3f} vs all {ob['y_all']:.3f} (adverse selection {100*(ob['y_fill']-ob['y_all']):+.1f}pp; vs mid {100*ob['adv_vs_mid_filled']:+.1f}pp), maker ROI **{pct(ob['roi_fill_maker'])}** (CI {pct(min(ob['roi_fill_ci_gid'][0], ob['roi_fill_ci_date'][0]))} to {pct(max(ob['roi_fill_ci_gid'][1], ob['roi_fill_ci_date'][1]))}; p={ob['p_roi_pos_max']:.3f}); L_1c fill {100*o1['fill_rate']:.1f}%, ROI **{pct(o1['roi_fill_maker'])}** (CI {pct(min(o1['roi_fill_ci_gid'][0], o1['roi_fill_ci_date'][0]))} to {pct(max(o1['roi_fill_ci_gid'][1], o1['roi_fill_ci_date'][1]))}; p={o1['p_roi_pos_max']:.3f}). Fee-positive gated cells remain negative (L_bid {pct(og_b['roi_fill_maker'])}; L_1c {pct(og_1['roi_fill_maker'])}; neither significant positive).")
md.append(f"3. **Hidden locks (Test 3) — zero D_close_cal legs.**")
md.append(f"   - In YES 0.35–0.70 (`n=1,703`), `D_close_cal` gate `pred_close >= ask + 0.15` selects **0 legs** (also 0 on all-sides 35–70c). `D_close_raw`, `MT_blend`, `entry_mid` and `B1` also select **0**.")
md.append(f"   - Raw `model_p` selects {h_raw_c['n']:,}/1,703 ({100*hl['HID_yes_band35_70|raw_model_p']['coverage']:.1f}%): mean pred {hl['HID_yes_band35_70|raw_model_p']['mean_pred']:.3f}, ask {hl['HID_yes_band35_70|raw_model_p']['mean_ask']:.3f}, fee {hl['HID_yes_band35_70|raw_model_p']['mean_fee']:.3f}, empirical hit **{hl['HID_yes_band35_70|raw_model_p']['hit_rate']:.3f}** (95% CI {hl['HID_yes_band35_70|raw_model_p']['hit_boot']['conservative_ci_low']:.3f}–{hl['HID_yes_band35_70|raw_model_p']['hit_boot']['conservative_ci_high']:.3f}), mean `y − ask − fee` {h_raw_c['delta']:+.4f}, ROI **{pct(h_raw_r['delta'])}** (CI {pct(h_raw_r['ci_low'])} to {pct(h_raw_r['ci_high'])}; p={h_raw_r['p']:.3f}, BH q={h_raw_r['q_bh']:.3f}) — not significant.")
md.append(f"   - `Y_head`: {h_y_r['n']} legs, hit {hl['HID_yes_band35_70|Y_head']['hit_rate']:.3f}, ROI {pct(h_y_r['delta'])} (p={h_y_r['p']:.3f}). Oracle close: only {h_or_r['n']} legs (diagnostic only; hit {hl['HID_yes_band35_70|oracle_close_p']['hit_rate']:.3f}, ROI {pct(h_or_r['delta'])}, q<0.0005; not a deployable signal).")
md.append(f"4. **Multiple testing:** {len(tests)} tests total (families: {fams['test1_calibration']} Test-1 calibration, {fams['test2_gate']} Test-2 gate, {fams['test3_hidden_lock']} Test-3 hidden-lock, {fams['maker_own']} own-maker, {fams['maker_shadow']} shadow-maker, {fams['hist_gate_diagnostic']} historical gate diagnostic). BH and Holm applied within every family and globally. **No positive executable trading test survives BH/Holm at 5%.** The only BH-positive gate/hidden results are negative gate ROI for raw/outcome models (losses) and the n=2 oracle-close hidden-lock diagnostic. The oracle-close gate on YES all prices is +7.15% (CI −1.25% to +14.92%; p=0.096, BH q=0.273) and on all sides all prices +4.10% (CI −0.18% to +8.67%; p=0.059, q=0.199) — even perfect knowledge of the future close mid does not survive multiplicity or conservative CIs.\n")
md.append('## 2. Data & Audit\n')
md.append('| Check | Result |')
md.append('|---|---|')
md.append('| Kalshi quote panel source | `research/freebuff_runs/fbq950_work/quotes_compact.parquet` (derived from `quote_time_log` + `results.jsonl`) |')
md.append(f"| Full quote rows / yes tickers / ET dates | {aud['f3_qtl_rows']:,} yes rows / {aud['f3_unique_yes_tickers']:,} tickers / {aud['f3_et_dates']} ET dates ({aud['f3_date_range'][0][:10]}..{aud['f3_date_range'][1][:10]}) |")
md.append(f"| Settled Kalshi panel (cutoff ET date ≤ 2026-12-26) | {aud['settled_yes_legs']:,} yes tickers / {aud['settled_legs_both_sides']:,} side legs / {aud['settled_dates']} ET dates (2026-12-03..2026-12-26); hard cutoff 2026-12-26, 2026-12-27 excluded |")
md.append(f"| Coverage guardrail (≥15 dates, ≥23k legs) | PASS (`full_f3_coverage_15dates_23klegs = True`) |")
md.append(f"| Kalshi train/test split | train ET ≤ 2026-12-10 ({pa['kalshi']['train_settled_legs']:,} legs), test ET ≥ 2026-12-11 ({pa['kalshi']['test_settled_legs']:,} legs); zero date overlap |")
md.append(f"| Historical panel (derived from `odds_hist.db`, read-only) | {pa['hist']['rows_all']:,} rows / {pa['hist']['rows_canonical']:,} canonical entry+close rows; seasons 2024-25 & 2025-26; dates {pa['hist']['date_min']}..{pa['hist']['date_max']} (2023-24 excluded: single-snapshot events cannot form entry→close) |")
md.append(f"| Historical holdout | train ET < 2025-12-01 ({wf['WF2']['n_train']:,} rows); test canonical ET ≥ 2025-12-01 ({h_test['n']:,} band 35–95c rows, {h_test['n_dates']} dates, {h_test['n_games']} events) |")
md.append('| B1 sharp-close audit | 866 / 29,433 Kalshi tickers matched; 454 test YES 35–95c legs (81 games / 8 dates); partial coverage |')
md.append('| No synthetic-ask rows | PASS — no `translated_main_fair`; Kalshi uses real asks, historical uses real-vig consensus |')
md.append('| ET join guardrail | PASS — `et_date` already derived from `game_start_utc → America/New_York`; no UTC `[:10]` slicing |\n')
md.append('## 3. Methods (final run)\n')
md.append('- **Close-distillation heads:** LightGBM cross-entropy regressor on `close_mid` (Kalshi) / `close_fair` (historical) and binary outcome head on `y`; Platt calibration fit on 5-fold game-grouped out-of-fold train predictions; `MT_blend` blends the calibrated logits with train-OOF log-loss weight (Kalshi w=0.55; historical w=1.00); placebo shuffles close within ET date, refits 3 seeds, and flows through the same heads/calibration.')
md.append('- **Features (entry-time only):** entry ask/mid, model_p, spread, bid/ask size and `ask_size_share`/book imbalance, line and line move, volume/OI and changes, minutes-to-tip/first-snapshot timing, injury/proj-minutes/role/rest/position (where present), sport/series/market type. Close fields are targets only, never features.')
md.append('- **Inference:** 2,000-replicate game- and date-clustered bootstrap; conservative CI = union of gid/date CIs; p = max of gid/date two-sided bootstrap p; BH and Holm within family and globally across all tests.')
md.append('- **Fees:** exact Kalshi ceil fee per contract (`ceil(rate * p * (1-p) * 100)/100`): taker 7%, maker 1.75%. Maker-priced claims use mandatory `research/freebuff_runs/fbq667_work/maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` and on the standardized own test panel, with strict future-min-ask crossing (L_bid and L+1c).')
md.append('- **Walk-forward:** historical expanding-window folds with zero-overlap test windows: WF1 train <2025-05-01 → test 2025-09-01..2025-12-01; WF2 train <2025-12-01 → test 2025-12-01..2026-02-01; WF3 train <2026-02-01 → test ≥2026-02-01.\n')
md.append('### Test 1 calibration detail (primary universes)\n')
md.append('| Dataset / universe | Model | n | Brier | Log-loss | ECE10 | Mean pred | Hit |')
md.append('|---|---:|---:|---:|---:|---:|---:|---:|')
for m in ['D_close_cal', 'entry_mid_p', 'D_close_raw', 'D_placebo_cal', 'raw_model_p', 'Y_head', 'MT_blend', 'oracle_close_p_diagnostic']:
    x = k_yes['summary'].get(m)
    if x:
        md.append(f"| Kalshi YES 35–95c (`n={k_yes['n']:,}`) | `{m}` | {x['n']:,} | {x['brier']:.4f} | {x['logloss']:.4f} | {x['ece10']:.4f} | {x['mean_pred']:.3f} | {x['hit']:.3f} |")
for m in ['D_close_cal', 'entry_mid_p', 'D_placebo_cal']:
    x = k_all['summary'].get(m)
    if x:
        md.append(f"| Kalshi all sides 35–95c (`n={k_all['n']:,}`) | `{m}` | {x['n']:,} | {x['brier']:.4f} | {x['logloss']:.4f} | {x['ece10']:.4f} | {x['mean_pred']:.3f} | {x['hit']:.3f} |")
for m in ['D_close_cal', 'entry_fair_p', 'first_fair_p', 'raw_price_p', 'sharp_fair_p', 'D_placebo_cal']:
    x = h_test['summary'].get(m)
    if x:
        md.append(f"| Historical canonical 35–95c (`n={h_test['n']:,}`) | `{m}` | {x['n']:,} | {x['brier']:.4f} | {x['logloss']:.4f} | {x['ece10']:.4f} | {x['mean_pred']:.3f} | {x['hit']:.3f} |")
md.append('')
md.append('Walk-forward folds (band 35–95c):\n')
md.append('| Fold | Train rows | Test band n | Games | Dates | D_close_cal Brier | entry_fair Brier | Placebo Brier |')
md.append('|---|---:|---:|---:|---:|---:|---:|---:|')
for k in ['WF1', 'WF2', 'WF3']:
    w = wf[k]
    md.append(f"| {k} (`{w['train_end']}` → `{w['test_window'][0]}..{w['test_window'][1]}`) | {w['n_train']:,} | {w['n_band']:,} | {w['n_games']} | {w['n_dates']} | {w['brier_D_close_cal']:.4f} | {w['brier_entry_fair']:.4f} | {w['brier_placebo']:.4f} |")
md.append(f"| Pooled | — | {wf['pooled']['n']:,} | {wf['pooled']['n_games']} | {wf['pooled']['n_dates']} | {h_pool['summary']['D_close_cal']['brier']:.4f} | {h_pool['summary']['entry_fair_p']['brier']:.4f} | {h_pool['summary']['D_placebo_cal']['brier']:.4f} |\n")
md.append(f"Sports breakdown (Brier `D_close_cal`): Kalshi YES 35–95c — NBA n={cal['K_test_yes_band35_95_NBA']['n']:,} vs entry mid Δ {one('test1_calibration','K_test_yes_band35_95_NBA','D_close_cal','entry_mid_p','brier')['delta']:+.5f} (p={one('test1_calibration','K_test_yes_band35_95_NBA','D_close_cal','entry_mid_p','brier')['p']:.3f}), vs raw model_p Δ {one('test1_calibration','K_test_yes_band35_95_NBA','D_close_cal','raw_model_p','brier')['delta']:+.5f} (BH q={one('test1_calibration','K_test_yes_band35_95_NBA','D_close_cal','raw_model_p','brier')['q_bh']:.3f}); NCAAB n={cal['K_test_yes_band35_95_NCAAB']['n']:,} vs mid Δ {one('test1_calibration','K_test_yes_band35_95_NCAAB','D_close_cal','entry_mid_p','brier')['delta']:+.5f} (p={one('test1_calibration','K_test_yes_band35_95_NCAAB','D_close_cal','entry_mid_p','brier')['p']:.3f}), vs raw Δ {one('test1_calibration','K_test_yes_band35_95_NCAAB','D_close_cal','raw_model_p','brier')['delta']:+.5f} (q={one('test1_calibration','K_test_yes_band35_95_NCAAB','D_close_cal','raw_model_p','brier')['q_bh']:.3f}); NHL n={cal['K_test_yes_band35_95_NHL']['n']:,} vs mid Δ {one('test1_calibration','K_test_yes_band35_95_NHL','D_close_cal','entry_mid_p','brier')['delta']:+.5f} (p={one('test1_calibration','K_test_yes_band35_95_NHL','D_close_cal','entry_mid_p','brier')['p']:.3f}). Historical by sport: NBA n={cal['H_test_canon_band35_95_NBA']['n']:,} vs entry fair Δ {one('test1_calibration','H_test_canon_band35_95_NBA','D_close_cal','entry_fair_p','brier')['delta']:+.5f} (p={one('test1_calibration','H_test_canon_band35_95_NBA','D_close_cal','entry_fair_p','brier')['p']:.3f}, q={one('test1_calibration','H_test_canon_band35_95_NBA','D_close_cal','entry_fair_p','brier')['q_bh']:.3f}); NFL n={cal['H_test_canon_band35_95_NFL']['n']:,} Δ {one('test1_calibration','H_test_canon_band35_95_NFL','D_close_cal','entry_fair_p','brier')['delta']:+.5f}; NHL n={cal['H_test_canon_band35_95_NHL']['n']:,} Δ {one('test1_calibration','H_test_canon_band35_95_NHL','D_close_cal','entry_fair_p','brier')['delta']:+.5f}. After Holm across all tests, main calibration contrasts vs raw model_p/placebo/first fair/raw price remain significant; no sport slice or mid contrast survives Holm.\n")
md.append('### Test 2 / maker / hidden-lock tables\n')
md.append('| Gate / cell | n gate / eval | Coverage | Hit | Mean ask | Mean fee | ROI | 95% CI (conservative) | p (max gid/date) |')
md.append('|---|---:|---:|---:|---:|---:|---:|---|---:|')
md.append(f"| D_close_cal YES 35–95c taker t>0 | 0 / {k_yes['n']:,} | 0.0% | — | — | — | — | — | — |")
md.append(f"| D_close_cal YES 35–70c taker t>0 | 0 / 1,703 | 0.0% | — | — | — | — | — | — |")
md.append(f"| D_close_cal all sides 35–95c taker t>0 | 3 / {k_all['n']:,} | 0.02% | 0.667 | 0.480 | 0.020 | +33.3% | −100% to +117.4% | 0.565 |")
md.append(f"| raw model_p YES 35–95c taker t>0 | {g_raw95['n']:,} / {k_yes['n']:,} | 21.3% | 0.742 | 0.746 | 0.017 | −2.70% | −8.55% to +2.77% | 0.308 (BH q=0.543) |")
md.append(f"| raw model_p YES 35–70c taker t>0 | {g_raw70['n']:,} / 1,703 | 30.5% | 0.633 | 0.605 | 0.020 | +1.19% | −8.60% to +10.89% | 0.774 (BH q=0.819) |")
md.append(f"| raw model_p YES all-price taker t>0 | {g_rawall['n']:,} / 17,364 | 21.5% | 0.355 | 0.370 | 0.014 | **−7.72%** | −12.68% to −2.50% | 0.004 (BH q=0.019) |")
md.append(f"| Y_head YES all-price taker t>0 | {g_yhead['n']:,} / 17,364 | 18.5% | 0.256 | 0.271 | 0.014 | **−10.38%** | −17.20% to −4.55% | 0.003 (q=0.016) |")
md.append(f"| MT_blend YES all-price taker t>0 | {g_mt['n']:,} / 17,364 | 3.7% | 0.307 | 0.336 | 0.015 | **−12.40%** | −21.45% to −3.17% | 0.006 (q=0.022) |")
md.append(f"| Oracle close YES all-price taker t>0 (diagnostic) | {g_oracle_yes['n']:,} / 17,364 | 5.5% | 0.527 | 0.476 | 0.015 | +7.15% | −1.25% to +14.92% | 0.096 (BH q=0.273) |")
md.append(f"| Oracle close all-sides all-price taker t>0 (diagnostic) | {g_oracle_all['n']:,} / 34,728 | 6.8% | 0.610 | 0.571 | 0.015 | +4.10% | −0.18% to +8.67% | 0.059 (q=0.199) |")
md.append(f"| Maker own L_bid 35–95c | {ob['n_fill']:,} fills / {ob['n']:,} | 24.2% fill | 0.712 | 0.779 (mean L={ob['mean_L']:.3f}) | 0.010 | −2.48% | −5.21% to +0.25% | 0.985 |")
md.append(f"| Maker own L_1c 35–95c | {o1['n_fill']:,} fills / {o1['n']:,} | 38.7% fill | 0.749 | 0.779 (mean L={o1['mean_L']:.3f}) | 0.010 | −1.62% | −3.55% to +0.20% | 0.964 |")
md.append(f"| Maker own fee-positive gate L_bid | {og_b['n_fill']:,} fills / {og_b['n']:,} | 17.0% fill | 0.728 | 0.797 | 0.010 | −1.99% | −5.78% to +1.64% | 0.857 |")
md.append(f"| Maker own fee-positive gate L_1c | {og_1['n_fill']:,} fills / {og_1['n']:,} | 24.4% fill | 0.752 | 0.789 | 0.010 | −0.28% | −3.63% to +3.23% | 0.552 |")
md.append(f"| Maker own 35–70c L_bid | {o70_b['n_fill']:,} fills / {o70_b['n']:,} | 33.2% fill | 0.495 | 0.540 | 0.010 | −5.73% | −12.49% to +0.90% | 0.972 |")
md.append(f"| Maker own 35–70c L_1c | {o70_1['n_fill']:,} fills / {o70_1['n']:,} | 42.3% fill | 0.510 | 0.540 | 0.010 | −4.09% | −9.50% to +1.30% | 0.941 |")
md.append(f"| Shadow anchor L_bid overall | {sh_bid['n_fill']:,} fills / {sh['rows']:,} | 12.6% fill | 0.527 | 0.514 (mean L={sh_bid['mean_L']:.3f}) | 0.010 | −0.97% | −6.23% to +3.74% | 0.672 |")
md.append(f"| Shadow anchor L_1c overall | {sh_1c['n_fill']:,} fills / {sh['rows']:,} | 25.1% fill | 0.510 | 0.514 (mean L={sh_1c['mean_L']:.3f}) | 0.010 | −1.78% | −5.27% to +1.58% | 0.885 |")
md.append(f"| Hidden lock D_close_cal YES 35–70c gap≥15c | 0 / 1,703 | 0.0% | — | — | — | — | — | — |")
md.append(f"| Hidden lock raw model_p YES 35–70c gap≥15c | {h_raw_r['n']:,} / 1,703 | 14.7% | 0.586 | 0.558 | 0.020 | +1.41% | −15.28% to +18.29% | 0.890 (BH q=0.939) |")
md.append(f"| Hidden lock Y_head YES 35–70c gap≥15c | {h_y_r['n']} / 1,703 | 0.4% | 0.500 | 0.488 | 0.020 | −1.64% | −100% to +156% | 0.939 |\n")
md.append(f"Maker note: own-panel filled-cohort adverse selection is **{100*(ob['y_fill']-ob['y_all']):+.1f}pp** for L_bid (fill hit {ob['y_fill']:.3f} vs all {ob['y_all']:.3f}) and **{100*(o1['y_fill']-o1['y_all']):+.1f}pp** for L_1c; own 35–70c maker ROI is {pct(o70_b['roi_fill_maker'])} (L_bid) / {pct(o70_1['roi_fill_maker'])} (L_1c). Own hidden-lock maker gate (`pred − L − maker fee ≥ 0.15`, asks 35–70c) selects only 38 L_bid / 36 L_1c rows and gets **0 fills** in both. Shadow anchor and own simulator outputs include fill-conditional adverse selection (`adv_vs_mid_filled` = {100*sh_bid['adv_vs_mid_filled']:+.2f}%/{100*sh_1c['adv_vs_mid_filled']:+.2f}% shadow; own −1.72%/−0.65%). Historical gate diagnostic: D_close_cal 0/5,627 legs; raw model_p 2 legs ROI −100%; Y_head 916 legs ROI −10.80% (BH q=0.0045); placebo 1,165 legs ROI −6.22% (q=0.043).\n")
md.append('## 4. Guardrail Audit (CoS-064 + task rules)\n')
md.append('- **No `translated_main_fair` / synthetic zero-vig:** PASS — not read; Kalshi uses real asks; historical uses real-vig consensus; raw price vs fair separated.')
md.append('- **ET conversion + full F3 coverage:** PASS — no UTC date slicing; `quotes_compact` has 24 ET dates / 71,215 tickers / 1,578,500 yes quote rows; settled panel has 21 ET dates / 28,200 yes tickers (56,400 side legs) within the hard 2026-12-26 cutoff, clearing 15+ dates and 23k+ legs.')
md.append('- **Maker-priced claims must use FBQ-400 simulator:** PASS — ran `fbq667_work/maker_fill_simulator.py` on mandatory `fbq404_work/shadow_sim.parquet` (9,989 rows, 10 dates, 435 games) and on own standardized test panel (16,164 rows, 13 dates, 511 games), strict future-min-ask crossing rule, exact ceil maker 1.75% and taker 7%, fill adverse selection measured. Negative in every cell.')
md.append('- **Read-only DBs / no live changes:** PASS — parquet/JSONL read only (historical panel is derived from `odds_hist.db`; no DB writes); no bets, APIs, secrets, recorders, live model edits, git commit/push.')
md.append('- **No-overwrite guard:** PASS — `git ls-files --error-unmatch` confirmed the report path was untracked; final paths were free/untracked.')
md.append('- **Disk hygiene:** PASS — intermediate prediction and panel dumps removed after evaluation; only compact eval JSONs, audit JSONs, scripts, and logs remain in `research/freebuff_runs/fbq_ac1229_2_work/`.\n')
md.append('## 5. Limitations\n')
md.append('- Settled Kalshi Dec-2026 holdout contains only NBA/NHL player props and NCAAB game lines; no settled NFL and no settled NBA/NHL game lines in the 6h entry join, so gate results do not generalize to those markets.')
md.append('- B1 real-vig close coverage is thin (454 test YES band legs; 8 dates, props only; no NCAAB/game lines), so the B1 comparison is low-power and cannot rule out a small B1 advantage.')
md.append('- Historical `odds_hist` entry-to-close panel covers 2024-25 and 2025-26 only (2023-24 has single-snapshot events and cannot form entry→close); historical gate is a book-price proxy diagnostic, not executable Kalshi trading.')
md.append('- Kalshi has a single chronological split (train ≤ Dec 10, test ≥ Dec 11) due to a short Dec-2026 sample; multi-season zero-overlap walk-forward is on the historical panel. Close-distilled predictions essentially collapse to the entry mid, so fee/spread dominates any remaining residual.\n')
md.append('## 6. Verdict & Next Branch\n')
md.append(f'**Verdict: {verdict}.**  ')
md.append('Close distillation is a strong denoiser/calibrator relative to raw `model_p` (Kalshi common-subset Brier 0.1650 vs 0.1791; BH q<0.0005; same direction in historical and walk-forward), but it adds nothing over entry mid and produces **zero** fee-adjusted taker/hidden-lock legs on the distilled model; maker simulation is negative after adverse selection. Deploy only as a calibration fix: replace raw `model_p` in fair-value/EV contexts with a mid-anchored/Platt-calibrated probability (or simply the book mid), not as a trading signal.\n')
md.append(f'**Next branch:** {next_branch}\n')
md.append('## 7. Artifacts\n')
md.append(f'- Final report: `research/freebuff_runs/{STEM}.md`')
md.append(f'- Final JSON: `research/freebuff_runs/{STEM}.json`')
md.append('- Work scripts & compact eval JSONs: `research/freebuff_runs/fbq_ac1229_2_work/` (`prep_kalshi.py`, `prep_hist.py`, `build_b1.py`, `analysis.py`, `write_final_report.py`; `analysis_results.json`, `analysis.log`, `hist_prep_audit.json`, `kalshi_prep_audit.json`, `b1_audit.json`). Intermediate parquet/prediction dumps were removed per disk hygiene; shared input parquets untouched.')
(HERE / f'{STEM}.md').write_text('\n'.join(md) + '\n')
print('wrote', HERE / f'{STEM}.md', 'and', HERE / f'{STEM}.json')
print('tests', len(tests), dict(fams))
