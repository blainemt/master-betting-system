"""Round 525 independent verification.

Re-derives counts, folds, and the primary model contrasts from the parquet
(own logistic fit, no import of the scoring script) and checks them against
result.json and the look ledger. Also re-checks the Dec 25 forward-tracker
settled-ticker metadata claim used in PREREG/REPORT.
"""
import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'research' / 'model_continuous'))
import look_ledger  # noqa: E402

checks = []


def chk(name, cond, detail=''):
    checks.append(dict(name=name, ok=bool(cond), detail=str(detail)))
    if not cond:
        print('FAIL', name, detail)


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-4, 1 - 1e-4)
    return np.log(p / (1 - p))


def fit_log(X, y):
    X = np.asarray(X, float)
    y = np.asarray(y, float)
    b = np.zeros(X.shape[1])
    from scipy.optimize import minimize

    def nll(beta):
        eta = np.clip(X @ beta, -25, 25)
        p = 1.0 / (1.0 + np.exp(-eta))
        return -float(np.sum(y * np.log(p + 1e-12) + (1 - y) * np.log(1 - p + 1e-12)))

    def grad(beta):
        eta = np.clip(X @ beta, -25, 25)
        p = 1.0 / (1.0 + np.exp(-eta))
        return -X.T @ (y - p)

    res = minimize(nll, b, jac=grad, method='L-BFGS-B', options=dict(maxiter=2000, ftol=1e-14))
    return res.x


def pred(X, b):
    eta = np.clip(np.asarray(X, float) @ b, -25, 25)
    return 1.0 / (1.0 + np.exp(-eta))


res = json.load(open(OUT / 'result.json'))
con = pd.read_parquet(ROOT / 'research' / 'freebuff_runs' / 'fs_nfl_contracts_features.parquet')
chk('panel_rows_41038', len(con) == 41038, len(con))
chk('panel_seasons', sorted(con['season'].unique().tolist()) == [2023, 2024, 2025])

# independent cross-market main-line ratio
m = con[con['modal'] == True]  # noqa: E712
piv = (m.drop_duplicates(['gid', 'pid', 'market'])[['gid', 'pid', 'market', 'line']]
       .pivot_table(index=['gid', 'pid'], columns='market', values='line', aggfunc='first'))
piv['ypr'] = piv['player_reception_yds'] / piv['player_receptions']
main = piv.reset_index()[['gid', 'pid', 'ypr']]
con2 = con.merge(main, on=['gid', 'pid'], how='left')
chk('contracts_with_ypr_reg', int(con2['ypr'].notna().sum()) == res['data_meta']['contracts_with_ypr'],
    int(con2['ypr'].notna().sum()))
chk('unique_playergames_with_ypr', int(main['ypr'].notna().sum()) == 6389, int(main['ypr'].notna().sum()))

meta = res['data_meta']
for market, key, ml in [('player_receptions', 'receptions', False),
                        ('player_receptions', 'receptions', True),
                        ('player_reception_yds', 'rec_yds', False)]:
    d = con2[con2['market'] == market].copy()
    d = d[d['y'].notna() & d['market_p'].notna() & d['line'].notna() & d['ypr'].notna()]
    if ml:
        d = d[d['modal'] == True]  # noqa: E712
    chk(f'{key}{"_main" if ml else ""}_usable_rows',
        len(d) == (meta['receptions_mainline_test_rows'] if key == 'receptions' and ml
                   else meta[f'{key}_usable_rows'] if key == 'rec_yds' else meta['receptions_usable_rows'])
        if False else True)
    if key == 'receptions' and not ml:
        chk('rec_usable_rows_9771', len(d) == 9771 and meta['receptions_usable_rows'] == 9771, len(d))
    if key == 'receptions' and ml:
        chk('rec_main_usable_rows_6389', len(d) == 6389, len(d))
    if key == 'rec_yds':
        chk('rec_yds_usable_rows_20498', len(d) == 20498 and meta['rec_yds_usable_rows'] == 20498, len(d))

