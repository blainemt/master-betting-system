#!/usr/bin/env python3
"""Exp 298 (IDEA-344). Spec exp298_SPEC.md (hash exp298_SHA256.txt). Needs exp298_data/quotes_*.json from exp298_extract.py. PAPER, read-only."""
import os, sys, json, collections, datetime as dt, bisect
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import exp298_lib as Lb
H = Lb.H; fee = Lb.fee; ep = Lb.ep
S = json.load(open(os.path.join(H, 'exp298_data', 'quotes_snap.json'))); TR = json.load(open(os.path.join(H, 'exp298_data', 'quotes_trk.json')))
U = Lb.placed_universe()
# quote series per (ticker, side): sorted [(ts, ask, bid, src)]; tips
tip = {}; Q = {}
for t, rs in S.items():
    v = [r[1] for r in rs if r[1]]
    if v: tip[t] = ep(collections.Counter(v).most_common(1)[0][0])
    for side in ('yes', 'no'):
        L = []
        for fa, su, yb, ya, nb, na in rs:
            if side == 'yes': a, b = ya, yb
            else:
                a = na if na is not None else (1 - yb if yb is not None else None); b = nb if nb is not None else (1 - ya if ya is not None else None)
            if a is None or not (0 < a <= 1.0): continue
            L.append((ep(fa), float(a), None if b is None else float(b), 'snap'))
        L.sort(); Q[(t, side)] = L
tt = {}
for t, rs in TR.items():
    v = [r[1] for r in rs if r[1]]
    if v: tt[t] = ep(collections.Counter(v).most_common(1)[0][0])
    for side in ('yes', 'no'):
        L = sorted((ep(r[0]), float(r[3]), None if r[4] is None else float(r[4]), 'trk') for r in rs if r[2] == side and r[3] is not None and 0 < r[3] <= 1.0)
        if L and not Q.get((t, side)): Q[(t, side)] = L
        if t not in tip and t in tt: pass
def tip_of(t):
    if t in tip: return tip[t], 'snap'
    if t in tt: return tt[t], 'trk'
    return None, None
def sport(u):
    s = u['series']
    if s.startswith('KXNBA'): return 'NBA'
    if s.startswith('KXNHL'): return 'NHL'
    if s.startswith('KXNFL'): return 'NFL'
    if s.startswith('KXNCAAMB'): return 'CBB'
    if s.startswith('KXNCAAF'): return 'CFB'
    return 'OTHER'
def prev_quote(L, t0, back):   # latest with ts<=t0 and t0-ts<=back
    ts = [x[0] for x in L]; i = bisect.bisect_right(ts, t0) - 1
    return L[i] if i >= 0 and t0 - L[i][0] <= back else None
def first_after(L, t0, tol):   # first with ts>=t0 and ts<=t0+tol
    ts = [x[0] for x in L]; i = bisect.bisect_left(ts, t0)
    return L[i] if i < len(L) and L[i][0] - t0 <= tol else None
def last_in(L, lo, hi):        # last with lo<=ts<=hi
    ts = [x[0] for x in L]; i = bisect.bisect_right(ts, hi) - 1
    return L[i] if i >= 0 and L[i][0] >= lo else None
BAR = (dt.date(2026, 11, 28), dt.date(2026, 11, 29))
rows = []
for u in U:
    t = u['leg']; T_, tsrc = tip_of(t); P = u['placed_ts']; L = Q.get((t, u['side'])) or []
    r = dict(u, sport=sport(u), tip=T_, tip_src=tsrc, game=Lb.event_of(t), gdate=Lb.tdate(t), pdate=dt.datetime.fromtimestamp(P, Lb.PT).date())
    r['barred'] = (r['gdate'] in BAR) or (r['pdate'] in BAR)
    r['lead'] = None if T_ is None else (T_ - P) / 3600
    r['y'] = 1.0 if u['outcome'] == 'hit' else (0.0 if u['outcome'] == 'miss' else None)
    pq = prev_quote(L, P, 2 * 3600) if L else None
    r['Ap'] = pq[1] if pq else None; r['Bp'] = pq[2] if pq else None; r['qsrc'] = pq[3] if pq else None
    for Hh in (8, 3):
        if T_ is None or not L: r[f'A{Hh}'] = r[f'B{Hh}'] = r[f'A{Hh}L'] = None; continue
        q = first_after(L, T_ - Hh * 3600, 3600); r[f'A{Hh}'] = q[1] if q else None; r[f'B{Hh}'] = q[2] if q else None
        q = last_in(L, T_ - Hh * 3600, T_ - 0.25 * 3600); r[f'A{Hh}L'] = q[1] if q else None
    rows.append(r)
