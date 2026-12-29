#!/usr/bin/env python3
"""MR-58 scoring per PREREG.md (committed a1e55a1fd before this script ran). Read-only inputs."""
import json, collections, math, sys
import numpy as np, pandas as pd
R = '/workspace/master-betting/'
FRESH_H = float(sys.argv[1]) if len(sys.argv) > 1 else 3.0
SEED, B = 20261211, 2000
fee = lambda a: 0.07*a*(1-a)
SER = {'KXNBAPTS': ('nba', 'player_points'), 'KXNBAREB': ('nba', 'player_rebounds'), 'KXNBAAST': ('nba', 'player_assists'),
       'KXNBA3PT': ('nba', 'player_threes'), 'KXNHLPTS': ('nhl', 'player_points'), 'KXNCAAMBTOTAL': ('ncaab', 'total'),
       'KXNCAAMBSPREAD': ('ncaab', 'spread'), 'KXNCAAMBGAME': ('ncaab', 'moneyline')}
tok = lambda t: t.split('-')[1] if '-' in t else t
# results
res = {}
for l in open(R+'research/forward_tracker/results.jsonl'):
    try:
        z = json.loads(l)
        if z.get('result') in ('yes', 'no') and z.get('status') in ('settled', 'finalized', 'determined'): res[z['ticker']] = z['result']
    except ValueError: pass
latest = {}
for l in open(R+'data/real_kalshi_combos.jsonl'):
    z = json.loads(l)
    if z.get('row_type') == 'leg_grades': latest[z['ticker']] = z
conf = collections.Counter()
for z in latest.values():
    for a in z.get('legs', []):
        if a.get('result') in ('yes', 'no') and a.get('market_status') in ('settled', 'finalized', 'determined'):
            t = a['market_ticker']
            if t in res and res[t] != a['result']: conf['conflict'] += 1; continue
            res[t] = a['result']
ref = json.load(open('/workspace/overnight_dec11/native_results_refresh.json'))
for t, z in ref['markets'].items():
    if z.get('status') in ('settled', 'finalized', 'determined') and z.get('result') in ('yes', 'no'):
        if t in res and res[t] != z['result']: conf['conflict'] += 1; continue
        res.setdefault(t, z['result'])
# tracker: last pre-tip quote per ticker-side
last = {}
for l in open(R+'research/forward_tracker/log.jsonl'):
    r = json.loads(l)
    if r.get('src') != 'live' or r.get('side') not in ('yes', 'no'): continue
    tip = pd.Timestamp(r['tip']); t = pd.Timestamp(r['logged_at'])
    d = tip.tz_convert('America/Los_Angeles').strftime('%Y-%m-%d')
    if not ('2026-12-03' <= d <= '2026-12-10') or t >= tip: continue
    k = (r['ticker'], r['side'])
    if k not in last or t > last[k][0]: last[k] = (t, tip, d, r)
rows = []
cnt = collections.Counter()
for (tk, sd), (t, tip, d, r) in last.items():
    cnt['tracker_last'] += 1
    if (tip - t).total_seconds() > FRESH_H*3600: cnt['stale'] += 1; continue
    if r.get('spread') is None or r['spread'] > .10: cnt['wide'] += 1; continue
    if tk not in res: cnt['unsettled'] += 1; continue
    cp, a = r.get('cal_p'), r.get('ask')
    if not isinstance(cp, (int, float)) or not isinstance(a, (int, float)) or not 0 < a < 1: cnt['nop'] += 1; continue
    rows.append(dict(src='T', ticker=tk, side=sd, sport=r['sport'], market=r['market'], date=d, game=r['sport']+'|'+tok(tk),
                     cal=float(cp), ask=float(a), y=int(res[tk] == sd)))
T = pd.DataFrame(rows)
# placed legs Dec 1-10 with p_cal
P = {}
for z in latest.values():
    for a in z.get('legs', []):
        tk, sd = a['market_ticker'], a.get('side')
        ser = tk.split('-')[0]
        dd = tok(tk)[:7]
        try: d = pd.Timestamp(dd, tz=None).strftime('%Y-%m-%d') if False else pd.to_datetime(dd, format='%y%b%d').strftime('%Y-%m-%d')
        except Exception: continue
        if not ('2026-12-01' <= d <= '2026-12-10'): continue
        if a.get('p_cal') is None or a.get('side_ask') is None or a.get('outcome') not in ('hit', 'miss'): continue
        sp, mk = SER.get(ser, (a.get('sport') or 'other', 'other:'+ser))
        P.setdefault((tk, sd), dict(src='P', ticker=tk, side=sd, sport=sp, market=mk, date=d, game=sp+'|'+tok(tk),
                                    cal=float(a['p_cal']), ask=float(a['side_ask']), y=int(a['outcome'] == 'hit')))
P = pd.DataFrame(P.values())
cnt['placed_with_pcal'] = len(P)
if len(P):
    keys = set(zip(P.ticker, P.side)); T = T[[k not in keys for k in zip(T.ticker, T.side)]]