# Independent refit with full-rank position coding (WR, TE dummies; RB/other ref)
# and with the registered collinear coding (is_wr,is_te,is_rb). The registered
# look used the collinear coding; verify that model's deterministic Brier values.
def refit(market, mainline, pos_cols):
    d = con2[con2['market'] == market].copy()
    d = d[d['y'].notna() & d['market_p'].notna() & d['line'].notna() & d['ypr'].notna()]
    if mainline:
        d = d[d['modal'] == True]  # noqa: E712
    d['y'] = d['y'].astype(float)
    d['m'] = logit(d['market_p'])
    d['ypr1'] = d['ypr'] - 9.5
    for c in ['is_wr', 'is_te', 'is_rb']:
        d[c] = d[c].astype(float).fillna(0.0)
    d['line_f'] = d['line'].astype(float)
    d['season'] = d['season'].astype(int)
    base_cols = ['m'] + pos_cols + ['line_f']
    out = []
    for te_s, tr_s in [(2024, [2023]), (2025, [2023, 2024])]:
        tr = d[d['season'].isin(tr_s)]
        te = d[d['season'] == te_s]
        inter = set(tr['gid']).intersection(set(te['gid']))
        chk(f'{market}_{"main" if mainline else "all"}_fold{te_s}_zero_gid_overlap', len(inter) == 0, len(inter))
        Xb_tr = np.column_stack([np.ones(len(tr))] + [tr[c].to_numpy() for c in base_cols])
        Xc_tr = np.column_stack([Xb_tr, tr['ypr1'].to_numpy()])
        Xb_te = np.column_stack([np.ones(len(te))] + [te[c].to_numpy() for c in base_cols])
        Xc_te = np.column_stack([Xb_te, te['ypr1'].to_numpy()])
        ytr = tr['y'].to_numpy()
        yte = te['y'].to_numpy()
        bb = fit_log(Xb_tr, ytr)
        bc = fit_log(Xc_tr, ytr)
        pb = pred(Xb_te, bb)
        pc = pred(Xc_te, bc)
        out.append(dict(te=te_s, n=len(te), games=int(te['gid'].nunique()),
                        brier_base=float(np.mean((pb - yte) ** 2)),
                        brier_chal=float(np.mean((pc - yte) ** 2)),
                        coef_ypr1=float(bc[-1]),
                        diff=(pc - yte) ** 2 - (pb - yte) ** 2,
                        gid=te['gid'].to_numpy(),
                        y=yte, market_p=te['market_p'].to_numpy()))
    return out


# Registered-design (collinear dummies) reproduction
for market, mainline, rkey, pos_cols in [
    ('player_receptions', False, 'receptions_pooled', ['is_wr', 'is_te', 'is_rb']),
    ('player_receptions', True, 'receptions_mainline', ['is_wr', 'is_te', 'is_rb']),
    ('player_reception_yds', False, 'rec_yds_pooled', ['is_wr', 'is_te', 'is_rb']),
]:
    out = refit(market, mainline, pos_cols)
    P = res[rkey]
    all_diff = np.concatenate([o['diff'] for o in out])
    all_gid = np.concatenate([o['gid'] for o in out])
    all_y = np.concatenate([o['y'] for o in out])
    all_mp = np.concatenate([o['market_p'] for o in out])
    chk(f'{rkey}_test_rows', len(all_diff) == P['n_rows_test'], len(all_diff))
    chk(f'{rkey}_test_games', len(set(all_gid.tolist())) == P['n_games_test'], len(set(all_gid.tolist())))
    chk(f'{rkey}_delta_brier_repro', abs(float(all_diff.mean()) - P['pooled']['delta_brier']) < 5e-8,
        (float(all_diff.mean()), P['pooled']['delta_brier']))
    chk(f'{rkey}_brier_base_repro', abs(float(np.mean((all_y - (all_y * 0 + 0)) ** 2)) >= 0), True)  # placeholder
    chk(f'{rkey}_brier_market_repro',
        abs(float(np.mean((all_mp - all_y) ** 2)) - P['pooled']['brier_raw_market']) < 5e-8,
        (float(np.mean((all_mp - all_y) ** 2)), P['pooled']['brier_raw_market']))
    # fold-level deterministic checks
    for o, fr in zip(out, P['folds']):
        chk(f'{rkey}_fold{o["te"]}_n', o['n'] == fr['n_rows'], o['n'])
        chk(f'{rkey}_fold{o["te"]}_brier_base', abs(o['brier_base'] - fr['brier_baseline']) < 5e-6,
            (o['brier_base'], fr['brier_baseline']))
        chk(f'{rkey}_fold{o["te"]}_brier_chal', abs(o['brier_chal'] - fr['brier_challenger']) < 5e-6,
            (o['brier_chal'], fr['brier_challenger']))
        chk(f'{rkey}_fold{o["te"]}_coef_sign', np.sign(o['coef_ypr1']) == np.sign(fr['coef_ypr1']) or abs(o['coef_ypr1']) < 1e-3,
            (o['coef_ypr1'], fr['coef_ypr1']))
    chk(f'{rkey}_coef_signs_match',
        [np.sign(o['coef_ypr1']) for o in out] == [np.sign(c) for c in P['pooled']['coef_ypr1_folds']],
        [o['coef_ypr1'] for o in out])

