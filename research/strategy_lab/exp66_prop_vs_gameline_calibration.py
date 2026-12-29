#!/usr/bin/env python3
"""Exp 66: realized leg hit rate vs stored model p on REAL Kalshi ticket legs, player props vs game lines. PAPER / READ-ONLY.
Sources: data/real_kalshi_combos.jsonl rows with a legs_file (+ those legs files). Outcomes: market result stored on the leg, else
research/strategy_lab/cache/kalshi_markets.json, else a public unauthenticated GET /trade-api/v2/markets/{ticker} (paced, 429 backoff),
cached in exp66_cache/markets.json. No orders, no auth.
PREREG (declared before computing; ONE look; descriptive calibration, no rule is chosen from it):
 - Unit (primary): leg record per placed ticket (a leg on two tickets counts twice, as it was bet twice). Sensitivity: unique (ticker, side).
 - Ticket = distinct legs_file. Game = ticker segment 2 (event code). Day = event date in the ticker (26MONDD).
 - Model p: first numeric in (0,1) of model_p > p > model > model_live (same as Exp 60). Legs without one are excluded (counted).
 - Fill-time ask (Exp 19b): entry_ask > live_ask > ask > yes_ask > ask_drafted; yes_ask is NOT used for NO-side legs; values > 1 are cents.
   NOT price / ask_now / market_ask / prod_ask.
 - Hit = (market result == leg side). result 'scalar'/void/unsettled -> excluded (counted).
 - Type: GAME-LINE if series (ticker segment 1 minus league prefix) in {GAME, SPREAD, TOTAL, TEAMTOTAL, 1H, 1HSPREAD, 1HTOTAL,
   2H, 2HSPREAD, 2HTOTAL, ML}; else PLAYER-PROP.
 - BARRED window: legs whose game date is 2026-11-28 or 2026-11-29 are reported in their own rows and excluded from the primary rows.
 - Per cell: n legs, n tickets, n games, n_days, date_min/max (IDEA-56: n_days < 14 -> TOO SHORT), mean model p, realized hit rate,
   hit - mean p with a game-clustered bootstrap 95% CI (B = 2000, seed 66), Brier and log loss of model p (p clipped to [0.001, 0.999]).
   Where an ask is stored: mean ask, hit - ask (game-clustered CI), Brier(ask), Brier(model) - Brier(ask) (CI). Signal-vs-actual
   (model p vs hit) is reported separately from beats-the-price (vs ask).
 - Splits: type x model-p band (<0.7, 0.7-0.8, 0.8-0.9, >=0.9); safe (ask >= 0.90) vs not (ask-stored legs only); live vs pregame;
   sport x type and series where n >= 30.
"""
import os, json, math, time, collections, urllib.request, urllib.error
import numpy as np, pandas as pd
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(os.path.join(H, '../..'))
GL = {'GAME', 'SPREAD', 'TOTAL', 'TEAMTOTAL', '1H', '1HSPREAD', '1HTOTAL', '2H', '2HSPREAD', '2HTOTAL', 'ML'}
LEAG = [('KXNCAAMB', 'cbb'), ('KXNCAAWB', 'cbbw'), ('KXNCAAF', 'cfb'), ('KXNBA', 'nba'), ('KXNHL', 'nhl'), ('KXNFL', 'nfl'), ('KXMLB', 'mlb')]
MON = dict(OCT='10', NOV='11', DEC='12')
def num(v):
    try:
        x = float(v)
    except Exception: return None
    if 1 < x <= 100: x /= 100
    return x if 0 < x < 1 else None
def first(l, keys, side=None):
    for k in keys:
        if k == 'yes_ask' and side == 'no': continue
        x = num(l.get(k))
        if x is not None: return x
    return None
OLD = json.load(open(os.path.join(H, 'cache/kalshi_markets.json')))
CF = os.path.join(H, 'exp66_cache/markets.json'); NEW = json.load(open(CF)) if os.path.exists(CF) else {}
def result(t):
    for c in (NEW, OLD):
        m = c.get(t)
        if m and m.get('result') in ('yes', 'no', 'scalar'): return m['result']
    if t in NEW and NEW[t].get('status') == '404': return None
    url = f'https://api.elections.kalshi.com/trade-api/v2/markets/{t}'
    for i in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'strategy-lab-readonly'}), timeout=15) as r: m = json.load(r)['market']
            NEW[t] = dict(result=m.get('result'), status=m.get('status')); time.sleep(0.15); return m.get('result') or None
        except urllib.error.HTTPError as e:
            if e.code == 404: NEW[t] = dict(status='404'); return None
            time.sleep(2 ** i)
        except Exception: time.sleep(2 ** i)
    return None
