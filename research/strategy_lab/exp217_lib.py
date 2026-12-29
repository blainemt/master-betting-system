"""Exp 217 shared loaders/stats (spec exp217_SPEC.md). READ-ONLY on data/real_kalshi_combos.jsonl, research/forward_tracker/*, research/market_scout/sweep17_settlements.jsonl."""
import os, json, re, collections
import numpy as np, pandas as pd
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(H, '..', '..'))
FT = os.path.join(ROOT, 'research', 'forward_tracker'); B = 2000; SEED = 20261208
MON = {m: i for i, m in enumerate(['JAN','FEB','MAR','APR','MAY','JUN','JUL','AUG','SEP','OCT','NOV','DEC'], 1)}
def tkdate(tk):
    m = re.search(r'-(\d\d)([A-Z]{3})(\d\d)', str(tk)); return f'20{m.group(1)}-{MON[m.group(2)]:02d}-{int(m.group(3)):02d}' if m else None
def fee(a): return 0.07 * a * (1 - a)
FAM = {'KXNCAAMBTOTAL': ('cbb', 'total'), 'KXNCAAMBSPREAD': ('cbb', 'spread'), 'KXNCAAMBGAME': ('cbb', 'moneyline')}
def line_of(tk, fam):
    suf = tk.split('-')[-1]
    if fam == 'total':
        try: return float(suf) - 0.5
        except Exception: return np.nan
    if fam == 'spread':
        m = re.search(r'(\d+)$', suf); return float(m.group(1)) - 0.5 if m else np.nan
    return np.nan
def combos():
    return [json.loads(l) for l in open(os.path.join(ROOT, 'data', 'real_kalshi_combos.jsonl')) if l.strip()]
def lg_latest(rows=None):
    rows = rows or combos(); latest = {}
    for r in rows:
        if r.get('row_type') == 'leg_grades': latest[r['ticker']] = r
    return latest
def lg_counts(latest):
    I = [(t, l) for t, r in latest.items() for l in r['legs']]; gi = [x for x in I if x[1]['outcome'] in ('hit', 'miss')]
    U = collections.OrderedDict()
    for t, l in gi: U.setdefault((l['market_ticker'], l['side']), []).append(l)
    return dict(instances_all=len(I), instances_graded=len(gi), instances_void=sum(1 for x in I if x[1]['outcome'] == 'void'), instances_unfinalized=sum(1 for x in I if x[1]['outcome'] == 'unfinalized'),
                instances_with_ask_any_outcome=sum(1 for x in I if x[1].get('side_ask') is not None), instances_graded_with_ask=sum(1 for x in gi if x[1].get('side_ask') is not None),
                unique_graded=len(U), unique_graded_with_ask_anywhere=sum(1 for v in U.values() if any(x.get('side_ask') is not None for x in v)),
                unique_graded_with_ask_first_instance=sum(1 for v in U.values() if v[0].get('side_ask') is not None),
                unique_with_differing_asks=sum(1 for v in U.values() if len({x.get('side_ask') for x in v if x.get('side_ask') is not None}) > 1),
                unique_games=len({k[0].split('-')[1] for k in U if len(k[0].split('-')) > 1}), tickets=len(latest))
def lg_unique(latest):
    U = collections.OrderedDict(); T = collections.defaultdict(set)
    for t, r in latest.items():
        for l in r['legs']:
            if l['outcome'] not in ('hit', 'miss'): continue
            k = (l['market_ticker'], l['side']); U.setdefault(k, []).append(l); T[k].add(t)
    rows = []
    for (tk, side), v in U.items():
        def first(f): return next((x.get(f) for x in v if x.get(f) is not None), None)
        ser = tk.split('-')[0]; sp, fam = FAM.get(ser, (v[0].get('sport_from_series'), None))
        ask = first('side_ask'); pc = first('p_cal'); mp = first('model_p')
        rows.append(dict(ticker=tk, side=side, series=ser, sport=v[0].get('sport_from_series'), fam=fam, line=line_of(tk, fam) if fam else np.nan, legdate=tkdate(tk),
                         game=tk.split('-')[1] if len(tk.split('-')) > 1 else tk, y=1.0 if v[0]['outcome'] == 'hit' else 0.0, ask=ask, p_cal=pc, model_p=mp,
                         p=pc if pc is not None else mp, n_tickets=len(T[(tk, side)]), tickets=sorted(T[(tk, side)])))
    d = pd.DataFrame(rows)
    for c in ('ask', 'p_cal', 'model_p', 'p'): d[c] = pd.to_numeric(d[c], errors='coerce')
    d['e'] = d.y - d.ask - fee(d.ask); return d
