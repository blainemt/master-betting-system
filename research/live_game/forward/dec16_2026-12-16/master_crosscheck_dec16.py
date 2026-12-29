#!/usr/bin/env python3
"""Descriptive cross-check (read-only): master.db in-game (pregame=0) Kalshi ML/SPREAD/TOTAL quotes for the 13 Dec 16 NBA games
vs the public 1-min candle yes_ask used by the grid grade. master.db stores both sides as selections; candle ask for a contract =
yes_ask close of the last candle with end_period_ts <= quote time. Also grades master rows under frozen clock_emp_v1 (same state rule).
Writes master_crosscheck_dec16.json. Paper only."""
import sys, json, gzip, sqlite3, collections
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'ladder_2026-12-15'))
import evaluate_forward_ladder_multi_v1 as ev
cm = ev.cm
import numpy as np
def load_mk(mf):
    if mf.exists(): return json.loads(mf.read_text())
    return json.loads(gzip.open(str(mf) + '.gz', 'rt').read())
CD = HERE / 'kalshi_hist/candles'; MK = HERE / 'kalshi_hist/markets'; SUM = HERE / 'espn_summary'
GAMES = {'401910117': 'WASBOS', '401910118': 'LACCHA', '401910119': 'PHXDET', '401910120': 'GSWIND', '401910121': 'CLEORL',
         '401910122': 'DALBKN', '401910123': 'SASTOR', '401910124': 'UTACHI', '401910125': 'MIAMEM', '401910126': 'NYKNOP',
         '401910127': 'SACOKC', '401910128': 'MILHOU', '401910129': 'LALMIN'}
mdb = sqlite3.connect('file:/workspace/master-betting/data/master.db?mode=ro', uri=True); mdb.execute('PRAGMA query_only=ON')
def fl(x):
    try: return float(x)
    except (TypeError, ValueError): return None
cache = {}
def candles(tk):
    if tk not in cache:
        p = CD / f'{tk}.json'; cache[tk] = json.loads(p.read_text()) if p.exists() else []
    return cache[tk]
def asof(tk, t):
    prev = [c for c in candles(tk) if c['end_period_ts'] <= t]
    return max(prev, key=lambda c: c['end_period_ts']) if prev else None