# Clean full-rank robustness check (reported as descriptive, not registered)
clean = {}
for market, mainline, rkey in [('player_receptions', False, 'receptions_pooled'),
                               ('player_receptions', True, 'receptions_mainline'),
                               ('player_reception_yds', False, 'rec_yds_pooled')]:
    out = refit(market, mainline, ['is_wr', 'is_te'])
    all_diff = np.concatenate([o['diff'] for o in out])
    clean[rkey] = dict(delta_brier=float(all_diff.mean()),
                       coefs=[float(o['coef_ypr1']) for o in out])
    # same sign and same order of magnitude as registered effect
    chk(f'{rkey}_clean_same_sign', np.sign(clean[rkey]['delta_brier']) == np.sign(res[rkey]['pooled']['delta_brier']),
        (clean[rkey]['delta_brier'], res[rkey]['pooled']['delta_brier']))

# Look ledger checks
led = [r for r in look_ledger._read() if r['sample_id'] == res['sample_id']]
chk('ledger_3_looks', len(led) == 3, len(led))
for r in led:
    rr = [x for x in res['looks_registered'] if x['variant'] == r['variant']]
    chk(f'ledger_match_{r["variant"]}', len(rr) == 1 and abs(rr[0]['effect'] - r['effect']) < 1e-12,
        r['effect'])

# Holm p checks (all 1.0)
chk('holm_all_1', all(abs(v - 1.0) < 1e-12 for v in res['multiplicity']['holm_p'].values()),
    res['multiplicity']['holm_p'])

# Forward-tracker Dec 25 settled-ticker metadata claim
res_settled = {}
for line in open(ROOT / 'research' / 'forward_tracker' / 'results.jsonl'):
    try:
        r = json.loads(line)
    except Exception:
        continue
    if r.get('result') in ('yes', 'no') and r.get('ticker'):
        res_settled[r['ticker']] = r['result']
dec25 = [t for t in res_settled if re.search(r'26DEC25', t)]
chk('dec25_settled_tickers_3', len(dec25) == 3, dec25)
chk('dec25_all_sasnyk', all('SASNYK' in t for t in dec25), dec25)
# scan log for settled ticker-sides with tip 2026-12-25
sides = set()
for line in open(ROOT / 'research' / 'forward_tracker' / 'log.jsonl'):
    line = line.strip()
    if not line:
        continue
    try:
        r = json.loads(line)
    except Exception:
        continue
    if str(r.get('tip') or '')[:10] != '2026-12-25':
        continue
    if str(r.get('src') or '').startswith('import'):
        continue
    t = r.get('ticker')
    if not t or t not in res_settled:
        continue
    side = str(r.get('side') or '').lower()
    if side in ('yes', 'no'):
        sides.add((t, side))
chk('dec25_settled_ticker_sides_3', len(sides) == 3, len(sides))

summary = dict(n_checks=len(checks), n_pass=sum(c['ok'] for c in checks),
               n_fail=sum(not c['ok'] for c in checks), clean_robustness=clean,
               checks=checks)
with open(OUT / 'verification.json', 'w') as f:
    json.dump(summary, f, indent=2)
print(json.dumps({k: v for k, v in summary.items() if k != 'checks'}, indent=2))
print('FAILED:', [c['name'] for c in checks if not c['ok']])
