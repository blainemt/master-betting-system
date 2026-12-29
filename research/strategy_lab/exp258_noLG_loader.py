#!/usr/bin/env python3
"""Exp 258: leg_grades-free replacement for exp217_lib.lg_latest(): per-ticket leg lists from placement receipts / live_snipe placed files / jsonl placed rows (leg_grades rows NEVER read) and, for tickets without them, the Exp 237 API-fetched legs with candle asks; outcomes from Kalshi public results (A9.load_results + results_public_cache); model_p and p_cal only from receipts. PAPER, read-only."""
import os, sys, json, glob, collections
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.dont_write_bytecode = True
import exp225_drift_dose as X
import exp233_placed_veto as P
import exp239_nba_threes_tails as A9
F = X.F; ROOT = X.ROOT; E237 = '/workspace/master-betting/research/strategy_lab/exp237_backfill'
def num(v):
    try: return None if v is None else float(v)
    except Exception: return None
SP = (('KXNBA', 'nba'), ('KXNHL', 'nhl'), ('KXNFL', 'nfl'), ('KXNCAAMB', 'cbb'), ('KXNCAAF', 'cfb'))
def sport(t):
    for p, s in SP:
        if t.startswith(p): return s
    return None
def clean_latest(rows=None):
    prows = P.jsonl_rows(); placed = {}
    for r in prows:
        if r.get('event') in ('accept_fill', 'accept_fill_reconstructed') or (r.get('event') is None and r.get('order_id')):
            for k in (r.get('ticker'), r.get('market_ticker'), r.get('mve')):
                if k and str(k).startswith('KXMVE'): placed.setdefault(k, r)
    cand = collections.defaultdict(list); allfiles = []
    for f in sorted(glob.glob(os.path.join(ROOT, 'data', 'real_bets', '*.json'))):
        try: d = json.load(open(f))
        except Exception: continue
        legs = P.legs_of(d)
        if not legs and isinstance(d, dict):   # nested {name: {ticker, legs}}
            for v_ in d.values():
                if isinstance(v_, dict) and P.legs_of(v_):
                    allfiles.append(P.legs_of(v_)); t_ = v_.get('ticker') or v_.get('mve')
                    if t_ in placed: cand[t_].append(P.legs_of(v_))
            continue
        if not legs: continue
        allfiles.append(legs)
        tk = (d.get('ticker') or d.get('mve')) if isinstance(d, dict) else None; base = os.path.basename(f)
        if tk is None:
            for k in placed:
                if k.split('-')[-1] in base: tk = k; break
        if tk in placed: cand[tk].append(legs)
    for f in sorted(glob.glob(os.path.join(ROOT, 'research', 'live_snipe', '*', 'placed*.json'))):
        try: d = json.load(open(f))
        except Exception: continue
        subs = [d] if P.legs_of(d) else ([v for v in d.values() if isinstance(v, dict) and P.legs_of(v)] if isinstance(d, dict) else [])   # nested {name: {ticker, legs}} placed files
        for d_ in subs:
            legs = P.legs_of(d_); tk = (d_.get('ticker') or d_.get('mve')) if isinstance(d_, dict) else None
            allfiles.append(legs)
            if tk in placed: cand[tk].append(legs)
    for tk, r in placed.items():
        if P.legs_of(r): cand[tk].append(P.legs_of(r))
    cj = json.load(open(os.path.join(E237, 'raw', 'combo_legs.json'))); ca = json.load(open(os.path.join(E237, 'raw', 'candle_asks.json')))
    res, scal = A9.load_results(); r2, _ = F.results()
    for k, v in r2.items(): res.setdefault(k, v)
    latest = {}
    for tk in placed:
        legs = collections.OrderedDict()
        for lg in cand.get(tk, []):
            for g in lg:
                t = g.get('ticker') or g.get('market_ticker')
                if not t: continue
                side = (g.get('side') or 'yes').lower(); rec = legs.setdefault((t, side), dict(ask=None, model_p=None, p_cal=None))
                if rec['ask'] is None:
                    for f_ in ('side_ask', 'ask', 'live_ask'):
                        if num(g.get(f_)) is not None: rec['ask'] = num(g.get(f_)); break
                if rec['model_p'] is None: rec['model_p'] = num(g.get('model_p'))
                if rec['p_cal'] is None: rec['p_cal'] = num(g.get('cal_p')) if g.get('cal_p') is not None else num(g.get('p_cal'))
        src = 'receipt_or_placed_file' if legs else 'api_backfill'
        if not legs and cj.get(tk, {}).get('status') == 'ok':
            for l in cj[tk]['legs']:
                a = ca.get(f"{tk}|{l['market_ticker']}|{l['side']}", {}).get('ask'); legs[(l['market_ticker'], l['side'])] = dict(ask=a, model_p=None, p_cal=None)
        linked = False
        if src == 'api_backfill' and legs:   # own leg-set overlap link to placement files (>=95% both ways); fills model_p/p_cal and ask only where missing
            S_ = set(legs)
            for fl_ in allfiles:
                F_ = {((g.get('ticker') or g.get('market_ticker')), (g.get('side') or 'yes').lower()): g for g in fl_ if (g.get('ticker') or g.get('market_ticker'))}
                I_ = S_ & set(F_)
                if len(I_) >= 0.95 * len(S_) and len(I_) >= 0.95 * len(F_):
                    linked = True
                    for k_ in I_:
                        g = F_[k_]; rec = legs[k_]
                        if rec['model_p'] is None: rec['model_p'] = num(g.get('model_p'))
                        if rec['p_cal'] is None: rec['p_cal'] = num(g.get('cal_p')) if g.get('cal_p') is not None else num(g.get('p_cal'))
                        if rec['ask'] is None:
                            for f_ in ('side_ask', 'ask', 'live_ask'):
                                if num(g.get(f_)) is not None: rec['ask'] = num(g.get(f_)); break
                    break
        out = []
        for (t, side), rec in legs.items():
            r = res.get(t); oc = ('hit' if r == side else 'miss') if r in ('yes', 'no') else ('void' if t in scal else 'unfinalized')
            out.append(dict(market_ticker=t, side=side, series=t.split('-')[0], sport_from_series=sport(t), outcome=oc, result=r, p_adj=None, cal_use=None, sport=None, side_ask=rec['ask'], model_p=rec['model_p'], p_cal=rec['p_cal']))
        if out: latest[tk] = dict(ticker=tk, legs=out, row_type='clean_noLG', ticket_type='combo', tag=None, src=src, linked=linked)
    return latest
if __name__ == '__main__':
    L = clean_latest(); n = sum(len(v['legs']) for v in L.values()); g = sum(1 for v in L.values() for l in v['legs'] if l['outcome'] in ('hit', 'miss')); a = sum(1 for v in L.values() for l in v['legs'] if l['outcome'] in ('hit', 'miss') and l['side_ask'] is not None)
    print('tickets', len(L), 'leg instances', n, 'graded', g, 'graded with ask', a)
