"""Exp 218 forward ledger: IDEA-288 (paired SHORT/LONG paper tickets + leg-band test) and V-285c (IDEA-285 restricted to ask .80-.85, POST HOC).
Spec exp218_SPEC.md + exp218_ADDENDUM_1_V285c.md. PAPER, read-only. Legs dated >= 2026-12-09 only. No refits, no live change.
Usage: python3 exp218_forward_ledger.py freeze YYYY-MM-DD   (writes exp218_pairs_<date>.json once; refuses if present)
       python3 exp218_forward_ledger.py score               (appends a state row to exp218_forward_ledger_log.jsonl; writes each LOOK file once)"""
import sys, os, json, glob, hashlib, datetime
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import numpy as np, pandas as pd
import exp217_lib as L, exp217_retro as R, exp218_lib as M
START = '2026-12-09'; END = '2099-12-31'; LOG = os.path.join(H, 'exp218_forward_ledger_log.jsonl')
KINDS = {'SHORT': dict(lo_ask=.55, hi_ask=.70, nmin=5, nmax=7), 'LONG': dict(lo_ask=.85, hi_ask=.95, nmin=15, nmax=25)}
TARGETS = (10, 20, 40); TOL = 1.3
def now(): return datetime.datetime.now().astimezone()
def hkey(date, tk, side): return hashlib.sha256(f'{date}|{tk}|{side}'.encode()).hexdigest()
def build(c, nmin, nmax, lo, hi):
    ch = []; gs = set(); m = 1.0
    for r in c:
        if r['game'] in gs: continue
        m2 = m / r['ask']
        if m2 > hi: continue
        if len(ch) >= nmax: break
        ch.append(r); gs.add(r['game']); m = m2
        if m >= lo and len(ch) >= nmin: break
    return ch if (m >= lo and nmin <= len(ch) <= nmax) else None
def freeze(date):
    outp = os.path.join(H, f'exp218_pairs_{date}.json')
    if os.path.exists(outp): print(json.dumps(dict(refused='pairs file exists', path=outp))); return
    lock = now(); last = {}
    for l in open(os.path.join(L.FT, 'log.jsonl')):
        r = json.loads(l)
        if r.get('src') != 'live' or L.tkdate(r['ticker']) != date or r.get('ask') is None: continue
        try: tip = datetime.datetime.fromisoformat(r['tip']); la = datetime.datetime.fromisoformat(r['logged_at'])
        except Exception: continue
        if la >= tip or tip <= lock: continue
        k = (r['ticker'], r['side'])
        if k not in last or r['logged_at'] >= last[k]['logged_at']: last[k] = r
    pool = [dict(ticker=k[0], side=k[1], game=M.gk(k[0]), sport=r['sport'], market=r['market'], ask=float(r['ask']), bid=r.get('bid'), model_p=r.get('model_p'), cal_p=r.get('cal_p'), tip=r['tip'], logged_at=r['logged_at'], leg=r.get('leg')) for k, r in last.items()]
    out = dict(slate=date, lock_time=lock.isoformat(timespec='seconds'), lock_time_label=lock.strftime('%-I:%M:%S %p PT'), pool_n=len(pool), pool_games=len({p['game'] for p in pool}),
               pool_sha256=hashlib.sha256(json.dumps(sorted((p['ticker'], p['side'], p['ask']) for p in pool)).encode()).hexdigest(), tickets=[], unbuildable=[])
    for kind, kp in KINDS.items():
        cands = sorted([p for p in pool if kp['lo_ask'] <= p['ask'] <= kp['hi_ask']], key=lambda p: hkey(date, p['ticker'], p['side'])); out[f'pool_{kind}_legs'] = len(cands); out[f'pool_{kind}_games'] = len({p['game'] for p in cands})
        for T in TARGETS:
            ch = build(cands, kp['nmin'], kp['nmax'], T / TOL, T * TOL)
            if ch is None: out['unbuildable'].append(dict(kind=kind, target=T)); continue
            Mx = float(np.prod([1 / r['ask'] for r in ch])); out['tickets'].append(dict(id=f'{kind}{T}', kind=kind, target=T, n_legs=len(ch), posted_multiple=round(Mx, 3), haircut=round(M.hc(Mx), 4), fill_multiple=round(Mx * M.hc(Mx), 3), legs=ch))
    json.dump(out, open(outp, 'w'), indent=1, default=str)
    print(json.dumps({k: v for k, v in out.items() if k != 'tickets'}, default=str), [(t['id'], t['n_legs'], t['posted_multiple'], t['fill_multiple']) for t in out['tickets']], hashlib.sha256(open(outp, 'rb').read()).hexdigest())
def settled():
    res = {}
    for l in open(os.path.join(L.FT, 'results.jsonl')):
        try:
            t = json.loads(l)
            if t.get('status') == 'finalized' and t.get('result') in ('yes', 'no'): res[t['ticker']] = t['result']
        except Exception: pass
    return res