diffs = collections.defaultdict(list); unmatched = collections.Counter(); per_game = {}
mrows = []
for eid, suf in GAMES.items():
    s = json.loads(gzip.open(SUM / f'{eid}.json.gz', 'rt').read()); g = ev.Game(eid, s)
    comp = s['header']['competitions'][0]; start = cm.parse_iso(comp['date'])
    teams = {x['homeAway']: x['team']['abbreviation'] for x in comp['competitors']}
    hk, ak = ev.kcode(teams['home']), ev.kcode(teams['away'])
    # market metadata
    mk_meta = {}
    for mk, ser in (('SPREAD', 'KXNBASPREAD'), ('TOTAL', 'KXNBATOTAL'), ('ML', 'KXNBAGAME')):
        d = load_mk(MK / f'{ser}-26DEC16{suf}.json'); mk_meta[mk] = d.get('markets') or d['event'].get('markets')
    qs = mdb.execute("SELECT market,selection,line,price,ask,fetched_at FROM quotes WHERE event_id=? AND league='nba' AND book='Kalshi' AND pregame=0 AND market IN ('ML','SPREAD','TOTAL')", (eid,)).fetchall()
    times = set(); n_in = 0
    for market, sel, line, price, ask, fa in qs:
        t = cm.parse_iso(fa)
        if t < start: unmatched['master_before_tip'] += 1; continue
        n_in += 1; times.add(fa[:19])
        a = cm.yes_ask(price, ask)
        sel = (sel or '').lower()
        # map to (ticker, side)
        tk = side = None
        if market == 'ML':
            tk = f'KXNBAGAME-26DEC16{suf}-{hk if sel == "home" else ak}'; side = 'YES'
        elif market == 'TOTAL':
            L = float(line); over_line = L
            n = int(round(over_line + 0.5)); tk = f'KXNBATOTAL-26DEC16{suf}-{n}'; side = 'YES' if sel == 'over' else 'NO'
        elif market == 'SPREAD':
            L = float(line)
            # selection covers if its margin > -L ; YES on TEAM ticker n means team wins by > n-0.5
            if L < 0:   # selection favoured: YES on selection team ticker
                team = hk if sel == 'home' else ak; tk = f'KXNBASPREAD-26DEC16{suf}-{team}{int(round(-L + 0.5))}'; side = 'YES'
            else:       # selection underdog by L: NO on opponent team ticker with floor L
                team = ak if sel == 'home' else hk; tk = f'KXNBASPREAD-26DEC16{suf}-{team}{int(round(L + 0.5))}'; side = 'NO'
        c = asof(tk, t.timestamp()) if tk else None
        if c is None:
            unmatched[f'{market}_no_candle_or_ticker'] += 1
        else:
            ya = fl(c.get('yes_ask', {}).get('close_dollars')); yb = fl(c.get('yes_bid', {}).get('close_dollars'))
            ca = ya if side == 'YES' else (round(1 - yb, 4) if yb is not None else None)
            if ca is not None and a is not None:
                diffs[market].append((a, ca, t.timestamp() - c['end_period_ts']))
        # grade master row
        st = g.state(fa)
        if st is None: unmatched['master_no_aligned_play'] += 1; continue
        mp = cm.predict(ev.TRAIN, st['sec_rem'], st['in_ot'], st['margin'], st['total'], market, sel, line)
        y = cm.grade_quote(sel, market, line, *g.scores)
        if mp is None or y is None or a is None: unmatched['master_ungradable'] += 1; continue
        mrows.append(dict(event_id=eid, market=market, selection=sel, line=line, ts=fa, model=mp, ask=a, y=y,
                          tbin=cm.time_bin(st['sec_rem'], st['in_ot']), side='master'))
    per_game[eid] = dict(master_ingame_rows=n_in, distinct_times=sorted(times))

def dstat(v):
    if not v: return {'n': 0}
    d = np.array([abs(a - c) for a, c, _ in v])
    return {'n': len(v), 'median_abs': float(np.median(d)), 'mean_abs': float(d.mean()), 'share_exact': float((d < 1e-9).mean()),
            'share_within_0.01': float((d <= 0.0100001).mean()), 'p95_abs': float(np.percentile(d, 95)),
            'candle_age_s_median': float(np.median([x[2] for x in v]))}
out = {'note': 'master.db in-game Kalshi quotes (pregame=0) for Dec 16 NBA vs candle as-of ask; descriptive only',
       'per_game': per_game, 'unmatched': dict(unmatched),
       'candle_vs_master': {mk: dstat(v) for mk, v in diffs.items()}, 'candle_vs_master_all': dstat([x for v in diffs.values() for x in v]),
       'master_rows_graded': {mk: ev.summarize([r for r in mrows if r['market'] == mk and ev.LO_DEG < r['ask'] < ev.HI_DEG]) for mk in ('ML', 'SPREAD', 'TOTAL')}}
out['master_rows_graded']['ALL'] = ev.summarize([r for r in mrows if ev.LO_DEG < r['ask'] < ev.HI_DEG])
(HERE / 'master_crosscheck_dec16.json').write_text(json.dumps(out, indent=1, default=str))
print(json.dumps({k: out[k] for k in ('unmatched', 'candle_vs_master', 'candle_vs_master_all')}, indent=1))
for e, v in per_game.items(): print(e, v)
for mk, s in out['master_rows_graded'].items():
    if s.get('rows'): print(mk, s['rows'], s['games'], round(s['brier_model_minus_ask'], 4), s.get('brier_diff_ci90'))
