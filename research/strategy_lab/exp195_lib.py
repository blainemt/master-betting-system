"""Exp 195 shared library (spec exp195_SPEC_exploratory.md). READ-ONLY on chalk_capture/data and data/predictions. No API, no DB."""
import os, sys, gzip, json, math, glob
from datetime import datetime
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, '/workspace/master-betting')
import exp194_lib as L0
from exp194_lib import boot_ratio, idea56, gap, fit_c, p_cap, settled_complete_dates, gdate, SEED, B
HERE = L0.HERE; CC = L0.CC; PRED = '/workspace/master-betting/data/predictions'
TEST_MIN = '2026-12-04'

def load_settled(cc=CC):
    S = {}
    for l in open(os.path.join(cc, 'settled.jsonl')):
        if l.strip(): r = json.loads(l); S[r['ticker']] = r
    return S

def read_snaps(cc=CC):
    rows = []
    for f in sorted(os.listdir(cc)):
        if f.startswith('snap_') and f.endswith('.jsonl.gz'):
            with gzip.open(os.path.join(cc, f), 'rt') as fh:
                for l in fh:
                    if l.strip(): rows.append(json.loads(l))
    return rows

def yval(s, side):
    v = 1.0 if s['result'] == 'yes' else 0.0 if s['result'] == 'no' else float(s.get('settlement_value_dollars') or 0)
    return v if side == 'yes' else 1 - v

def load_legs(ask_min=0.90, cc=CC, snaps=None):
    """report rule (nearest hours_to_occ = 5, ask >= ask_min at that snapshot, settled). Keeps fetch_ts."""
    S = load_settled(cc); best = {}
    for r in (snaps if snaps is not None else read_snaps(cc)):
        if r['ticker'] not in S: continue
        k = (r['ticker'], r['side'])
        if k not in best or abs(r['hours_to_occ'] - 5.0) < abs(best[k]['hours_to_occ'] - 5.0): best[k] = r
    rows = []
    for (t, side), r in best.items():
        if r['ask'] < ask_min: continue
        s = S[t]; gm = r['event'].split('-')[1]
        rows.append(dict(sport=r['sport'], mtype=r['mtype'], ticker=t, event=r['event'], series=t.split('-')[0], side=side, ask=r['ask'], bid=r['bid'], spread=round(r['ask'] - r['bid'], 4), strike=r.get('strike'), title=r.get('title'),
                         gdate=gdate(r['event']), game=r['sport'] + ':' + gm, y=yval(s, side), fetch_ts=r['fetch_ts'], hto=r['hours_to_occ']))
    df = pd.DataFrame(rows); df['wide'] = df.spread > 0.05; df['tight'] = df.spread <= 0.02; return df

# ---------- NBA forecast issuances strictly before the snapshot
MK = {'KXNBAPTS': 'player_points', 'KXNBAREB': 'player_rebounds', 'KXNBAAST': 'player_assists', 'KXNBA3PT': 'player_threes', 'KXNBAPRA': 'player_points_rebounds_assists'}
_ISS = {}
def issuances(gd):
    if gd in _ISS: return _ISS[gd]
    seen = {}
    for f in sorted(glob.glob(os.path.join(PRED, f'nba_{gd}*.json'))):
        try: d = json.load(open(f))
        except Exception: continue
        g = d.get('generated')
        if not g: continue
        t = datetime.fromisoformat(g.replace('Z', '+00:00'))
        if g not in seen: seen[g] = (t, os.path.basename(f), d.get('players', {}))
    _ISS[gd] = sorted(seen.values(), key=lambda x: x[0]); return _ISS[gd]

def _norm(n):
    from models.harness import norm_name
    return norm_name(n)

def over_from_pmf(pmf, line):
    k = math.floor(line) + 1
    return max(0.0, 1 - sum(pmf[:max(0, k)]))

def p_model(row, strict=True):
    """returns (p_side or None, reason, issuance_file). strict: latest issuance with generated < fetch_ts; else last issuance."""
    mk = MK.get(row.series)
    if not mk or row.strike is None or (isinstance(row.strike, float) and math.isnan(row.strike)): return None, 'no_market_map', None
    iss = issuances(row.gdate)
    if not iss: return None, 'no_issuance_files', None
    ft = datetime.fromisoformat(row.fetch_ts.replace('Z', '+00:00'))
    cand = [i for i in iss if i[0] < ft] if strict else iss
    if not cand: return None, 'no_issuance_before_snapshot', None
    t, fn, pl = cand[-1]; name = str(row.title).rsplit(':', 1)[0].strip(); pv = pl.get(_norm(name))
    if not pv: return None, 'player_not_in_issuance', fn
    m = pv.get('markets', {}).get(mk)
    if not m or not m.get('pmf'): return None, 'market_not_in_issuance', fn
    o = over_from_pmf(m['pmf'], float(row.strike)); return (o if row.side == 'yes' else 1 - o), 'ok', fn