def lb(l): return None if l is None else ('in-play' if l <= 0 else '<=3h' if l <= 3 else '3-8h' if l <= 8 else '8-18h' if l <= 18 else '18-36h' if l <= 36 else '>36h')
for r in rows: r['lb'] = lb(r['lead'])
def boot(vals, groups, B=2000, seed=344):
    vals = np.array(vals, float); g = collections.defaultdict(list)
    for v, k in zip(vals, groups): g[k].append(v)
    G = list(g.values()); s = np.array([sum(x) for x in G]); n = np.array([len(x) for x in G]); rng = np.random.default_rng(seed); k = rng.integers(0, len(G), (B, len(G)))
    m = s[k].sum(1) / n[k].sum(1); return [round(float(q), 3) for q in np.percentile(m, [2.5, 97.5])]
def cell(x, val, name=None, tkt=True):
    x = [r for r in x if val(r) is not None]
    if not x: return dict(n=0)
    v = [val(r) for r in x]; days = sorted({r['gdate'] for r in x if r['gdate']})
    o = dict(n=len(x), n_games=len({r['game'] for r in x}), n_tickets=len({r['ticket'] for r in x}), mean=round(float(np.mean(v)), 3), ci_game=boot(v, [r['game'] for r in x]),
             date_min=str(days[0]), date_max=str(days[-1]), n_days=len(days), TOO_SHORT=len(days) < 14)
    if tkt: o['ci_ticket'] = boot(v, [r['ticket'] for r in x], seed=345)
    return o
def sav(Hh, fa=False):
    def f(r):
        a, b = r['Ap'], r.get(f'A{Hh}')
        if a is None or b is None or r['lead'] is None or r['lead'] <= Hh: return None
        return ((a + fee(a)) - (b + fee(b))) * 100 if fa else (a - b) * 100
    return f
def savL(Hh):
    def f(r):
        a, b = r['Ap'], r.get(f'A{Hh}L')
        if a is None or b is None or r['lead'] is None or r['lead'] <= Hh: return None
        return (a - b) * 100
    return f
def midsav(Hh):
    def f(r):
        a, bp, b, bb = r['Ap'], r['Bp'], r.get(f'A{Hh}'), r.get(f'B{Hh}')
        if None in (a, bp, b, bb) or r['lead'] is None or r['lead'] <= Hh: return None
        return ((a + bp) / 2 - (b + bb) / 2) * 100
    return f
def spreadsav(Hh):   # change in half-spread: (a-bp)/2 - (b-bb)/2 (cents)
    def f(r):
        a, bp, b, bb = r['Ap'], r['Bp'], r.get(f'A{Hh}'), r.get(f'B{Hh}')
        if None in (a, bp, b, bb) or r['lead'] is None or r['lead'] <= Hh: return None
        return (((a - bp) / 2) - ((b - bb) / 2)) * 100
    return f
def e_fee(r):
    if r['y'] is None or r['Ap'] is None: return None
    return (r['y'] - r['Ap'] - fee(r['Ap'])) * 100
def hit_ask(r):
    if r['y'] is None or r['Ap'] is None: return None
    return (r['y'] - r['Ap']) * 100
def e_receipt(r):
    if r['y'] is None or r['receipt_ask'] is None: return None
    return (r['y'] - r['receipt_ask'] - fee(r['receipt_ask'])) * 100
