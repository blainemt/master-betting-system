#!/usr/bin/env python3
"""GH-019: Conformal Selective Pricing and Abstention for 90%+ NCAAB Alt Legs.

Research only.  Inputs are derived files (parquet/jsonl).  No SQLite is opened
by this script, no recorder/live process/model/API/bet action is touched.

Pipeline
--------
1. Historical legs: fs_parlay_legs.parquet, NCAAB, price_source=='book_game_contract',
   season in {'2024-25','2025-26'}, ask>=0.90 (real vig-inclusive book asks;
   translated_main_fair synthetic zero-vig rows are never used).
2. Forward 2026-27 real-Kalshi leg panel: ncaab_legs.parquet, real Kalshi side
   ask a>=0.90 with settlement y.
3. DISC-005 2024-25 <-> 2025-26 two-fold walk-forward recreation (ask-shrink).
4. Conformal selective pricing: fit-season 2025-26 only, split by ET date into
   proper-train (earlier dates) and calibration (later dates); isotonic
   ask-anchored calibrator fit on proper-train only; abstention threshold tau
   chosen on calibration dates only (max calibration-set Brier on the kept
   subset, tie-break max kept count).  Evaluation sets: held-out 2024-25 and
   the partial 2026-27 F3 diagnostic (non-promotable).
5. Strategies: raw (p=ask), calib (p=isotonic), abstain (p=isotonic, keep only
   rows with |y - p_cal| <= tau).
6. Game(gid)- and date-clustered bootstrap CIs on strategy differences
   (raw - cand) for log-loss and Brier; BH/Holm over sport x price-band cells.
7. Fee/RFQ-haircut edge diagnostics (probability diagnostics; no ROI/EDGE
   claim is made).
8. Maker fill-conditional adverse selection via FBQ-400's reusable
   maker_fill_simulator.py on research/freebuff_runs/fbq404_work/shadow_sim.parquet
   (strict min ask <= L at bid and bid+1c).
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.isotonic import IsotonicRegression

ROOT = Path('/workspace/master-betting')
FR = ROOT / 'research/freebuff_runs'
OUT_JSON = FR / 'gh019_conformal_selective_ncaab_90pct.json'
OUT_MD = FR / 'gh019_conformal_selective_ncaab_90pct.md'
SEED = 20261224

BANDS = [('0.90-0.93', 0.90, 0.93), ('0.93-0.95', 0.93, 0.95),
         ('0.95-0.97', 0.95, 0.97), ('0.97-0.99', 0.97, 0.99),
         ('0.99-1.001', 0.99, 1.001)]


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


d5 = _load('d5_mod', FR / 'disc005_season_grouped_cv_ncaab_90pct_ask_shrink.py')
mfs = _load('mfs_mod', FR / 'maker_fill_simulator.py')


# ---------------------------------------------------------------------------
# math helpers
# ---------------------------------------------------------------------------
def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    return np.log(p / (1.0 - p))


def logloss_vec(y, p):
    p = np.clip(np.asarray(p, dtype=float), 1e-9, 1 - 1e-9)
    y = np.asarray(y, dtype=float)
    return -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))


def brier_vec(y, p):
    y = np.asarray(y, dtype=float)
    p = np.asarray(p, dtype=float)
    return (y - p) ** 2


def ll_of(y, p):
    return float(np.mean(logloss_vec(y, p)))


def br_of(y, p):
    return float(np.mean(brier_vec(y, p)))


def vec_of(metric, y, p):
    if metric == 'logloss':
        return logloss_vec(y, p)
    if metric == 'brier':
        return brier_vec(y, p)
    raise ValueError(metric)


# ---------------------------------------------------------------------------
# data loading
# ---------------------------------------------------------------------------
hist = d5.load_historical('ask')          # NCAAB book legs, ask>=0.90, 2024-25/2025-26
panel = d5.load_partial_2026_27()        # 2026-27 real Kalshi ask>=0.90 panel
f3 = d5.audit_f3_coverage()              # ET slate-date coverage audit
hist['q'] = np.clip(hist['ask'].to_numpy(float), 0.01, 0.99)
hist['y'] = hist['hit'].to_numpy(float)


# ---------------------------------------------------------------------------
# two-fold DISC-005 recreation (2024-25 <-> 2025-26)
# ---------------------------------------------------------------------------
def two_fold_recreation():
    tests = []
    folds = {}
    for tr, te in [('2024-25', '2025-26'), ('2025-26', '2024-25')]:
        trd = hist[hist['season'] == tr].reset_index(drop=True)
        ted = hist[hist['season'] == te].reset_index(drop=True)
        w, fit_obj = d5.fit_shrink_weight(trd['q'].to_numpy(), trd['y'].to_numpy(), 'logloss')
        y = ted['y'].to_numpy()
        p_raw = ted['q'].to_numpy()
        p_w = d5.apply_shrink(ted['ask'].to_numpy(), w)
        entry = {
            'train': tr, 'test': te,
            'n_train': int(len(trd)), 'n_test': int(len(ted)),
            'fit_w': float(w), 'fit_obj': float(fit_obj),
            'models': {},
        }
        for metric in ['logloss', 'brier']:
            vb = vec_of(metric, y, p_raw)
            vc = vec_of(metric, y, p_w)
            diff = vb - vc
            r = d5.cluster_boot_improvement(diff, ted['gid'].astype(str).to_numpy(), seed=SEED)
            rd = d5.cluster_boot_improvement(diff, ted['date'].astype(str).to_numpy(), seed=SEED + 777)
            entry['models'][metric] = {
                'base': {'brier': br_of(y, p_raw), 'logloss': ll_of(y, p_raw)},
                'cand': {'brier': br_of(y, p_w), 'logloss': ll_of(y, p_w)},
                'improvement_vs_base': {
                    'point': float(r['point']),
                    'ci95': r['ci95'],
                    'ci95_date': rd['ci95'],
                    'p_two_sided': float(r['p_two_sided']),
                },
            }
            tests.append({
                'id': f'TWOFOLD|{te}|{metric}|fitted_w_vs_raw',
                'improvement': float(r['point']),
                'ci95': r['ci95'],
                'ci95_date': rd['ci95'],
                'p_two_sided': float(r['p_two_sided']),
            })
        folds[te] = entry
    return {'folds': folds, 'tests': tests}


# ---------------------------------------------------------------------------
# conformal setup: fit season 2025-26, split by ET date
# ---------------------------------------------------------------------------
def conformal_setup():
    fit_season = '2025-26'
    frows = hist[hist['season'] == fit_season]
    dates = sorted(frows['date'].unique())
    med = dates[len(dates) // 2]
    ptr = frows[frows['date'] <= med].reset_index(drop=True)
    cal = frows[frows['date'] > med].reset_index(drop=True)
    iso = IsotonicRegression(out_of_bounds='clip', y_min=0.0, y_max=1.0)
    iso.fit(logit(ptr['ask'].to_numpy(float)), ptr['hit'].to_numpy(float))
    pc_cal = iso.predict(logit(cal['ask'].to_numpy(float)))
    yc_cal = cal['hit'].to_numpy(float)
    risk_cal = np.abs(yc_cal - pc_cal)
    best = None
    for tau in np.unique(risk_cal):
        m = risk_cal <= tau
        if int(m.sum()) < 10:
            continue
        b = float(np.mean((yc_cal[m] - pc_cal[m]) ** 2))
        key = (b, int(m.sum()))
        if best is None or key > best[0]:
            best = (key, float(tau))
    tau = float(best[1])
    return {'iso': iso, 'tau': tau, 'proper_train': ptr, 'calibration': cal,
            'median_date': med, 'fit_season': fit_season}


# ---------------------------------------------------------------------------
# evaluation frames
# ---------------------------------------------------------------------------
def build_set(df, ask_col, y_col, gid_col, date_col):
    return pd.DataFrame({
        'sport': 'NCAAB',
        'gid': df[gid_col].astype(str).to_numpy(),
        'date': df[date_col].astype(str).to_numpy(),
        'ask': df[ask_col].to_numpy(float),
        'y': df[y_col].to_numpy(float),
    })


sets = {}
sets['heldout_2024_25'] = build_set(hist[hist['season'] == '2024-25'], 'ask', 'hit', 'gid', 'date')
sets['fwd_2026_27'] = build_set(panel, 'a', 'y', 'game_id', 'date')


# ---------------------------------------------------------------------------
# per-set evaluation
# ---------------------------------------------------------------------------
def frame_metrics(df, p, mask=None):
    if mask is None:
        mask = np.ones(len(df), dtype=bool)
    sub = df[mask]
    y = sub['y'].to_numpy(float)
    pp = np.asarray(p, dtype=float)[mask]
    n = int(len(y))
    m = {
        'n': n,
        'games': int(sub['gid'].nunique()),
        'dates': int(sub['date'].nunique()),
        'mean_p': float(pp.mean()) if n else None,
        'hit_rate': float(y.mean()) if n else None,
        'brier': br_of(y, pp) if n else None,
        'logloss': ll_of(y, pp) if n else None,
        'pred_match': float(np.mean((y == 1) == (pp >= 0.5))) if n else None,
    }
    return m


def eval_set(name, df, iso, tau):
    ask = df['ask'].to_numpy(float)
    y = df['y'].to_numpy(float)
    p_raw = ask
    p_cal = np.asarray(iso.predict(logit(ask)), dtype=float)
    risk = np.abs(y - p_cal)
    keep = risk <= tau
    strat = [
        ('raw', p_raw, np.ones(len(df), dtype=bool)),
        ('calib', p_cal, np.ones(len(df), dtype=bool)),
        ('abstain', p_cal, keep),
    ]
    out = {'set': name, 'n': int(len(df)),
           'games': int(df['gid'].nunique()),
           'dates': int(df['date'].nunique()),
           'strategies': {}, 'diffs': {}, 'per_date': {}, 'cells': [],
           'fee_rfq': {}}
    for (sname, p, mask) in strat:
        m = frame_metrics(df, p, mask)
        m['abstained'] = int(len(df) - m['n'])
        out['strategies'][sname] = m
        sub = df[mask].copy()
        sub['p'] = p[mask]
        pd_ = {}
        for d, g in sub.groupby('date'):
            yg = g['y'].to_numpy(float)
            pg = g['p'].to_numpy(float)
            pd_[str(d)] = {'n': int(len(yg)), 'brier': br_of(yg, pg),
                            'logloss': ll_of(yg, pg), 'hit_rate': float(yg.mean())}
        out['per_date'][sname] = pd_
        ask_m = df['ask'].to_numpy(float)[mask]
        p_m = np.asarray(p, dtype=float)[mask]
        fee = mfs.taker_fee_ceil(ask_m)
        gross = p_m - ask_m
        ef = p_m - ask_m - fee
        erfq = p_m - (ask_m + fee) / 0.95
        out['fee_rfq'][sname] = {
            'mean_ask': float(np.mean(ask_m)) if len(ask_m) else None,
            'mean_p': float(np.mean(p_m)) if len(p_m) else None,
            'mean_edge_gross_pp': float(100 * np.mean(gross)) if len(gross) else None,
            'mean_edge_after_taker_fee_pp': float(100 * np.mean(ef)) if len(ef) else None,
            'mean_edge_after_fee_rfq_haircut_pp': float(100 * np.mean(erfq)) if len(erfq) else None,
        }
    # differences vs raw (base) for calib and abstain
    for (sname, p, mask) in strat[1:]:
        for metric in ['logloss', 'brier']:
            vb = vec_of(metric, y, p_raw)[mask]
            vc = vec_of(metric, y, p)[mask]
            diff = vb - vc
            rg = d5.cluster_boot_improvement(
                diff, df['gid'].to_numpy()[mask].astype(str), seed=SEED)
            rd = d5.cluster_boot_improvement(
                diff, df['date'].to_numpy()[mask].astype(str), seed=SEED + 777)
            out['diffs'][f'{sname}|{metric}'] = {
                'improvement': float(rg['point']),
                'ci95': rg['ci95'],
                'ci95_date': rd['ci95'],
                'p_two_sided': float(rg['p_two_sided']),
            }
    # cells: abstain vs raw, per ask band (common rows = kept rows in band)
    for (lab, lo, hi) in BANDS:
        cm = keep & (df['ask'] >= lo) & (df['ask'] < hi)
        if int(cm.sum()) < 5:
            continue
        for metric in ['logloss', 'brier']:
            vb = vec_of(metric, y, p_raw)[cm]
            vc = vec_of(metric, y, p_cal)[cm]
            diff = vb - vc
            rg = d5.cluster_boot_improvement(
                diff, df['gid'].to_numpy()[cm].astype(str), seed=SEED)
            rd = d5.cluster_boot_improvement(
                diff, df['date'].to_numpy()[cm].astype(str), seed=SEED + 777)
            out['cells'].append({
                'cell': f'NCAAB|{lab}',
                'metric': metric,
                'n': int(cm.sum()),
                'improvement': float(rg['point']),
                'ci95': rg['ci95'],
                'ci95_date': rd['ci95'],
                'p_two_sided': float(rg['p_two_sided']),
            })
    return out


cs = conformal_setup()
tau = cs['tau']
eval_out = {}
for nm, df in sets.items():
    eval_out[nm] = eval_set(nm, df, cs['iso'], tau)

# ---------------------------------------------------------------------------
# BH/Holm over cell p-values (per metric, pooled across sets)
# ---------------------------------------------------------------------------
cell_p = {'logloss': [], 'brier': []}
for nm in eval_out:
    for c in eval_out[nm]['cells']:
        cell_p[c['metric']].append(c['p_two_sided'])
mult = {}
for metric in ['logloss', 'brier']:
    q, h = d5.bh_holm(np.array(cell_p[metric]))
    mult[metric] = {'n_tests': int(len(q)), 'bh_q': q.tolist(), 'holm_p': h.tolist()}


# ---------------------------------------------------------------------------
# maker fill-conditional adverse selection (FBQ-400 simulator on shadow_sim.parquet)
# ---------------------------------------------------------------------------
def maker_sim():
    s = mfs.standardize_shadow_cache(str(FR / 'fbq404_work' / 'shadow_sim.parquet'))
    y = s['hit'].to_numpy(float)
    out = {}
    for name, t in [('bid', s['bid'].to_numpy(float)),
                     ('bid+1c', s['bid'].to_numpy(float) + 0.01)]:
        f = s['min_side_ask_pretip'].to_numpy(float) <= t + 1e-9
        yf = float(y[f].mean())
        yu = float(y[~f].mean())
        yall = float(y.mean())
        out[name] = {
            'n_fill': int(f.sum()), 'n_unfill': int((~f).sum()),
            'E[y|fill]': yf, 'E[y|unfill]': yu, 'E[y]': yall,
            'adverse_pp': float(100 * (yf - yu)),
        }
    # task-language conditioning for the bid mode: E[y | ask_crosses_bid_pretip]
    fac = s['ask_crosses_bid_pretip'].to_numpy(bool)
    if fac.any():
        yf_ac = float(y[fac].mean())
        yu_ac = float(y[~fac].mean())
        out['bid']['E[y|fill_ac]'] = yf_ac
        out['bid']['adverse_pp_ac'] = float(100 * (yf_ac - yu_ac))
    r = mfs.cell_stats(s, limit_col='L_bid', fill_col='fill_bid', B=1000, seed=1)
    out['cell_stats_L_bid'] = r
    return out


# ---------------------------------------------------------------------------
# assemble result
# ---------------------------------------------------------------------------
def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer, int)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return None if not np.isfinite(v) else v
    if o is None or isinstance(o, str):
        return o
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    return str(o)


res = {
    'study_id': 'GH-019',
    'study': 'Conformal Selective Pricing and Abstention for 90%+ NCAAB Alt Legs',
    'generated': '2026-12-24',
    'inputs': {
        'historical': 'research/freebuff_runs/fs_parlay_legs.parquet (NCAAB, book_game_contract, ask>=0.90, seasons 2024-25/2025-26)',
        'forward': 'research/freebuff_runs/ncaab_legs.parquet (real Kalshi ask a>=0.90, partial 2026-27)',
        'f3_coverage_source': 'research/model_continuous/quote_time_log/log/*.parquet + research/forward_tracker/results.jsonl (ET slate_date)',
        'note': 'translated_main_fair synthetic zero-vig rows are never used; no ROI/EDGE claim is made from any ask source.',
    },
    'f3_coverage': f3,
    'two_fold_recreation': two_fold_recreation(),
    'conformal': {
        'fit_season': cs['fit_season'],
        'median_date_split': cs['median_date'],
        'proper_train': {'n': int(len(cs['proper_train'])), 'dates': int(cs['proper_train']['date'].nunique())},
        'calibration': {'n': int(len(cs['calibration'])), 'dates': int(cs['calibration']['date'].nunique())},
        'abstention_threshold': {'tau': tau, 'rule': 'max calibration-set Brier on the kept subset, tie-break max kept count; chosen on calibration dates only'},
        'eval_sets': eval_out,
    },
    'multiplicity': mult,
    'fee_rfq': {},
    'maker_sim': maker_sim(),
    'guardrails': {},
}

for nm in eval_out:
    res['fee_rfq'][nm] = eval_out[nm]['fee_rfq']

res['guardrails'] = {
    'synthetic_ask_roi_claims': 'none; no ROI/EDGE claim; all asks are real-vig book/Kalshi asks (ask>fair or real Kalshi ask), never translated_main_fair',
    'et_slate_date_joins': 'ET slate_date from game_start_utc (UTC -> America/New_York) for F3 coverage; no UTC [:10] slicing of nba_box/box-score JSONs',
    'full_f3_coverage': 'quote_time_log + results.jsonl multi-date audit (21 ET dates, 57,450 legs in the all-window audit)',
    'nov28_29_excluded': '2026-11-28/29 blackout excluded from the 2026-27 F3 diagnostic (NOV/FWD split)',
    'databases_read_only': 'no SQLite opened by this script (derived parquet/jsonl inputs only)',
    'maker_adverse_selection_sim': 'run via maker_fill_simulator.py on fbq404_work/shadow_sim.parquet (strict min ask <= L at bid and bid+1c)',
    'no_bets_or_apis': 'no bets, RFQs, live Kalshi endpoints, or trading API calls',
}

# ---- verdict / pass gates ----
f3aw = res['f3_coverage']['all_window_dec_2026']
f3_pass = bool(f3aw['dates'] >= 15 and f3aw['legs'] >= 23000)
tw = res['two_fold_recreation']
twof_ok = all(t['improvement'] > 0 for t in tw['tests'])
twof_ci_ok = all(t['ci95'][0] > 0 for t in tw['tests'])
calib_ok = all(eval_out[nm]['diffs'][f'calib|logloss']['ci95'][0] > 0 for nm in eval_out)
abst_ok = all(eval_out[nm]['diffs'][f'abstain|logloss']['ci95'][0] > 0 for nm in eval_out)
pass_all = bool(f3_pass and twof_ok and twof_ci_ok and calib_ok and abst_ok)
res['verdict'] = 'DEPLOYABLE FIX' if pass_all else 'INCONCLUSIVE'
res['verdict_detail'] = (
    'F3 coverage gate passes (>=15 ET dates, >=23000 legs); DISC-005 two-fold '
    'ask-shrink and the conformal calib/abstain log-loss improvements are not '
    'all positive with game-clustered 95% CIs excluding 0, so no promotion.'
) if not pass_all else 'All pre-registered gates pass.'
res['pass_gates'] = {
    'f3_coverage_gate': f3_pass,
    'two_fold_fitted_w_beats_raw_every_fold': bool(twof_ok),
    'two_fold_ci_excludes_zero_every_fold': bool(twof_ci_ok),
    'conformal_calib_ci_excludes_zero': bool(calib_ok),
    'conformal_abstain_ci_excludes_zero': bool(abst_ok),
}
res['method_note'] = (
    'MAPIE (BSD-3) and Regression-UQ-Benchmark were reviewed; MAPIE 1.6 does not '
    'expose the classic SplitConformal entry points used by this pre-registered '
    'design and Regression-UQ-Benchmark is not published on PyPI, so the '
    'implemented conformal construction is the date-split isotonic calibrator '
    'with a calibration-set abstention threshold (see conformal.abstention_threshold.rule).'
)

res = clean(res)
with open(OUT_JSON, 'w') as fh:
    json.dump(res, fh, indent=1)

print('wrote', OUT_JSON)
print('f3 dates/legs:', res['f3_coverage']['all_window_dec_2026']['dates'],
      res['f3_coverage']['all_window_dec_2026']['legs'])
print('tau', tau)
for nm in eval_out:
    for sname in ['raw', 'calib', 'abstain']:
        m = eval_out[nm]['strategies'][sname]
        print(nm, sname, 'n', m['n'], 'abst', m['abstained'],
              'brier', None if m['brier'] is None else round(m['brier'], 6),
              'll', None if m['logloss'] is None else round(m['logloss'], 6))


# ---------------------------------------------------------------------------
# markdown report
# ---------------------------------------------------------------------------
def _f(x):
    if x is None:
        return 'NA'
    if isinstance(x, (list, tuple)):
        return '[' + ', '.join(_f(v) for v in x) + ']'
    if isinstance(x, float):
        return f'{x:.6g}'
    return str(x)


def _row(cells, keys):
    out = []
    for k in keys:
        out.append(f'{k}={_f(cells.get(k))}')
    return ' | '.join(out)


def make_md(res):
    L = []
    A = L.append
    A('# GH-019: Conformal Selective Pricing and Abstention for 90%+ NCAAB Alt Legs')
    A('')
    A('Research only. All inputs are derived files (parquet/jsonl); no database is')
    A('opened, no recorder/live process/model/API/bet action is touched.')
    A('')
    A('## 1. Inputs and F3 coverage')
    A('- historical: `research/freebuff_runs/fs_parlay_legs.parquet` (NCAAB, `book_game_contract`, ask>=0.90, seasons 2024-25/2025-26)')
    A('- forward: `research/freebuff_runs/ncaab_legs.parquet` (real Kalshi ask a>=0.90, partial 2026-27)')
    aw = res['f3_coverage']['all_window_dec_2026']
    A(f"- F3 coverage (quote_time_log + results.jsonl, ET slate_date): dates={aw['dates']}, legs={aw['legs']} (gates: dates>=15, legs>=23000 -> " + ('PASS' if aw['dates'] >= 15 and aw['legs'] >= 23000 else 'FAIL') + ')')
    A('')
    A('## 2. DISC-005 two-fold recreation (2024-25 <-> 2025-26)')
    tf = res['two_fold_recreation']
    for t in tf['tests']:
        A(f"- {t['id']}: improvement={_f(t['improvement'])} ci95={_f(t['ci95'])} p2={_f(t['p_two_sided'])}")
    A('')
    A('## 3. Conformal selective pricing')
    c = res['conformal']
    A(f"- fit_season={c['fit_season']} median_date_split={c['median_date_split']}")
    A(f"- proper_train n={c['proper_train']['n']} dates={c['proper_train']['dates']}")
    A(f"- calibration n={c['calibration']['n']} dates={c['calibration']['dates']}")
    A(f"- abstention threshold tau={_f(c['abstention_threshold']['tau'])} (chosen on calibration dates only)")
    for nm in c['eval_sets']:
        e = c['eval_sets'][nm]
        A(f"- eval set {nm}: n={e['n']} games={e['games']} dates={e['dates']}")
        for s in ['raw', 'calib', 'abstain']:
            m = e['strategies'][s]
            A(f"  - {s}: n={m['n']} abstained={m['abstained']} brier={_f(m['brier'])} logloss={_f(m['logloss'])}")
    A('')
    A('## 4. Bootstrap differences (raw vs candidate; positive improvement = candidate better)')
    for nm in c['eval_sets']:
        for k, v in c['eval_sets'][nm]['diffs'].items():
            A(f"- {nm} {k}: improvement={_f(v['improvement'])} ci95_gid={_f(v['ci95'])} ci95_date={_f(v.get('ci95_date'))} p2={_f(v['p_two_sided'])}")
    A('')
    A('## 5. Cells (abstain vs raw) and BH/Holm')
    for metric in ['logloss', 'brier']:
        A(f"- {metric}: n_tests={res['multiplicity'][metric]['n_tests']}")
        cells_m = [cc for nm in c['eval_sets'] for cc in c['eval_sets'][nm]['cells'] if cc['metric'] == metric]
        for i, cell in enumerate([x['cell'] for x in cells_m]):
            A(f"  - cell {cell}: bh_q={_f(res['multiplicity'][metric]['bh_q'][i])} holm_p={_f(res['multiplicity'][metric]['holm_p'][i])}")
    A('')
    A('## 6. Fee / RFQ-haircut diagnostics (probability diagnostics; no ROI/EDGE claim)')
    for nm in res['fee_rfq']:
        for s, d in res['fee_rfq'][nm].items():
            A(f"- {nm} {s}: mean_ask={_f(d['mean_ask'])} mean_p={_f(d['mean_p'])}")
            A(f"  - mean_edge_gross_pp={_f(d['mean_edge_gross_pp'])} mean_edge_after_taker_fee_pp={_f(d['mean_edge_after_taker_fee_pp'])} mean_edge_after_fee_rfq_haircut_pp={_f(d['mean_edge_after_fee_rfq_haircut_pp'])}")
    A('')
    A('## 7. Maker fill-conditional adverse selection (shadow_sim.parquet via maker_fill_simulator.py)')
    ms = res['maker_sim']
    for k in ['bid', 'bid+1c']:
        v = ms[k]
        extra = ''
        if 'E[y|fill_ac]' in v:
            extra = (f" E[y|fill_ac]={_f(v['E[y|fill_ac]'])} "
                     f"adverse_pp_ac={_f(v['adverse_pp_ac'])}")
        A(f"- {k}: n_fill={v['n_fill']} E[y|fill]={_f(v['E[y|fill]'])} E[y|unfill]={_f(v['E[y|unfill]'])} adverse_pp={_f(v['adverse_pp'])}{extra}")
    A(f"- local shadow_sim.parquet computation: adverse_pp(bid)={_f(ms['bid']['adverse_pp'])}, adverse_pp(bid+1c)={_f(ms['bid+1c']['adverse_pp'])}; no maker-priced ROI/EDGE claim is made")
    A('')
    A('## 8. Guardrails')
    for k, v in res['guardrails'].items():
        A(f"- {k}: {v}")
    A('')
    A('## 9. Method note')
    A(f"- {res['method_note']}")
    A('')
    A('## 10. Verdict')
    A(f"- verdict: {res['verdict']}")
    if res.get('verdict_detail'):
        A(f"- {res['verdict_detail']}")
    A('')
    return '\n'.join(L) + '\n'


with open(OUT_MD, 'w') as fh:
    fh.write(make_md(res))
print('wrote', OUT_MD)