def look(name, payload):
    p = os.path.join(H, f'exp218_LOOK_{name}.json')
    if os.path.exists(p): return 'LOOK ALREADY TAKEN'
    json.dump(payload, open(p, 'w'), indent=1, default=float); return 'LOOK WRITTEN'
def score():
    st = dict(ts=now().isoformat(timespec='seconds'), forward_from=START); res = settled()
    tk = []
    for p in sorted(glob.glob(os.path.join(H, 'exp218_pairs_*.json'))):
        P = json.load(open(p))
        for t in P['tickets']:
            ys = [(None if l['ticker'] not in res else float(res[l['ticker']] == l['side'])) for l in t['legs']]
            out = 'LOSS' if any(y == 0.0 for y in ys if y is not None) else ('WIN' if all(y == 1.0 for y in ys) else 'PENDING')
            tk.append(dict(slate=P['slate'], id=t['id'], kind=t['kind'], target=t['target'], n_legs=t['n_legs'], posted=t['posted_multiple'], fill=t['fill_multiple'], outcome=out, ret_per_dollar=(t['fill_multiple'] - 1 if out == 'WIN' else (-1.0 if out == 'LOSS' else None))))
        st.setdefault('pairs_files', []).append(os.path.basename(p)); st.setdefault('unbuildable', []).extend([dict(slate=P['slate'], **u) for u in P['unbuildable']])
    f = pd.DataFrame(tk); st['tickets'] = {}
    if len(f):
        for (kind, T), g in f.groupby(['kind', 'target']):
            r = g[g.outcome != 'PENDING']; st['tickets'][f'{kind}{T}'] = dict(n=len(g), resolved=len(r), wins=int((r.outcome == 'WIN').sum()), mean_ret_per_dollar=round(float(r.ret_per_dollar.mean()), 4) if len(r) else None)
    tr = M.load_tr(START, END); st['TR'] = L.idea56(tr)
    if len(tr):
        A = M.band_mask(tr, .55, .70).values; B = M.band_mask(tr, .85, .95, True).values
        g = M.gap(tr, A, B, 'e'); st['IDEA288_leg_band'] = g
        st['IDEA288_bands_e'] = {nm: M.stat_cell(tr[M.band_mask(tr, lo, hi, nm == '.85-.95')], 'e') for nm, lo, hi in (('.55-.70', .55, .70), ('.70-.85', .70, .85), ('.85-.95', .85, .95))}
        st['IDEA288_by_cat_descriptive'] = {c: dict(short_n=int((A & (tr.cat == c).values).sum()), long_n=int((B & (tr.cat == c).values).sum())) for c in sorted(tr.cat.unique())}
        if 'gap_pp' in g:
            trig = min(g['dates_A'], g['dates_B']) >= 10 and g['n_A'] >= 300 and g['n_B'] >= 300; g['trigger_met'] = bool(trig)
            if trig: g['PASS'] = bool(g['gap_pp'] >= 2 and g['CI95_pp'][0] > 0); g['look'] = look('IDEA288', g)
        d = tr[tr.p.notna() & (tr.p >= .80) & (tr.ask >= .80) & (tr.ask < .85)].copy()
        if len(d):
            bl = (d.p < d.ask).values; ab = (d.p >= d.ask + .03).values; g = M.gap(d, bl, ab, 'e'); st['V285c_TR'] = dict(**L.idea56(d), **g)
            if 'gap_pp' in g:
                trig = g['n_A'] >= 400 and g['n_B'] >= 400 and min(g['dates_A'], g['dates_B']) >= 10; st['V285c_TR']['trigger_met'] = bool(trig)
                if trig: st['V285c_TR']['PASS'] = bool(g['gap_pp'] >= 3 and g['CI95_pp'][0] > 0); st['V285c_TR']['look'] = look('V285c', st['V285c_TR'])
        else: st['V285c_TR'] = dict(n_legs=0)
    else: st['IDEA288_leg_band'] = dict(n_legs=0); st['V285c_TR'] = dict(n_legs=0)
    lg = M.load_lg(); lg = lg[(lg.legdate >= START) & lg.p.notna() & (lg.p >= .80) & (lg.ask >= .80) & (lg.ask < .85)]
    st['V285c_LG_descriptive'] = dict(**L.idea56(lg), n_BELOW=int((lg.p < lg.ask).sum()), n_ABOVE=int((lg.p >= lg.ask + .03).sum())) if len(lg) else dict(n_legs=0)
    open(LOG, 'a').write(json.dumps(st, default=float) + '\n'); print(json.dumps(st, default=float)[:3500])
if __name__ == '__main__':
    if len(sys.argv) > 2 and sys.argv[1] == 'freeze': freeze(sys.argv[2])
    else: score()
