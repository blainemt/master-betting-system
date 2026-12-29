#!/usr/bin/env python3
"""Exp 68: IDEA-105 forward look, frozen in PREREG_IDEA105_PROP_VS_GAMELINE.md (read it first). PAPER / READ-ONLY.
Primary arm = real ticket legs (legs files linked in data/real_kalshi_combos.jsonl, ticket placed_at >= CUT) with a stored fill ask.
Modes: count (counts only: legs/games/days by type; no prices, no outcomes) | score (refuses until trigger; ONE look ->
exp68_idea105_score.json; refuses if that file exists). Outcomes only in score: public unauthenticated GET /markets/{ticker}, paced.
Reuses Exp 66 leg parsing (model p not needed) and the Exp 56 return r = (y - a - 0.07a(1-a))*100.
"""
import os, sys, json, re, time, collections, urllib.request, urllib.error, datetime as dt
import numpy as np, pandas as pd
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(os.path.join(H, '../..'))
CUT = dt.datetime.fromisoformat('2026-12-02T00:00:00-08:00'); DEADLINE = '2027-02-28'
GL = {'GAME', 'SPREAD', 'TOTAL', 'TEAMTOTAL', '1H', '1HSPREAD', '1HTOTAL', '2H', '2HSPREAD', '2HTOTAL', 'ML'}
LEAG = ['KXNCAAMB', 'KXNCAAWB', 'KXNCAAF', 'KXNBA', 'KXNHL', 'KXNFL', 'KXMLB']; MON = dict(JAN='01', FEB='02', OCT='10', NOV='11', DEC='12')
def num(v):
    try: x = float(v)
    except Exception: return None
    if 1 < x <= 100: x /= 100
    return x if 0 < x < 1 else None
def ask(l, side):
    for k in ('entry_ask', 'live_ask', 'ask', 'yes_ask', 'ask_drafted'):
        if k == 'yes_ask' and side == 'no': continue
        x = num(l.get(k))
        if x is not None: return x
    return None
legs, seen = [], set()
for c in (json.loads(l) for l in open(os.path.join(R, 'data/real_kalshi_combos.jsonl')) if l.strip()):
    f, pa = c.get('legs_file'), c.get('placed_at')
    if not f or f in seen or not pa or dt.datetime.fromisoformat(str(pa).replace('Z', '+00:00')) < CUT: continue
    seen.add(f); d = json.load(open(os.path.join(R, f))); L = d.get('legs') if isinstance(d, dict) else d
    if isinstance(L, dict): L = list(L.values())
    for l in L or []:
        if not isinstance(l, dict): continue
        t = l.get('ticker') or l.get('kalshi_ticker') or l.get('market_ticker') or ''
        if not t or 'MVE' in t: continue
        side = str(l.get('side') or 'yes').lower(); seg = t.split('-'); pre = next((k for k in LEAG if seg[0].startswith(k)), 'KX')
        m = re.search(r'(\d\d)(JAN|FEB|OCT|NOV|DEC)(\d\d)', seg[1] if len(seg) > 1 else '')
        legs.append(dict(ticket=f, ticker=t, side=side, a=ask(l, side), game=seg[1] if len(seg) > 1 else t,
                         day=f"20{m.group(1)}-{MON[m.group(2)]}-{m.group(3)}" if m else None, type='GAME-LINE' if seg[0][len(pre):] in GL else 'PLAYER-PROP'))
D = pd.DataFrame(legs, columns=['ticket', 'ticker', 'side', 'a', 'game', 'day', 'type'])
A = D[D.a.notna()]
def cnt(x): return dict(legs=len(x), tickets=int(x.ticket.nunique()), games=int(x.game.nunique()), n_days=int(x.day.nunique()), date_min=x.day.min() if len(x) else None, date_max=x.day.max() if len(x) else None)
C = dict(cutoff=CUT.isoformat(), legs_total=len(D), legs_with_ask=len(A), legs_without_ask=int(D.a.isna().sum()), pooled=cnt(A), by_type={t: cnt(A[A.type == t]) for t in ('PLAYER-PROP', 'GAME-LINE')})
trig = C['pooled']['n_days'] >= 14 and all(C['by_type'][t]['legs'] >= 30 for t in C['by_type'])
C['trigger_met'] = trig
if sys.argv[1:] == ['count']: print(json.dumps(C, indent=1, default=str)); sys.exit()
if sys.argv[1:] != ['score']: sys.exit('usage: count | score')
OUT = os.path.join(H, 'exp68_idea105_score.json')
if not trig: sys.exit('trigger not met; no look. ' + json.dumps(C, default=str))
if os.path.exists(OUT): sys.exit('already looked: ' + OUT)
def res(t):
    for i in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(f'https://api.elections.kalshi.com/trade-api/v2/markets/{t}', headers={'User-Agent': 'strategy-lab-readonly'}), timeout=15) as r: m = json.load(r)['market']
            time.sleep(0.15); return m
        except urllib.error.HTTPError as e:
            if e.code == 404: return {}
            time.sleep(2 ** i)
        except Exception: time.sleep(2 ** i)
    return {}
ys = []
for t, s in zip(A.ticker, A.side):
    m = res(t); r_ = m.get('result')
    if r_ in ('yes', 'no'): ys.append(1.0 if r_ == s else 0.0)
    elif r_ == 'scalar' and m.get('settlement_value_dollars') is not None:
        v = float(m['settlement_value_dollars']); ys.append(v if s == 'yes' else 1 - v)
    else: ys.append(np.nan)
A = A.assign(y=ys).dropna(subset=['y']); A['r'] = (A.y - A.a - 0.07 * A.a * (1 - A.a)) * 100
def boot(x, seed=105):
    g = x.groupby('game').r.agg(['sum', 'size']); rng = np.random.default_rng(seed); k = rng.integers(0, len(g), (2000, len(g)))
    v = g['sum'].values[k].sum(1) / g['size'].values[k].sum(1); return [round(float(q), 3) for q in np.percentile(v, [2.5, 97.5])]
P_, G_ = A[A.type == 'PLAYER-PROP'], A[A.type == 'GAME-LINE']
gap = []; rng = np.random.default_rng(1050); gp, gg = P_.game.unique(), G_.game.unique()
for _ in range(2000):
    sp = pd.concat([P_[P_.game == g] for g in rng.choice(gp, len(gp))]); sg = pd.concat([G_[G_.game == g] for g in rng.choice(gg, len(gg))]); gap.append(sp.r.mean() - sg.r.mean())
OUTD = dict(C, prop=dict(cnt(P_), r=round(float(P_.r.mean()), 3), ci=boot(P_)), gameline=dict(cnt(G_), r=round(float(G_.r.mean()), 3), ci=boot(G_)),
            gap=round(float(P_.r.mean() - G_.r.mean()), 3), gap_ci=[round(float(q), 3) for q in np.percentile(gap, [2.5, 97.5])])
OUTD['verdict'] = 'TOO SHORT (IDEA-56)' if OUTD['pooled']['n_days'] < 14 else ('SUPPORTED: props-only stacks' if OUTD['prop']['ci'][0] > 0 and OUTD['gap_ci'][0] > 0 else 'NOT SUPPORTED')
json.dump(OUTD, open(OUT, 'w'), indent=1, default=str); print(json.dumps(OUTD, indent=1, default=str))
