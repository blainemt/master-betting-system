#!/usr/bin/env python3
"""CLA-190 test 2 (NHL): walk-forward starting-goalie probability prior and its value for tail totals.
Source: CLA-110 tg.jsonl (strictly pre-game team-game rows, 2024-25 to Dec 22 2026)."""
import json, math
import numpy as np, pandas as pd
from sklearn.linear_model import LogisticRegression
R = '/workspace/master-betting/research/claude_architect/reports/'
OUT = R + 'CLA-190_scripts/'
T = pd.DataFrame([json.loads(l) for l in open(R + 'CLA-110_scripts/tg.jsonl')])
T = T.sort_values(['d', 'gid']).reset_index(drop=True)
print('team-games', len(T), 'seasons', T['s'].value_counts().sort_index().to_dict())
D = T[(T['n'] >= 10) & T['n1share'].notna() & T['isn1'].notna()].copy()
D['y'] = D['isn1'].astype(int)
D['b2b2'] = D['b2b2'].astype(int); D['b2b1'] = D['b2b1'].astype(int); D['n1prev'] = D['n1prev'].astype(int)
D['home'] = (D['hr'] == 'H').astype(int)
D['rest'] = D['rest'].fillna(2).clip(upper=5)
D['x_b2b2_prev'] = D['b2b2'] * D['n1prev']
D['x_b2b1_noprev'] = D['b2b1'] * (1 - D['n1prev'])
D['dq'] = (D['qalt'].fillna(D['lgr']) - D['qn1'].fillna(D['lgr'])) * 100   # alternate minus No.1 goals against per 100 shots
FE = ['n1share', 'b2b2', 'b2b1', 'n1prev', 'x_b2b2_prev', 'x_b2b1_noprev', 'home', 'rest', 'dq']
D['ym'] = D['d'].str[:7]
months = sorted(D['ym'].unique())
first_test = '2025-10'
pred = np.full(len(D), np.nan); base = np.full(len(D), np.nan)
ymv = D['ym'].values
for m in months:
    if m < first_test: continue
    tr = ymv < m; te = ymv == m
    if tr.sum() < 500 or te.sum() == 0: continue
    lr = LogisticRegression(C=1.0, max_iter=500).fit(D.loc[tr, FE].values, D.loc[tr, 'y'].values)
    pred[te] = lr.predict_proba(D.loc[te, FE].values)[:, 1]
    base[te] = D.loc[tr, 'y'].mean()
D['p'] = pred; D['p0'] = base
Ev = D[D['p'].notna()].copy()
res = {'n_rows_model': int(len(D)), 'n_test': int(len(Ev)), 'test_span': [Ev['d'].min(), Ev['d'].max()], 'base_rate_test': round(float(Ev['y'].mean()), 4)}
res['brier_model'] = round(float(((Ev['p'] - Ev['y']) ** 2).mean()), 4)
res['brier_base'] = round(float(((Ev['p0'] - Ev['y']) ** 2).mean()), 4)
# naive rule: No.1 starts unless second night of a back-to-back after starting the first
naive = np.where((Ev['b2b2'] == 1) & (Ev['n1prev'] == 1), 0.1, 0.75)
res['brier_naive_rule'] = round(float(((naive - Ev['y']) ** 2).mean()), 4)
dd = (Ev['p'] - Ev['y']) ** 2 - (Ev['p0'] - Ev['y']) ** 2
cl = dd.groupby(Ev['d']).sum().values; C = len(cl)
res['brier_diff_se_date'] = round(math.sqrt(C / (C - 1.0) * (cl ** 2).sum()) / len(Ev), 4)
bands = [0, 0.2, 0.4, 0.6, 0.8, 0.9, 1.01]
cal = []
for a, b in zip(bands[:-1], bands[1:]):
    x = Ev[(Ev['p'] >= a) & (Ev['p'] < b)]
    if len(x): cal.append({'band': '%.1f-%.1f' % (a, b), 'n': int(len(x)), 'pred': round(float(x['p'].mean()), 3), 'actual': round(float(x['y'].mean()), 3)})
res['calibration'] = cal
print(json.dumps(res, indent=0))
lr = LogisticRegression(C=1.0, max_iter=500).fit(D[FE].values, D['y'].values)
res['coef_full_sample'] = dict(zip(FE, [round(float(c), 3) for c in lr.coef_[0]])); res['intercept'] = round(float(lr.intercept_[0]), 3)
print('coef', res['coef_full_sample'], res['intercept'])
# ---------------- value for tail totals: expected goalie mix vs actual-starter oracle vs base rate
Ev['q_exp'] = Ev['p'] * Ev['qn1'].fillna(Ev['lgr']) + (1 - Ev['p']) * Ev['qalt'].fillna(Ev['lgr'])
Ev['q_act'] = Ev['qst']
Ev['pb'] = 1 - Ev['p']; Ev['isbk'] = 1 - Ev['y']
G = Ev.groupby('gid').agg(n=('t', 'size'), d=('d', 'first'), tot=('tot', 'first'), ym=('ym', 'first'), qexp=('q_exp', 'sum'), qact=('q_act', 'sum'), pb=('pb', 'sum'), nbk=('isbk', 'sum'), pbprod=('pb', 'prod')).reset_index()
G = G[G['n'] == 2].sort_values('d').reset_index(drop=True)
print('games with both sides scored', len(G), G['d'].min(), G['d'].max())
res['games'] = int(len(G))
res['tail'] = {}
gm = sorted(G['ym'].unique())
def wf_tail(thr, feat):
    out = []
    for m in gm[2:]:
        tr = G[G['ym'] < m]; te = G[G['ym'] == m]
        if len(tr) < 150 or len(te) == 0: continue
        ytr = (tr['tot'] >= thr).astype(int).values
        p0 = (ytr.sum() + 1.0) / (len(ytr) + 2.0)
        if feat is None: p1 = np.full(len(te), p0)
        else:
            mu = tr[feat].mean(); sdv = tr[feat].std() + 1e-9
            lr = LogisticRegression(C=0.5, max_iter=500).fit(((tr[[feat]] - mu) / sdv).values, ytr)
            p1 = lr.predict_proba(((te[[feat]] - mu) / sdv).values)[:, 1]
        out.append(pd.DataFrame({'d': te['d'].values, 'y': (te['tot'] >= thr).astype(int).values, 'p0': p0, 'p1': p1}))
    O = pd.concat(out); dd = (O['p1'] - O['y']) ** 2 - (O['p0'] - O['y']) ** 2
    cl = dd.groupby(O['d']).sum().values; C = len(cl)
    return {'n': int(len(O)), 'rate': round(float(O['y'].mean()), 4), 'brier_base': round(float(((O['p0'] - O['y']) ** 2).mean()), 5), 'brier_feat': round(float(((O['p1'] - O['y']) ** 2).mean()), 5),
            'diff': round(float(dd.mean()), 5), 'se_date': round(math.sqrt(C / (C - 1.0) * (cl ** 2).sum()) / len(O), 5)}