def tracker(date_min, date_max, sports=None, include_scout_dec8=False):
    res = {}
    for l in open(os.path.join(FT, 'results.jsonl')):
        try:
            t = json.loads(l)
            if t.get('status') == 'finalized' and t.get('result') in ('yes', 'no'): res[t['ticker']] = (t['result'], 'tracker')
        except Exception: pass
    if include_scout_dec8:
        p = os.path.join(ROOT, 'research', 'market_scout', 'sweep17_settlements.jsonl')
        for l in open(p):
            t = json.loads(l)
            if t.get('result') in ('yes', 'no') and t['ticker'] not in res: res[t['ticker']] = (t['result'], 'scout_cache')
    last = {}
    for l in open(os.path.join(FT, 'log.jsonl')):
        r = json.loads(l)
        if sports and r.get('sport') not in sports: continue
        if r.get('src') != 'live': continue
        d = tkdate(r['ticker'])
        if not d or d < date_min or d > date_max: continue
        if r.get('tip') and r.get('logged_at') and r['logged_at'] >= r['tip']: continue
        k = (r['ticker'], r['side'])
        if k not in last or r['logged_at'] >= last[k]['logged_at']: last[k] = r
    rows = []
    for (tk, side), r in last.items():
        if tk not in res or r.get('ask') is None: continue
        cp = r.get('cal_p'); mp = r.get('model_p')
        rows.append(dict(ticker=tk, side=side, sport=r['sport'], fam=r['market'], line=r.get('threshold'), ask=float(r['ask']), bid=r.get('bid'), spread=r.get('spread'), cal_p=cp, model_p=mp,
                         p=cp if cp is not None else mp, gap8=bool(r.get('gap8')), legdate=tkdate(tk), game=str(r.get('game_id')), y=1.0 if res[tk][0] == side else 0.0, src=res[tk][1]))
    d = pd.DataFrame(rows)
    if len(d):
        for c in ('ask', 'cal_p', 'model_p', 'p', 'line', 'spread'): d[c] = pd.to_numeric(d[c], errors='coerce')
        d['e'] = d.y - d.ask - fee(d.ask); d['tight'] = d.spread <= 0.03
    return d
def idea56(d):
    if len(d) == 0: return dict(n_legs=0)
    ds = sorted(d.legdate.dropna().unique())
    return dict(n_legs=int(len(d)), n_games=int(d.game.nunique()), n_days=len(ds), date_min=ds[0], date_max=ds[-1], flag='TOO SHORT (n_days<14)' if len(ds) < 14 else 'ok')
def gboot(d, stat, B_=B, seed=SEED):
    """Game-clustered bootstrap of stat(df) -> float. Returns point, CI95, array."""
    games = d.game.values; ug = pd.unique(games); idx = {g: np.where(games == g)[0] for g in ug}; rng = np.random.default_rng(seed)
    pt = stat(d); bs = []
    for _ in range(B_):
        ii = np.concatenate([idx[g] for g in rng.choice(ug, len(ug))]); v = stat(d.iloc[ii])
        if v is not None and v == v: bs.append(v)
    bs = np.array(bs)
    return pt, ([float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))] if len(bs) else [None, None]), bs
def mean_e(d): return float(d.e.mean()) if len(d) else np.nan
def holm(ps):
    srt = sorted(ps.items(), key=lambda x: x[1]); m = len(srt); prev = 0; out = {}
    for i, (k, p) in enumerate(srt): adj = min(1.0, max(prev, (m - i) * p)); out[k] = round(adj, 4); prev = adj
    return out
def pp(x): return None if x is None or x != x else round(100 * float(x), 2)
