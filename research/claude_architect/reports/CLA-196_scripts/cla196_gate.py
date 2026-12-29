#!/usr/bin/env python3
"""CLA-196: emulate the per-leg edge gate of scripts/placer_gate.py (rule 2: calibrated p >= ask + taker fee + 0.01)
on the tracked walk-forward legs and score passers against failers. Run after cla196_wf.py: python3 -I cla196_gate.py
"""
import numpy as np, pandas as pd
S = '/workspace/master-betting/research/claude_architect/reports/CLA-196_scripts'
pd.set_option('display.width', 250); pd.set_option('display.max_rows', 500)
pd.set_option('display.float_format', lambda v: '%.4f' % v)


def cs(e, d):
    e = np.asarray(e, float); n = len(e)
    if n == 0:
        return 0, np.nan, np.nan
    mu = e.mean()
    g = pd.Series(e - mu).groupby(np.asarray(d)).sum().values
    D = len(g)
    se = np.sqrt(D / (D - 1) * (g ** 2).sum()) / n if D > 1 else np.nan
    return n, mu, se


wf = pd.read_json(S + '/wf_trk_iso.jsonl', lines=True, dtype={'g': str}); wf['d'] = wf.d.astype(str).str[:10]
T = wf[wf.w <= 0.0501].copy()
T['fee'] = np.ceil((T.a + 0.07 * T.a * (1 - T.a)) * 10000 - 1e-9) / 10000 - T.a
print('mean fee per contract at ask>=0.90: %.4f ; at ask 0.80-0.90: %.4f' % (T[T.a >= 0.90].fee.mean(), T[(T.a >= 0.80) & (T.a < 0.90)].fee.mean()))
rows = []
for sc in ['c', 'ic']:
    T['pass_'] = T[sc] >= T.a + T.fee + 0.01
    for lab, d0 in [('ask>=0.80', T[T.a >= 0.80]), ('ask>=0.90', T[T.a >= 0.90]), ('ask>=0.90 PROP_YES', T[(T.a >= 0.90) & (T.cls == 'PROP_YES')]),
                    ('ask>=0.90 PROP_NO', T[(T.a >= 0.90) & (T.cls == 'PROP_NO')]), ('ask>=0.90 LINE', T[(T.a >= 0.90) & T.cls.str.startswith('LINE')]),
                    ('ask>=0.90 nba', T[(T.a >= 0.90) & (T.sp == 'nba')]), ('ask>=0.90 ncaab', T[(T.a >= 0.90) & (T.sp == 'ncaab')]), ('ask>=0.90 nhl', T[(T.a >= 0.90) & (T.sp == 'nhl')])]:
        for nm, g in [('pass', d0[d0.pass_]), ('fail', d0[~d0.pass_])]:
            n, mu, se = cs(g.y - g.a, g.d); _, mu2, se2 = cs(g.y - g.m, g.d)
            rows.append(dict(score=sc, set=lab, gate=nm, n=n, dates=g.d.nunique(), hit=g.y.mean() if n else np.nan, ask=g.a.mean() if n else np.nan, claimed=g[sc].mean() if n else np.nan,
                             hit_minus_ask_pp=100 * mu, se_pp=100 * se, hit_minus_mid_pp=100 * mu2, net_per_1usd_after_fee=((g.y - g.a - g.fee) / (g.a + g.fee)).mean() if n else np.nan))
        p_, f_ = d0[d0.pass_], d0[~d0.pass_]
        if len(p_) and len(f_):
            e = pd.concat([p_.assign(s=1), f_.assign(s=0)])
            # difference in (hit - ask) between passers and failers with a date-clustered SE via per-date contrast
            dd = e.assign(r=e.y - e.a).groupby(['d', 's']).r.agg(['sum', 'size']).unstack('s').fillna(0)
            mp = (p_.y - p_.a).mean(); mf = (f_.y - f_.a).mean()
            infl = (dd[('sum', 1)] - mp * dd[('size', 1)]) / len(p_) - (dd[('sum', 0)] - mf * dd[('size', 0)]) / len(f_)
            D = len(infl); se_d = float(np.sqrt(D / (D - 1) * (infl ** 2).sum()))
            rows.append(dict(score=sc, set=lab, gate='pass minus fail', n=len(p_), dates=D, hit_minus_ask_pp=100 * (mp - mf), se_pp=100 * se_d))
print(pd.DataFrame(rows).to_string(index=False))
print('DONE')
