#!/usr/bin/env python3
"""MR-59 frozen scorer (PREREG.md, commit b2fe8f080). Loaders/filters copied from MR-58 score.py
(sha256 feb8ee7c353c37f2b54534f8f57fc7aee7462168fe694b3d45c58e150fe777af), with the date window parametrized.
Read-only inputs. Writes only score_<mode>.json in this folder.

Usage:
  python3 score.py                      # forward test, PT dates 2026-12-12 .. 2026-12-31
  python3 score.py --sanity             # reproduce MR-58 on Dec 1-10 (placed Dec 1-10, tracker Dec 3-10)
  python3 score.py --from 2026-12-12 --to 2026-12-31
"""
import json, collections, os, sys, argparse
import numpy as np, pandas as pd
R = '/workspace/master-betting/'
HERE = os.path.dirname(os.path.abspath(__file__))
ap = argparse.ArgumentParser()
ap.add_argument('--sanity', action='store_true')
ap.add_argument('--from', dest='dfrom', default=None)
ap.add_argument('--to', dest='dto', default=None)
A = ap.parse_args()
if A.sanity:
    MODE = 'sanity'; P_FROM, T_FROM, D_TO = '2026-12-01', '2026-12-03', '2026-12-10'
else:
    MODE = 'forward'; P_FROM = T_FROM = A.dfrom or '2026-12-12'; D_TO = A.dto or '2026-12-31'
    if P_FROM < '2026-12-12': sys.exit('forward window must start on or after 2026-12-12 (Dec 1-10 is sanity only)')
SEED, B = 20261211, 2000
fee = lambda a: 0.07*a*(1-a)
SER = {'KXNBAPTS': ('nba', 'player_points'), 'KXNBAREB': ('nba', 'player_rebounds'), 'KXNBAAST': ('nba', 'player_assists'),
       'KXNBA3PT': ('nba', 'player_threes'), 'KXNHLPTS': ('nhl', 'player_points'), 'KXNCAAMBTOTAL': ('ncaab', 'total'),
       'KXNCAAMBSPREAD': ('ncaab', 'spread'), 'KXNCAAMBGAME': ('ncaab', 'moneyline')}
tok = lambda t: t.split('-')[1] if '-' in t else t
# results (MR-58 order and precedence)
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
REFP = '/workspace/overnight_dec11/native_results_refresh.json'
if os.path.exists(REFP):
    ref = json.load(open(REFP))
    for t, z in ref['markets'].items():
        if z.get('status') in ('settled', 'finalized', 'determined') and z.get('result') in ('yes', 'no'):
            if t in res and res[t] != z['result']: conf['conflict'] += 1; continue
            res.setdefault(t, z['result'])

def load(FRESH_H):
    last = {}
    for l in open(R+'research/forward_tracker/log.jsonl'):
        r = json.loads(l)
        if r.get('src') != 'live' or r.get('side') not in ('yes', 'no'): continue
        tip = pd.Timestamp(r['tip']); t = pd.Timestamp(r['logged_at'])
        d = tip.tz_convert('America/Los_Angeles').strftime('%Y-%m-%d')
        if not (T_FROM <= d <= D_TO) or t >= tip: continue
        k = (r['ticker'], r['side'])
        if k not in last or t > last[k][0]: last[k] = (t, tip, d, r)
    rows = []; cnt = collections.Counter(); unsettled_seg = []
    for (tk, sd), (t, tip, d, r) in last.items():
        cnt['tracker_last'] += 1
        if (tip - t).total_seconds() > FRESH_H*3600: cnt['stale'] += 1; continue
        if r.get('spread') is None or r['spread'] > .10: cnt['wide'] += 1; continue
        if tk not in res:
            cnt['unsettled'] += 1
            if tk.startswith('KXNCAAMBSPREAD-') and sd == 'no': unsettled_seg.append((tk, d))
            continue
        cp, a = r.get('cal_p'), r.get('ask')
        if not isinstance(cp, (int, float)) or not isinstance(a, (int, float)) or not 0 < a < 1: cnt['nop'] += 1; continue
        rows.append(dict(src='T', ticker=tk, side=sd, sport=r['sport'], market=r['market'], date=d, game=r['sport']+'|'+tok(tk),
                         cal=float(cp), ask=float(a), y=int(res[tk] == sd)))
    T = pd.DataFrame(rows)
    P = {}
    for z in latest.values():
        for a in z.get('legs', []):
            tk, sd = a['market_ticker'], a.get('side')
            ser = tk.split('-')[0]
            dd = tok(tk)[:7]
            try: d = pd.to_datetime(dd, format='%y%b%d').strftime('%Y-%m-%d')
            except Exception: continue
            if not (P_FROM <= d <= D_TO): continue
            if a.get('p_cal') is None or a.get('side_ask') is None or a.get('outcome') not in ('hit', 'miss'): continue
            sp, mk = SER.get(ser, (a.get('sport') or 'other', 'other:'+ser))
            P.setdefault((tk, sd), dict(src='P', ticker=tk, side=sd, sport=sp, market=mk, date=d, game=sp+'|'+tok(tk),
                                        cal=float(a['p_cal']), ask=float(a['side_ask']), y=int(a['outcome'] == 'hit')))
    P = pd.DataFrame(P.values())
    cnt['placed_with_pcal'] = len(P)
    if len(P):
        keys = set(zip(P.ticker, P.side)); T = T[[k not in keys for k in zip(T.ticker, T.side)]]
    D = pd.concat([P, T], ignore_index=True)
    if not len(D):  # no settled legs in window yet
        return pd.DataFrame(columns=['src', 'ticker', 'side', 'sport', 'market', 'date', 'game', 'cal', 'ask', 'y', 'seg', 'sel']), cnt, unsettled_seg
    D['fee'] = fee(D.ask); D['r'] = D.y - D.ask - D.fee
    D['floor'] = (np.minimum(D.cal, D.ask) >= .80) & (D.ask >= .825)
    D['sel'] = D.floor & (D.cal >= D.ask + D.fee)
    D['band'] = pd.cut(D.ask, [.825, .85, .90, .95, 1.0], right=False, labels=['.825-.85', '.85-.90', '.90-.95', '.95+']).astype(str)
    D['seg'] = D.sport+'|'+D.market+'|'+D.side+'|'+D.band
    S = D[(D.seg == 'ncaab|spread|no|.90-.95') & D.sel & D.ticker.str.startswith('KXNCAAMBSPREAD-')].copy()
    return S, cnt, unsettled_seg