for thr in [7, 8, 9, 10]:
    for feat in ['qexp', 'pb', 'pbprod', 'qact', 'nbk']:
        res['tail']['over_%d|%s' % (thr, feat)] = wf_tail(thr, feat)
        print('tot>=%d' % thr, feat, json.dumps(res['tail']['over_%d|%s' % (thr, feat)]))
for thr in [4, 5]:
    for feat in ['qexp', 'qact']:
        # floor side: P(total >= thr) is the YES-floor event (Over 3.5 / 4.5)
        res['tail']['floor_%d|%s' % (thr, feat)] = wf_tail(thr, feat)
        print('floor tot>=%d' % thr, feat, json.dumps(res['tail']['floor_%d|%s' % (thr, feat)]))
# bucket table: NO Over 9.5 / 8.5 / 7.5 hit rate by predicted two-backup probability and by expected-mix tercile
G['pb2'] = G['pbprod']
tb = []
for lab, x in [('P(both backups) < 2%', G[G['pb2'] < 0.02]), ('2-10%', G[(G['pb2'] >= 0.02) & (G['pb2'] < 0.10)]), ('10%+', G[G['pb2'] >= 0.10])]:
    if len(x): tb.append({'bucket': lab, 'n': int(len(x)), 'no_over_7.5': round(float((x['tot'] <= 7).mean()), 4), 'no_over_8.5': round(float((x['tot'] <= 8).mean()), 4), 'no_over_9.5': round(float((x['tot'] <= 9).mean()), 4), 'over_3.5': round(float((x['tot'] >= 4).mean()), 4), 'mean_tot': round(float(x['tot'].mean()), 3), 'actual_two_backups': round(float((x['nbk'] == 2).mean()), 3)})
res['bucket_pb2'] = tb
q = G['qexp'].quantile([1 / 3.0, 2 / 3.0]).values
tb2 = []
for lab, x in [('strong expected pair', G[G['qexp'] <= q[0]]), ('middle', G[(G['qexp'] > q[0]) & (G['qexp'] <= q[1])]), ('weak expected pair', G[G['qexp'] > q[1]])]:
    tb2.append({'bucket': lab, 'n': int(len(x)), 'no_over_7.5': round(float((x['tot'] <= 7).mean()), 4), 'no_over_8.5': round(float((x['tot'] <= 8).mean()), 4), 'no_over_9.5': round(float((x['tot'] <= 9).mean()), 4), 'over_3.5': round(float((x['tot'] >= 4).mean()), 4), 'mean_tot': round(float(x['tot'].mean()), 3)})
res['bucket_qexp'] = tb2
tb3 = []
for k in [0, 1, 2]:
    x = G[G['nbk'] == k]
    tb3.append({'actual_non_no1_starters': k, 'n': int(len(x)), 'no_over_7.5': round(float((x['tot'] <= 7).mean()), 4), 'no_over_8.5': round(float((x['tot'] <= 8).mean()), 4), 'no_over_9.5': round(float((x['tot'] <= 9).mean()), 4), 'over_3.5': round(float((x['tot'] >= 4).mean()), 4), 'mean_tot': round(float(x['tot'].mean()), 3)})
res['bucket_actual'] = tb3
for t in (tb, tb2, tb3):
    for r in t: print(json.dumps(r))
# listing-time flag quality: how often is the eventual starter foreseeable at 90%+ / 10%-
res['confident_share'] = {'p>=0.85': round(float((Ev['p'] >= 0.85).mean()), 3), 'p<=0.25': round(float((Ev['p'] <= 0.25).mean()), 3),
                          'hit_when_p>=0.85': round(float(Ev[Ev['p'] >= 0.85]['y'].mean()), 3) if (Ev['p'] >= 0.85).any() else None,
                          'hit_when_p<=0.25': round(float(Ev[Ev['p'] <= 0.25]['y'].mean()), 3) if (Ev['p'] <= 0.25).any() else None}
print(res['confident_share'])
Ev[['gid', 'd', 't', 'o', 'p', 'p0', 'y', 'q_exp', 'q_act', 'tot']].to_json(OUT + 'nhl_goalie_start_wf.jsonl', orient='records', lines=True)
json.dump(res, open(OUT + 'res_t2_goalie_start.json', 'w'), indent=1, default=str)