D = pd.concat([P, T], ignore_index=True)
D['fee'] = fee(D.ask); D['r'] = D.y - D.ask - D.fee
D['floor'] = (np.minimum(D.cal, D.ask) >= .80) & (D.ask >= .825)
D['sel'] = D.floor & (D.cal >= D.ask + D.fee)
D['band'] = pd.cut(D.ask, [.825, .85, .90, .95, 1.0], right=False, labels=['.825-.85', '.85-.90', '.90-.95', '.95+']).astype(str)
D['seg'] = D.sport+'|'+D.market+'|'+D.side+'|'+D.band
def boot(d, col, clus, rng):
    g = d.groupby(clus)[col].agg(['sum', 'count']); s, n = g['sum'].to_numpy(), g['count'].to_numpy()
    idx = rng.integers(0, len(n), (B, len(n))); return s[idx].sum(1)/n[idx].sum(1)
def summ(d):
    rng = np.random.default_rng(SEED)
    d = d.assign(cg=d.y - d.cal, bd=(d.cal-d.y)**2-(d.ask-d.y)**2)
    o = dict(n=len(d), games=int(d.game.nunique()), dates=int(d.date.nunique()), hit=round(d.y.mean(), 4), ask=round(d.ask.mean(), 4),
             cal=round(d.cal.mean(), 4), r=round(d.r.mean(), 4), brier_cal_minus_ask=round(d.bd.mean(), 5))
    if d.game.nunique() >= 2:
        bg = boot(d, 'r', 'game', rng); o['r_ci_game'] = [round(float(x), 4) for x in np.percentile(bg, [2.5, 97.5])]
        o['p_one_sided'] = float((1+np.sum(bg <= 0))/(B+1))
        cg = boot(d, 'cg', 'game', rng); o['hit_minus_cal_ci'] = [round(float(x), 4) for x in np.percentile(cg, [2.5, 97.5])]
        bb = boot(d, 'bd', 'game', rng); o['brier_ci_game'] = [round(float(x), 5) for x in np.percentile(bb, [2.5, 97.5])]
    if d.date.nunique() >= 2:
        bd = boot(d, 'r', 'date', rng); o['r_ci_date'] = [round(float(x), 4) for x in np.percentile(bd, [2.5, 97.5])]
    x = d[d.date != '2026-12-10']; o['r_ex_dec10'] = round(x.r.mean(), 4) if len(x) else None; o['n_ex_dec10'] = len(x)
    return o
out = dict(fresh_h=FRESH_H, counts=dict(cnt), conflicts=dict(conf), n_rows=len(D), n_floor=int(D.floor.sum()), n_sel=int(D.sel.sum()),
           by_src=D[D.sel].src.value_counts().to_dict(), segments={}, segments_floor_all={}, pooled={})
for k, g in D[D.sel].groupby('seg'): out['segments'][k] = summ(g)
for k, g in D[D.floor].groupby('seg'): out['segments_floor_all'][k] = summ(g)
out['pooled']['selected'] = summ(D[D.sel]); out['pooled']['floor_all'] = summ(D[D.floor])
for sp, g in D[D.sel].groupby('sport'): out['pooled']['selected|'+sp] = summ(g)
# eligibility + Holm
el = [k for k, v in out['segments'].items() if v['n'] >= 100 and v['games'] >= 30 and v['dates'] >= 5]
ps = sorted(el, key=lambda k: out['segments'][k]['p_one_sided']); run = 0
for i, k in enumerate(ps):
    run = max(run, (len(ps)-i)*out['segments'][k]['p_one_sided']); out['segments'][k]['holm_p'] = min(1., run)
for k, v in out['segments'].items():
    v['eligible_min_n'] = k in el
    v['certify'] = bool(k in el and v['r_ci_game'][0] > 0 and v.get('r_ci_date', [-1])[0] > 0 and v['holm_p'] < .05
                        and v['hit_minus_cal_ci'][1] >= 0 and (v['r_ex_dec10'] or -1) > 0)
out['eligible'] = el; out['certified'] = [k for k, v in out['segments'].items() if v['certify']]
tag = str(FRESH_H).replace('.', 'p')
json.dump(out, open(f'results_fresh{tag}h.json', 'w'), indent=1)
D.to_csv(f'legs_fresh{tag}h.csv.gz', index=False, compression='gzip')
print(json.dumps({k: out[k] for k in ('counts', 'conflicts', 'n_rows', 'n_floor', 'n_sel', 'by_src', 'eligible', 'certified')}))
print('POOLED', json.dumps(out['pooled']))
for k, v in sorted(out['segments'].items(), key=lambda x: -x[1]['n']):
    print(k, {x: v.get(x) for x in ('n', 'games', 'dates', 'hit', 'ask', 'cal', 'r', 'r_ci_game', 'r_ci_date', 'hit_minus_cal_ci', 'holm_p', 'r_ex_dec10', 'certify')})
