#!/usr/bin/env python3
"""CLA-907 follow-ups: (c) within-date permutation p-values for the mid-rung opponent contrast on the
production ladder; (a) placed-vs-passed split of the wide-open volume lead on the Kalshi threes universe.
Reads only JSONL extracts. Single thread."""
import os
for v in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[v] = '1'
import json, re, math
import numpy as np, pandas as pd
REP = '/workspace/master-betting/research/claude_architect/reports/'
rng = np.random.default_rng(9074)
SUF = {'Jr.', 'Jr', 'Sr.', 'Sr', 'II', 'III', 'IV'}


def nc(s):
    w = [x for x in str(s).split(' ') if x not in SUF]
    return re.sub('[^A-Za-z]', '', w[0][:1] + w[-1]).upper()


def cl(d, g):
    d = np.asarray(d, float); m = d.mean()
    s = pd.DataFrame({'d': d, 'g': g}).groupby('g').d.agg(['sum', 'count']); G = len(s)
    if G < 2:
        return m, float('nan')
    e = s['sum'] - m * s['count']
    return m, math.sqrt((e ** 2).sum() * G / (G - 1)) / len(d)


out = {}
T = pd.read_json(REP + 'CLA-907_scripts/wf_prod_ladder.jsonl', lines=True, dtype={'gid': str}, convert_dates=False)
T['date'] = T['date'].astype(str).str[:10]
bands = (('mid', (T.pr >= 0.35) & (T.pr <= 0.65)), ('lower_mid', (T.pr >= 0.15) & (T.pr < 0.35)), ('upper_mid', (T.pr > 0.65) & (T.pr < 0.85)))
for reg, mk in bands:
    S = T[mk].reset_index(drop=True); r = (S.y - S.pr).values
    tg = S.drop_duplicates(['gid', 'opp'])[['date', 'gid', 'opp', 'z_dat', 'z_das', 'z_dao']].reset_index(drop=True)
    tg['ix'] = np.arange(len(tg))
    idx = S[['gid', 'opp']].merge(tg[['gid', 'opp', 'ix']], on=['gid', 'opp'], how='left')['ix'].values
    grp = list(tg.groupby('date').indices.values())
    for f in ('dat', 'das', 'dao'):
        z0 = tg['z_' + f].values

        def st(zv):
            zz = zv[idx]; hi = zz > 0.43; lo = zz < -0.43
            return r[hi].mean() - r[lo].mean()
        ob = st(z0); nul = []
        for _ in range(2000):
            zv = z0.copy()
            for ii in grp:
                zv[ii] = rng.permutation(zv[ii])
            nul.append(st(zv))
        nul = np.array(nul)
        out[reg + '|' + f] = dict(n=len(S), games=int(S.gid.nunique()), team_games=len(tg), diff_pp=round(100 * ob, 2),
                                  null_sd_pp=round(100 * float(nul.std()), 2), p_perm=round(float((np.abs(nul) >= abs(ob)).mean()), 4))
    for fo, s in S.groupby('fold'):
        hi = s.z_dat > 0.43; lo = s.z_dat < -0.43
        out[reg + '|dat|fold%d' % fo] = dict(nh=int(hi.sum()), nl=int(lo.sum()), d0=s.date.min(), d1=s.date.max(),
                                             diff_pp=round(100 * float((s.y - s.pr)[hi].mean() - (s.y - s.pr)[lo].mean()), 2))

H = pd.read_json(REP + 'CLA-605_scripts/half.jsonl', lines=True, dtype={'gid': str, 'id': str}, convert_dates=False)
H['key'] = H.gid + '|' + H.n.map(nc)
Hk = H.drop_duplicates('key', keep=False)[['key', 'wo36']]
U = pd.read_json(REP + 'CLA-605_scripts/univ_half.jsonl', lines=True, dtype={'gid': str}, convert_dates=False)
U['dt'] = U['dt'].astype(str).str[:10]
U = U[U.dt < '2026-12-27'].copy(); U['key'] = U.gid + '|' + U.player.map(nc); U = U.merge(Hk, on='key', how='left')
A = U[((U.ask - U.bid) <= 0.0401) & (U.chk == U.hit)].dropna(subset=['wo36', 'mid'])
sets = (('yes80', A[(A.side == 'yes') & (A.mid >= 0.80)]), ('yes85', A[(A.side == 'yes') & (A.mid >= 0.85)]), ('no90', A[(A.side == 'no') & (A.mid >= 0.90)]))
for nm, s in sets:
    for pl in (True, False):
        cells = (('wo36_hi', s[(s.placed == pl) & (s.wo36 > 4.37)]), ('wo36_lo', s[(s.placed == pl) & (s.wo36 <= 4.37)]),
                 ('t36_hi', s[(s.placed == pl) & (s.t36 > 6.5)]), ('t36_lo', s[(s.placed == pl) & (s.t36 <= 6.5)]))
        for fl, ss in cells:
            if len(ss) < 5:
                continue
            m, se = cl((ss.hit - ss.mid).values, ss.dt.values)
            out['%s|placed=%s|%s' % (nm, pl, fl)] = dict(n=len(ss), dates=int(ss.dt.nunique()), hit=round(float(ss.hit.mean()), 4), mid=round(float(ss.mid.mean()), 4),
                                                         ask=round(float(ss.ask.mean()), 4), d_pp=round(100 * m, 2), se_pp=round(100 * se, 2))
    out[nm + '|rung1_share'] = dict(placed=round(float((s[s.placed].thr == 1).mean()), 3) if s.placed.sum() else None, passed=round(float((s[~s.placed].thr == 1).mean()), 3))
json.dump(out, open(REP + 'CLA-907_scripts/cla907_followups.json', 'w'), indent=1)
for k, v in out.items():
    print(k, json.dumps(v))