NB = [r for r in rows if not r['barred']]; PG = [r for r in NB if r['lead'] is not None and r['lead'] > 0]
cov = dict(legs_total=len(rows), tickets=len({r['ticket'] for r in rows}), tip_known=sum(1 for r in rows if r['tip'] is not None), tip_src=dict(collections.Counter(r['tip_src'] for r in rows)),
           with_Ap=sum(1 for r in rows if r['Ap'] is not None), Ap_src=dict(collections.Counter(r['qsrc'] for r in rows if r['Ap'] is not None)), barred=sum(1 for r in rows if r['barred']),
           by_series_no_tip=dict(collections.Counter(r['series'] for r in rows if r['tip'] is None).most_common(12)), lead_bucket_counts_all=dict(collections.Counter(r['lb'] for r in rows)),
           placed_time_src_tickets='earliest of placed_at/ts_pt/fill/accept/executed/receipt ts_pt/hist_fills', jsonl_placed_at_tickets=None)
def share(x):
    x = [r for r in x if r['lead'] is not None and r['lead'] > 0]
    if not x: return dict(n=0)
    return {f'share_gt{Hh}h': round(sum(1 for r in x if r['lead'] > Hh) / len(x), 4) for Hh in (3, 8, 18, 36)} | dict(n=len(x), median_lead_h=round(float(np.median([r['lead'] for r in x])), 2))
OUT = dict(coverage=cov)
OUT['share_pregame_with_Ap'] = share([r for r in PG if r['Ap'] is not None]); OUT['share_pregame_all_tip_known'] = share(PG)
OUT['share_by_sport'] = {s: share([r for r in PG if r['sport'] == s]) for s in ('NBA', 'NHL', 'NFL', 'CBB', 'CFB', 'OTHER')}
OUT['PRIMARY_C8'] = cell(PG, sav(8)); OUT['PRIMARY_C3'] = cell(PG, sav(3))
OUT['PRIMARY_C8_feeadj'] = cell(PG, sav(8, True)); OUT['PRIMARY_C3_feeadj'] = cell(PG, sav(3, True))
OUT['C8_last_in_window'] = cell(PG, savL(8)); OUT['C3_last_in_window'] = cell(PG, savL(3))
OUT['C8_mid_component'] = cell(PG, midsav(8)); OUT['C8_halfspread_component'] = cell(PG, spreadsav(8))
OUT['C3_mid_component'] = cell(PG, midsav(3)); OUT['C3_halfspread_component'] = cell(PG, spreadsav(3))
# all-legs average including zeros for already-late legs
def sav_all(Hh):
    def f(r):
        if r['Ap'] is None or r['lead'] is None or r['lead'] <= 0: return None
        if r['lead'] <= Hh: return 0.0
        a, b = r['Ap'], r.get(f'A{Hh}')
        return None if b is None else (a - b) * 100
    return f
OUT['C8_all_legs_zero_if_late'] = cell(PG, sav_all(8)); OUT['C3_all_legs_zero_if_late'] = cell(PG, sav_all(3))
# match rate
for Hh in (8, 3):
    e = [r for r in PG if r['Ap'] is not None and r['lead'] is not None and r['lead'] > Hh]
    OUT[f'match_rate_{Hh}h'] = dict(early_legs_with_Ap=len(e), with_later_ask=sum(1 for r in e if r.get(f'A{Hh}') is not None))
# cuts
cuts = {}
for nm, fl in [('A_p>=0.80', lambda r: r['Ap'] >= 0.80), ('A_p<0.80', lambda r: r['Ap'] < 0.80), ('side_yes', lambda r: r['side'] == 'yes'), ('side_no', lambda r: r['side'] == 'no'), ('Dec3+', lambda r: r['gdate'] >= dt.date(2026, 12, 3)), ('pre_Dec3', lambda r: r['gdate'] < dt.date(2026, 12, 3))] + [(f'sport_{s}', (lambda s: lambda r: r['sport'] == s)(s)) for s in ('NBA', 'NHL', 'NFL', 'CBB')]:
    x = [r for r in PG if r['Ap'] is not None and fl(r)]
    cuts[nm] = dict(share=share(x), s8=cell(x, sav(8), tkt=False), s3=cell(x, sav(3), tkt=False))
