#!/usr/bin/env python3
"""Exp 103 = scout-2026-12-01-131 (Lopez & Schuckers 2016): NHL shootouts are near coin flips -> drop/neutralise
SO results in team strength and shrink the SO share of the win prob toward 0.5. PAPER / RESEARCH ONLY.
Network: public api-web.nhle.com club schedules (read-only GET, cached in exp103_cache/, not committed).

PREREG (written before first scored run, 2026-12-01 ~20:10 PT):
- Data: NHL regular-season games (gameType 2), seasons 2021-22 .. 2026-27 (current season to date, finals only).
  Outcome: home win incl. OT/SO (Kalshi NHL moneyline settles incl. shootout). lastPeriodType gives REG/OT/SO.
- Model: plain Elo on win/loss, rating start 1500, season carry-over r <- 1500 + (1-R)*(r-1500) with R=1/3,
  p_home = 1/(1+10^(-(dr+HFA)/400)). Grid K in {4,6,8,10,12,16}, HFA in {0,20,35,50,65} fit per variant by log
  loss on TRAIN = 2022-23..2024-25 (2021-22 is warm-up only, never scored).
- Variants:
  A  baseline: every game updates with its W/L.
  B  SO-as-tie: SO games update with result 0.5 (SO winner ignored in strength).
  C  B ratings + SO-shrunk prediction: p = (1-s)*p_B + s*0.5, s = TRAIN SO share of games (fixed, not refit).
- OOS: 2025-26 full season (VAL) and 2026-27 to date (CUR). Both strictly after TRAIN, no refit.
- Primary: LL(A) - LL(variant) on VAL+CUR pooled; game-date cluster bootstrap B=2000 seed 0.
  CONFIRMED if the best of B/C has 95% CI lower bound > 0 (variant better) on pooled OOS AND point > 0 in each of
  VAL and CUR. Otherwise NOT CONFIRMED. Brier reported too. SO rate and SO home-win rate reported as context.
- Counterargument up front: Elo on W/L is a weak baseline; a gain over it may not survive vs the market close.
  Current-season market closes in game_lines.db (is_close) are few; any market comparison is descriptive only.
"""
import json, os, time, urllib.request, numpy as np
SL = os.path.dirname(os.path.abspath(__file__)); CA = os.path.join(SL, 'exp103_cache'); os.makedirs(CA, exist_ok=True)
TEAMS = ['ANA','BOS','BUF','CGY','CAR','CHI','COL','CBJ','DAL','DET','EDM','FLA','LAK','MIN','MTL','NSH','NJD','NYI','NYR',
         'OTT','PHI','PIT','SJS','SEA','STL','TBL','TOR','VAN','VGK','WSH','WPG','ARI','UTA']
SEAS = ['20212022','20222023','20232024','20242025','20252026','20262027']
def get(team, s):
    f = os.path.join(CA, f'{team}_{s}.json')
    if os.path.exists(f): return json.load(open(f))
    try:
        with urllib.request.urlopen(urllib.request.Request(f'https://api-web.nhle.com/v1/club-schedule-season/{team}/{s}', headers={'User-Agent': 'curl/8.5.0'}), timeout=30) as r: d = json.load(r)
    except Exception as e: d = {'games': [], 'err': str(e)}
    json.dump(d, open(f, 'w')); time.sleep(0.15); return d
G = {}
for s in SEAS:
    for t in TEAMS:
        for g in get(t, s).get('games', []):
            if g.get('gameType') != 2: continue
            o = (g.get('gameOutcome') or {}).get('lastPeriodType'); hs = g['homeTeam'].get('score'); as_ = g['awayTeam'].get('score')
            if o is None or hs is None or as_ is None or hs == as_: continue
            G[g['id']] = dict(id=g['id'], date=g['gameDate'], season=s, h=g['homeTeam']['abbrev'], a=g['awayTeam']['abbrev'],
                              y=int(hs > as_), o=o)
