"""Exp 221 shared helpers (spec exp221_SPEC.md). PAPER, read-only. Imports frozen exp217/218/219/220 modules unchanged."""
import os, sys, re, json
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.dont_write_bytecode = True
import numpy as np, pandas as pd
import exp217_lib as L, exp217_retro as R, exp218_lib as M
import exp220_idea289_matched as X
ROOT = L.ROOT
def book_cbb():
    cl = pd.read_parquet(os.path.join(ROOT, 'data', 'cbb', 'closing_lines.parquet')); cl = cl[cl.home_spread.notna()]
    sp = {str(k): float(v) for k, v in cl.groupby('game_id').home_spread.median().items()}
    tot = {str(k): float(v) for k, v in cl[cl.total.notna()].groupby('game_id').total.median().items()}
    return sp, tot
def side_of(ticker):
    seg = ticker.split('-')[1][7:]; code = re.sub(r'\d+$', '', ticker.split('-')[-1]); st, en = seg.startswith(code), seg.endswith(code)
    return 'home' if (en and not st) else ('away' if (st and not en) else None)
def feat_map(dmin, dmax):
    """Replays exp217_lib.tracker row selection (src live, last pre-tip snapshot per (ticker, side)) and keeps tip/logged_at/game_id/threshold."""
    last = {}
    for l in open(os.path.join(L.FT, 'log.jsonl')):
        r = json.loads(l)
        if r.get('src') != 'live': continue
        d = L.tkdate(r['ticker'])
        if not d or d < dmin or d > dmax: continue
        if r.get('tip') and r.get('logged_at') and r['logged_at'] >= r['tip']: continue
        k = (r['ticker'], r['side'])
        if k not in last or r['logged_at'] >= last[k]['logged_at']: last[k] = r
    return last
def load_feat_tr(dmin, dmax, scout_dec8=False):
    d = M.load_tr(dmin, dmax, scout_dec8=scout_dec8)
    fm = feat_map(dmin, dmax)
    miss = 0; tip = []; lga = []; gid = []; thr = []; ask2 = []
    for r in d.itertuples():
        f = fm.get((r.ticker, r.side))
        if f is None: miss += 1; tip.append(None); lga.append(None); gid.append(None); thr.append(None); ask2.append(np.nan); continue
        tip.append(f.get('tip')); lga.append(f.get('logged_at')); gid.append(str(f.get('game_id'))); thr.append(f.get('threshold')); ask2.append(float(f['ask']))
    d = d.copy(); d['tip'] = tip; d['logged_at'] = lga; d['game_id'] = gid; d['thr'] = thr
    ok = np.allclose(np.nan_to_num(d.ask.values.astype(float), nan=-1), np.nan_to_num(np.array(ask2, float), nan=-1)) and miss == 0
    return d, dict(rows=len(d), missing_in_feat_map=miss, ask_identical=bool(ok))
def add_features(d, picked_by_game):
    sp, tot = book_cbb(); d = d.copy()
    d['f1_modelp_minus_ask'] = d.model_p - d.ask
    d['f4_spread'] = d.spread
    t = pd.to_datetime(d.tip, utc=True, errors='coerce'); la = pd.to_datetime(d.logged_at, utc=True, errors='coerce')
    d['f5_min_to_tip'] = (t - la).dt.total_seconds() / 60.0
    d['f3_picked_in_game'] = [picked_by_game.get(g, 0) for g in d.game]
    f2 = []
    for r in d.itertuples():
        v = np.nan
        if r.sport == 'cbb' and r.fam in ('total', 'spread') and r.game_id in sp and r.thr is not None and r.thr == r.thr:
            if r.fam == 'total' and r.game_id in tot: v = abs(float(r.thr) - tot[r.game_id])
            elif r.fam == 'spread':
                sd = side_of(r.ticker)
                if sd is not None:
                    mh = -sp[r.game_id]; sX = mh if sd == 'home' else -mh; v = abs(float(r.thr) - sX)
        f2.append(v)
    d['f2_main_rung_dist'] = f2
    return d
FEATS = ['f1_modelp_minus_ask', 'f2_main_rung_dist', 'f3_picked_in_game', 'f4_spread', 'f5_min_to_tip']
def eligible(d):
    g = d.groupby('stratum').picked.agg(['sum', 'count']); g['skip'] = g['count'] - g['sum']
    ok = set(g[(g['sum'] >= 1) & (g.skip >= 3)].index); return d[d.stratum.isin(ok)].copy()
def cell_lift_stat(strata):
    def stat(S):
        num = den = 0.0
        for s in strata:
            P, Q = S.get(f'{s}|P'), S.get(f'{s}|S')
            if P is None or Q is None or P[2] == 0 or Q[2] == 0: continue
            num += P[2] * (P[0] / P[2] - Q[0] / Q[2]); den += P[2]
        return num / den if den else np.nan
    return stat