recs, excl = [], collections.Counter(); seen_files = set()
for c in (json.loads(l) for l in open(os.path.join(R, 'data/real_kalshi_combos.jsonl')) if l.strip()):
    f = c.get('legs_file')
    if not f or f in seen_files: continue
    seen_files.add(f); d = json.load(open(os.path.join(R, f))); L = d.get('legs') if isinstance(d, dict) else d
    if isinstance(L, dict): L = list(L.values())
    for l in L or []:
        if not isinstance(l, dict): continue
        t = l.get('ticker') or l.get('kalshi_ticker') or l.get('market_ticker') or ''
        if not t or 'MVE' in t: excl['no leg ticker'] += 1; continue
        side = str(l.get('side') or 'yes').lower(); p = first(l, ['model_p', 'p', 'model', 'model_live'])
        if p is None: excl['missing model p'] += 1; continue
        res = l.get('result') if l.get('result') in ('yes', 'no') else result(t)
        if res not in ('yes', 'no'): excl['void/scalar' if res == 'scalar' else 'ungraded/unsettled'] += 1; continue
        seg = t.split('-'); lg = next((v for k, v in LEAG if seg[0].startswith(k)), 'other')
        ser = seg[0][len(next((k for k, v in LEAG if seg[0].startswith(k)), 'KX')):]
        import re; m = re.search(r'26(OCT|NOV|DEC)(\d\d)', seg[1] if len(seg) > 1 else '')
        recs.append(dict(ticket=f, ticker=t, side=side, p=p, ask=first(l, ['entry_ask', 'live_ask', 'ask', 'yes_ask', 'ask_drafted'], side),
                         hit=int(res == side), game=seg[1] if len(seg) > 1 else t, day=f"2026-{MON[m.group(1)]}-{m.group(2)}" if m else None,
                         sport=lg, series=ser, type='GAME-LINE' if ser in GL else 'PLAYER-PROP',
                         live=bool(l.get('live') or l.get('in_game') or l.get('placed_in_game') or l.get('live_ask'))))
json.dump(NEW, open(CF, 'w'))
D = pd.DataFrame(recs); D['barred'] = D.day.isin(['2026-11-28', '2026-11-29'])
def boot(x, col):
    g = x.groupby('game')[col].agg(['sum', 'size']); rng = np.random.default_rng(66); s, n = g['sum'].values, g['size'].values
    k = rng.integers(0, len(g), (2000, len(g))); v = s[k].sum(1) / n[k].sum(1); return [round(float(q), 4) for q in np.percentile(v, [2.5, 97.5])]
def cell(x):
    if len(x) == 0: return dict(n=0)
    x = x.copy(); pc = x.p.clip(.001, .999); x['res_p'] = x.hit - x.p; x['bri'] = (x.p - x.hit) ** 2
    o = dict(n=len(x), tickets=int(x.ticket.nunique()), games=int(x.game.nunique()), n_days=int(x.day.nunique()), date_min=x.day.min(), date_max=x.day.max(),
             mean_p=round(float(x.p.mean()), 4), hit=round(float(x.hit.mean()), 4), hit_minus_p=round(float(x.res_p.mean()), 4), ci=boot(x, 'res_p'),
             brier=round(float(x.bri.mean()), 4), logloss=round(float(-(x.hit * np.log(pc) + (1 - x.hit) * np.log(1 - pc)).mean()), 4))
    a = x[x.ask.notna()].copy()
    if len(a):
        a['res_a'] = a.hit - a.ask; a['bd'] = (a.p - a.hit) ** 2 - (a.ask - a.hit) ** 2
        o.update(n_ask=len(a), mean_ask=round(float(a.ask.mean()), 4), hit_ask_sub=round(float(a.hit.mean()), 4), hit_minus_ask=round(float(a.res_a.mean()), 4), ci_ask=boot(a, 'res_a'),
                 brier_ask=round(float(((a.ask - a.hit) ** 2).mean()), 4), brier_model_minus_ask=round(float(a.bd.mean()), 4), ci_bd=boot(a, 'bd'))
    return o
def band(p): return '<0.7' if p < .7 else ('0.7-0.8' if p < .8 else ('0.8-0.9' if p < .9 else '0.9+'))
D['band'] = D.p.map(band)
P, B = D[~D.barred], D[D.barred]
OUT = dict(excluded=dict(excl), n_records=len(D), tickets_total=len(seen_files))
for lab, X in (('primary_excl_barred', P), ('barred_nov28_29', B), ('all_incl_barred', D)):
    r = dict(all=cell(X))
    for ty in ('PLAYER-PROP', 'GAME-LINE'):
        Y = X[X.type == ty]; r[ty] = dict(all=cell(Y), bands={b: cell(Y[Y.band == b]) for b in ('<0.7', '0.7-0.8', '0.8-0.9', '0.9+')},
                                          safe_ask_ge_090=cell(Y[Y.ask >= .9]), ask_lt_090=cell(Y[Y.ask < .9]), live=cell(Y[Y.live]), pregame=cell(Y[~Y.live]))
    r['bands_all'] = {b: cell(X[X.band == b]) for b in ('<0.7', '0.7-0.8', '0.8-0.9', '0.9+')}
    r['by_sport_type'] = {f'{s}|{t}': cell(g) for (s, t), g in X.groupby(['sport', 'type']) if len(g) >= 30}
    r['by_series'] = {f'{s}|{se}': cell(g) for (s, se), g in X.groupby(['sport', 'series']) if len(g) >= 30}
    OUT[lab] = r
U = P.sort_values('ticket').drop_duplicates(['ticker', 'side'])
OUT['sensitivity_unique_legs_excl_barred'] = {ty: cell(U[U.type == ty]) for ty in ('PLAYER-PROP', 'GAME-LINE')}
json.dump(OUT, open(os.path.join(H, 'exp66_prop_vs_gameline_results.json'), 'w'), indent=1, default=str)
print(json.dumps(dict(excluded=OUT['excluded'], n=len(D), tickets=len(seen_files), barred=int(D.barred.sum())), default=str))