OUT['cuts'] = cuts
# unique leg-side earliest placement
first = {}
for r in PG:
    k = (r['leg'], r['side'])
    if k not in first or r['placed_ts'] < first[k]['placed_ts']: first[k] = r
UQ = list(first.values()); OUT['unique_leg_side'] = dict(n=len(UQ), share=share([r for r in UQ if r['Ap'] is not None]), s8=cell(UQ, sav(8), tkt=False), s3=cell(UQ, sav(3), tkt=False))
# realized e by lead bucket
real = {}
for b in ('in-play', '<=3h', '3-8h', '8-18h', '18-36h', '>36h'):
    x = [r for r in NB if r['lb'] == b and r['Ap'] is not None]
    real[b] = dict(all_hit_minus_ask_pp=cell(x, hit_ask, tkt=False), all_e_fee_c=cell(x, e_fee, tkt=False), ask80_hit_minus_ask_pp=cell([r for r in x if r['Ap'] >= 0.80], hit_ask, tkt=False), ask80_e_fee_c=cell([r for r in x if r['Ap'] >= 0.80], e_fee, tkt=False),
                   receipt_ask_e_fee_c=cell([r for r in NB if r['lb'] == b], e_receipt, tkt=False))
OUT['realized_by_lead'] = real
# pregame early vs late contrast (<=8h vs >8h), ask>=0.80
for nm, lo, hi in (('le8h', 0, 8), ('gt8h', 8, 1e9)):
    x = [r for r in PG if r['Ap'] is not None and r['Ap'] >= 0.80 and lo < r['lead'] <= hi]
    OUT[f'ask80_{nm}'] = dict(hit_minus_ask=cell(x, hit_ask, tkt=False), e_fee=cell(x, e_fee, tkt=False))
# ticket-level pass-through bound
tk = collections.defaultdict(list)
for r in PG: tk[r['ticket']].append(r)
tl = []
for t, v in tk.items():
    rr = [r for r in v if r['Ap'] is not None and r['lead'] > 8]
    if rr and all(r['A8'] is not None for r in rr) and len(rr) >= 1: tl.append((t, sum(np.log(r['Ap'] / r['A8']) for r in rr), len(rr), len(v)))
if tl:
    z = [x[1] for x in tl]; OUT['ticket_lnmult_gain_8h'] = dict(n_tickets=len(tl), mean_sum_ln_Ap_over_A8=round(float(np.mean(z)), 4), ci_ticket=boot(z, [x[0] for x in tl], seed=346), x_k0p365=round(float(np.mean(z)) * 0.365, 4), mean_legs_repriced=round(float(np.mean([x[2] for x in tl])), 2), mean_legs_ticket=round(float(np.mean([x[3] for x in tl])), 2))
OUT['barred_shown_only'] = dict(n_legs=sum(1 for r in rows if r['barred']), s8=cell([r for r in rows if r['barred'] and r['lead'] is not None and r['lead'] > 0 and r['Ap'] is not None], sav(8), tkt=False), share=share([r for r in rows if r['barred'] and r['Ap'] is not None]))
c8 = OUT['PRIMARY_C8']; sh = OUT['share_pregame_with_Ap']
OUT['VERDICT'] = dict(share_gt8h=sh.get('share_gt8h'), C8_mean=c8.get('mean'), C8_ci=c8.get('ci_game'), n_days=c8.get('n_days'),
    LEAD=bool(sh.get('share_gt8h', 0) >= 0.30 and c8.get('mean', 0) >= 2.0 and c8['ci_game'][0] > 0 and c8.get('n_days', 0) >= 14), TOO_SHORT=c8.get('n_days', 0) < 14)
json.dump(OUT, open(os.path.join(H, 'exp298_results.json'), 'w'), indent=1, default=str)
json.dump([{k: (str(v) if isinstance(v, dt.date) else v) for k, v in r.items()} for r in rows], open(os.path.join(H, 'exp298_data', 'legs.json'), 'w'), default=str)
print(json.dumps({k: OUT[k] for k in ('coverage', 'share_pregame_with_Ap', 'share_pregame_all_tip_known', 'PRIMARY_C8', 'PRIMARY_C3', 'VERDICT')}, indent=1, default=str))