games = sorted(G.values(), key=lambda x: (x['date'], x['id']))
print('games', len(games), {s: sum(g['season'] == s for g in games) for s in SEAS})
def run(K, HFA, so_tie):
    r = {}; cur = None; out = []
    for g in games:
        if g['season'] != cur:
            cur = g['season']; r = {k: 1500 + (2/3) * (v - 1500) for k, v in r.items()}
        rh, ra = r.get(g['h'], 1500), r.get(g['a'], 1500)
        p = 1 / (1 + 10 ** (-(rh - ra + HFA) / 400)); out.append(p)
        res = 0.5 if (so_tie and g['o'] == 'SO') else g['y']
        d = K * (res - p); r[g['h']] = rh + d; r[g['a']] = ra - d
    return np.array(out)
y = np.array([g['y'] for g in games]); seas = np.array([g['season'] for g in games]); dates = np.array([g['date'] for g in games])
TR = np.isin(seas, ['20222023','20232024','20242025']); VAL = seas == '20252026'; CUR = seas == '20262027'; OOS = VAL | CUR
ll = lambda p, m: -(y[m]*np.log(p[m]) + (1-y[m])*np.log(1-p[m]))
def fit(so_tie):
    best = None
    for K in [4,6,8,10,12,16]:
        for H in [0,20,35,50,65]:
            p = run(K, H, so_tie); v = ll(p, TR).mean()
            if best is None or v < best[0]: best = (v, K, H, p)
    return best
fA = fit(False); fB = fit(True)
so = np.array([g['o'] == 'SO' for g in games], dtype=bool); s_share = so[TR].mean()
P = {'A': fA[3], 'B': fB[3], 'C': (1 - s_share) * fB[3] + s_share * 0.5}
out = dict(fit={'A': dict(K=fA[1], HFA=fA[2]), 'B': dict(K=fB[1], HFA=fB[2])}, train_SO_share=float(s_share),
           n={'TRAIN': int(TR.sum()), 'VAL': int(VAL.sum()), 'CUR': int(CUR.sum())},
           SO_home_win_rate={k: float(y[so & m].mean()) for k, m in [('TRAIN', TR), ('OOS', OOS)]},
           SO_n={k: int((so & m).sum()) for k, m in [('TRAIN', TR), ('VAL', VAL), ('CUR', CUR)]})
for k, m in [('TRAIN', TR), ('VAL', VAL), ('CUR', CUR), ('OOS', OOS)]:
    out[k] = {v: dict(LL=round(float(ll(P[v], m).mean()), 5), Brier=round(float(((P[v][m]-y[m])**2).mean()), 5)) for v in P}
rng = np.random.default_rng(0); ud = np.unique(dates[OOS]); idx = {d: np.where(OOS & (dates == d))[0] for d in ud}
bs = {v: [] for v in ['B', 'C']}
la = ll(P['A'], np.ones(len(y), bool)); lv = {v: ll(P[v], np.ones(len(y), bool)) for v in ['B', 'C']}
for b in range(2000):
    ii = np.concatenate([idx[d] for d in rng.choice(ud, len(ud))])
    for v in bs: bs[v].append(float((la[ii] - lv[v][ii]).mean()))
out['OOS_LLgain_vs_A'] = {v: dict(point=float((la[OOS]-lv[v][OOS]).mean()), ci=[float(np.percentile(bs[v], 2.5)), float(np.percentile(bs[v], 97.5))],
                                  VAL=float((la[VAL]-lv[v][VAL]).mean()), CUR=float((la[CUR]-lv[v][CUR]).mean())) for v in bs}
ok = [v for v in bs if out['OOS_LLgain_vs_A'][v]['ci'][0] > 0 and out['OOS_LLgain_vs_A'][v]['VAL'] > 0 and out['OOS_LLgain_vs_A'][v]['CUR'] > 0]
out['verdict'] = 'CONFIRMED (' + ','.join(ok) + ')' if ok else 'NOT CONFIRMED'
json.dump(out, open(os.path.join(SL, 'exp103_scout131_results.json'), 'w'), indent=1)
print(json.dumps(out, indent=1))