def boot(d, col, clus, rng):
    g = d.groupby(clus)[col].agg(['sum', 'count']); s, n = g['sum'].to_numpy(), g['count'].to_numpy()
    idx = rng.integers(0, len(n), (B, len(n))); return s[idx].sum(1)/n[idx].sum(1)

def summ(d):
    o = dict(n=int(len(d)), games=int(d.game.nunique()), dates=int(d.date.nunique()))
    if not len(d): return o
    rng = np.random.default_rng(SEED)
    d = d.assign(cg=d.y - d.cal, bd=(d.cal-d.y)**2-(d.ask-d.y)**2)  # MR-58 drew these bootstraps before the date bootstrap
    o.update(hit=round(float(d.y.mean()), 4), ask=round(float(d.ask.mean()), 4), cal=round(float(d.cal.mean()), 4),
             r=round(float(d.r.mean()), 4), by_src=d.src.value_counts().to_dict(), by_date=d.groupby('date').size().to_dict())
    if d.game.nunique() >= 2:
        o['r_ci_game'] = [round(float(x), 4) for x in np.percentile(boot(d, 'r', 'game', rng), [2.5, 97.5])]
        boot(d, 'cg', 'game', rng); boot(d, 'bd', 'game', rng)  # consume RNG draws exactly as MR-58 summ() did
    if d.date.nunique() >= 2:
        o['r_ci_date'] = [round(float(x), 4) for x in np.percentile(boot(d, 'r', 'date', rng), [2.5, 97.5])]
    return o

S3, c3, u3 = load(3.0)
S1, c1, u1 = load(1.0)
p, s = summ(S3), summ(S1)
out = dict(mode=MODE, window=dict(placed_from=P_FROM, tracker_from=T_FROM, to=D_TO), conflicts=dict(conf),
           primary_3h=p, secondary_1h=s, counts_3h=dict(c3), counts_1h=dict(c1))

if MODE == 'sanity':
    status = 'SANITY'
else:
    n, g, dt = p['n'], p['games'], p['dates']
    minn = n >= 100 and g >= 30 and dt >= 5
    lo_g = p.get('r_ci_game', [None])[0]; lo_d = p.get('r_ci_date', [None])[0]
    passed = bool(minn and lo_g is not None and lo_d is not None and lo_g > 0 and lo_d > 0)
    now = pd.Timestamp.now(tz='America/Los_Angeles')
    dec31_unsettled = sorted({t for t, d in u3 if d == '2026-12-31'})
    deadline = bool(n >= 250 or now > pd.Timestamp('2027-01-01 06:00', tz='America/Los_Angeles')
                    or (now >= pd.Timestamp('2027-01-01 00:00', tz='America/Los_Angeles') and not dec31_unsettled))
    if passed: status = 'PASS'
    elif minn and p['r'] <= 0: status = 'KILL'
    elif deadline: status = 'KILL'
    else: status = 'CONTINUE'
    out.update(min_n_met=minn, deadline_reached=deadline, dec31_unsettled_spread_no=len(dec31_unsettled), status=status)
out['status'] = status
json.dump(out, open(os.path.join(HERE, f'score_{MODE}.json'), 'w'), indent=1)
f = lambda v: 'na' if v is None else f'{v:+.4f}'
ci = lambda v: 'na' if not v else f'[{v[0]:+.4f},{v[1]:+.4f}]'
print(f"MR-59 {MODE} window placed>={P_FROM} tracker>={T_FROM} to<={D_TO} | PRIMARY<=3h n={p['n']} games={p['games']} dates={p['dates']} "
      f"r={f(p.get('r'))} CI_game={ci(p.get('r_ci_game'))} CI_date={ci(p.get('r_ci_date'))} | "
      f"SECONDARY<=1h n={s['n']} games={s['games']} dates={s['dates']} r={f(s.get('r'))} CI_game={ci(s.get('r_ci_game'))} "
      f"CI_date={ci(s.get('r_ci_date'))} | STATUS={status}")
